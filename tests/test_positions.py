"""Step 5: outlet positions."""
import random
from datetime import timedelta

from app.rules.positions import Item, estimate, krippendorff_alpha_interval, outlet_reliability, side_agreement


def test_alpha_matches_known_cases():
    assert krippendorff_alpha_interval([[1, 1], [2, 2], [-1, -1]]) == 1.0
    assert krippendorff_alpha_interval([[1, None], [None, 2]]) is None
    # value checked against the reference implementation (krippendorff package, interval metric)
    units = [[-2, -2, None], [0, 1, 0], [1, 1, 1], [2, 0, None], [-1, -1, -1], [0, 0, 1]]
    assert abs(krippendorff_alpha_interval(units) - 0.71875) < 1e-9


def test_estimate_recovers_order_and_removes_agenda_effects():
    rng = random.Random(3)
    true = {0: -0.8, 1: -0.3, 2: 0.0, 3: 0.3, 4: 0.8}
    items, aid = [], 0
    for e in range(80):
        effect = rng.choice([-1.5, 0, 1.5])  # some weeks the news itself favours a side
        for o in true:
            lat = effect + 2 * true[o] + rng.gauss(0, 0.5)
            items.append(Item(aid, o, e, [max(-2, min(2, round(lat + rng.gauss(0, 0.4)))) for _ in range(2)]))
            aid += 1
    est = {x.outlet_id: x for x in estimate(items, reps=300)}
    assert [o for o, _ in sorted(est.items(), key=lambda kv: kv[1].score)] == [0, 1, 2, 3, 4]
    assert est[0].hi < 0 < est[4].lo and est[2].lo < 0 < est[2].hi


def test_outlet_reliability_and_side_agreement():
    rng = random.Random(4)
    slant = {o: (o - 4) / 4 for o in range(9)}
    def world(second_sees_the_outlet):
        return [Item(e * 10 + o, o, e, [slant[o] * 2 + rng.gauss(0, .8),
                                        (slant[o] * 2 if second_sees_the_outlet else 0) + rng.gauss(0, .8)])
                for e in range(30) for o in slant]
    r, n = outlet_reliability(world(True))
    assert n == 9 and r > 0.9
    assert outlet_reliability(world(False))[0] < 0.8
    assert outlet_reliability([i for i in world(True) if i.outlet_id < 5]) == (None, 5)  # too few outlets
    assert outlet_reliability(world(True), exclude={0, 1, 2, 3}) == (None, 5)
    assert side_agreement([(1, 2), (-1, -.5), (1, -1), (0, 2), (None, 1), (2, None)]) == (2 / 3, 3)
    assert side_agreement([(0, 1)]) == (None, 0)


def test_gate_reasons():
    from app.agents.positions import gate
    ok = {"n": 40, "con_inclinacion": 12, "mismo_lado": 0.9}
    assert gate(0.85, 8, ok) == ([], False)
    assert gate(0.79, 8, ok)[0] and not gate(0.79, 8, ok)[1]
    assert gate(None, 5, ok)[0]
    for missing in (None, {**ok, "n": 39}, {**ok, "con_inclinacion": 9}):
        reasons, only_editor = gate(0.85, 8, missing)
        assert reasons and only_editor
    reasons, only_editor = gate(0.85, 8, {**ok, "mismo_lado": 0.7})
    assert reasons and not only_editor


def test_actor_lists_match_the_principal_axis():
    from types import SimpleNamespace
    from app.agents.positions import actors_for
    from app.seed.country import config_module
    for cid in ("BR", "PE", "BO", "AR"):
        slug = next(a[0] for a in config_module(cid).AXES if a[2] == "principal")
        a = actors_for(SimpleNamespace(country_id=cid, slug=slug))
        assert a and a["campo_a"] and a["campo_b"] and a["ninguno"] and all(u.startswith("https://") for u in a["fuentes"])
        assert actors_for(SimpleNamespace(country_id=cid, slug="otro")) is None


def _world(s, n_events=24):
    from sqlalchemy import select
    from app import models as m
    from app.agents.cluster import current_monday, week_bounds
    from app.seed.brasil import seed_brasil
    seed_brasil(s)
    start, _ = week_bounds(current_monday())
    outs = s.scalars(select(m.Outlet).where(m.Outlet.country_id == "BR", m.Outlet.es_ficticio.is_(False), m.Outlet.es_fuente_oficial.is_(False))
                     .order_by(m.Outlet.id)).all()[:9]
    lean = {o.id: ("AA" if k < 3 else "BB" if k < 6 else "NN") for k, o in enumerate(outs)}
    for e in range(n_events):
        ev = m.Event(country_id="BR", slug=f"t-pos-{e}", titulo_provisional=f"Evento político {e}", seccion="politica",
                     fecha_inicio=start, estado="candidato", impacto=10, origen="agente", semana_inicio=start)
        s.add(ev)
        s.flush()
        for o in outs:
            a = m.Article(outlet_id=o.id, url=f"https://ex.com/pos/{e}/{o.id}", titular=f"Fato {e} narrado {lean[o.id]}",
                          fecha_pub=start + timedelta(hours=3), hash_texto=f"pos-{e}-{o.id}", es_ficticio=False)
            s.add(a)
            s.flush()
            s.add(m.ArticleEvent(article_id=a.id, event_id=ev.id, score_similitud=1.0))
    s.flush()
    return outs, lean


def _fake(noisy_verifier=False):
    import re as _re
    rng = random.Random(5)

    def fake_llm(self, st, system, user, prompt_version, json_mode=True, max_tokens=None, role="agent"):
        st.modelo, st.prompt_version = role, prompt_version
        out = []
        for line in user.splitlines():
            mt = _re.match(r"\((\d+)\) .*?(AA|BB|NN|$)", line)
            if not mt:
                continue
            lab = {"AA": "campo-lulista_forte", "BB": "campo-bolsonarista_forte", "NN": "neutro"}.get(mt.group(2), "nao_se_aplica")
            if noisy_verifier and role == "verifier":
                lab = rng.choice(["campo-lulista_forte", "campo-lulista", "neutro", "campo-bolsonarista", "campo-bolsonarista_forte"])
            out.append({"n": int(mt.group(1)), "rotulo": lab})
        return {"codigos": out}
    return fake_llm


def test_positions_end_to_end_gate_then_publish(demo_db, monkeypatch):
    from sqlalchemy import select
    from app import models as m
    from app.agents import base
    from app.agents.cluster import current_monday
    from app.agents.positions import current_coders, editor_sample, estimate_positions
    from app.analytics.core import pole_members
    from app.db import session

    with session() as s:
        outs, lean = _world(s)
        axis = s.scalars(select(m.Cleavage).where(m.Cleavage.slug == "lulismo-bolsonarismo")).one()
        ours = m.OutletPosition.outlet_id.in_([o.id for o in outs])
        published = select(m.OutletPosition).where(m.OutletPosition.cleavage_id == axis.id, ours)
        # 1. A verifier that codes at random: the models do not place the outlets alike.
        monkeypatch.setenv("VERIFIER_MODEL", "fake-noisy")
        monkeypatch.setattr(base.Run, "llm", _fake(noisy_verifier=True))
        r1 = estimate_positions(s, "BR", current_monday(), force=True)
        assert r1["correlacion_medios"] < 0.8 and r1["bloqueo"] and "estimados" not in r1
        assert s.scalars(select(m.ReviewItem).where(m.ReviewItem.tipo == "posicoes_nao_publicadas")).first()
        # 2. Consistent annotators but no editor sample: still nothing, and the queue asks for it.
        monkeypatch.setenv("VERIFIER_MODEL", "fake-consistent")
        monkeypatch.setattr(base.Run, "llm", _fake())
        r2 = estimate_positions(s, "BR", current_monday(), force=True)
        assert r2["correlacion_medios"] > 0.9 and "estimados" not in r2 and not s.scalars(published).all()
        assert s.scalars(select(m.ReviewItem).where(m.ReviewItem.tipo == "validacao_editor_pendente")).first()
        # 3. The editor codes the blind sample as the texts read: positions published, provisional, with details.
        sample = editor_sample(s, axis, "test")
        # The replaced verifier's codes stay out of it: two thirds are texts the current models see leaning.
        assert set(current_coders(s, axis)) == set(r2["anotadores"]) and "modelo:fake-consistent" in r2["anotadores"]
        assert len(sample) == 40 and sum(a.titular.endswith(("AA", "BB")) for a in sample) == 27
        for a in sample:
            s.add(m.PositionAnnotation(article_id=a.id, cleavage_id=axis.id, codificador="editor:test", prompt_version="editor",
                                       valor={"AA": -1, "BB": 1, "NN": 0}.get(a.titular[-2:])))
        s.flush()
        r2 = estimate_positions(s, "BR", current_monday(), force=True)
        assert r2["validacion_editor"]["mismo_lado"] == 1.0 and r2["estimados"] >= 9
        assert r2["codigos_nuevos_agent"] == r2["codigos_nuevos_verifier"] == 0  # codes are reused, no model cost
        from datetime import datetime, timezone
        members = {pm.pole.slug: pm.outlet_ids for pm in pole_members(s, axis, datetime.now(timezone.utc))}
        a_side = {o.id for o in outs if lean[o.id] == "AA"}
        b_side = {o.id for o in outs if lean[o.id] == "BB"}
        assert a_side <= members["campo-lulista"] and b_side <= members["campo-bolsonarista"]
        assert not ({o.id for o in outs if lean[o.id] == "NN"} & (members["campo-lulista"] | members["campo-bolsonarista"]))
        p = s.scalars(select(m.OutletPosition).where(m.OutletPosition.outlet_id == outs[0].id,
                                                     m.OutletPosition.cleavage_id == axis.id)
                      .order_by(m.OutletPosition.id.desc())).first()
        assert p.provisional and p.detalle["correlacion_medios"] > 0.9 and p.ic_inferior <= p.score <= p.ic_superior
        # 4. Renewal: within 28 days nothing happens unless forced.
        assert "omitido" in estimate_positions(s, "BR", current_monday())
        # 5. Territorial axis comes from the head-office region.
        terr = s.scalars(select(m.Cleavage).where(m.Cleavage.tipo == "territorial", m.Cleavage.country_id == "BR")).one()
        assert s.scalars(select(m.OutletPosition).where(m.OutletPosition.cleavage_id == terr.id)).first()
