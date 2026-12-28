"""Panel pages stay small with a real week's volume, and charts can be rebuilt (D74)."""
from datetime import timedelta

from sqlalchemy import insert, select

from app import models as m
from tests.test_withdraw import AUTH, _client, _edition

N_EVENTS, N_ARTICLES = 400, 300


def test_edition_and_events_pages_stay_small(demo_db, monkeypatch):
    from app.admin import EVENTS_PER_PAGE, csrf_token
    from app.db import session
    client = _client(monkeypatch)
    with session() as s:
        ed_id, ids = _edition(s, 9)
        ed = s.get(m.Edition, ed_id)
        start = s.get(m.Event, ids[0]).semana_inicio
        outlet = s.scalars(select(m.Outlet).where(m.Outlet.country_id == "PE")).first()
        s.execute(insert(m.Event), [dict(country_id="PE", slug=f"t-scale-{i}", titulo_provisional=f"Evento de escala {i}",
                                         seccion="politica", fecha_inicio=start, semana_inicio=start, impacto=1) for i in range(N_EVENTS)])
        s.execute(insert(m.Article), [dict(outlet_id=outlet.id, url=f"https://x.test/scale/{i}", titular=f"Titular {i}",
                                           fecha_pub=start + timedelta(hours=1), hash_texto=f"scale-{i}") for i in range(N_ARTICLES)])
        arts = s.scalars(select(m.Article.id).where(m.Article.hash_texto.like("scale-%")).order_by(m.Article.id)).all()
        s.execute(insert(m.ArticleEvent), [dict(article_id=a, event_id=ids[0]) for a in arts])
        other = s.scalars(select(m.Event.id).where(m.Event.slug == "t-scale-399")).one()
        foreign = s.scalars(select(m.Event.id).where(m.Event.country_id == "BR")).first()
    html = client.get(f"/admin/edicao/{ed_id}", auth=AUTH).text
    assert html.count("Evento de escala 7<") == 1  # listed once, not once per article
    assert "Titular 299" in html and len(html) < 600_000

    week = ed.semana_inicio.date().isoformat() if ed.semana_inicio.weekday() == 0 else (ed.semana_inicio + timedelta(days=1)).date().isoformat()
    client.get("/admin/pais/PE", auth=AUTH)
    page = client.get(f"/admin/eventos?semana={week}", auth=AUTH).text
    assert page.count('<section id="ev') == EVENTS_PER_PAGE and "seguinte →" in page
    assert f'id="ev{other}"' not in page
    assert f'id="ev{other}"' in client.get(f"/admin/eventos?semana={week}&evento={other}", auth=AUTH).text

    form = {"ed_id": ed_id, "article_id": arts[0], "from_event": ids[0], "csrf": csrf_token(AUTH[0])}
    for bad in (foreign, ids[0], 10**8):
        client.post("/admin/artigo/reatribuir", data={**form, "to_event": bad}, auth=AUTH)
    with session() as s:
        assert s.get(m.ArticleEvent, (arts[0], ids[0])) is not None


def test_rebuild_visuals_button(demo_db, monkeypatch):
    from app.admin import csrf_token
    from app.db import session
    client = _client(monkeypatch)
    with session() as s:
        ed = s.scalars(select(m.Edition).where(m.Edition.es_demo.is_(True))).first()
        ed_id, before = ed.id, ed.estado
        ed.estado = "en_revision"
        n = len(s.scalars(select(m.Visual).where(m.Visual.edition_id == ed_id)).all())
        s.execute(m.Visual.__table__.update().where(m.Visual.edition_id == ed_id).values(estado="rechazada"))
    form = {"csrf": csrf_token(AUTH[0])}
    assert client.post(f"/admin/edicao/{ed_id}/visuais", data=form).status_code == 401
    assert client.post(f"/admin/edicao/{ed_id}/visuais", data=form, auth=AUTH).status_code == 303
    with session() as s:
        states = s.scalars(select(m.Visual.estado).where(m.Visual.edition_id == ed_id)).all()
        assert len(states) == n and set(states) == {"verificada"}
        s.get(m.Edition, ed_id).estado = before
