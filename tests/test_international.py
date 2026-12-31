"""International section (D76): origins, selection, grouping across languages, and the tab inside each country."""
import json
from datetime import timedelta

from app.rules.origins import Source, decide_by_origin, note_origin, origin_key


def test_note_origin_reads_only_what_the_feed_says():
    assert note_origin("EFE, elDiario.es", None, "elDiario.es", True) == ("agencia", "EFE")
    assert note_origin("Agence France-Presse", None, "The Guardian", True) == ("agencia", "AFP")
    assert note_origin("Andrew Roth in Washington", None, "The Guardian", True) == ("propio", None)
    assert note_origin("Sam Jones and agencies", None, "The Guardian", True) == (None, None)
    assert note_origin("Ana Pérez", None, "El Tiempo", False) == (None, None)  # feed without bylines
    assert note_origin(None, "Belgrado, 27 dic (EFE).- ...", "El Tiempo", False) == ("agencia", "EFE")
    assert note_origin(None, "Una mapa con chapas", "DW", False) == (None, None)


def test_one_cable_counts_once_and_translations_belong_to_the_original():
    efe1 = origin_key(Source(1, "elDiario.es", "agencia", "EFE"))
    efe2 = origin_key(Source(2, "El País", "agencia", "EFE"))
    own = origin_key(Source(3, "The Guardian", "propio", None, "Andrew Roth"))
    republished = {1: (3, {"andrew roth"})}
    copy = origin_key(Source(1, "elDiario.es", "propio", None, "Andrew Roth"), republished)
    assert efe1 == efe2 and copy == own
    assert origin_key(Source(9, "Agência Brasil", "propio", None, oficial=True)) is None
    assert origin_key(Source(9, "X", "agencia", "Xinhua")) is None
    assert decide_by_origin([(efe1, "afirma"), (efe2, "afirma")]).modo == "atribuido"
    assert decide_by_origin([(efe1, "afirma"), (own, "afirma")]).modo == "llano"
    assert decide_by_origin([(efe1, "afirma"), (own, "afirma"), (None, "contradice")]).modo == "atribuido"
    assert decide_by_origin([(None, "afirma"), (None, "afirma")]).modo == "atribuido"
    assert decide_by_origin([(None, "afirma")], True).modo == "llano"


def test_foreign_urls_of_national_outlets():
    from app.agents.international import INTL_PATH
    assert INTL_PATH.search("https://elcomercio.pe/mundo/europa/nota-1/")
    assert INTL_PATH.search("https://agenciabrasil.ebc.com.br/internacional/noticia/2026-12/x")
    assert not INTL_PATH.search("https://elcomercio.pe/politica/el-mundo-al-reves/")


def test_figures_are_read_in_each_fragments_language():
    from app.rules.claims import unsupported_numbers
    assert not unsupported_numbers("Murieron 1.240 personas.", ["1,240 people died"], "es", ["en"])
    assert unsupported_numbers("Murieron 1.340 personas.", ["1,240 people died"], "es", ["en"])


def test_the_section_is_not_a_country():
    from app.countries import ALL, INTERNATIONAL, PROFILES, by_slug, profile
    assert INTERNATIONAL not in PROFILES and INTERNATIONAL in ALL and by_slug("internacional") is None
    assert not profile("XW").con_eje and all(p.con_eje for p in PROFILES.values())


HEADS = [  # outlet, title, byline, language
    ("elDiario.es", "Saičić se declara ganador de la elección presidencial en Serbia", "EFE", "es"),
    ("The Guardian", "Student movement candidate Saičić claims victory in Serbia presidential election", "Andrew Roth", "en"),
    ("The Hindu", "Serbia presidential election: student movement candidate Saičić claims victory", None, "en"),
    # The same cable in two outlets: one origin, so it never becomes an event.
    ("elDiario.es", "Un terremoto sacude la costa norte de Japón sin causar víctimas", "EFE", "es"),
    ("El País", "Terremoto en la costa norte de Japón sin víctimas", "EFE", "es"),
]


def _articles(s):
    from sqlalchemy import select
    from app import models as m
    from app.agents.cluster import current_monday, week_bounds
    from app.rules.origins import note_origin as origin
    from app.seed.country import seed_country
    seed_country(s, "XW")
    start, _ = week_bounds(current_monday(country_id="XW"), "XW")
    outs = {o.nombre: o for o in s.scalars(select(m.Outlet).where(m.Outlet.country_id == "XW"))}
    for i, (name, title, autor, lang) in enumerate(HEADS):
        org, ag = origin(autor, None, name, name != "The Hindu")
        s.add(m.Article(outlet_id=outs[name].id, url=f"https://ex.com/xw{i}", titular=title, autor=autor, idioma=lang,
                        resumen=title + ".", origen_nota=org, agencia=ag, fecha_pub=start + timedelta(minutes=5 + i),
                        hash_texto=f"xw-test-{i}", es_ficticio=False))
    s.flush()
    return start


def _fake_llm(self, st, system, user, prompt_version, json_mode=True, max_tokens=None, role="agent"):
    st.modelo, st.prompt_version = f"fake-{role}", prompt_version
    if prompt_version.startswith("pair"):
        lines = user.split("\n")
        return {"grupos": [[int(x.split(".")[0]) for x in lines if "Serbia" in x],
                           [int(x.split(".")[0]) for x in lines if "Japón" in x]]}
    if prompt_version.startswith("cluster"):
        return {"um_evento": True, "fora_do_evento": [], "titulo": "Radomir Saičić se declara ganador en Serbia",
                "secao": "politica", "alcance": "dentro"}
    if prompt_version.startswith("verify"):
        return {"verificacoes": [{"id": i, "veredito": "confirmada", "motivo": "ok"} for i in (1, 2, 3)]}
    if prompt_version.startswith("extract"):
        n = {k: next(i for i, x in enumerate(user.split("[")[1:], 1) if k in x) for k in ("elDiario.es", "The Guardian", "The Hindu")}
        es, en, hi = HEADS[0][1], HEADS[1][1], HEADS[2][1]
        return {"afirmacoes": [
            {"texto": "Saičić se declaró ganador de la elección presidencial en Serbia.", "tipo": "que",
             "apoios": [{"n": n["elDiario.es"], "postura": "afirma", "fragmento": es},
                        {"n": n["The Guardian"], "postura": "afirma", "fragmento": en}]},
            {"texto": "Saičić es el candidato del movimiento estudiantil, según The Hindu.", "tipo": "quien",
             "apoios": [{"n": n["The Hindu"], "postura": "afirma", "fragmento": hi}]},
            {"texto": "La elección presidencial fue en Serbia, según The Guardian.", "tipo": "donde",
             "apoios": [{"n": n["The Guardian"], "postura": "afirma", "fragmento": en}]}]}
    if prompt_version.startswith("draft"):
        from re import findall
        c = sorted(set(findall(r"c\d+-\d+", user)))
        return {"titulo": "Radomir Saičić se declara ganador en Serbia, según medios", "titulo_claim_ids": c[:1],
                "paragrafos": [[{"texto": "Saičić se declaró ganador de la elección presidencial en Serbia.", "claim_ids": c[:1]}],
                               [{"texto": "Saičić es el candidato del movimiento estudiantil, según The Hindu.", "claim_ids": c[1:2]}]]}
    if prompt_version.startswith("faithful"):
        return {"titulo": {"ok": True}, "oracoes": [{"n": 0, "ok": True}, {"n": 1, "ok": True}]}
    p = json.loads(user)  # translation: the Spanish text with an attribution the code checks accept in both languages
    tr = {k: v.replace("según", "segundo, according to") for k, v in p.get("oracoes", {}).items()}
    return {"titulo": p.get("titulo"), "oracoes": tr, "afirmacoes": p.get("afirmacoes", {})}


def test_week_end_to_end_with_fake_agents(demo_db, monkeypatch, tmp_path):
    """Grouping across languages, selection by origins, drafting, and the tab once the edition is published."""
    from sqlalchemy import select
    from app import models as m
    from app.agents import base
    from app.agents.cluster import cluster_week, current_monday
    from app.agents.draft import draft_edition
    from app.agents.extract import extract_week
    from app.analytics.core import run_event
    from app.analytics.visuals import build_standard_visuals
    from app.db import session
    from app.editorial import edition_gates
    from app.pipeline.weekly import ensure_edition, window_for_monday
    from app.site import cases
    from app.site.build import build_site

    monkeypatch.setattr(base.Run, "llm", _fake_llm)
    # Published cases add their own tab; this test is about the Internacional one.
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path / "casos")
    monkeypatch.setenv("SITE_COUNTRIES", "BR,PE")
    monday = current_monday(country_id="XW")
    with session() as s:
        from app.seed.country import seed_country
        seed_country(s, "PE")
        start = _articles(s)
        out = cluster_week(s, "XW", monday)
        evs = s.scalars(select(m.Event).where(m.Event.country_id == "XW", m.Event.semana_inicio == start)).all()
        assert out["eventos_creados"] == 1 == len(evs)  # Japan: one cable, one origin
        ev = evs[0]
        assert ev.seccion == "politica"
        assert extract_week(s, "XW", monday)["eventos_procesados"] == 1
        modes = {c.texto_normalizado[:12]: c.modo for c in s.scalars(select(m.Claim).where(m.Claim.event_id == ev.id))}
        assert modes["Saičić se de"] == "llano" and modes["Saičić es el"] == "atribuido" and modes["La elección "] == "atribuido"
        ed = ensure_edition(s, "XW", window_for_monday(monday, "XW"))
        draft_edition(s, ed)
        run_event(s, ed, ev)
        build_standard_visuals(s, ed)
        brief = s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == ev.id)).one()
        assert brief.estado == "verificada", brief.verificacion
        assert any("5–8" in p for p in edition_gates(s, ed))
        s.flush()
        # In review: the site has no tab and no page for it.
        site = build_site(s, tmp_path / "before")
        assert not (site / "pe/es/internacional").exists() and "secciones" not in (site / "pe/es/index.html").read_text()
        brief.estado, ed.estado, ed.aprobada_por = "aprobada", "publicada", "Prueba"
        s.flush()
        site = build_site(s, tmp_path / "after")
        for page in ("pe/es", "br/pt"):  # a coming-soon country and one with an edition
            assert f'href="/{page}/internacional/index.html"' in (site / page / "index.html").read_text()
        cover = (site / "pe/es/internacional/index.html").read_text()
        assert "Radomir Saičić" in cover and "Informado por" in cover and 'country:"XW"' in cover
        assert '<link rel="canonical" href="' in cover and "/pe/es/internacional/index.html" in cover
        page = (site / f"br/es/internacional/eventos/{ev.slug}.html").read_text()
        assert "EFE, publicada por elDiario.es (España)" in page and 'lang="en">“Student movement' in page
        assert "dos orígenes independientes" in page and "polos" not in page
        assert "/pe/es/internacional/eventos/" in page.split('rel="canonical"')[1][:200]
        for f in ("metodologia.html", "contestar.html", "claims.json"):
            assert (site / "pe/en/internacional" / f).exists()
        claims = json.loads((site / "pe/es/internacional/claims.json").read_text())
        assert all(c["url"].startswith("/pe/es/internacional/eventos/") for c in claims.values())
        # Leave the shared test site as the other tests expect it: no published international edition.
        ed.estado = "en_revision"


def test_national_runs_do_not_touch_the_section(demo_db):
    from sqlalchemy import select
    from app import models as m
    from app.agents.cluster import cluster_week, current_monday
    from app.db import session
    with session() as s:
        before = {e.id for e in s.scalars(select(m.Event).where(m.Event.country_id == "XW"))}
        cluster_week(s, "PE", current_monday(country_id="PE"), use_model=False)
        assert before and before == {e.id for e in s.scalars(select(m.Event).where(m.Event.country_id == "XW"))}


def test_panel_and_chat_accept_the_section(demo_db):
    from app.chat.corpus import build_corpus
    from app.db import session
    from sqlalchemy import select
    from app import models as m
    with session() as s:
        ed = s.scalars(select(m.Edition).where(m.Edition.country_id == "XW")).first()
        assert build_corpus(s, ed)


def test_foreign_events_leave_the_country_and_reach_the_section(demo_db, monkeypatch):
    """A storm in the US is not Bolivian news (D79)."""
    from sqlalchemy import select
    from app import models as m
    from app.agents import base
    from app.agents.cluster import cluster_week, current_monday, system_for, week_bounds
    from app.agents.international import _pool
    from app.db import session
    from app.seed.country import seed_country
    assert "outside Bolivia" in system_for("BO") and '"vinculo"' not in system_for("XW")

    def fake(self, st, system, user, prompt_version, json_mode=True, max_tokens=None, role="agent"):
        st.modelo, st.prompt_version = "fake", prompt_version
        storm = "ormenta" in user
        return {"um_evento": True, "titulo": "Tormenta deja cortes de luz en Estados Unidos" if storm else "YPFB firma contrato de gas",
                "secao": "sociedade" if storm else "economia", "alcance": "dentro", "lugar": "exterior" if storm else "pais", "vinculo": ""}

    monkeypatch.setattr(base.Run, "llm", fake)
    monday = current_monday(country_id="BO")
    with session() as s:
        seed_country(s, "BO")
        start, end = week_bounds(monday, "BO")
        outs = s.scalars(select(m.Outlet).where(m.Outlet.country_id == "BO", m.Outlet.es_fuente_oficial.is_(False))).all()[:3]
        for i, o in enumerate(outs):
            for k, title in enumerate(("Tormenta invernal cancela vuelos y deja cortes de luz en Estados Unidos",
                                       "YPFB firma contrato de exportación de gas natural con Brasil")):
                s.add(m.Article(outlet_id=o.id, url=f"https://ex.com/bo{i}{k}", titular=title, idioma="es",
                                fecha_pub=start + timedelta(minutes=9 + i), hash_texto=f"bo-abroad-{i}{k}", es_ficticio=False))
        s.flush()
        out = cluster_week(s, "BO", monday)
        evs = {e.titulo_provisional[:8]: e for e in s.scalars(select(m.Event).where(m.Event.country_id == "BO", m.Event.semana_inicio == start))}
        assert out["enviados_a_internacional"] == 1
        assert evs["Tormenta"].fuera_de_alcance and not evs["YPFB fir"].fuera_de_alcance
        urls = {a.url for a, _ in _pool(s, start, end)}
        assert {"https://ex.com/bo00", "https://ex.com/bo10"} <= urls and "https://ex.com/bo01" not in urls
