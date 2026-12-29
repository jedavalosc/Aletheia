"""Weekly pipeline entrypoint: python -m app.pipeline.weekly [--forcar]

Idempotent. Safe to trigger more often than weekly (Fly's --schedule cannot
pin an exact time): it acts only between Saturday 00:00 and Monday 06:00 BRT,
i.e. after the Friday 23:59 ingestion cutoff and before publication, and only
if the week's draft edition does not exist yet. The weekend is for human review.

Stages:  ingest -> normalise/dedupe -> embed+entities -> cluster (7-day window)
         -> atomic claims -> cross-article alignment -> framing | coverage |
         selection + constrained drafting -> sentence verifier -> human review
         -> translation -> static site on approval.
Implemented: collection (step 1), grouping into candidate events (step 2),
the stages that run on loaded events (selection, coverage, blind spots,
framing, verifier, standard visuals), claim extraction with cross-check (step 3),
edition assembly and constrained drafting in three languages (step 4), outlet positions (step 5).
See docs/agentes.md.
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from .. import models as m
from ..analytics.core import run_event
from ..analytics.visuals import build_standard_visuals
from ..chat.store import purge_expired
from ..config import get_settings
from ..countries import profile
from ..db import session
from ..editorial import verify_brief_all_languages
from ..llm import ProviderUnavailable, balance, complete

BRT = ZoneInfo("America/Sao_Paulo")
log = logging.getLogger("aletheia.pipeline")


def _zone(country_id: str | None = None):
    return profile(country_id or get_settings().country_code).zone


def week_window(now: datetime, country_id: str | None = None) -> dict | None:
    """Return the edition window if the pipeline should run now, else None (local time of the country)."""
    local = now.astimezone(_zone(country_id))
    wd = local.weekday()  # Monday = 0
    if wd in (5, 6):
        monday = (local - timedelta(days=wd)).replace(hour=0, minute=0, second=0, microsecond=0)
    elif wd == 0 and local.hour < 6:
        monday = (local - timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        return None
    return {"semana_inicio": monday, "semana_fin": monday + timedelta(days=6, hours=23, minutes=59),
            "corte_ingesta": monday + timedelta(days=4, hours=23, minutes=59),
            "publicacion_prevista": monday + timedelta(days=7, hours=6)}


def window_for_monday(monday, country_id: str | None = None) -> dict:
    """Edition window of the week starting on `monday` (a date)."""
    start = datetime.combine(monday, datetime.min.time(), _zone(country_id))
    return week_window(start + timedelta(days=5), country_id)


def ensure_edition(s, country: str, win: dict) -> m.Edition:
    ed = s.scalars(select(m.Edition).where(m.Edition.country_id == country, m.Edition.semana_inicio == win["semana_inicio"],
                                           m.Edition.es_demo.is_(False))).first()
    if ed is not None:
        return ed
    last = s.scalars(select(m.Edition).where(m.Edition.country_id == country, m.Edition.es_demo.is_(False))
                     .order_by(m.Edition.numero.desc())).first()
    ed = m.Edition(country_id=country, numero=(last.numero + 1) if last else 1, estado="borrador", **win)
    s.add(ed)
    s.flush()
    log.info("Edição n.º %s criada em rascunho.", ed.numero)
    return ed


def ingest(window: dict) -> dict:
    """Step 1 (collection) runs every two hours during the week; one more pass here
    catches anything published just before the cutoff."""
    from ..agents.collect import collect
    with session() as s:
        return collect(s, get_settings().country_code, disparado_por="pipeline")


def group(window: dict) -> dict:
    """Step 2: group the week's articles into candidate events (agent + gates)."""
    from ..agents.cluster import cluster_week
    with session() as s:
        return cluster_week(s, get_settings().country_code, window["semana_inicio"].date(), disparado_por="pipeline")


def positions(window: dict) -> dict:
    """Step 5: outlet positions (two model annotators + agreement gate), renewed every 28 days."""
    if not profile(get_settings().country_code).con_eje:
        return {"omitido": "seção sem eixo político"}
    from ..agents.positions import estimate_positions
    with session() as s:
        return estimate_positions(s, get_settings().country_code, window["semana_inicio"].date(), disparado_por="pipeline")


def extract(window: dict) -> dict:
    """Step 3: atomic claims with an independent cross-check (agent + checker + gates)."""
    from ..agents.extract import extract_week
    with session() as s:
        return extract_week(s, get_settings().country_code, window["semana_inicio"].date(), disparado_por="pipeline")


def draft(window: dict) -> dict:
    """Step 4: assemble the edition and draft each chronicle (agent + code verifier + checker + translation)."""
    from ..agents.draft import draft_edition
    with session() as s:
        ed = s.scalars(select(m.Edition).where(m.Edition.country_id == get_settings().country_code,
                                               m.Edition.semana_inicio == window["semana_inicio"],
                                               m.Edition.es_demo.is_(False))).first()
        return draft_edition(s, ed, disparado_por="pipeline")


def preflight() -> dict:
    """Before spending an hour on the week: check that the model account answers at all.

    Raises ProviderUnavailable when the account is refused (no credit, suspended, bad key, retired model), so the run
    stops before collection instead of failing hundreds of calls one by one (editions 8 to 10, D61).
    A low balance only warns."""
    cfg = get_settings()
    out: dict = {}
    seen = set()
    for role, key, base_url in (("agent", cfg.agent_api_key, cfg.agent_base_url),
                                ("verifier", cfg.verifier_api_key, cfg.verifier_base_url),
                                ("translator", cfg.translator_api_key, cfg.translator_base_url)):
        if not key:
            raise ProviderUnavailable(f"Sem chave de modelo para o papel {role}.")
        b = balance(cfg, role)
        if b is not None:
            out[f"saldo_{role}"] = b
            if b <= 0:
                raise ProviderUnavailable(f"Saldo do provedor esgotado ({b}) para o papel {role}.")
        if (key, base_url, cfg.model_for(role)) in seen:  # each model is tried: one can be retired alone (D69)
            continue
        seen.add((key, base_url, cfg.model_for(role)))
        try:
            complete(cfg, "Answer with one word.", "ping", json_mode=False, max_tokens=16, role=role)
        except ProviderUnavailable:
            raise
        except Exception as e:  # noqa: BLE001 - a transient error is not a reason to skip the week
            log.warning("Pré-verificação do modelo (%s) falhou sem recusar a conta: %s", role, e)
        out[f"ok_{role}"] = True
    return out


def _alert(country: str, tipo: str, target_tipo: str, target_id, motivo: str, datos: dict | None = None) -> None:
    """A priority-1 item in the editor's queue, deduplicated while pending."""
    with session() as s:
        existing = s.scalars(select(m.ReviewItem).where(m.ReviewItem.tipo == tipo, m.ReviewItem.target_tipo == target_tipo,
                                                        m.ReviewItem.target_id == str(target_id),
                                                        m.ReviewItem.estado == "pendiente")).first()
        if existing:
            existing.motivo, existing.datos = motivo, {**existing.datos, **(datos or {})}
            return
        s.add(m.ReviewItem(country_id=country, tipo=tipo, target_tipo=target_tipo, target_id=str(target_id),
                           motivo=motivo, datos=datos or {}, prioridad=1))


def run(force: bool = False, now: datetime | None = None, monday: date | None = None) -> int:
    """monday: produce that week's edition instead of the current one, at any time."""
    now = now or datetime.now(timezone.utc)
    country = get_settings().country_code
    tzl = profile(country).tz_label["pt"]
    with session() as s:
        purge_expired(s)
    win = window_for_monday(monday, country) if monday else week_window(now, country)
    if monday and now > win["semana_fin"]:
        win["corte_ingesta"] = win["semana_fin"]  # produced afterwards, with the whole week: the page must say so
    if win is None and not force:
        log.info("[%s] Fora da janela de produção (sábado 00:00 a segunda 06:00, %s). Nada a fazer.", country, tzl)
        return 0
    if win is None:
        local = now.astimezone(_zone(country))
        monday = (local - timedelta(days=local.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        win = week_window(monday + timedelta(days=5), country)
    with session() as s:
        ed = s.scalars(select(m.Edition).where(m.Edition.country_id == country,
                                               m.Edition.semana_inicio == win["semana_inicio"],
                                               m.Edition.es_demo.is_(False))).first()
        if ed is not None and ed.estado in ("aprobada", "publicada"):
            log.info("Edição n.º %s já aprovada; nada a recalcular.", ed.numero)
            return 0
        if ed is None:
            ed = ensure_edition(s, country, win)
        ed_id, ed_num = ed.id, ed.numero
    try:
        log.info("Pré-verificação: %s", preflight())
        log.info("Recoleção: %s", ingest(win))
        log.info("Agrupamento: %s", group(win))
        log.info("Posições: %s", positions(win))
        log.info("Afirmações: %s", extract(win))
        log.info("Redação: %s", draft(win))
    except ProviderUnavailable as e:
        msg = (f"O provedor de modelos recusou a conta ou o modelo: a edição n.º {ed_num} ficou em rascunho, sem crônicas. "
               f"Recarregue o saldo (ou corrija a chave ou o modelo) e rode o pipeline de novo pelo GitHub (weekly-pipeline, "
               f"opção forçar) antes de segunda 06:00 ({tzl}).")
        _alert(country, "provedor_sem_credito", "edition", ed_id, msg, {"erro": str(e)[:500]})
        log.error("%s Erro: %s", msg, e)
        print(f"::error title=Pipeline parado::{msg}", flush=True)
        return 2
    with session() as s:
        ed = s.scalars(select(m.Edition).where(m.Edition.country_id == country,
                                               m.Edition.semana_inicio == win["semana_inicio"],
                                               m.Edition.es_demo.is_(False))).first()
        for ee in ed.events:
            run_event(s, ed, ee.event)
            for b in s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ee.event_id,
                                                            m.NeutralBrief.edition_id == ed.id)):
                b.verificacion = verify_brief_all_languages(s, b)
                # The code verifier can only downgrade here: a chronicle the drafting run rejected
                # (failed faithfulness check or title) stays rejected until the editor acts.
                if b.estado != "aprobada" and not all(r["ok"] for r in b.verificacion.values()):
                    b.estado = "rechazada"
        build_standard_visuals(s, ed)
        n_art = len(set(s.scalars(select(m.Article.outlet_id).where(m.Article.fecha_pub >= ed.semana_inicio,
                                                                   m.Article.fecha_pub <= ed.corte_ingesta))))
        _ingestion_alerts(s, ed)
        n_briefs = len(list(s.scalars(select(m.NeutralBrief.id).where(m.NeutralBrief.edition_id == ed.id))))
        ed.estado = "en_revision"
        log.info("Edição n.º %s em revisão: %d eventos, %d veículos ativos.", ed.numero, len(ed.events), n_art)
        ed_id, ed_num, n_events = ed.id, ed.numero, len(ed.events)
    if n_events == 0 or n_briefs == 0:
        msg = (f"A edição n.º {ed_num} terminou sem {'eventos' if n_events == 0 else 'crônicas'}. "
               f"Veja em Corridas qual etapa falhou antes de rodar de novo.")
        _alert(country, "edicion_vacia", "edition", ed_id, msg, {"eventos": n_events, "cronicas": n_briefs})
        log.error(msg)
        print(f"::error title=Edição vazia::{msg}", flush=True)
        return 3
    return 0


def _ingestion_alerts(s, ed: m.Edition) -> None:
    """Alert when a pole's active outlets drop sharply versus the previous edition:
    it may be a technical failure, not a blind spot."""
    if not profile(ed.country_id).con_eje:
        return
    from ..analytics.core import active_outlets, pole_members
    prev = s.scalars(select(m.Edition).where(m.Edition.country_id == ed.country_id, m.Edition.numero == ed.numero - 1,
                                             m.Edition.es_demo.is_(False))).first()
    if prev is None:
        return
    axis = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == ed.country_id, m.Cleavage.tipo == "principal",
                                              m.Cleavage.activo.is_(True))).first()
    now_a, prev_a = active_outlets(s, ed), active_outlets(s, prev)
    for pm in pole_members(s, axis, ed.corte_ingesta):
        a, b = len(pm.outlet_ids & now_a), len(pm.outlet_ids & prev_a)
        if b and a < 0.6 * b:
            log.error("ALERTA de ingestão: polo %s caiu de %d para %d veículos ativos. Verificar coletores antes de "
                      "interpretar cobertura.", pm.pole.slug, b, a)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--forcar", action="store_true", help="Roda fora da janela (sábado a segunda 06:00, hora local do país em COUNTRY)")
    ap.add_argument("--semana", type=date.fromisoformat, help="Segunda-feira da semana a produzir (AAAA-MM-DD), em qualquer momento")
    a = ap.parse_args()
    if a.semana and a.semana.weekday() != 0:
        ap.error("--semana precisa ser uma segunda-feira")
    sys.exit(run(a.forcar, monday=a.semana))
