"""Web app: static site + chat API + dispute channel + editorial panel."""
from __future__ import annotations

import asyncio
import json
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from . import models as m
from .admin import router as admin_router
from .chat.cases import handle_case
from .chat.service import handle
from .chat.store import limiter, purge_expired
from .config import LANGS, get_settings
from .db import session
from .i18n import t

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("aletheia")


_built_marker: dict = {"v": None}
_rebuild_lock = threading.Lock()


def rebuild_site(only_if_stale: bool = False) -> bool:
    """One rebuild at a time: two of them would write to the same temporary folder and leave a partial
    site (D78). The marker is read before building, so a publication during the build triggers another."""
    from .site import youtube
    from .site.build import build_site
    with _rebuild_lock:
        marker = (_publication_marker(), youtube.current())
        if only_if_stale and marker == _built_marker["v"]:
            return False
        with session() as s:
            build_site(s)
        _built_marker["v"] = marker
        return True


def _publication_marker():
    from sqlalchemy import func, select
    with session() as s:
        return s.scalar(select(func.max(m.Edition.publicada_en)).where(m.Edition.estado == "publicada"))


async def _site_sync():
    """Each web Machine rebuilds its static copy when a newer edition is published
    (approval may have happened on another Machine) or the YouTube channel changed (D86). The panel rebuilds its own process at once, so this
    is only a fallback: hourly, because asking every two minutes kept the database awake all day (D82)."""
    while True:
        await asyncio.sleep(get_settings().site_sync_seconds)
        try:
            from .site import youtube
            await run_in_threadpool(youtube.refresh)
            if await run_in_threadpool(rebuild_site, True):
                from .chat.service import invalidate_corpus
                invalidate_corpus()
                log.info("site rebuilt: new publication or new videos")
        except Exception:  # noqa: BLE001
            log.exception("site sync failed")


async def _daily_purge():
    while True:
        try:
            with session() as s:
                n = purge_expired(s)
            if n:
                log.info("purged %d expired chat sessions", n)
        except Exception:  # noqa: BLE001
            log.exception("purge failed")
        await asyncio.sleep(24 * 3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from .site import youtube
        await run_in_threadpool(youtube.refresh)
        await run_in_threadpool(rebuild_site)
    except Exception:  # noqa: BLE001
        log.exception("site build at startup failed; serving the previous build if any")
    tasks = [asyncio.create_task(_daily_purge()), asyncio.create_task(_site_sync())]
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="Aletheia News", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(admin_router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Content-Security-Policy",
                            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                            "script-src 'self' 'unsafe-inline' https://cloud.umami.is; "
                            # Umami Cloud analytics: the script and where it sends page views (gateway.umami.is; api-gateway is the old host).
                            "connect-src 'self' https://cloud.umami.is https://gateway.umami.is "
                            "https://api-gateway.umami.dev; "
                            # The player, only after the reader presses play (D86).
                            "frame-src https://www.youtube-nocookie.com; "
                            "font-src 'self'; frame-ancestors 'none'")
    return resp


def client_key(request: Request) -> str:
    # Fly sets Fly-Client-IP. The value is used only in memory for rate limiting.
    return request.headers.get("fly-client-ip") or (request.client.host if request.client else "?")


class ChatIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=800)
    idioma: str = "pt"
    pais: str | None = Field(default=None, max_length=2)  # BR, PE, BO, AR; default: COUNTRY
    edicao: int | None = None
    evento: str | None = None
    caso: str | None = Field(default=None, max_length=120)  # a case page (D88); edition and event are ignored
    modo_factual: bool = False
    sessao: str | None = None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/api/chat")
async def chat(body: ChatIn, request: Request):
    lang = body.idioma if body.idioma in LANGS else "pt"
    if not limiter.allow(client_key(request), get_settings().chat_rate_per_ip_per_hour):
        return JSONResponse({"mensagem": t("chat_rate", lang)}, status_code=429)

    def work():
        with session() as s:
            if body.caso:
                return handle_case(s, body.pergunta, lang, body.caso, body.sessao)
            return handle(s, body.pergunta, lang, body.edicao, body.evento, body.modo_factual, body.sessao,
                          body.pais)

    async def stream():
        yield _sse("status", {"estado": "verificando"})
        try:
            sid, ans = await run_in_threadpool(work)
        except Exception:  # noqa: BLE001
            log.exception("chat failed")
            yield _sse("error", {"mensagem": t("chat_unavailable", lang)})
            return
        if ans is None:
            yield _sse("error", {"mensagem": t("chat_unavailable" if body.caso else "no_edition", lang)})
            return
        yield _sse("session", {"sessao": sid})
        # Segments are streamed only after the whole answer passed verification.
        for seg in ans.segments:
            yield _sse("segment", seg)
            await asyncio.sleep(0)
        yield _sse("done", {"modo": ans.mode, "verificado": ans.check.get("ok", False)})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


class DisputeIn(BaseModel):
    target_tipo: str = Field(max_length=30)
    target_ref: str = Field(min_length=1, max_length=80)
    texto: str = Field(min_length=1, max_length=4000)
    evidencia: str = Field(default="", max_length=4000)
    contacto: str | None = Field(default=None, max_length=200)
    idioma: str = "pt"


@app.post("/api/disputa")
async def dispute(body: DisputeIn, request: Request):
    if not limiter.allow("disputa:" + client_key(request), 20):
        raise HTTPException(429)
    allowed = {"brief_sentence", "claim", "visual", "commentary_statement", "outlet_position", "theme"}
    if body.target_tipo not in allowed:
        raise HTTPException(422, "target_tipo")
    with session() as s:
        s.add(m.Dispute(target_tipo=body.target_tipo, target_ref=body.target_ref, texto=body.texto,
                        evidencia=body.evidencia, contacto=(body.contacto or None)))
    return {"ok": True}


class SubscriptionIn(BaseModel):
    correo: str = Field(max_length=254)
    paises: list[str] = Field(min_length=1, max_length=10)
    idioma: str = "es"
    web: str = Field(default="", max_length=200)  # hidden field: only bots fill it


@app.post("/api/suscripcion")
async def subscription(body: SubscriptionIn, request: Request):
    """Send the confirmation email. The answer is the same whether or not the address is already subscribed."""
    from . import newsletter as nl
    if not nl.enabled():
        raise HTTPException(503)
    if body.web:
        return {"ok": True}
    correo = nl.valid_email(body.correo)
    paises = [c for c in nl.site_country_ids() if c in body.paises]
    if correo is None or not paises:
        raise HTTPException(422)
    if not (limiter.allow("suscripcion:" + client_key(request), 10) and limiter.allow("correo:" + correo.lower(), 3)
            and nl.daily_cap.take()):
        raise HTTPException(429)
    try:
        await run_in_threadpool(nl.send_confirmation, correo, paises, body.idioma if body.idioma in LANGS else "es")
    except nl.NewsletterError as e:
        log.error("subscription email not sent: %s", e)
        raise HTTPException(502) from None
    return {"ok": True}


class ConfirmationIn(BaseModel):
    token: str = Field(max_length=1000)


@app.post("/api/suscripcion/confirmar")
async def confirm_subscription(body: ConfirmationIn, request: Request):
    from . import newsletter as nl
    if not nl.enabled():
        raise HTTPException(503)
    if not limiter.allow("confirmar:" + client_key(request), 20):
        raise HTTPException(429)
    data = nl.read_token(body.token)
    if data is None:
        raise HTTPException(422)
    try:
        await run_in_threadpool(nl.subscribe, *data)
    except nl.NewsletterError as e:
        log.error("subscription not saved: %s", e)
        raise HTTPException(502) from None
    return {"ok": True}


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.get("/", include_in_schema=False)
async def home(request: Request):
    """Open the visitor's edition (D63); ?elegir shows the country chooser."""
    from fastapi.responses import FileResponse, RedirectResponse
    from .geo import COOKIE, available, pick_country, pick_lang
    settings = get_settings()
    root = settings.site_dir / "index.html"
    vary = f"Cookie, Accept-Language, {settings.geo_header}"
    prof = None
    if "elegir" not in request.query_params:
        prof = pick_country(request.cookies.get(COOKIE), request.headers.get(settings.geo_header),
                            available(settings.site_dir, settings.site_countries))
    if prof is None:
        if not root.exists():
            raise HTTPException(404)
        return FileResponse(root, media_type="text/html", headers={"Cache-Control": "private, no-cache", "Vary": vary})
    lang = pick_lang(request.headers.get("accept-language"), prof)
    return RedirectResponse(f"/{prof.slug}/{lang}/index.html", status_code=302,
                            headers={"Cache-Control": "private, no-store", "Vary": vary})


site_dir = get_settings().site_dir
site_dir.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=str(site_dir), html=True, check_dir=False), name="site")
