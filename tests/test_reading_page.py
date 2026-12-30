"""The reading page (D85): sources per sentence, coverage side by side, and what stays without JavaScript."""
import re

from test_unclassified_poles import _empty_poles

EVENT = "itaquara-emergencia-hidrica.html"


def _page(site, lang="es"):
    return (site / "br" / lang / "eventos" / EVENT).read_text()


def test_each_sentence_counts_the_outlets_that_back_it(demo_db):
    from sqlalchemy import select
    from app import models as m
    from app.db import session
    from app.site.build import build_site
    with session() as s:
        html = _page(build_site(s, demo_db["site"]))
        ev = s.scalars(select(m.Event).where(m.Event.slug == EVENT[:-5])).one()
        backers = {c.codigo: {x.article.outlet_id for x in c.supports if x.postura != "contradice"}
                   for c in s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id))}
    sents = re.findall(r'class="sent"[^>]*data-claims="([^"]*)" data-n="(\d+)"', html)
    assert sents
    for ids, n in sents:
        assert int(n) == len(set().union(*(backers[i] for i in ids.split())))
        for i in ids.split():  # the panel copies the claim from the page, so it has to be there
            assert f'id="{i}"' in html
    assert '<details class="src"' in html and re.search(r'<details class="src"[^>]* open>', html)
    assert 'id="fuentes"' in html and "{n} medios la respaldan" in html


def _shown_axis(html):
    return re.search(r'data-axis-btn="([^"]+)" aria-pressed="true"', html)[1]


def test_page_opens_on_an_axis_with_outlets(demo_db, tmp_path):
    from app.db import session
    from app.site.build import build_site
    with session() as s:
        assert _shown_axis(_page(build_site(s, tmp_path / "a"))) == "lulismo-bolsonarismo"
        _empty_poles(s)
        html = _page(build_site(s, tmp_path / "b"))
        s.rollback()
    assert _shown_axis(html) == "centro-sul-norte-nordeste"
    # The principal axis stays one tap away, with its sentence instead of a figure.
    assert 'data-axis-btn="lulismo-bolsonarismo" aria-pressed="false"' in html
    assert "todavía sin medios clasificados en este campo" in html
    # The chart that is visible belongs to the same axis.
    visible = re.findall(r'<div class="variant" data-axis="([^"]+)" data-measure="medios">', html)
    assert "centro-sul-norte-nordeste" in visible


def test_cover_keeps_the_order_by_impact(demo_db):
    from app.db import session
    from app.site.build import build_site
    with session() as s:
        site = build_site(s, demo_db["site"])
    html = (site / "br" / "es" / "index.html").read_text()
    main = html[html.index('class="opening'):]
    order = re.findall(r'<h[12]><a href="/br/es/eventos/([^"]+)\.html"', main)
    assert order[0] == "itaquara-emergencia-hidrica" and len(order) == len(set(order)) == 3
    assert re.search(r'<h1><a href="/br/es/eventos/itaquara-emergencia-hidrica', html)
