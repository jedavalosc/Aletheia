"""Editorial panel (protected). Server-rendered, minimal, Portuguese.

Every approval records the editor's name. Publication is refused while any
gate fails (app/editorial.edition_gates)."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from . import models as m
from .config import get_settings
from .countries import ALL, profile
from .db import session
from .editorial import (approve_brief, approve_edition, edition_gates, mark_translation_reviewed, restore_event,
                        verify_brief_all_languages, moved_abroad, withdraw_event, withdrawn_events)

EVENTS_PER_PAGE = 40  # a real week has hundreds of events and thousands of articles
router = APIRouter(prefix="/admin")
security = HTTPBasic(auto_error=False)
env = Environment(loader=FileSystemLoader(Path(__file__).parent / "admin_templates"), autoescape=select_autoescape(["html"]))


SESSION_COOKIE = "aletheia_painel"
SESSION_SECONDS = 12 * 3600


def _valid_login(username: str, password: str) -> bool:
    st = get_settings()
    ok_user = secrets.compare_digest(username.encode(), st.admin_user.encode())
    ok_pass = secrets.compare_digest(password.encode(), st.admin_password.encode())
    return ok_user and ok_pass


def _session_mac(expires: str) -> str:
    # Keyed by the password, so changing ADMIN_PASSWORD closes every open session.
    st = get_settings()
    return hmac.new(st.admin_password.encode(), f"session:{st.admin_user}:{expires}".encode(), hashlib.sha256).hexdigest()


def session_token(now: float | None = None) -> str:
    expires = str(int((now or time.time()) + SESSION_SECONDS))
    return f"{expires}.{_session_mac(expires)}"


def _valid_session(token: str | None) -> bool:
    expires, _, mac = (token or "").partition(".")
    if not (expires.isascii() and expires.isdigit()) or int(expires) < time.time():
        return False
    return hmac.compare_digest(_session_mac(expires).encode(), mac.encode())


def _require_password() -> None:
    if not get_settings().admin_password:
        raise HTTPException(503, "Painel desativado: defina ADMIN_PASSWORD.")


def editor(request: Request, creds: HTTPBasicCredentials | None = Depends(security)) -> str:
    """Signed-in editor: session cookie from /admin/entrar, or HTTP Basic (scripts)."""
    _require_password()
    if _valid_session(request.cookies.get(SESSION_COOKIE)):
        return get_settings().admin_user
    if creds is not None and _valid_login(creds.username, creds.password):
        return creds.username
    if creds is None and request.method == "GET" and "text/html" in request.headers.get("accept", ""):
        raise HTTPException(303, headers={"Location": "/admin/entrar"})
    raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})


@router.get("/entrar")
def login_page():
    _require_password()
    return HTMLResponse(env.get_template("login.html").render(erro=False))


@router.post("/entrar")
def login(usuario: str = Form(""), senha: str = Form("")):
    _require_password()
    if not _valid_login(usuario.strip(), senha):
        time.sleep(1)  # slows password guessing; this route runs in the thread pool
        return HTMLResponse(env.get_template("login.html").render(erro=True), status_code=401)
    resp = RedirectResponse("/admin", status_code=303)
    resp.set_cookie(SESSION_COOKIE, session_token(), max_age=SESSION_SECONDS, path="/admin", httponly=True,
                    samesite="strict", secure=get_settings().public_base_url.startswith("https://"))
    return resp


@router.post("/sair")
def logout():
    resp = RedirectResponse("/admin/entrar", status_code=303)
    resp.delete_cookie(SESSION_COOKIE, path="/admin")
    return resp


def csrf_token(user: str) -> str:
    key = (get_settings().admin_password or "").encode()
    return hmac.new(key, f"csrf:{user}".encode(), hashlib.sha256).hexdigest()


def check_csrf(user: str, token: str) -> None:
    if not hmac.compare_digest(csrf_token(user), token or ""):
        raise HTTPException(403, "CSRF")


COUNTRY_COOKIE = "aletheia_pais"


def current_country(request: Request) -> str:
    """Country the editor is working on: chosen in the panel header (cookie), else COUNTRY."""
    c = (request.cookies.get(COUNTRY_COOKIE) or "").upper()
    return c if c in ALL else get_settings().country_code


def page(name: str, user: str, pais: str | None = None, **kw) -> HTMLResponse:
    paises = [{"id": p.id, "nombre": p.name("pt")} for p in ALL.values()]
    return HTMLResponse(env.get_template(name).render(user=user, csrf=csrf_token(user), pais=pais, paises=paises,
                                                      pais_nombre=profile(pais).name("pt") if pais else None, **kw))


def _back(url: str, msg: str = "") -> RedirectResponse:
    from urllib.parse import quote
    return RedirectResponse(f"{url}?msg={quote(msg)}" if msg else url, status_code=303)


@router.get("/pais/{code}")
def choose_country(code: str, request: Request, user: str = Depends(editor)):
    code = code.upper()
    if code not in ALL:
        raise HTTPException(404)
    resp = RedirectResponse("/admin", status_code=303)
    resp.set_cookie(COUNTRY_COOKIE, code, httponly=True, samesite="strict", secure=request.url.scheme == "https",
                    max_age=60 * 60 * 24 * 365, path="/admin")
    return resp


@router.get("", response_class=HTMLResponse)
def home(request: Request, user: str = Depends(editor), pais: str = Depends(current_country)):
    with session() as s:
        eds = s.scalars(select(m.Edition).where(m.Edition.country_id == pais).order_by(m.Edition.numero.desc())).all()
        rows = [{"ed": e, "gates": edition_gates(s, e) if e.estado != "publicada" else []} for e in eds]
        disputes = s.scalars(select(m.Dispute).where(m.Dispute.estado == "recibida")).all()
        sugs = s.scalars(select(m.ChatSuggestion).where(m.ChatSuggestion.estado == "pendiente")).all()
        country = s.get(m.Country, pais)
        n_queue = len(s.scalars(select(m.ReviewItem.id).where(m.ReviewItem.estado == "pendiente",
                                                              m.ReviewItem.country_id == pais)).all())
        last_runs = s.scalars(select(m.AgentRun).where(m.AgentRun.country_id == pais)
                              .order_by(m.AgentRun.id.desc()).limit(5)).all()
        return page("home.html", user, pais=pais, rows=rows, n_disputes=len(disputes), n_sugs=len(sugs), country=country,
                    n_queue=n_queue, last_runs=last_runs, msg=request.query_params.get("msg"))


@router.get("/edicao/{ed_id}", response_class=HTMLResponse)
def edition_page(ed_id: int, request: Request, user: str = Depends(editor)):
    with session() as s:
        ed = s.get(m.Edition, ed_id) or _404()
        events = []
        for ee in ed.events:
            ev = ee.event
            brief = s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ev.id, m.NeutralBrief.edition_id == ed.id)
                              .order_by(m.NeutralBrief.version.desc())).first()
            trs = []
            if brief:
                for st in brief.sentences:
                    for tr in s.scalars(select(m.Translation).where(m.Translation.source_tipo == "brief_sentence",
                                                                    m.Translation.source_id == st.id)):
                        trs.append({"tr": tr, "orig": st.texto})
            events.append({
                "ev": ev, "brief": brief, "translations": trs,
                "claims": s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id)).all(),
                "flags": [(f, s.get(m.Pole, f.pole_id)) for f in s.scalars(select(m.BlindspotFlag).where(m.BlindspotFlag.event_id == ev.id))],
                "visuals": s.scalars(select(m.Visual).where(m.Visual.event_id == ev.id, m.Visual.edition_id == ed.id)).all(),
                "articles": s.execute(
                    select(m.Article.id, m.Article.titular, m.Outlet.nombre)
                    .join(m.ArticleEvent, m.ArticleEvent.article_id == m.Article.id)
                    .join(m.Outlet, m.Outlet.id == m.Article.outlet_id)
                    .where(m.ArticleEvent.event_id == ev.id).order_by(m.Article.id)).all(),
            })
        # Targets for moving an article: this country and week only, listed once in the page (D74).
        targets = s.execute(select(m.Event.id, m.Event.titulo_provisional)
                            .where(m.Event.country_id == ed.country_id, m.Event.semana_inicio == ed.semana_inicio)
                            .order_by(m.Event.impacto.desc(), m.Event.id)).all()
        withdrawn = [s.get(m.Event, i) for i in sorted(withdrawn_events(s, ed))]
        abroad = set(moved_abroad(s, ed))
        return page("edition.html", user, ed=ed, withdrawn=withdrawn, abroad=abroad, country_page=profile(ed.country_id).con_eje, events=events, gates=edition_gates(s, ed), targets=targets,
                    msg=request.query_params.get("msg"))


def _404():
    raise HTTPException(404)


@router.post("/cronica/{brief_id}/aprovar")
def approve_brief_route(brief_id: int, nome: str = Form(...), comentarios: str = Form(""), csrf: str = Form(...),
                        user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        b = s.get(m.NeutralBrief, brief_id) or _404()
        try:
            approve_brief(s, b, nome.strip(), comentarios)
            msg = "Crônica aprovada."
        except ValueError as e:
            msg = str(e)
        return _back(f"/admin/edicao/{b.edition_id}", msg)


@router.post("/cronica/{brief_id}/verificar")
def reverify(brief_id: int, csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        b = s.get(m.NeutralBrief, brief_id) or _404()
        b.verificacion = verify_brief_all_languages(s, b)
        if b.estado != "aprobada":
            b.estado = "verificada" if all(r["ok"] for r in b.verificacion.values()) else "rechazada"
        return _back(f"/admin/edicao/{b.edition_id}", "Verificação refeita.")


@router.post("/cronica/{brief_id}/rejeitar")
def reject_brief(brief_id: int, nome: str = Form(...), comentarios: str = Form(...), csrf: str = Form(...),
                 user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        b = s.get(m.NeutralBrief, brief_id) or _404()
        b.estado = "rechazada"
        s.add(m.HumanReview(target_tipo="brief", target_id=b.id, revisor=nome.strip(), decision="rechazada", comentarios=comentarios))
        return _back(f"/admin/edicao/{b.edition_id}", "Crônica devolvida.")


@router.post("/evento/{ev_id}/confirmar-inclusao")
def confirm_inclusion(ev_id: int, ed_id: int = Form(...), nome: str = Form(...), csrf: str = Form(...),
                      user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        ev = s.get(m.Event, ev_id) or _404()
        ev.razon_inclusion_confirmada_por = nome.strip()
        s.add(m.HumanReview(target_tipo="event", target_id=ev.id, revisor=nome.strip(), decision="aprobada",
                            comentarios="Inclusão excepcional confirmada: " + (ev.razon_inclusion or "")))
        return _back(f"/admin/edicao/{ed_id}", "Inclusão confirmada.")


async def _refresh_if_published(ed_id: int) -> str:
    """A change to a published edition shows at once: rebuild the site and the chat's corpus."""
    with session() as s:
        ed = s.get(m.Edition, ed_id)
        if ed is None or ed.estado != "publicada":
            return ""
    from .chat.service import invalidate_corpus
    from .main import rebuild_site
    await run_in_threadpool(rebuild_site)
    invalidate_corpus()
    return " Site regenerado."


@router.post("/evento/{ev_id}/retirar")
async def withdraw_event_route(ev_id: int, ed_id: int = Form(...), nome: str = Form(...), motivo: str = Form(""),
                               exterior: str = Form(""), csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    abroad = exterior == "1"
    if not abroad and not motivo.strip():
        return _back(f"/admin/edicao/{ed_id}", "Informe o motivo.")
    try:
        with session() as s:
            withdraw_event(s, s.get(m.Edition, ed_id) or _404(), ev_id, nome.strip(),
                           motivo.strip() or "Notícia do exterior sem vínculo com o país", abroad)
    except ValueError as e:
        return _back(f"/admin/edicao/{ed_id}", str(e))
    return _back(f"/admin/edicao/{ed_id}", "Evento retirado da edição." + await _refresh_if_published(ed_id))


@router.post("/evento/{ev_id}/devolver")
async def restore_event_route(ev_id: int, ed_id: int = Form(...), nome: str = Form(...), csrf: str = Form(...),
                              user: str = Depends(editor)):
    check_csrf(user, csrf)
    try:
        with session() as s:
            restore_event(s, s.get(m.Edition, ed_id) or _404(), ev_id, nome.strip())
    except ValueError as e:
        return _back(f"/admin/edicao/{ed_id}", str(e))
    return _back(f"/admin/edicao/{ed_id}", "Evento devolvido à edição." + await _refresh_if_published(ed_id))


@router.post("/traducao/{tr_id}/revisada")
def translation_reviewed(tr_id: int, ed_id: int = Form(...), nome: str = Form(...), texto: str = Form(...),
                         csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        tr = s.get(m.Translation, tr_id) or _404()
        tr.texto = texto.strip()
        mark_translation_reviewed(s, tr, nome.strip())
        # A changed translation invalidates the brief approval until re-verified and re-approved.
        st = s.get(m.BriefSentence, tr.source_id)
        b = s.get(m.NeutralBrief, st.brief_id)
        b.verificacion = verify_brief_all_languages(s, b)
        if not all(r["ok"] for r in b.verificacion.values()):
            b.estado = "rechazada"
        return _back(f"/admin/edicao/{ed_id}", "Tradução marcada como revisada.")


@router.post("/bandeira/{flag_id}")
def flag_state(flag_id: int, ed_id: int = Form(...), estado: str = Form(...), csrf: str = Form(...),
               user: str = Depends(editor)):
    check_csrf(user, csrf)
    if estado not in ("provisional", "confirmada", "descartada"):
        raise HTTPException(422)
    with session() as s:
        f = s.get(m.BlindspotFlag, flag_id) or _404()
        f.estado = estado
        return _back(f"/admin/edicao/{ed_id}", "Bandeira atualizada.")


def _redraft_job(ed_id: int, ev_id: int, instruction: str | None, user: str) -> None:
    from .agents.draft import draft_edition
    with session() as s:
        draft_edition(s, s.get(m.Edition, ed_id), [ev_id], redo=True, instruction=instruction or None,
                      disparado_por=f"editor:{user}")


@router.post("/evento/{ev_id}/redigir")
def redraft(ev_id: int, background: BackgroundTasks, ed_id: int = Form(...), instrucao: str = Form(""),
            csrf: str = Form(...), user: str = Depends(editor)):
    """Draft the chronicle again (new version), optionally with an editor instruction. Runs in the background:
    the drafter, checker and translator take one to two minutes."""
    check_csrf(user, csrf)
    if not get_settings().agent_api_key:
        return _back(f"/admin/edicao/{ed_id}", "Sem chave de modelo configurada (AGENT_API_KEY ou CHAT_API_KEY).")
    background.add_task(_redraft_job, ed_id, ev_id, instrucao.strip()[:1000], user)
    return _back(f"/admin/edicao/{ed_id}", "Redação iniciada: recarregue a página em dois minutos (ver Corridas).")


def _retranslate_job(brief_id: int, orden: int, user: str) -> None:
    from .agents.draft import retranslate_sentence
    with session() as s:
        b = s.get(m.NeutralBrief, brief_id)
        retranslate_sentence(s, b, orden, disparado_por=f"editor:{user}")
        b.verificacion = verify_brief_all_languages(s, b)
        b.estado = "verificada" if all(r["ok"] for r in b.verificacion.values()) else "rechazada"


@router.post("/oracao/{sent_id}/editar")
def edit_sentence(sent_id: int, background: BackgroundTasks, texto: str = Form(...), claim_ids: str = Form(...),
                  nome: str = Form(...), csrf: str = Form(...), user: str = Depends(editor)):
    """The editor rewrites one Portuguese sentence. Its machine translations are discarded and redone; the
    chronicle is verified again and needs a new approval."""
    check_csrf(user, csrf)
    with session() as s:
        st = s.get(m.BriefSentence, sent_id) or _404()
        b = s.get(m.NeutralBrief, st.brief_id)
        if b.estado == "aprobada":
            return _back(f"/admin/edicao/{b.edition_id}", "Crônica aprovada: redija uma nova versão para alterá-la.")
        old = st.texto
        st.texto = texto.strip()
        st.claim_ids = [c.strip() for c in claim_ids.replace(";", ",").split(",") if c.strip()]
        for tr in s.scalars(select(m.Translation).where(m.Translation.source_tipo == "brief_sentence",
                                                        m.Translation.source_id == st.id)):
            s.delete(tr)
        s.add(m.HumanReview(target_tipo="brief", target_id=b.id, revisor=nome.strip(), decision="cambios",
                            comentarios=f"Oração {st.orden} editada. Antes: {old}"))
        s.flush()
        b.verificacion = verify_brief_all_languages(s, b)
        b.estado = "rechazada"  # until translations are redone and verified
        ed_id, orden, bid = b.edition_id, st.orden, b.id
    if get_settings().agent_api_key:
        background.add_task(_retranslate_job, bid, orden, user)
        return _back(f"/admin/edicao/{ed_id}", "Oração editada; tradução em andamento (recarregue em um minuto).")
    return _back(f"/admin/edicao/{ed_id}", "Oração editada. Sem chave de modelo: traduza no bloco Traduções.")


@router.get("/posicoes", response_class=HTMLResponse)
def positions_page(request: Request, user: str = Depends(editor), pais: str = Depends(current_country)):
    from .agents.positions import EDITOR_TEXTS, actors_for, current_coders, editor_agreement, editor_sample, prompt_version
    from .analytics.core import positions_in_force
    with session() as s:
        country = pais
        axis = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == country, m.Cleavage.tipo == "principal",
                                                  m.Cleavage.activo.is_(True))).first()
        if axis is None:
            if not profile(country).con_eje:
                return _back("/admin", "A seção Internacional não tem eixo político nem posições de veículos.")
            return _back("/admin", f"{country}: sem eixo principal ativo (rode seed-pais --pais {country}).")
        poles = sorted(axis.poles, key=lambda p: p.orden)
        from datetime import datetime, timezone
        pos = positions_in_force(s, axis.id, datetime.now(timezone.utc))
        rows = []
        for oid, p in sorted(pos.items(), key=lambda kv: kv[1].score):
            o = s.get(m.Outlet, oid)
            if o.es_ficticio:
                continue
            side = poles[0].etiqueta if p.ic_superior < 0 else poles[1].etiqueta if p.ic_inferior > 0 else "sem polo (intervalo cruza zero)"
            rows.append({"o": o, "p": p, "side": side})
        agreement = editor_agreement(s, axis, current_coders(s, axis))
        sample = editor_sample(s, axis, user)
        last_run = s.scalars(select(m.AgentRun).where(m.AgentRun.tipo == "posiciones", m.AgentRun.country_id == country)
                             .order_by(m.AgentRun.id.desc())).first()
        return page("positions.html", user, pais=pais, axis=axis, poles=poles, rows=rows, agreement=agreement, sample=sample,
                    last_run=last_run, prompt=prompt_version(axis), actors=actors_for(axis), needed=EDITOR_TEXTS, msg=request.query_params.get("msg"))


@router.post("/posicoes/codificar")
async def positions_code(request: Request, user: str = Depends(editor)):
    """The editor's blind codes. Field names: v_<article_id> = -2..2 or 'na'."""
    form = await request.form()
    check_csrf(user, form.get("csrf", ""))
    with session() as s:
        axis_id = int(form.get("axis_id"))
        ev_of = {}
        n = 0
        for k, v in form.items():
            if not k.startswith("v_") or v == "":
                continue
            aid = int(k[2:])
            val = None if v == "na" else int(v)
            if val is not None and not -2 <= val <= 2:
                continue
            if aid not in ev_of:
                ev_of[aid] = s.scalars(select(m.PositionAnnotation.event_id).where(
                    m.PositionAnnotation.article_id == aid, m.PositionAnnotation.cleavage_id == axis_id)).first()
            exists = s.scalars(select(m.PositionAnnotation).where(
                m.PositionAnnotation.article_id == aid, m.PositionAnnotation.cleavage_id == axis_id,
                m.PositionAnnotation.codificador == f"editor:{user}")).first()
            if exists is None:
                s.add(m.PositionAnnotation(article_id=aid, event_id=ev_of[aid], cleavage_id=axis_id,
                                           codificador=f"editor:{user}", prompt_version="editor", valor=val))
                n += 1
        return _back("/admin/posicoes", f"{n} textos codificados.")


def _positions_job(user: str, pais: str) -> None:
    from .agents.positions import estimate_positions
    with session() as s:
        estimate_positions(s, pais, disparado_por=f"editor:{user}", force=True)


@router.post("/posicoes/estimar")
def positions_estimate(background: BackgroundTasks, csrf: str = Form(...), user: str = Depends(editor),
                       pais: str = Depends(current_country)):
    check_csrf(user, csrf)
    if not get_settings().agent_api_key:
        return _back("/admin/posicoes", "Sem chave de modelo configurada.")
    background.add_task(_positions_job, user, pais)
    return _back("/admin/posicoes", "Estimativa iniciada (alguns minutos); ver Corridas dos agentes.")


@router.post("/artigo/reatribuir")
def reassign_article(ed_id: int = Form(...), article_id: int = Form(...), from_event: int = Form(...),
                     to_event: int = Form(...), csrf: str = Form(...), user: str = Depends(editor)):
    """Manual merge/split primitive for clusters: move an article between events,
    then recompute coverage, framing and selection for both events."""
    check_csrf(user, csrf)
    from .analytics.core import run_event
    with session() as s:
        ae = s.get(m.ArticleEvent, (article_id, from_event)) or _404()
        target = s.get(m.Event, to_event)
        if target is None or to_event == from_event or target.country_id != s.get(m.Event, from_event).country_id:
            return _back(f"/admin/edicao/{ed_id}", "Evento de destino inválido.")
        s.delete(ae)
        s.flush()
        if s.get(m.ArticleEvent, (article_id, to_event)) is None:
            s.add(m.ArticleEvent(article_id=article_id, event_id=to_event, score_similitud=1.0, asignacion="manual"))
        s.flush()
        ed = s.get(m.Edition, ed_id)
        for eid in (from_event, to_event):
            ev = s.get(m.Event, eid)
            if ev and any(ee.event_id == eid for ee in ed.events):
                run_event(s, ed, ev)
        return _back(f"/admin/edicao/{ed_id}", "Artigo reatribuído; cobertura recalculada.")


@router.post("/edicao/{ed_id}/visuais")
def rebuild_visuals(ed_id: int, csrf: str = Form(...), user: str = Depends(editor)):
    """Build and check the edition's charts again, e.g. after a pole label changed (D74)."""
    check_csrf(user, csrf)
    from .analytics.visuals import build_standard_visuals
    with session() as s:
        ed = s.get(m.Edition, ed_id) or _404()
        if ed.estado == "publicada":
            return _back(f"/admin/edicao/{ed_id}", "Edição já publicada: as peças visuais não mudam.")
        build_standard_visuals(s, ed)
        s.flush()
        bad = s.scalars(select(m.Visual).where(m.Visual.edition_id == ed.id, m.Visual.estado == "rechazada")).all()
        msg = f"Peças visuais refeitas; {len(bad)} ainda não passam na verificação." if bad else "Peças visuais refeitas e verificadas."
    return _back(f"/admin/edicao/{ed_id}", msg)


@router.post("/edicao/{ed_id}/aprovar")
async def approve_edition_route(ed_id: int, nome: str = Form(...), csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        ed = s.get(m.Edition, ed_id) or _404()
        problems = approve_edition(s, ed, nome.strip())
    if problems:
        return _back(f"/admin/edicao/{ed_id}", "Não aprovada: " + " | ".join(problems))
    from .chat.service import invalidate_corpus
    from .main import rebuild_site
    await run_in_threadpool(rebuild_site)
    invalidate_corpus()
    return _back("/admin", f"Edição publicada e site regenerado.")


# ---- weekly email (D90)

@router.get("/correo", response_class=HTMLResponse)
def newsletter_page(request: Request, user: str = Depends(editor), pais: str = Depends(current_country)):
    from . import newsletter as nl
    p = profile(pais)
    if not p.con_eje:
        return _back("/admin", "A seção Internacional vai dentro do e-mail de cada país.")
    done = error = None
    with session() as s:
        mail = nl.compose(s, p)
    if nl.enabled():
        try:
            nl.audience()  # shows here, and not to a reader, what Resend refuses
            done = nl.sent_broadcast(mail["name"]) if mail else None
        except nl.NewsletterError as e:
            error = str(e)
    return page("newsletter.html", user, pais=pais, mail=mail, ligado=nl.enabled(), feito=done, erro=error,
                quando=nl.next_sunday(p), msg=request.query_params.get("msg"))


@router.post("/correo/prueba")
def newsletter_test(para: str = Form(...), csrf: str = Form(...), user: str = Depends(editor),
                    pais: str = Depends(current_country)):
    check_csrf(user, csrf)
    from . import newsletter as nl
    to = nl.valid_email(para)
    with session() as s:
        mail = nl.compose(s, profile(pais))
    if not (to and mail and nl.enabled()):
        return _back("/admin/correo", "Não foi possível enviar o teste: confira o endereço e a configuração.")
    try:
        nl.send_test(mail, to)
    except nl.NewsletterError as e:
        return _back("/admin/correo", f"Teste não enviado: {e}")
    return _back("/admin/correo", "Teste enviado.")


@router.post("/correo/programar")
def newsletter_schedule(numero: int = Form(...), csrf: str = Form(...), user: str = Depends(editor),
                        pais: str = Depends(current_country)):
    """The editor's go-ahead: nothing is sent to subscribers without this click."""
    check_csrf(user, csrf)
    from . import newsletter as nl
    with session() as s:
        mail = nl.compose(s, profile(pais))
    if not (mail and nl.enabled()) or mail["demo"] or mail["numero"] != numero:
        return _back("/admin/correo", "Não programado: a edição mudou ou não pode ser enviada. Confira a prévia.")
    try:
        at = nl.schedule(mail, profile(pais))
    except nl.NewsletterError as e:
        return _back("/admin/correo", f"Não programado: {e}")
    return _back("/admin/correo", f"Programado para {at.strftime('%d/%m/%Y às %H:%M')} (hora do país).")


# ---- configuration: loaded terms, axes, exclusions

@router.get("/termos", response_class=HTMLResponse)
def terms(request: Request, user: str = Depends(editor), pais: str = Depends(current_country)):
    with session() as s:
        rows = s.scalars(select(m.LoadedTerm).where(m.LoadedTerm.country_id == pais)
                         .order_by(m.LoadedTerm.idioma, m.LoadedTerm.termino)).all()
        return page("terms.html", user, pais=pais, rows=rows, today=date.today(), msg=request.query_params.get("msg"))


@router.post("/termos")
def add_term(idioma: str = Form(...), termino: str = Form(...), patron: str = Form(...), permitido_si: str = Form(...),
             alternativa: str = Form(""), nota: str = Form(""), csrf: str = Form(...), user: str = Depends(editor),
             pais: str = Depends(current_country)):
    check_csrf(user, csrf)
    import re
    try:
        re.compile(patron)
    except re.error as e:
        return _back("/admin/termos", f"Padrão inválido: {e}")
    with session() as s:
        s.add(m.LoadedTerm(country_id=pais, idioma=idioma, termino=termino.strip(),
                           patron=patron.strip(), permitido_si=permitido_si, alternativa=alternativa or None,
                           nota=nota, vigente_desde=date.today()))
    return _back("/admin/termos", "Termo adicionado.")


@router.post("/termos/{term_id}/encerrar")
def end_term(term_id: int, csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        t_ = s.get(m.LoadedTerm, term_id) or _404()
        t_.vigente_hasta = date.today()
    return _back("/admin/termos", "Vigência encerrada (o histórico é mantido).")


@router.get("/eixos", response_class=HTMLResponse)
def axes(request: Request, user: str = Depends(editor), pais: str = Depends(current_country)):
    with session() as s:
        rows = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == pais).order_by(m.Cleavage.orden)).all()
        excl = s.scalars(select(m.ExclusionList).where(m.ExclusionList.country_id == pais)).all()
        return page("axes.html", user, pais=pais, rows=rows, excl=excl, msg=request.query_params.get("msg"))


@router.post("/eixos/{axis_id}")
def update_axis(axis_id: int, activo: str = Form("0"), descripcion: str = Form(...), es_hipotesis: str = Form("0"),
                csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        a = s.get(m.Cleavage, axis_id) or _404()
        a.activo, a.es_hipotesis, a.descripcion = activo == "1", es_hipotesis == "1", descripcion
    return _back("/admin/eixos", "Eixo atualizado. Recalcule as edições em revisão para refletir a mudança.")


@router.post("/eixos/novo")
def new_axis(slug: str = Form(...), nombre: str = Form(...), tipo: str = Form(...), polo_a: str = Form(...),
             polo_b: str = Form(...), descripcion: str = Form(""), csrf: str = Form(...), user: str = Depends(editor),
             pais: str = Depends(current_country)):
    check_csrf(user, csrf)
    with session() as s:
        n = len(s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == pais)).all())
        c = m.Cleavage(country_id=pais, slug=slug, nombre=nombre, tipo=tipo, activo=False,
                       es_hipotesis=True, orden=n, descripcion=descripcion, vigente_desde=date.today())
        s.add(c)
        s.flush()
        s.add_all([m.Pole(cleavage_id=c.id, slug=slug + "-a", etiqueta=polo_a, orden=0),
                   m.Pole(cleavage_id=c.id, slug=slug + "-b", etiqueta=polo_b, orden=1)])
    return _back("/admin/eixos", "Eixo criado inativo; ative-o quando houver posições estimadas.")


@router.post("/exclusoes")
def add_exclusion(elemento: str = Form(...), motivo: str = Form(...), colores: str = Form(""), csrf: str = Form(...),
                  user: str = Depends(editor), pais: str = Depends(current_country)):
    check_csrf(user, csrf)
    cols = [c.strip() for c in colores.split(",") if c.strip()]
    with session() as s:
        s.add(m.ExclusionList(country_id=pais, elemento=elemento, colores=cols, motivo=motivo,
                              confirmado=True, vigente_desde=date.today()))
    return _back("/admin/eixos", "Exclusão adicionada.")


@router.post("/exclusoes/{ex_id}/confirmar")
def confirm_exclusion(ex_id: int, csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        x = s.get(m.ExclusionList, ex_id) or _404()
        x.confirmado = True
    return _back("/admin/eixos", "Exclusão confirmada.")


@router.get("/entradas", response_class=HTMLResponse)
def inbox(request: Request, user: str = Depends(editor)):
    with session() as s:
        return page("inbox.html", user, disputes=s.scalars(select(m.Dispute).order_by(m.Dispute.id.desc())).all(),
                    sugs=s.scalars(select(m.ChatSuggestion).order_by(m.ChatSuggestion.id.desc())).all(),
                    msg=request.query_params.get("msg"))


@router.post("/entradas/disputa/{d_id}")
def dispute_state(d_id: int, estado: str = Form(...), resolucion: str = Form(""), csrf: str = Form(...),
                  user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        d = s.get(m.Dispute, d_id) or _404()
        d.estado, d.resolucion = estado, resolucion or d.resolucion
    return _back("/admin/entradas", "Contestação atualizada.")


@router.post("/entradas/sugestao/{s_id}")
def suggestion_state(s_id: int, estado: str = Form(...), csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    with session() as s:
        x = s.get(m.ChatSuggestion, s_id) or _404()
        x.estado = estado
    return _back("/admin/entradas", "Sugestão atualizada.")


# ---- agentic process: exception queue, run log, candidate events, autonomy (docs/agentes.md)

@router.get("/fila", response_class=HTMLResponse)
def queue(request: Request, estado: str = "pendiente", user: str = Depends(editor),
          pais: str = Depends(current_country)):
    with session() as s:
        items = s.scalars(select(m.ReviewItem).where(m.ReviewItem.estado == estado, m.ReviewItem.country_id == pais)
                          .order_by(m.ReviewItem.prioridad, m.ReviewItem.id.desc()).limit(300)).all()
        events = {int(i.target_id): s.get(m.Event, int(i.target_id)) for i in items
                  if i.target_tipo == "event" and i.target_id.isdigit()}
        claims = {}
        for i in items:
            if i.target_tipo == "claim" and i.target_id.isdigit():
                c = s.get(m.Claim, int(i.target_id))
                if c is not None:
                    claims[int(i.target_id)] = {"c": c, "ev": s.get(m.Event, c.event_id),
                                                "sups": [(sp, s.get(m.Outlet, sp.article.outlet_id)) for sp in c.supports]}
        return page("queue.html", user, pais=pais, items=items, events=events, claims=claims, estado=estado,
                    msg=request.query_params.get("msg"))


@router.post("/fila/{item_id}")
def resolve_item(item_id: int, estado: str = Form(...), nome: str = Form(...), resolucion: str = Form(""),
                 afirmacao: str = Form(""), csrf: str = Form(...), user: str = Depends(editor)):
    check_csrf(user, csrf)
    if estado not in ("resuelto", "descartado", "pendiente"):
        raise HTTPException(422)
    from datetime import datetime, timezone
    msg = "Item atualizado."
    with session() as s:
        it = s.get(m.ReviewItem, item_id) or _404()
        it.estado, it.resuelto_por, it.resolucion = estado, nome.strip(), resolucion or None
        it.resuelto_en = datetime.now(timezone.utc) if estado != "pendiente" else None
        if it.target_tipo == "claim" and afirmacao in ("aceptada", "rechazada") and it.target_id.isdigit():
            c = s.get(m.Claim, int(it.target_id))
            if c is not None:
                c.estado = afirmacao
                c.verificacion = {**(c.verificacion or {}), "editor": {"nome": nome.strip(), "decisao": afirmacao,
                                                                       "nota": resolucion,
                                                                       "em": datetime.now(timezone.utc).isoformat()}}
                s.add(m.HumanReview(target_tipo="claim", target_id=c.id, revisor=nome.strip(), decision=afirmacao,
                                    comentarios=resolucion))
                s.flush()
                ev = s.get(m.Event, c.event_id)
                principal = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == ev.country_id,
                                                               m.Cleavage.tipo == "principal",
                                                               m.Cleavage.activo.is_(True))).first()
                if principal is not None or not profile(ev.country_id).con_eje:
                    from types import SimpleNamespace
                    from .analytics.core import apply_selection
                    apply_selection(s, c.event_id, SimpleNamespace(corte_ingesta=datetime.now(timezone.utc)), principal)
                msg = f"Afirmação {c.codigo}: {afirmacao}."
    return _back("/admin/fila", msg)


@router.get("/corridas", response_class=HTMLResponse)
def runs(request: Request, user: str = Depends(editor), pais: str = Depends(current_country)):
    with session() as s:
        rows = s.scalars(select(m.AgentRun).where(m.AgentRun.country_id == pais).order_by(m.AgentRun.id.desc())
                         .limit(60)).all()
        return page("runs.html", user, pais=pais, rows=rows, msg=request.query_params.get("msg"))


@router.get("/corridas/{run_id}", response_class=HTMLResponse)
def run_detail(run_id: int, request: Request, user: str = Depends(editor)):
    with session() as s:
        r = s.get(m.AgentRun, run_id) or _404()
        steps = s.scalars(select(m.AgentStep).where(m.AgentStep.run_id == run_id).order_by(m.AgentStep.id)).all()
        return page("run.html", user, r=r, steps=steps, msg=request.query_params.get("msg"))


def _week_start(semana: str | None, pais: str = "BR"):
    from .agents.cluster import current_monday, week_bounds
    wk = date.fromisoformat(semana) if semana else current_monday(country_id=pais)
    return wk, week_bounds(wk, pais)[0]


@router.get("/eventos", response_class=HTMLResponse)
def week_events(request: Request, semana: str | None = None, pagina: int = 1,
                evento: int | None = None, user: str = Depends(editor),
                pais: str = Depends(current_country)):
    from datetime import timedelta
    wk, start = _week_start(semana, pais)
    with session() as s:
        week = (m.Event.country_id == pais, m.Event.semana_inicio == start, m.Event.es_ficticio.is_(False))
        ids = s.scalars(select(m.Event.id).where(*week)
                        .order_by(m.Event.fuera_de_alcance, m.Event.impacto.desc(), m.Event.id)).all()
        pages = max(1, -(-len(ids) // EVENTS_PER_PAGE))
        if evento in ids:  # links from the queue open the page that holds the event
            pagina = ids.index(evento) // EVENTS_PER_PAGE + 1
        pagina = min(max(pagina, 1), pages)
        evs = [s.get(m.Event, i) for i in ids[(pagina - 1) * EVENTS_PER_PAGE:pagina * EVENTS_PER_PAGE]]
        rows = []
        for ev in evs:
            arts = s.execute(select(m.Article, m.Outlet).join(m.ArticleEvent, m.ArticleEvent.article_id == m.Article.id)
                             .join(m.Outlet, m.Outlet.id == m.Article.outlet_id)
                             .where(m.ArticleEvent.event_id == ev.id).order_by(m.Article.fecha_pub)).all()
            claims = s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id).order_by(m.Claim.id)).all()
            rows.append({"ev": ev, "arts": arts, "n_outlets": len({o.id for _, o in arts}), "claims": claims})
        return page("events.html", user, pais=pais, rows=rows, wk=wk, pagina=pagina, pages=pages, prev=(wk - timedelta(days=7)).isoformat(),
                    next=(wk + timedelta(days=7)).isoformat(), msg=request.query_params.get("msg"))


@router.post("/eventos/{ev_id}")
def edit_event(ev_id: int, accion: str = Form(...), nome: str = Form(...), titulo: str = Form(""),
               seccion: str = Form(""), destino: str = Form(""), razon: str = Form(""), csrf: str = Form(...),
               user: str = Depends(editor)):
    """Editor decisions on a candidate event. Confirmed events survive later regroupings."""
    check_csrf(user, csrf)
    from sqlalchemy import delete as sqldelete
    from .editorial import load_terms
    from .rules.loaded_terms import violations
    with session() as s:
        ev = s.get(m.Event, ev_id) or _404()
        wk = ev.semana_inicio.astimezone(profile(ev.country_id).zone).date().isoformat() if ev.semana_inicio else ""
        if accion == "confirmar":
            if titulo.strip():
                src = profile(ev.country_id).source_lang
                bad = violations(titulo, load_terms(s, ev.country_id, src), src)
                if bad:
                    return _back(f"/admin/eventos?semana={wk}", "Título com termo carregado: " + ", ".join(h.termino for h in bad))
                ev.titulo_provisional = titulo.strip()
            if seccion:
                ev.seccion, ev.secciones_tocadas = seccion, [seccion]
            ev.estado, ev.fuera_de_alcance = "confirmado", False
        elif accion == "fora":
            ev.fuera_de_alcance, ev.estado = True, "confirmado"
        elif accion == "fundir":
            dest = s.get(m.Event, int(destino)) if destino.isdigit() else None
            if dest is None or dest.id == ev.id:
                return _back(f"/admin/eventos?semana={wk}", "Evento de destino inválido.")
            for ae in s.scalars(select(m.ArticleEvent).where(m.ArticleEvent.event_id == ev.id)).all():
                if s.get(m.ArticleEvent, (ae.article_id, dest.id)) is None:
                    s.add(m.ArticleEvent(article_id=ae.article_id, event_id=dest.id, score_similitud=ae.score_similitud,
                                         asignacion="manual"))
            s.execute(sqldelete(m.ArticleEvent).where(m.ArticleEvent.event_id == ev.id))
            s.flush()
            dest.estado = "confirmado"
            s.delete(ev)
        elif accion == "quitar_articulo":
            if destino.isdigit():
                s.execute(sqldelete(m.ArticleEvent).where(m.ArticleEvent.event_id == ev.id,
                                                          m.ArticleEvent.article_id == int(destino)))
            ev.estado = "confirmado"
        else:
            raise HTTPException(422)
        s.add(m.HumanReview(target_tipo="event", target_id=ev_id, revisor=nome.strip(), decision=accion,
                            comentarios=razon or titulo))
    return _back(f"/admin/eventos?semana={wk}", "Evento atualizado.")


_panel_cache: dict = {"at": 0.0, "html": None}


@router.get("/painel", response_class=HTMLResponse)
async def handoff_panel(fresh: bool = False, user: str = Depends(editor)):
    """Didactic handoff panel (app/panel): generated from the repository plus read-only
    aggregates from the database. Cached five minutes; ?fresh=1 rebuilds it."""
    import time
    from .panel.build import build_panel
    if fresh or _panel_cache["html"] is None or time.monotonic() - _panel_cache["at"] > 300:
        html, _ = await run_in_threadpool(build_panel, None, True)
        _panel_cache.update(at=time.monotonic(), html=html)
    return HTMLResponse(_panel_cache["html"], headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


@router.post("/autonomia")
def set_autonomy(nivel: int = Form(...), nome: str = Form(...), razon: str = Form(...), csrf: str = Form(...),
                 user: str = Depends(editor), pais: str = Depends(current_country)):
    check_csrf(user, csrf)
    if nivel not in (0, 1, 2, 3):
        raise HTTPException(422)
    with session() as s:
        c = s.get(m.Country, pais) or _404()
        old = c.autonomy_level
        c.autonomy_level = nivel
        s.add(m.HumanReview(target_tipo="autonomia", target_id=0, revisor=nome.strip(), decision=f"{old}->{nivel}",
                            comentarios=razon))
    return _back("/admin", f"Nível de autonomia: {old} → {nivel}.")
