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
    assert 'aria-current="true">Perú' in pe
    # No edition yet: a coming-soon page with why/what/how, and no links to pages that do not exist yet.
    assert "Próximamente" in pe and "Por qué" in pe and "Cómo" in pe and pe.index("Por qué<") < pe.index("Cómo<") < pe.index("Qué<")
    assert "metodologia.html" not in pe and "contestar.html" not in pe
    assert not (site / "pe" / "es" / "metodologia.html").exists()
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


def test_home_opens_the_visitors_edition(demo_db, monkeypatch):
    from fastapi.testclient import TestClient
    from app.db import session
    from app.geo import pick_lang
    from app.main import app
    from app.site.build import build_site
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE,BO,AR")
    monkeypatch.setenv("SITE_DIR", str(demo_db["site"]))
    with session() as s:
        build_site(s, demo_db["site"])
    c = TestClient(app)
    r = c.get("/", headers={"CF-IPCountry": "PE", "Accept-Language": "es-PE,es;q=0.9"}, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/pe/es/index.html" and "no-store" in r.headers["cache-control"]
    r = c.get("/", headers={"CF-IPCountry": "AR", "Accept-Language": "en-US,en;q=0.8"}, follow_redirects=False)
    assert r.headers["location"] == "/ar/es/index.html"  # local language first, even for an English browser (D67)
    # A saved choice beats the IP country.
    r = c.get("/", headers={"CF-IPCountry": "AR", "Cookie": "aletheia_sitio=bo"}, follow_redirects=False)
    assert r.headers["location"] == "/bo/es/index.html"
    # Uncovered country, or a country not on the site: the chooser (with the time-zone hint).
    monkeypatch.setenv("SITE_COUNTRIES", "BR")
    for h in ({"CF-IPCountry": "CL"}, {"CF-IPCountry": "PE"}, {}):
        r = c.get("/", headers=h, follow_redirects=False)
        assert r.status_code == 200 and "America/Lima" in r.text
    assert c.get("/?elegir", headers={"CF-IPCountry": "BR"}, follow_redirects=False).status_code == 200
    assert pick_lang("fr-FR, pt;q=0.5, en;q=0.7", PROFILES["BR"]) == "pt"
    assert pick_lang(None, PROFILES["PE"]) == "es"



def test_coming_soon_page_has_hero_loop_and_manifesto(demo_db, monkeypatch):
    from app.db import session
    from app.site.build import build_site
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE")
    monkeypatch.setenv("SITE_SHOW_DEMO", "0")
    with session() as s:
        site = build_site(s, demo_db["site"])
    pe = (site / "pe" / "es" / "index.html").read_text()
    for f in ("hero-loop.webm", "hero-loop.mp4", "hero-poster.jpg", "manifiesto.webm", "manifiesto.mp4"):
        assert f"/static/video/{f}?v=" in pe and (site / "static" / "video" / f).exists()
    assert "autoplay muted loop playsinline" in pe and 'id="manifesto"' in pe
    # Brazil has its own Portuguese videos, in every language of its page.
    br_files = ("hero-loop-br.webm", "hero-loop-br.mp4", "hero-poster-br.jpg", "manifesto-br.webm", "manifesto-br.mp4")
    for lang in ("pt", "es", "en"):
        br = (site / "br" / lang / "index.html").read_text()
        for f in br_files:
            assert f"/static/video/{f}?v=" in br and (site / "static" / "video" / f).exists()
        assert "/static/video/manifiesto." not in br and "/static/video/hero-loop." not in br
    assert not any(f in pe for f in br_files)


def test_public_site_hides_demo_unless_asked(demo_db, monkeypatch):
    from app.db import session
    from app.site.build import build_site
    monkeypatch.setenv("SITE_COUNTRIES", "BR")
    monkeypatch.setenv("SITE_SHOW_DEMO", "0")
    with session() as s:
        site = build_site(s, demo_db["site"])
    br = (site / "br" / "pt" / "index.html").read_text()
    assert "Em breve" in br and "Itaquara" not in br
    monkeypatch.setenv("SITE_SHOW_DEMO", "1")
    with session() as s:
        site = build_site(s, demo_db["site"])
    assert "Itaquara" in (site / "br" / "pt" / "index.html").read_text()


def test_umami_only_when_configured(demo_db, monkeypatch):
    from app.db import session
    from app.site.build import build_site
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE")
    monkeypatch.setenv("UMAMI_WEBSITE_ID", "")
    with session() as s:
        site = build_site(s, demo_db["site"])
    assert "umami" not in (site / "pe" / "es" / "index.html").read_text()
    monkeypatch.setenv("UMAMI_WEBSITE_ID", "8c661cdc-bdf7-4312-9e36-e877253a3f57")
    with session() as s:
        site = build_site(s, demo_db["site"])
    tag = 'src="https://cloud.umami.is/script.js" data-website-id="8c661cdc-bdf7-4312-9e36-e877253a3f57"'
    for page in ("index.html", "pe/es/index.html", "br/pt/index.html", "br/pt/metodologia.html"):
        assert tag in (site / page).read_text(), page


def test_csp_allows_umami():
    from fastapi.testclient import TestClient
    from app.main import app
    csp = TestClient(app).get("/healthz").headers.get("content-security-policy", "")
    assert "script-src 'self' 'unsafe-inline' https://cloud.umami.is" in csp and "https://api-gateway.umami.dev" in csp


def test_two_builds_at_once_leave_a_complete_site(demo_db, tmp_path):
    """An approval and the periodic check may rebuild together; the site must not lose its pages."""
    from concurrent.futures import ThreadPoolExecutor
    from app.db import session
    from app.site.build import build_site

    def one(_):
        with session() as s:
            build_site(s, tmp_path / "site")
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, range(4)))
    assert (tmp_path / "site" / "index.html").exists() and (tmp_path / "site" / "br" / "pt" / "index.html").exists()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["site"]
