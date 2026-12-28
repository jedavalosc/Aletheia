"""Sign-in page of the editorial panel (D73). Needs no database."""
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import admin

HTML = {"accept": "text/html"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ADMIN_USER", "editor")
    monkeypatch.setenv("ADMIN_PASSWORD", "s3cret")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://testserver")
    monkeypatch.setattr(admin.time, "sleep", lambda _: None)
    app = FastAPI()
    app.include_router(admin.router)

    @app.get("/admin/_who")
    def who(user: str = admin.Depends(admin.editor)):
        return {"user": user}

    yield TestClient(app, base_url="https://testserver", follow_redirects=False)


def test_browser_goes_to_the_form_and_scripts_get_401(client):
    r = client.get("/admin/_who", headers=HTML)
    assert (r.status_code, r.headers["location"]) == (303, "/admin/entrar")
    assert client.get("/admin/_who").status_code == 401
    assert client.get("/admin/_who", auth=("editor", "s3cret")).json() == {"user": "editor"}
    assert client.get("/admin/_who", auth=("editor", "bad"), headers=HTML).status_code == 401


def test_sign_in_and_out(client):
    assert 'name="senha"' in client.get("/admin/entrar").text
    bad = client.post("/admin/entrar", data={"usuario": "editor", "senha": "nope"})
    assert bad.status_code == 401 and "set-cookie" not in bad.headers
    ok = client.post("/admin/entrar", data={"usuario": "editor", "senha": "s3cret"})
    assert (ok.status_code, ok.headers["location"]) == (303, "/admin")
    cookie = ok.headers["set-cookie"].lower()
    assert all(x in cookie for x in ("httponly", "secure", "samesite=strict", "path=/admin"))
    assert client.get("/admin/_who").json() == {"user": "editor"}
    client.post("/admin/sair")
    assert client.get("/admin/_who").status_code == 401


def test_bad_sessions_are_refused(client, monkeypatch):
    good = admin.session_token()
    expires, mac = good.split(".")
    old = admin.session_token(time.time() - admin.SESSION_SECONDS - 5)
    for token in ("", "x", "9.\u00e9", old, f"{int(expires) + 1}.{mac}", f"{expires}."):
        assert not admin._valid_session(token)
    assert admin._valid_session(good)
    monkeypatch.setenv("ADMIN_PASSWORD", "changed")
    assert not admin._valid_session(good)
