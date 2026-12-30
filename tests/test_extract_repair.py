"""D80: a claim is not lost for an incidental number, and the title's central fact reaches the extractor.
The cases are the ones that left facts out of the first editions (26/12/2026)."""
from app.agents.extract import add_repaired, gate, title_numbers_missing
from app.rules.claims import unsupported_numbers
from app.rules.language import number_words_in


class Art:
    def __init__(self, titular, resumen=None, idioma="es"):
        self.titular, self.resumen, self.idioma = titular, resumen, idioma


def test_written_numbers_support_a_figure():
    assert unsupported_numbers("Nancy Forlini fue condenada a 8 años de prisión.", ["fue sentenciada a ocho años"], "es") == []
    assert unsupported_numbers("Fue condenada a 9 años.", ["fue sentenciada a ocho años"], "es") == [9.0]


def test_compound_written_numbers_are_not_split():
    assert number_words_in("treinta y seis heridos", "es") == set()
    assert number_words_in("trinta e seis feridos", "pt") == set()
    assert number_words_in("veinte mil personas", "es") == set()
    assert number_words_in("nove anos e seis meses", "pt") == {9.0, 6.0}
    assert number_words_in("los seis acusados", "es") == {6.0}


def test_type_labels_do_not_cost_a_claim():
    arts = [(Art("El reportaje alcanzó un récord de audiencia"), None)]
    raw = [{"texto": "El reportaje alcanzó un récord de audiencia.", "tipo": t, "apoios": [
        {"n": 1, "postura": "afirma", "fragmento": "El reportaje alcanzó un récord de audiencia"}]} for t in ("cifra", "quando")]
    kept, rejected = gate(raw, arts, [], "es")
    assert [c["tipo"] for c in kept] == ["que", "cuando"] and not rejected


def test_missing_title_numbers():
    sup = lambda f: {"apoios": [{"n": 1, "postura": "afirma", "fragmento": f}]}
    t = "Quaest aponta 47% de aprovação e 45% de desaprovação"
    assert title_numbers_missing(t, [{"texto": "45% desaprovam", **sup("45% desaprovam")}], "pt") == [47.0]
    six = "La Justicia condena a los seis acusados por la muerte de Diego Maradona"
    assert title_numbers_missing(six, [{"texto": "Luque fue condenado", **sup("Luque fue condenado")}], "es") == [6.0]


def test_repaired_claims_go_first_and_do_not_repeat():
    a, b = {"texto": "A."}, {"texto": "B."}
    assert add_repaired([a], [b, {"texto": "a."}]) == [b, a]


def test_second_pass_recovers_the_central_figure(demo_db, monkeypatch):
    from datetime import timedelta

    from sqlalchemy import select

    from app import models as m
    from app.agents import base
    from app.agents.cluster import current_monday, week_bounds
    from app.agents.extract import extract_week, pick_articles
    from app.db import session
    from app.seed.brasil import seed_brasil

    with session() as s:
        seed_brasil(s)
        start, _ = week_bounds(current_monday())
        o = s.scalars(select(m.Outlet).where(m.Outlet.country_id == "BR", m.Outlet.es_ficticio.is_(False),
                                             m.Outlet.es_fuente_oficial.is_(False)).order_by(m.Outlet.id)).all()[:2]
        ev = m.Event(country_id="BR", slug="t-quaest", titulo_provisional="Pesquisa aponta 47% de aprovação", seccion="politica",
                     fecha_inicio=start, estado="candidato", impacto=1000, origen="agente", semana_inicio=start)
        s.add(ev)
        s.flush()
        # The first outlet already has two better-ranked articles; the one with the title's number comes third.
        heads = [(o[0], "Pesquisa sobre o governo sai hoje", 0.9), (o[0], "Governo comenta pesquisa de opinião", 0.8),
                 (o[0], "Pesquisa: 47% aprovam o governo", 0.1), (o[1], "Governo tem 47% de aprovação, diz pesquisa", 0.7)]
        for i, (out, h, sc) in enumerate(heads):
            a = m.Article(outlet_id=out.id, url=f"https://ex.com/q{i}", titular=h, fecha_pub=start + timedelta(hours=5),
                          hash_texto=f"quaest-test-{i}", es_ficticio=False)
            s.add(a)
            s.flush()
            s.add(m.ArticleEvent(article_id=a.id, event_id=ev.id, score_similitud=sc))
        s.flush()
        arts = pick_articles(s, ev.id)
        assert "Pesquisa: 47% aprovam o governo" in [a.titular for a, _ in arts]
        n = next(i for i, (a, _) in enumerate(arts, 1) if a.titular.startswith("Governo tem 47%"))
        seen = []

        def fake_llm(self, st, system, user, prompt_version, json_mode=True, max_tokens=None, role="agent"):
            st.modelo, st.prompt_version = "fake", prompt_version
            if role == "verifier":
                return {"verificacoes": [{"id": 1, "veredito": "confirmada", "apoios": [{"n": n, "postura_correta": "afirma"}]}]}
            text = "Pesquisa mostra que 47% aprovam o governo."
            if prompt_version.startswith("extract-repair"):
                seen.append(user)
            else:
                text = "Pesquisa divulgada nesta quarta-feira (23) mostra que 47% aprovam o governo."
            return {"afirmacoes": [{"texto": text, "tipo": "cifra", "medida": "aprovação", "valor": 47,
                                    "apoios": [{"n": n, "postura": "afirma", "fragmento": "Governo tem 47% de aprovação"}]}]}

        monkeypatch.setattr(base.Run, "llm", fake_llm)
        extract_week(s, "BR", current_monday(), max_events=1)
        claims = s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id)).all()
        assert [(c.valor, c.estado) for c in claims] == [(47.0, "aceptada")]
        assert len(seen) == 1 and "números ausentes dos fragmentos: [23.0]" in seen[0]
        s.rollback()
