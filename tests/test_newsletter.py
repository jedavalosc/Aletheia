"""Weekly edition by email (D90). Resend is replaced by a small in-memory copy; nothing leaves the test."""
import json
from datetime import datetime, timezone

import httpx
import pytest

from app import newsletter as nl
from app.countries import profile


class FakeResend:
    def __init__(self):
        self.sent, self.contacts, self.segments, self.broadcasts, self.log, self.fail = [], {}, {}, [], [], None
        self.topics, self.message = {}, "lector@ex.com"

    def __call__(self, method, url, json=None, timeout=None, headers=None):
        assert headers["Authorization"] == "Bearer re_test"
        path = url.removeprefix(nl.API).split("?")[0]
        self.log.append((method, path))
        if self.fail:
            return httpx.Response(self.fail, json={"name": "boom", "message": self.message})
        parts = path.strip("/").split("/")
        ok = lambda d: httpx.Response(200, json=d)  # noqa: E731
        if path == "/emails":
            self.sent.append(json)
            return ok({"id": "e"})
        if path == "/segments":
            if method == "POST":
                if len(self.segments) == 3:  # the free plan's limit
                    return httpx.Response(403, json={"name": "validation_error", "message": "segment limit"})
                self.segments[json["name"]] = "seg-" + json["name"]
                return ok({"id": self.segments[json["name"]]})
            return ok({"data": [{"name": n, "id": i} for n, i in self.segments.items()], "has_more": False})
        if path == "/topics":
            if method == "POST":
                assert json["default_subscription"] == "opt_out"
                self.topics[json["name"]] = json["name"].removeprefix("Aletheia ")
                return ok({"id": self.topics[json["name"]]})
            return ok({"data": [{"name": n, "id": i} for n, i in self.topics.items()], "has_more": False})
        if path == "/broadcasts":
            if method == "POST":
                self.broadcasts.append({**json, "id": "b", "status": "scheduled"})
                return ok({"id": "b"})
            return ok({"data": self.broadcasts, "has_more": False})
        if path == "/contacts":
            self.contacts[json["email"]] = {"unsubscribed": False, "segs": {x["id"] for x in json["segments"]}, "topics": self.opted(json["topics"])}
            return ok({"id": "c"})
        who = parts[1].replace("%40", "@").replace("%2B", "+")
        c = self.contacts.get(who)
        if c is None:
            return httpx.Response(404, json={"name": "not_found"})
        if len(parts) == 2:
            if method == "PATCH":
                c.update(json)
            return ok({"id": "c", "email": who})
        if parts[2] == "topics":
            assert method == "PATCH"
            c["topics"] = self.opted(json)
            return ok({"id": "c"})
        if len(parts) == 3:
            return ok({"data": [{"id": i} for i in c["segs"]], "has_more": False})
        (c["segs"].add if method == "POST" else c["segs"].discard)(parts[3])
        return ok({})

    @staticmethod
    def opted(topics):
        return {x["id"] for x in topics if x["subscription"] == "opt_in"}


@pytest.fixture
def resend(monkeypatch):
    fake = FakeResend()
    monkeypatch.setenv("RESEND_API_KEY", "re_test")
    monkeypatch.setenv("CONTACT_EMAIL", "contacto@ex.com")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://ex.com")
    monkeypatch.setattr(nl.httpx, "request", fake)
    monkeypatch.setattr(nl, "_audience", {})
    monkeypatch.setattr(nl, "daily_cap", nl._DailyCap())
    from app.chat.store import limiter
    limiter.hits.clear()
    return fake


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SITE_DIR", str(tmp_path / "s"))
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


def ask(client, **kw):
    return client.post("/api/suscripcion", json={"correo": "lector+a@ex.com", "paises": ["PE"], "idioma": "es", **kw})


def link_token(mail):
    return mail["text"].split("confirmar.html#")[1].split()[0]


def test_nobody_is_added_until_they_confirm(resend, client):
    assert ask(client).status_code == 200
    assert resend.contacts == {} and len(resend.sent) == 1
    mail = resend.sent[0]
    assert mail["to"] == ["lector+a@ex.com"] and "https://ex.com/pe/es/confirmar.html#" in mail["html"]
    r = client.post("/api/suscripcion/confirmar", json={"token": link_token(mail)})
    assert r.status_code == 200
    assert resend.contacts["lector+a@ex.com"] == {"unsubscribed": False, "segs": {"seg-Aletheia"}, "topics": {"Perú"}}


def test_confirming_again_changes_countries_and_undoes_an_unsubscription(resend):
    nl.subscribe("a@ex.com", ["PE", "BO"])
    resend.contacts["a@ex.com"]["unsubscribed"] = True
    nl.subscribe("a@ex.com", ["BO", "AR"])
    assert resend.contacts["a@ex.com"] == {"unsubscribed": False, "segs": {"seg-Aletheia"}, "topics": {"Bolivia", "Argentina"}}


def test_a_full_free_plan_still_takes_subscribers(resend):
    """The three segments may already be taken, two of them by the first version of this code."""
    resend.segments = {"General": "g", "Aletheia BR": "br", "Aletheia PE": "pe"}
    nl.subscribe("a@ex.com", ["AR"])
    assert resend.contacts["a@ex.com"]["segs"] == {"br"} and resend.contacts["a@ex.com"]["topics"] == {"Argentina"}
    assert len(resend.segments) == 3 and len(resend.topics) == 4


def test_a_send_only_key_is_named(resend):
    resend.fail, resend.message = 401, "restricted_api_key"
    with pytest.raises(nl.NewsletterError, match="Full access"):
        nl.subscribe("a@ex.com", ["PE"])


@pytest.mark.parametrize("token", ["", "x", "x.y", "ñ.ñ"])
def test_a_forged_link_is_refused(resend, client, token):
    assert client.post("/api/suscripcion/confirmar", json={"token": token}).status_code == 422
    assert resend.log == []


def test_altered_and_expired_links_are_refused(resend):
    good = nl.make_token("a@ex.com", ["PE"])
    assert nl.read_token(good) == ("a@ex.com", ["PE"])
    other = nl.make_token("b@ex.com", ["PE"])
    assert nl.read_token(other.split(".")[0] + "." + good.split(".")[1]) is None
    assert nl.read_token(nl.make_token("a@ex.com", ["PE"], now=1)) is None


@pytest.mark.parametrize("kw", [{"correo": "no"}, {"correo": "a@b"}, {"correo": "a@ex.com, b@ex.com"},
                                {"correo": "a\n@ex.com"}, {"paises": ["XW"]}, {"paises": []}])
def test_bad_requests(resend, client, kw):
    assert ask(client, **kw).status_code == 422
    assert resend.sent == []


def test_limits_and_hidden_field(resend, client, monkeypatch):
    assert ask(client, web="http://spam").status_code == 200 and resend.sent == []
    assert [ask(client).status_code for _ in range(4)] == [200, 200, 200, 429]
    monkeypatch.setattr(nl, "CONFIRMATIONS_PER_DAY", 0)
    assert ask(client, correo="otro@ex.com").status_code == 429


def test_errors_never_show_the_address(resend, client, caplog):
    resend.fail = 500
    assert ask(client).status_code == 502
    assert "ex.com" not in caplog.text


def test_off_without_the_two_settings(client, monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("CONTACT_EMAIL", "contacto@ex.com")
    assert ask(client).status_code == 503


def test_next_sunday_is_eight_in_each_country():
    sat = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)
    hours = {c: nl.next_sunday(profile(c), sat).astimezone(timezone.utc).strftime("%d %H:%M") for c in ("BR", "PE", "BO", "AR")}
    assert hours == {"BR": "03 11:00", "PE": "03 13:00", "BO": "03 12:00", "AR": "03 11:00"}
    late = datetime(2027, 1, 3, 13, 55, tzinfo=timezone.utc)
    assert nl.next_sunday(profile("PE"), datetime(2027, 1, 3, 12, 55, tzinfo=timezone.utc)).day == 10
    assert nl.next_sunday(profile("PE"), late).day == 10


def published(s):
    from tests.test_unclassified_poles import _empty_poles
    _empty_poles(s)  # publishes the demo edition inside this transaction


def test_the_email_carries_only_the_published_edition(demo_db, resend):
    from app import db
    with db.session() as s:
        published(s)
        mail = nl.compose(s, profile("BR"))
        assert nl.compose(s, profile("PE")) is None
        s.rollback()
    assert nl.UNSUBSCRIBE in mail["html"] and nl.UNSUBSCRIBE in mail["text"]
    assert "https://ex.com/br/pt/eventos/" in mail["html"] and "Cancelar assinatura" in mail["html"]
    assert "Bolívia" not in mail["html"] and len(mail["html"]) < 100_000  # Gmail cuts longer messages
    json.dumps({k: mail[k] for k in ("html", "text", "subject", "name")})


def test_an_edition_is_scheduled_once(resend):
    mail = {"name": "PE edición 1", "subject": "s", "html": "h", "text": "t"}
    at = nl.schedule(mail, profile("PE"))
    b = resend.broadcasts[0]
    assert b["segment_id"] == "seg-Aletheia" and b["topic_id"] == "Perú" and b["send"] is True and at.weekday() == 6 and b["scheduled_at"].endswith("13:00:00.000Z")
    with pytest.raises(nl.NewsletterError, match="já foi"):
        nl.schedule(mail, profile("PE"))
    assert len(resend.broadcasts) == 1


def test_panel_needs_the_editor_and_the_same_edition(demo_db, resend, client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "x")
    assert client.post("/admin/correo/programar", data={"numero": 1, "csrf": "x"}).status_code == 401
    from app.admin import csrf_token
    auth = ("editor", "x")
    assert client.get("/admin/correo", auth=auth).status_code == 200
    r = client.post("/admin/correo/programar", data={"numero": 99, "csrf": csrf_token("editor")}, auth=auth, follow_redirects=False)
    assert r.status_code == 303 and resend.broadcasts == []


@pytest.mark.parametrize("on", [True, False])
def test_site_shows_the_form_only_when_configured(demo_db, tmp_path, monkeypatch, on, request):
    from app import db
    from app.site import build
    if on:
        request.getfixturevalue("resend")
    else:
        monkeypatch.delenv("RESEND_API_KEY", raising=False)
    monkeypatch.setenv("UMAMI_WEBSITE_ID", "abc")
    with db.session() as s:
        published(s)
        out = build.build_site(s, tmp_path / "out")
        s.rollback()
    cover = (out / "br/pt/index.html").read_text()
    assert ('id="sus-form"' in cover) is on and "/br/pt/privacidad.html" in cover
    assert ("contacto@ex.com" in (out / "br/es/privacidad.html").read_text()) is on
    assert (out / "br/pt/confirmar.html").exists() is on
    if on:
        page = (out / "br/pt/confirmar.html").read_text()
        assert "umami" not in page and "noindex" in page and 'id="sus-form"' not in page
