"""Editorial workflow: verification in every language, human approval gates.

Nothing is published without a named human editor. Approval of an edition
is refused while any gate fails; the reasons are returned to the panel.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .config import LANGS
from .countries import profile
from .rules.loaded_terms import Term
from .rules.language import allowed_numbers
from .rules.verifier import ClaimRef, verify_brief

MIN_EVENTS, MAX_EVENTS = 6, 12  # a country's edition; see event_limits


def event_limits(country_id: str) -> tuple[int, int]:
    """Fewest and most events an edition may have: 6-12 for a country, 5-8 for the international section."""
    p = profile(country_id)
    return p.min_events, p.max_events


def load_terms(s: Session, country_id: str, lang: str | None = None, at: date | None = None) -> list[Term]:
    at = at or date.today()
    q = select(m.LoadedTerm).where(m.LoadedTerm.country_id == country_id, m.LoadedTerm.vigente_desde <= at)
    if lang:
        q = q.where(m.LoadedTerm.idioma == lang)
    return [Term(t.termino, t.patron, t.idioma, t.permitido_si, t.alternativa) for t in s.scalars(q)
            if t.vigente_hasta is None or t.vigente_hasta >= at]


def claim_refs(s: Session, event_ids: list[int] | None = None) -> dict[str, ClaimRef]:
    q = select(m.Claim)
    if event_ids is not None:
        q = q.where(m.Claim.event_id.in_(event_ids))
    return {c.codigo: claim_ref(c) for c in s.scalars(q)}


def claim_ref(c: m.Claim) -> ClaimRef:
    nums = allowed_numbers(c.texto_normalizado, "pt")
    if c.valor is not None:
        nums.add(float(c.valor))
    return ClaimRef(c.codigo, c.event_id, c.modo, c.medida, c.valor, c.estado or "aceptada", frozenset(nums))


def translation_of(s: Session, tipo: str, sid: int, campo: str, lang: str) -> m.Translation | None:
    return s.scalars(select(m.Translation).where(m.Translation.source_tipo == tipo, m.Translation.source_id == sid,
                                                 m.Translation.campo == campo, m.Translation.idioma == lang)).first()


def verify_brief_all_languages(s: Session, brief: m.NeutralBrief) -> dict:
    event = s.get(m.Event, brief.event_id)
    claims = claim_refs(s, [brief.event_id])
    out = {}
    sents = s.scalars(select(m.BriefSentence).where(m.BriefSentence.brief_id == brief.id)
                      .order_by(m.BriefSentence.orden)).all()
    src = profile(event.country_id).source_lang
    for lang in LANGS:
        terms = load_terms(s, event.country_id, lang)
        rows = []
        missing = []
        for st in sents:
            if lang == src:
                rows.append({"orden": st.orden, "texto": st.texto, "claim_ids": st.claim_ids})
            else:
                tr = translation_of(s, "brief_sentence", st.id, "texto", lang)
                if tr is None:
                    missing.append(st.orden)
                    continue
                if sorted(tr.claim_ids) != sorted(st.claim_ids):
                    missing.append(st.orden)
                rows.append({"orden": st.orden, "texto": tr.texto, "claim_ids": tr.claim_ids})
        res = verify_brief(rows, brief.event_id, claims, terms, lang).as_dict()
        for o in missing:
            res["ok"] = False
            res["issues"].append({"orden": o, "codigo": "traduccion_faltante_o_claims_distintos",
                                  "detalle": "Tradução ausente ou com claim_ids diferentes do original"})
        out[lang] = res
    return out


def approve_brief(s: Session, brief: m.NeutralBrief, editor: str, comentarios: str = "") -> None:
    result = verify_brief_all_languages(s, brief)
    brief.verificacion = result
    if not all(r["ok"] for r in result.values()):
        raise ValueError("A crônica não passou no verificador em todas as línguas; não pode ser aprovada.")
    brief.estado = "aprobada"
    s.add(m.HumanReview(target_tipo="brief", target_id=brief.id, revisor=editor, decision="aprobada",
                        comentarios=comentarios))


def mark_translation_reviewed(s: Session, tr: m.Translation, editor: str) -> None:
    tr.metodo = "maquina_revisada"
    tr.revisor = editor
    tr.fecha = datetime.now(timezone.utc)


def edition_gates(s: Session, ed: m.Edition) -> list[str]:
    problems: list[str] = []
    n = len(ed.events)
    low, high = event_limits(ed.country_id)
    if not ed.es_demo and not (low <= n <= high):
        problems.append(f"A edição tem {n} eventos; o intervalo é {low}–{high}.")
    for ee in ed.events:
        ev = ee.event
        brief = s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ev.id,
                                                      m.NeutralBrief.edition_id == ed.id)
                          .order_by(m.NeutralBrief.version.desc())).first()
        if brief is None:
            problems.append(f"[{ev.slug}] sem crônica")
            continue
        if brief.estado != "aprobada":
            problems.append(f"[{ev.slug}] crônica não aprovada por editor (estado: {brief.estado})")
        if ev.tema_excepcional and not ev.razon_inclusion_confirmada_por:
            problems.append(f"[{ev.slug}] inclusão excepcional sem confirmação do editor")
        for v in s.scalars(select(m.Visual).where(m.Visual.event_id == ev.id, m.Visual.edition_id == ed.id)):
            if v.estado not in ("verificada", "aprobada"):
                problems.append(f"[{ev.slug}] peça visual {v.tipo} não verificada")
    return problems


FOREIGN_OUT = "exterior"  # human_review decision: taken off a country's page because it is foreign news (D87)


def _withdrawals(s: Session, ed: m.Edition) -> dict[int, m.HumanReview]:
    """Event id -> the decision that keeps it out of this edition."""
    last: dict[int, m.HumanReview] = {}
    for r in s.scalars(select(m.HumanReview).where(m.HumanReview.target_tipo == f"edicao_{ed.id}")
                       .order_by(m.HumanReview.id)):
        last[r.target_id] = r
    return {ev_id: r for ev_id, r in last.items() if r.decision in ("retirada", FOREIGN_OUT)}


def withdrawn_events(s: Session, ed: m.Edition) -> set[int]:
    """Events the editor took out of this edition and has not put back. Drafting never re-adds them (D71)."""
    return set(_withdrawals(s, ed))


def moved_abroad(s: Session, ed: m.Edition) -> dict[int, datetime]:
    """Event id -> when it left this edition for being foreign news. The site keeps a notice at its address (D87)."""
    return {ev_id: r.fecha for ev_id, r in _withdrawals(s, ed).items() if r.decision == FOREIGN_OUT}


def reorder_by_impact(ed: m.Edition) -> None:
    """Cover order follows impact, not insertion order."""
    for k, ee in enumerate(sorted(ed.events, key=lambda x: (-x.event.impacto, x.event_id))):
        ee.orden = k


def withdraw_event(s: Session, ed: m.Edition, event_id: int, editor: str, motivo: str, exterior: bool = False) -> None:
    """Take an event out of an edition. Its chronicle, claims and articles stay in the database.

    A published edition only lets go of foreign news (exterior=True), because the site tells readers that reason (D87)."""
    if exterior and not profile(ed.country_id).con_eje:
        raise ValueError("A seção Internacional não tem notícias do exterior para retirar.")
    if ed.estado == "publicada" and not exterior:
        raise ValueError("A edição já foi publicada; não é possível retirar eventos.")
    ee = next((x for x in ed.events if x.event_id == event_id), None)
    if ee is None:
        raise ValueError("O evento não está nesta edição.")
    low = event_limits(ed.country_id)[0]
    if len(ed.events) <= low:
        raise ValueError(f"A edição tem {len(ed.events)} eventos e o mínimo é {low}; não é possível retirar mais.")
    s.delete(ee)
    s.add(m.HumanReview(target_tipo=f"edicao_{ed.id}", target_id=event_id, revisor=editor,
                        decision=FOREIGN_OUT if exterior else "retirada",
                        comentarios=motivo))
    # Its chronicle no longer needs a decision: close what is pending about it in the queue.
    briefs = [str(i) for i in s.scalars(select(m.NeutralBrief.id).where(m.NeutralBrief.event_id == event_id,
                                                                        m.NeutralBrief.edition_id == ed.id))]
    for it in s.scalars(select(m.ReviewItem).where(m.ReviewItem.target_tipo == "brief", m.ReviewItem.target_id.in_(briefs),
                                                   m.ReviewItem.estado == "pendiente")):
        it.estado, it.resuelto_por, it.resuelto_en = "descartado", editor, datetime.now(timezone.utc)
        it.resolucion = "Evento retirado da edição"
    s.flush()
    s.refresh(ed)
    reorder_by_impact(ed)


def restore_event(s: Session, ed: m.Edition, event_id: int, editor: str) -> None:
    """Undo withdraw_event. The chronicle comes back in the state it had."""
    out = _withdrawals(s, ed).get(event_id)
    if out is None:
        raise ValueError("O evento não foi retirado desta edição.")
    if ed.estado == "publicada" and out.decision != FOREIGN_OUT:
        raise ValueError("A edição já foi publicada; não é possível devolver eventos.")
    high = event_limits(ed.country_id)[1]
    if len(ed.events) >= high:
        raise ValueError(f"A edição já tem o máximo de {high} eventos.")
    s.add(m.EditionEvent(edition_id=ed.id, event_id=event_id, orden=len(ed.events), version_evento=1))
    s.add(m.HumanReview(target_tipo=f"edicao_{ed.id}", target_id=event_id, revisor=editor, decision="devolvida"))
    s.flush()
    s.refresh(ed)
    reorder_by_impact(ed)


def approve_edition(s: Session, ed: m.Edition, editor: str) -> list[str]:
    problems = edition_gates(s, ed)
    if problems:
        return problems
    ed.estado = "publicada"
    ed.aprobada_por = editor
    ed.publicada_en = datetime.now(timezone.utc)
    s.add(m.HumanReview(target_tipo="edition", target_id=ed.id, revisor=editor, decision="aprobada"))
    return []
