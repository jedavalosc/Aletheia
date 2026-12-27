"""The editor withdraws an event from an unpublished edition and puts it back (D71)."""
from datetime import timedelta

from sqlalchemy import select

from app import models as m

AUTH = ("editor", "test-password")


def _edition(s, n: int) -> tuple[int, list[int]]:
    """A Peru edition with n events, far from the weeks other tests use; the last one has a rejected chronicle."""
    from datetime import date
    from app.agents.cluster import week_bounds
    from app.pipeline.weekly import window_for_monday
    from app.seed.country import seed_country
    seed_country(s, "PE")
    monday = date(2026, 3, 2) + timedelta(weeks=n)
    start, _ = week_bounds(monday, "PE")
    ed = m.Edition(country_id="PE", numero=900 + n, estado="en_revision", **window_for_monday(monday, "PE"))
    s.add(ed)
    s.flush()
    ids = []
    for i in range(n):
        ev = m.Event(country_id="PE", slug=f"t-withdraw-{n}-{i}", titulo_provisional=f"Evento {n}-{i}", seccion="politica",
                     fecha_inicio=start, estado="candidato", impacto=90 - i, origen="agente", semana_inicio=start)
        s.add(ev)
        s.flush()
        for k in range(3):
            s.add(m.Claim(event_id=ev.id, codigo=f"c{ev.id}-{k}", texto_normalizado="x", tipo="que", estado="aceptada",
                          origen="agente"))
        s.add(m.EditionEvent(edition_id=ed.id, event_id=ev.id, orden=i))
        b = m.NeutralBrief(event_id=ev.id, edition_id=ed.id, titulo="t", modelo="fake", prompt_version="t",
                           estado="rechazada" if i == n - 1 else "aprobada")
        s.add(b)
        ids.append(ev.id)
    s.flush()
    s.add(m.ReviewItem(country_id="PE", tipo="cronica_rejeitada", target_tipo="brief", target_id=str(b.id), motivo="x",
                       datos={}, prioridad=1))
    s.flush()
    return ed.id, ids


def _client(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setenv("ADMIN_USER", AUTH[0])
    monkeypatch.setenv("ADMIN_PASSWORD", AUTH[1])
    return TestClient(app, follow_redirects=False)


def test_withdraw_and_restore_in_the_panel(demo_db, monkeypatch):
    from app.admin import csrf_token
    from app.agents.draft import assemble_edition
    from app.db import session
    from app.editorial import edition_gates
    client = _client(monkeypatch)
    with session() as s:
        ed_id, ids = _edition(s, 7)
    bad = ids[-1]
    form = {"ed_id": ed_id, "nome": "Editor", "motivo": "rejeitada", "csrf": csrf_token(AUTH[0])}

    assert client.post(f"/admin/evento/{bad}/retirar", data=form).status_code == 401
    assert client.post(f"/admin/evento/{bad}/retirar", data={**form, "csrf": "x"}, auth=AUTH).status_code == 403
    assert "Retirar da edição" in client.get(f"/admin/edicao/{ed_id}", auth=AUTH).text

    assert client.post(f"/admin/evento/{bad}/retirar", data=form, auth=AUTH).status_code == 303
    with session() as s:
        ed = s.get(m.Edition, ed_id)
        assert [ee.event_id for ee in ed.events] == ids[:-1]
        assert edition_gates(s, ed) == []  # the rejected chronicle no longer blocks
        assemble_edition(s, ed)  # every redraft assembles again: the withdrawn event must stay out
        assert bad not in {ee.event_id for ee in ed.events}
        brief = s.scalars(select(m.NeutralBrief).where(m.NeutralBrief.event_id == bad)).one()  # kept
        item = s.scalars(select(m.ReviewItem).where(m.ReviewItem.target_tipo == "brief",
                                                    m.ReviewItem.target_id == str(brief.id))).one()
        assert item.estado == "descartado"
    assert "Devolver à edição" in client.get(f"/admin/edicao/{ed_id}", auth=AUTH).text

    # Six left: the minimum. A further withdrawal is refused.
    client.post(f"/admin/evento/{ids[0]}/retirar", data=form, auth=AUTH)
    with session() as s:
        assert len(s.get(m.Edition, ed_id).events) == 6

    client.post(f"/admin/evento/{bad}/devolver", data=form, auth=AUTH)
    with session() as s:
        ed = s.get(m.Edition, ed_id)
        assert [ee.event_id for ee in ed.events] == ids  # back, in impact order
        assert any("crônica não aprovada" in g for g in edition_gates(s, ed))


def test_withdrawn_slot_is_not_refilled_and_published_is_locked(demo_db):
    import pytest
    from app.agents.draft import assemble_edition
    from app.db import session
    from app.editorial import withdraw_event
    with session() as s:
        ed_id, ids = _edition(s, 12)
        ed = s.get(m.Edition, ed_id)
        extra = m.Event(country_id="PE", slug="t-withdraw-extra", titulo_provisional="Extra", seccion="politica",
                        fecha_inicio=ed.semana_inicio, estado="candidato", impacto=5, origen="agente",
                        semana_inicio=ed.semana_inicio)
        s.add(extra)
        s.flush()
        for k in range(3):
            s.add(m.Claim(event_id=extra.id, codigo=f"c{extra.id}-{k}", texto_normalizado="x", tipo="que",
                          estado="aceptada", origen="agente"))
        withdraw_event(s, ed, ids[-1], "Editor", "rejeitada")
        assemble_edition(s, ed)
        assert {ee.event_id for ee in ed.events} == set(ids[:-1])
        ed.estado = "publicada"
        with pytest.raises(ValueError):
            withdraw_event(s, ed, ids[0], "Editor", "x")
        s.rollback()
