"""Weekly edition by email (D90): subscription with confirmation, and one broadcast per country and week.

Resend keeps the list: one segment, and one topic per country (its free plan allows only three segments). This server and its database never store an address. Before the
reader confirms, the address travels only inside the signed link of the confirmation email. Everything stays off
until RESEND_API_KEY and CONTACT_EMAIL are set."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import quote

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path
from sqlalchemy.orm import Session

from .config import get_settings
from .countries import INTERNATIONAL, PROFILES, Profile, profile
from .i18n import Tr, fmt_date

log = logging.getLogger("aletheia")
API = "https://api.resend.com"
UNSUBSCRIBE = "{{{RESEND_UNSUBSCRIBE_URL}}}"  # Resend replaces it and adds the one-click List-Unsubscribe headers
LINK_DAYS = 7
CONFIRMATIONS_PER_DAY = 90   # Resend's free plan sends 100 a day; the rest is for the editor's tests
EMAIL = re.compile(r"[^@\s<>\"'(),;:\\]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
_env = Environment(loader=FileSystemLoader(Path(__file__).parent / "email_templates"), autoescape=select_autoescape(["html"]),
                   trim_blocks=True, lstrip_blocks=True)

TEXT = {
    "pt": {"confirm_subject": "Confirme sua assinatura da Aletheia", "confirm_h": "Falta só um passo",
           "confirm_p": "Alguém, esperamos que você, pediu para receber neste endereço a edição semanal da Aletheia ({c}).",
           "confirm_b": "Confirmar assinatura", "confirm_x": "O link vale por 7 dias. Se não foi você, ignore este e-mail: "
           "sem a confirmação, não guardamos seu endereço.",
           "week": "Semana de {d}", "lead": "O que aconteceu na semana, com cada oração ligada às suas fontes.",
           "case": "Caso", "intl": "Internacional", "read": "Ler a edição no site",
           "why": "Você recebe este e-mail porque confirmou sua assinatura em aletheia-news.org.",
           "privacy": "Privacidade", "unsub": "Cancelar assinatura", "ai": "Textos preparados com ajuda de IA e aprovados por um editor."},
    "es": {"confirm_subject": "Confirma tu suscripción a Aletheia", "confirm_h": "Falta un solo paso",
           "confirm_p": "Alguien, esperamos que tú, pidió recibir en esta dirección la edición semanal de Aletheia ({c}).",
           "confirm_b": "Confirmar suscripción", "confirm_x": "El enlace vale 7 días. Si no fuiste tú, ignora este correo: "
           "sin la confirmación, no guardamos tu dirección.",
           "week": "Semana del {d}", "lead": "Lo que ocurrió en la semana, con cada oración enlazada a sus fuentes.",
           "case": "Caso", "intl": "Internacional", "read": "Leer la edición en el sitio",
           "why": "Recibes este correo porque confirmaste tu suscripción en aletheia-news.org.",
           "privacy": "Privacidad", "unsub": "Darse de baja", "ai": "Textos preparados con ayuda de IA y aprobados por un editor."},
    "en": {"confirm_subject": "Confirm your Aletheia subscription", "confirm_h": "One step left",
           "confirm_p": "Someone, hopefully you, asked to receive Aletheia's weekly edition ({c}) at this address.",
           "confirm_b": "Confirm subscription", "confirm_x": "The link works for 7 days. If it was not you, ignore this email: "
           "without confirmation we do not keep your address."},
}


class NewsletterError(RuntimeError):
    """Resend refused or did not answer. The message never carries an address."""


def enabled() -> bool:
    st = get_settings()
    return bool(st.resend_api_key and st.contact_email)


def _call(method: str, path: str, body: dict | list | None = None, ok404: bool = False, **headers) -> dict | None:
    st = get_settings()
    for attempt in (1, 2, 3):
        try:
            r = httpx.request(method, API + path, json=body, timeout=15,
                              headers={"Authorization": f"Bearer {st.resend_api_key}", **headers})
        except httpx.HTTPError as e:
            raise NewsletterError(f"Resend não respondeu ({type(e).__name__})") from None
        if r.status_code != 429 or attempt == 3:
            break
        time.sleep(attempt)
    if r.status_code == 404 and ok404:
        return None
    if r.status_code >= 400:
        try:
            d = r.json()
            why = f"{d.get('name', '')}: {d.get('message', '')}"
        except (ValueError, AttributeError):
            why = ""
        if "restricted_api_key" in why:
            why = "a chave só permite enviar; crie outra com Full access e troque RESEND_API_KEY no Render"
        raise NewsletterError(f"Resend: {r.status_code} {EMAIL.sub('[e-mail]', why)[:300]}".strip())
    return r.json() if r.content else {}


# ---- subscription

def valid_email(text: str) -> str | None:
    e = text.strip()
    return e if len(e) <= 254 and EMAIL.fullmatch(e) else None


def site_country_ids() -> list[str]:
    return [c for c in get_settings().site_countries if c in PROFILES]


def _mac(payload: str) -> str:
    key = hashlib.sha256(b"aletheia-suscripcion:" + (get_settings().resend_api_key or "").encode()).digest()
    return base64.urlsafe_b64encode(hmac.new(key, payload.encode(), hashlib.sha256).digest()).decode().rstrip("=")


def make_token(email: str, countries: list[str], now: float | None = None) -> str:
    data = {"e": email, "c": countries, "x": int(now or time.time()) + LINK_DAYS * 86400}
    payload = base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{payload}.{_mac(payload)}"


def read_token(token: str) -> tuple[str, list[str]] | None:
    payload, _, mac = token.partition(".")
    if not hmac.compare_digest(_mac(payload).encode(), mac.encode()):
        return None
    data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    return None if data["x"] < time.time() else (data["e"], data["c"])


class _DailyCap:
    def __init__(self):
        self.day, self.n, self.lock = None, 0, threading.Lock()

    def take(self) -> bool:
        with self.lock:
            today = datetime.now(timezone.utc).date()
            if self.day != today:
                self.day, self.n = today, 0
            self.n += 1
            return self.n <= CONFIRMATIONS_PER_DAY


daily_cap = _DailyCap()


def send_confirmation(email: str, countries: list[str], lang: str) -> None:
    st = get_settings()
    p, x = profile(countries[0]), TEXT[lang]
    # After the "#", so the address in the link never reaches a server log or the analytics.
    link = f"{st.public_base_url.rstrip('/')}/{p.slug}/{lang}/confirmar.html#{make_token(email, countries)}"
    names = ", ".join(profile(c).name(lang) for c in countries)
    lead = x["confirm_p"].format(c=names)
    _call("POST", "/emails", {
        "from": st.newsletter_from, "to": [email], "reply_to": st.contact_email, "subject": x["confirm_subject"],
        "html": _env.get_template("confirmar.html").render(x=x, lead=lead, link=link, lang=lang),
        "text": f"{x['confirm_h']}\n\n{lead}\n\n{x['confirm_b']}: {link}\n\n{x['confirm_x']}\n"})


LIST_NAME = "Aletheia"
_audience: dict = {}
_audience_lock = threading.Lock()


def _pages(path: str):
    after = ""
    while True:
        page = _call("GET", f"{path}?limit=100{after}")
        yield from page["data"]
        if not page.get("has_more") or not page["data"]:
            return
        after = f"&after={page['data'][-1]['id']}"


def audience() -> tuple[str, dict[str, str]]:
    """(segment id, {country: topic id}), creating what is missing."""
    with _audience_lock:
        if "segment" not in _audience:
            # Any segment of ours will do: with the three of the free plan taken, a new one is refused.
            ours = sorted((x["name"], x["id"]) for x in _pages("/segments") if x["name"].startswith(LIST_NAME))
            _audience["segment"] = ours[0][1] if ours else _call("POST", "/segments", {"name": LIST_NAME})["id"]
        topics = _audience.setdefault("topics", {})
        if any(c not in topics for c in site_country_ids()):
            found = {x["name"]: x["id"] for x in _pages("/topics")}
            for c in site_country_ids():
                name = f"Aletheia {profile(c).name(profile(c).source_lang)}"
                topics[c] = found.get(name) or _call("POST", "/topics", {
                    "name": name, "default_subscription": "opt_out", "visibility": "public"})["id"]
        return _audience["segment"], dict(topics)


def subscribe(email: str, countries: list[str]) -> None:
    """Leave the contact with exactly the countries chosen. Confirming again changes them, or undoes an unsubscription."""
    segment, topics = audience()
    if not set(countries) & set(topics):
        raise NewsletterError("nenhum país válido")
    choice = [{"id": t, "subscription": "opt_in" if c in countries else "opt_out"} for c, t in topics.items()]
    who = quote(email, safe="")
    if _call("GET", f"/contacts/{who}", ok404=True) is None:
        _call("POST", "/contacts", {"email": email, "unsubscribed": False, "segments": [{"id": segment}], "topics": choice})
        return
    if segment not in {x["id"] for x in _pages(f"/contacts/{who}/segments")}:
        _call("POST", f"/contacts/{who}/segments/{segment}")
    _call("PATCH", f"/contacts/{who}/topics", choice)
    _call("PATCH", f"/contacts/{who}", {"unsubscribed": False})


# ---- the weekly email

def _stories(s: Session, ed, lang: str, root: str) -> list[dict]:
    from .site.build import approved_brief
    tr, out = Tr(s), []
    for ee in sorted(ed.events, key=lambda ee: -ee.event.impacto):
        brief = approved_brief(s, ee.event, ed)
        if brief is None or not brief.sentences:
            continue
        first = min(brief.sentences, key=lambda st: st.orden)
        out.append({"titulo": tr.get("neutral_brief", brief.id, "titulo", lang, brief.titulo),
                    "texto": tr.get("brief_sentence", first.id, "texto", lang, first.texto),
                    "url": f"{root}/eventos/{ee.event.slug}.html"})
    return out


def compose(s: Session, p: Profile) -> dict | None:
    """The email of the country's latest published edition, in its own language. Only what the site already shows."""
    from .site.build import published_editions
    from .site.cases import card, cases_of, load_cases
    eds = published_editions(s, p.id)
    if not eds:
        return None
    ed, lang, x = eds[0], p.source_lang, TEXT[p.source_lang]
    base = get_settings().public_base_url.rstrip("/")
    root = f"{base}/{p.slug}/{lang}"
    stories = _stories(s, ed, lang, root)
    if not stories:
        return None
    intl = next((e for e in published_editions(s, INTERNATIONAL) if e.semana_inicio.date() == ed.semana_inicio.date()), None)
    since = (ed.publicada_en or ed.publicacion_prevista).astimezone(p.zone).date() - timedelta(days=7)
    case = next((c for c in cases_of(load_cases(), p.id) if c.published > since), None)
    caso = None
    if case:
        cd = card(case, p, lang)
        caso = {"titulo": cd["titulo"], "texto": cd["resumen"], "url": base + cd["url"], "note": cd["note"], "img": base + cd["img"]}
    week = x["week"].format(d=fmt_date(ed.semana_inicio.astimezone(p.zone), lang))
    ctx = {"x": x, "lang": lang, "site": p.site_name(lang), "week": week, "root": root, "stories": stories, "caso": caso,
           "intl": _stories(s, intl, lang, f"{root}/internacional")[:3] if intl else [], "unsubscribe": UNSUBSCRIBE}
    # Same edition, same name: that is how a second send of it is refused.
    return {"name": f"{p.id} edición {ed.numero}", "subject": f"{stories[0]['titulo']} · Aletheia {p.name(lang)}",
            "html": _env.get_template("semana.html").render(**ctx), "text": _plain(ctx), "numero": ed.numero,
            "publicada": ed.publicada_en, "demo": ed.es_demo}


def _plain(c: dict) -> str:
    x = c["x"]
    items = [(None, c["stories"]), (x["case"], [c["caso"]] if c["caso"] else []), (x["intl"], c["intl"])]
    out = [c["site"], c["week"], ""]
    for head, rows in items:
        if rows and head:
            out += [head.upper(), ""]
        for r in rows:
            out += [r["titulo"], r["texto"], r["url"], ""]
    return "\n".join(out + [x["ai"], x["why"], f"{x['privacy']}: {c['root']}/privacidad.html", f"{x['unsub']}: {UNSUBSCRIBE}", ""])


def next_sunday(p: Profile, now: datetime | None = None) -> datetime:
    """Next Sunday at 8:00 in the country, at least ten minutes away."""
    local = (now or datetime.now(timezone.utc)).astimezone(p.zone)
    day = local.date() + timedelta(days=(6 - local.weekday()) % 7)
    at = datetime(day.year, day.month, day.day, 8, tzinfo=p.zone)
    return at if at - local > timedelta(minutes=10) else at + timedelta(days=7)


def sent_broadcast(name: str) -> dict | None:
    """The broadcast of that edition, if one was already scheduled or sent (a cancelled one goes back to draft)."""
    return next((b for b in _pages("/broadcasts") if b.get("name") == name and b.get("status") != "draft"), None)


def send_test(mail: dict, to: str) -> None:
    st = get_settings()
    home = st.public_base_url.rstrip("/")
    _call("POST", "/emails", {"from": st.newsletter_from, "to": [to], "reply_to": st.contact_email,
                              "subject": f"[Prueba] {mail['subject']}", "html": mail["html"].replace(UNSUBSCRIBE, escape(home)),
                              "text": mail["text"].replace(UNSUBSCRIBE, home)})


_schedule_lock = threading.Lock()


def schedule(mail: dict, p: Profile) -> datetime:
    st = get_settings()
    with _schedule_lock:  # two clicks do not schedule it twice
        if sent_broadcast(mail["name"]):
            raise NewsletterError("esta edição já foi programada ou enviada")
        at = next_sunday(p)
        segment, topics = audience()
        _call("POST", "/broadcasts", {
            "segment_id": segment, "topic_id": topics[p.id], "from": st.newsletter_from, "reply_to": st.contact_email, "name": mail["name"],
            "subject": mail["subject"], "html": mail["html"], "text": mail["text"], "send": True,
            "scheduled_at": at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")})
        return at
