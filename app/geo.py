"""Which edition "/" opens (D63): the visitor's own choice, then their country, then the chooser.

1. Cookie ``aletheia_sitio`` (set when the visitor picks a country on the site).
2. Country header from a CDN in front of the site (``GEO_COUNTRY_HEADER``, Cloudflare's CF-IPCountry by
   default). Render adds no such header; without a CDN this step is skipped.
3. Otherwise the static chooser, whose script tries the browser's time zone (America/Lima -> Peru ...).
Only countries on the public site (SITE_COUNTRIES, already built) are candidates. Nothing is stored.
"""
from __future__ import annotations

from pathlib import Path

from .countries import LANGS, PROFILES, Profile

COOKIE = "aletheia_sitio"


def available(site_dir: Path, codes) -> list[Profile]:
    return [PROFILES[c] for c in codes if c in PROFILES and (site_dir / PROFILES[c].slug / "index.html").exists()]


def pick_country(cookie: str | None, header: str | None, avail: list[Profile]) -> Profile | None:
    by_slug = {p.slug: p for p in avail}
    by_id = {p.id: p for p in avail}
    if cookie and cookie.strip().lower() in by_slug:
        return by_slug[cookie.strip().lower()]
    if header and header.strip().upper() in by_id:
        return by_id[header.strip().upper()]
    return None


def pick_lang(accept_language: str | None, prof: Profile) -> str:
    """First pt/es/en in Accept-Language (by q order); otherwise the country's source language."""
    items = []
    for i, part in enumerate((accept_language or "").split(",")):
        bits = part.strip().split(";")
        tag = bits[0].strip().lower()
        q = 1.0
        for b in bits[1:]:
            b = b.strip()
            if b.startswith("q="):
                try:
                    q = float(b[2:])
                except ValueError:
                    q = 0.0
        if tag:
            items.append((-q, i, tag.split("-")[0]))
    for _, _, lang in sorted(items):
        if lang in LANGS:
            return lang
    return prof.source_lang
