"""Purpose page (D91): why, how and what, only where there is an edition, and honest about what is missing."""
import re

from app.config import LANGS
from app.purpose_text import PURPOSE


def _shape(x):
    if isinstance(x, dict):
        return {k: _shape(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_shape(v) for v in x]
    return None if x is None else type(x).__name__


def test_same_texts_in_every_language():
    assert set(PURPOSE) == set(LANGS)
    assert _shape(PURPOSE["es"]) == _shape(PURPOSE["pt"]) == _shape(PURPOSE["en"])


def test_page_exists_only_with_an_edition(demo_db, tmp_path, monkeypatch):
    from app.db import session
    from app.seed.country import seed_country
    from app.site.build import PAGE_BUDGET, build_site, page_weight
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE")
    with session() as s:
        seed_country(s, "PE")
        s.commit()
        site = build_site(s, tmp_path / "site")
    for lang in LANGS:
        page = site / "br" / lang / "proposito.html"
        html = page.read_text()
        for h in (PURPOSE[lang]["why_h"], PURPOSE[lang]["how_h"], PURPOSE[lang]["what_h"], PURPOSE[lang]["yet_h"]):
            assert h in html
        assert page_weight(site, page) < PAGE_BUDGET
        assert re.findall(r'href="([^"]*)" aria-current="page"', html) == [f"/br/{lang}/proposito.html"] * 2  # bar and phone row
        # Every link inside the site leads to a page that exists.
        for href in re.findall(rf'href="(/br/{lang}/[^"#?]+)', html):
            assert (site / href.lstrip("/")).exists(), href
        assert f'/br/{lang}/proposito.html' in (site / "br" / lang / "index.html").read_text()
    assert not (site / "pe" / "es" / "proposito.html").exists()
    assert "proposito.html" not in (site / "pe" / "es" / "index.html").read_text()


def test_says_outlets_are_unclassified_only_while_they_are(demo_db, tmp_path):
    from sqlalchemy import delete
    from app import models as m
    from app.db import session
    from app.site.build import build_site
    said = PURPOSE["es"]["yet_poles"]
    with session() as s:
        assert said not in (build_site(s, tmp_path / "a") / "br" / "es" / "proposito.html").read_text()
        s.execute(delete(m.OutletPosition))
        s.expire_all()
        assert said in (build_site(s, tmp_path / "b") / "br" / "es" / "proposito.html").read_text()
        s.rollback()
