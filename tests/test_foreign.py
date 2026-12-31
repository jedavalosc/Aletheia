"""Foreign news stays off a country's page unless the headlines show the link (D86)."""
import pytest

from app.agents.cluster import foreign_check

U = ["https://ex.com/sociedad/nota"] * 3
W = ["https://ex.com/mundo/nota", "https://ex2.com/internacional/nota", "https://ex3.com/sociedad/nota"]


def _abroad(link):
    return {"lugar": "exterior", "vinculo": link}


@pytest.mark.parametrize("country, titles, decision, foreign, doubt", [
    # The three stories published on 21-27 December that did not belong.
    ("BO", ["Tormenta cancela vuelos y deja cortes de luz en Estados Unidos"], _abroad(""), True, False),
    ("BO", ["OpenAI suspende un experimento en el que agentes de IA organizaron una boda virtual"], _abroad(""), True, False),
    ("AR", ["El papa León XIV pide paz mundial en la misa de Nochebuena"], _abroad(""), True, False),
    # Abroad, but the country takes part: they stay.
    ("AR", ["Lula invita a Villarruel a su asunción y excluye a Milei"], _abroad("Villarruel"), False, False),
    ("BR", ["Papa Leão XIV nomeia cardeal Sérgio da Rocha arcebispo de São Paulo"], _abroad("arcebispo de Sao Paulo"), False, False),
    ("BO", ["Mueren tres bolivianos en un accidente en Chile"], _abroad("«bolivianos»"), False, False),
    # A link nobody wrote in a headline does not count, and the editor hears about it.
    ("BO", ["Tormenta cancela vuelos en Estados Unidos"], _abroad("migrantes bolivianos"), True, True),
    ("BO", ["YPFB firma contrato de gas con Brasil"], {"lugar": "pais", "vinculo": ""}, False, False),
])
def test_link_must_be_in_the_headlines(country, titles, decision, foreign, doubt):
    out, why = foreign_check(decision, titles, U, country)
    assert (out, bool(why)) == (foreign, doubt)


def test_without_the_model_the_world_section_decides():
    storm = ["Tormenta cancela vuelos en Estados Unidos"]
    assert foreign_check(None, storm, W, "BO")[0]
    assert foreign_check({"titulo": "x"}, storm, W, "BO")[0]
    assert not foreign_check(None, storm, U, "BO")[0]
    assert not foreign_check(None, ["Chile expulsa a dos ciudadanos bolivianos"], W, "BO")[0]
    assert not foreign_check(None, ["Deportan a peruanos"], W, "PE")[0]


def test_foreign_news_leaves_a_published_edition_with_a_notice(demo_db, monkeypatch, tmp_path):
    from sqlalchemy import select
    from app import main, models as m
    from app.admin import csrf_token
    from app.db import session
    from app.editorial import moved_abroad, withdrawn_events
    from app.site.build import build_site
    from tests.test_withdraw import AUTH, _client, _edition
    client = _client(monkeypatch)
    rebuilt = []
    monkeypatch.setattr(main, "rebuild_site", lambda *a: rebuilt.append(1) or True)
    with session() as s:
        ed_id, ids = _edition(s, 8)
        for b in s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.edition_id == ed_id)):
            b.estado = "aprobada"
            s.add(m.BriefSentence(brief_id=b.id, orden=0, texto="Texto.", claim_ids=[f"c{b.event_id}-0"]))
        s.get(m.Edition, ed_id).estado = "publicada"
        slugs = [s.get(m.Event, i).slug for i in ids]
    form = {"ed_id": ed_id, "nome": "Editor", "csrf": csrf_token(AUTH[0])}
    out = f"/admin/evento/{ids[0]}/retirar"
    try:
        assert "notícia do exterior" in client.get(f"/admin/edicao/{ed_id}", auth=AUTH).text
        # Any other reason still cannot change a published edition.
        client.post(out, data={**form, "motivo": "x"}, auth=AUTH)
        with session() as s:
            assert len(s.get(m.Edition, ed_id).events) == 8 and not rebuilt
        assert client.post(out, data={**form, "exterior": "1"}, auth=AUTH).status_code == 303
        assert rebuilt == [1]
        with session() as s:
            ed = s.get(m.Edition, ed_id)
            assert withdrawn_events(s, ed) == set(moved_abroad(s, ed)) == {ids[0]}
            site = build_site(s, tmp_path / "site")
        for lang, words in (("es", "ocurrió fuera del país"), ("pt", "ocorreu fora do país"), ("en", "happened outside the country")):
            assert words in (site / "pe" / lang / "eventos" / f"{slugs[0]}.html").read_text()
            assert slugs[0] not in (site / "pe" / lang / "index.html").read_text()
            assert slugs[1] in (site / "pe" / lang / "index.html").read_text()
        client.post(f"/admin/evento/{ids[0]}/devolver", data=form, auth=AUTH)
        with session() as s:
            ed = s.get(m.Edition, ed_id)
            assert ids[0] in {ee.event_id for ee in ed.events} and not moved_abroad(s, ed)
    finally:
        with session() as s:  # other tests expect Peru without a published edition
            s.get(m.Edition, ed_id).estado = "en_revision"
