"""A pole without classified outlets has no percentage: it must not read as 0% (D77)."""
import re

from sqlalchemy import select

from app import models as m


def _empty_poles(s):
    ed = s.scalars(select(m.Edition).where(m.Edition.country_id == "BR", m.Edition.es_demo.is_(True))).one()
    if ed.estado != "publicada":  # alone, without test_demo_e2e: publish it only inside this transaction
        from app.editorial import approve_brief, approve_edition
        for ee in ed.events:
            ee.event.razon_inclusion_confirmada_por = "Teste"
            for b in s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ee.event_id)):
                approve_brief(s, b, "Teste", "")
        assert approve_edition(s, ed, "Teste") == []
    principal = s.scalars(select(m.Cleavage).where(m.Cleavage.country_id == ed.country_id,
                                                   m.Cleavage.tipo == "principal")).first()
    poles = [p.id for p in principal.poles]
    for sn in s.scalars(select(m.CoverageSnapshot).where(m.CoverageSnapshot.edition_id == ed.id,
                                                         m.CoverageSnapshot.pole_id.in_(poles))):
        sn.medios_que_cubren = sn.medios_activos_del_polo = 0
        sn.pct, sn.pct_ponderado_audiencia = 0.0, None
    s.flush()


def test_pole_without_outlets_shows_no_percentage(demo_db, tmp_path):
    from app.db import session
    from app.site.build import build_site
    with session() as s:
        _empty_poles(s)
        site = build_site(s, tmp_path / "site")
        s.rollback()
    pages = list((site / "br" / "pt").rglob("*.html"))
    events = [p.read_text() for p in pages if p.parent.name == "eventos"]
    cover = (site / "br" / "pt" / "index.html").read_text()
    assert events and "minicov" not in cover
    for html in events + [cover]:
        assert not re.search(r"\b0 de 0 ve", html)
    assert all("ainda sem veículos classificados neste campo" in h for h in events)


def test_bars_keep_the_scale_only_when_there_is_a_value():
    from app.site import svg
    tx = {"title": "T", "alt": "A", "note": None, "footer": ["F"]}
    empty = svg.bars(tx, [{"label": "P", "value": None, "right_text": "sem", "color": "#000000"}], "u")
    full = svg.bars(tx, [{"label": "P", "value": 0.0, "right_text": "0%", "color": "#000000"}], "u")
    assert ">100%<" not in empty and "sem" in empty
    assert ">100%<" in full
