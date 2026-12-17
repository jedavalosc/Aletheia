"""Peru, Bolivia and Argentina next to Brazil on one site (D62)."""
import json

from sqlalchemy import func, select

from app import models as m
from app.countries import PROFILES


def test_country_seeds_are_complete_and_idempotent(demo_db):
    from app.db import session
    from app.seed.country import seed_country
    for _ in range(2):
        for cid in ("PE", "BO", "AR"):
            with session() as s:
                seed_country(s, cid)
    with session() as s:
        for cid in ("PE", "BO", "AR"):
            c = s.get(m.Country, cid)
            assert c is not None and c.idiomas[0] == "es" and c.zona_horaria == PROFILES[cid].tz
            axes = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == cid)).all()
            assert sorted(a.tipo for a in axes) == ["candidato", "principal", "secundario", "territorial"]
            assert all(a.es_hipotesis for a in axes)
            n_out = s.scalar(select(func.count()).select_from(m.Outlet).where(m.Outlet.country_id == cid))
            assert n_out >= 15
            # No outlet receives a position from the seed.
            assert not s.scalar(select(func.count()).select_from(m.OutletPosition)
                                .join(m.Outlet).where(m.Outlet.country_id == cid))
            terms = s.scalars(select(m.LoadedTerm).where(m.LoadedTerm.country_id == cid)).all()
            assert {t.idioma for t in terms} == {"es", "pt", "en"} and len(terms) >= 30


def test_feed_lists_match_outlets():
    import importlib
    from app.agents.collect import feeds_file
    for cid, p in PROFILES.items():
        mod = importlib.import_module(f"app.seed.{p.seed_module}")
        names = {o[0] for o in mod.OUTLETS + getattr(mod, "OFFICIAL", [])}
        feeds = json.loads(feeds_file(cid).read_text(encoding="utf-8"))
        assert set(feeds) - {"_nota"} <= names, cid
        for name, rows in feeds.items():
            if not name.startswith("_"):
                assert all(r["tipo"] in ("rss", "news_sitemap") and r["url"].startswith("https://") for r in rows)


def test_site_has_a_section_per_country(demo_db, monkeypatch):
    from app.db import session
    from app.site.build import build_site
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE,BO,AR")
    with session() as s:
        site = build_site(s, demo_db["site"])
    root = (site / "index.html").read_text()
    for slug, name in (("br", "Brasil"), ("pe", "Perú"), ("bo", "Bolivia"), ("ar", "Argentina")):
        assert f"/{slug}/" in root and name in root
    pe = (site / "pe" / "es" / "index.html").read_text()
    assert '<html lang="es-PE"' in pe or 'lang="es' in pe
    assert 'href="/pe/es/metodologia.html"' in pe and 'aria-current="true">Perú' in pe
    for slug in ("pe", "bo", "ar"):
        for lang in ("es", "pt", "en"):
            assert (site / slug / lang / "index.html").exists()
    # x-default points to each country's source language.
    assert 'hreflang="x-default"' in pe and '/pe/es/' in pe


def test_chat_rejects_unknown_country(demo_db):
    from app.chat.service import handle
    from app.db import session
    with session() as s:
        assert handle(s, "¿Qué pasó?", "es", None, None, False, None, country="XX") == (None, None)
        # A country without a published edition has no corpus yet.
        assert handle(s, "¿Qué pasó?", "es", None, None, False, None, country="PE") == (None, None)
