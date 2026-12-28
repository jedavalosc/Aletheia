"""Check a country's ingestion sources without a database (python -m app.cli check-feeds PE).

For every source in app/seed/feeds_<cc>.json: robots.txt allows AletheiaNewsBot, the URL answers, the
content parses and has recent entries. Used to verify a new country's list before it goes live, from a
machine that can reach the outlets (GitHub Actions: workflow feeds-check). Never stores anything.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from ..config import get_settings
from ..countries import profile
from .collect import SEED_DIR, Fetcher, feeds_file, parse_news_sitemap, parse_rss

RECENT_DAYS = 3
# Candidate sources of the international section: a feed list, no country profile yet. Not "XX": Cloudflare
# sends that code for visitors whose country it does not know.
INTERNATIONAL = "XW"


def check_source(fetcher: Fetcher, tipo: str, url: str, now: datetime) -> dict:
    if not fetcher.allowed(url):
        return {"ok": False, "detalle": "robots.txt não permite"}
    try:
        r = fetcher.get(url)
        items = parse_rss(r.content) if tipo == "rss" else parse_news_sitemap(r.content)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "detalle": f"{type(e).__name__}: {e}"[:200]}
    dated = [it["fecha"] for it in items if it.get("fecha")]
    newest = max(dated) if dated else None
    with_summary = sum(1 for it in items if it.get("resumen"))
    recent = newest is not None and newest >= now - timedelta(days=RECENT_DAYS)
    ok = bool(items) and (recent or newest is None)
    detail = f"{len(items)} entradas, {with_summary} com resumo, mais recente {newest.isoformat() if newest else '?'}"
    if items and not recent and newest is not None:
        detail += f" (nada nos últimos {RECENT_DAYS} dias)"
    if not items:
        detail = "sem entradas: " + detail
    return {"ok": ok, "detalle": detail, "entradas": len(items), "com_resumo": with_summary,
            "mais_recente": newest.isoformat() if newest else None,
            "itens": [{"titular": it["titular"], "autor": it.get("autor"),
                       "fecha": it["fecha"].isoformat() if it.get("fecha") else None} for it in items]}


def source_list(country_id: str) -> tuple[dict, str]:
    """The feed list to check and the Accept-Language to check it with."""
    if country_id.upper() == INTERNATIONAL:
        path, language = SEED_DIR / "feeds_xw.json", "es,en;q=0.8,pt;q=0.6"
    else:
        p = profile(country_id)
        path, language = feeds_file(p.id), p.accept_language
    return json.loads(path.read_text(encoding="utf-8")), language


def check_country(country_id: str) -> list[dict]:
    conf, language = source_list(country_id)
    fetcher = Fetcher(get_settings().collector_user_agent, language)
    now = datetime.now(timezone.utc)
    rows = []
    for name, feeds in conf.items():
        if name.startswith("_"):
            continue
        for f in feeds:
            res = check_source(fetcher, f["tipo"], f["url"], now)
            rows.append({"medio": name, "tipo": f["tipo"], "url": f["url"], **res})
    return rows
