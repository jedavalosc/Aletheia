"""The channel's videos reach the site on their own (D86)."""
import httpx
import pytest

from app.site import youtube

CHANNEL = "UC" + "a" * 22
JPG = b"\xff\xd8\xff" + b"0" * 50


def feed(*entries):
    items = "".join(f"<entry><yt:videoId>{i}</yt:videoId><title>{t}</title><published>{d}</published></entry>"
                    for i, t, d in entries)
    return ('<?xml version="1.0" encoding="UTF-8"?><feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
            f'xmlns="http://www.w3.org/2005/Atom"><title>Aletheia</title>{items}</feed>').encode()


OLD = ("aaaaaaaaaaa", "Primero", "2026-12-20T10:00:00+00:00")
NEW = ("bbbbbbbbbbb", "Segundo &lt;b&gt; &amp; m\u00e1s", "2026-12-28T02:00:00+00:00")


@pytest.fixture
def channel(monkeypatch):
    monkeypatch.setenv("YOUTUBE_CHANNEL_ID", CHANNEL)
    monkeypatch.setattr(youtube, "_videos", ())


def client(content=b"", status=200, thumb=200):
    def answer(req):
        if req.url.host == "i.ytimg.com":
            return httpx.Response(thumb, content=JPG)
        assert req.url.params["channel_id"] == CHANNEL
        return httpx.Response(status, content=content)
    return httpx.Client(transport=httpx.MockTransport(answer))


def test_newest_first_and_bad_ids_left_out(channel):
    youtube.refresh(client(feed(OLD, ("../../etc/x", "Malo", OLD[2]), NEW)))
    assert [v.id for v in youtube.current()] == [NEW[0], OLD[0]]
    assert youtube.current()[0].title == "Segundo <b> & m\u00e1s"


@pytest.mark.parametrize("bad", [dict(status=500), dict(status=404), dict(content=b"<html>consent</html>")])
def test_a_failure_keeps_the_known_videos(channel, bad):
    youtube.refresh(client(feed(OLD)))
    youtube.refresh(client(**bad))
    assert [v.id for v in youtube.current()] == [OLD[0]]


def test_a_video_removed_from_the_channel_leaves_the_site(channel):
    youtube.refresh(client(feed(OLD)))
    youtube.refresh(client(feed()))
    assert youtube.current() == ()


def test_a_missing_thumbnail_is_tried_again(channel):
    youtube.refresh(client(feed(OLD), thumb=404))
    assert youtube.current()[0].img is None
    youtube.refresh(client(feed(OLD)))
    assert youtube.current()[0].img == "/videos-img/aaaaaaaaaaa.jpg"


def test_off_without_a_channel(monkeypatch):
    monkeypatch.setenv("YOUTUBE_CHANNEL_ID", "")
    monkeypatch.setattr(youtube, "_videos", ())
    youtube.refresh(httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("no request expected"))))
    assert youtube.current() == ()


def test_only_a_change_in_the_channel_rebuilds(channel, monkeypatch):
    from contextlib import nullcontext
    from app import main
    from app.site import build
    monkeypatch.setattr(build, "build_site", lambda s: None)
    monkeypatch.setattr(main, "session", lambda: nullcontext())
    monkeypatch.setattr(main, "_publication_marker", lambda: "ed1")
    youtube.refresh(client(feed(OLD)))
    assert main.rebuild_site(only_if_stale=True) is True
    youtube.refresh(client(feed(OLD)))
    assert main.rebuild_site(only_if_stale=True) is False
    youtube.refresh(client(feed(NEW, OLD)))
    assert main.rebuild_site(only_if_stale=True) is True


def test_pages(demo_db, channel, tmp_path):
    from app.db import session
    from app.site.build import build_site
    with session() as s:
        page = (build_site(s, tmp_path / "none") / "br" / "pt" / "index.html").read_text()
        assert "data-video" not in page and "/videos/" not in page
        youtube.refresh(client(feed(OLD, NEW)))
        site = build_site(s, tmp_path / "some")
    cover = (site / "br" / "pt" / "index.html").read_text()
    assert cover.index(f'data-video="{NEW[0]}"') < cover.index(f'data-video="{OLD[0]}"')
    assert "Segundo &lt;b&gt; &amp; m\u00e1s" in cover and 'href="/br/pt/videos/index.html"' in cover
    assert (site / "videos-img" / f"{NEW[0]}.jpg").read_bytes() == JPG
    videos = (site / "br" / "es" / "videos" / "index.html").read_text()
    assert "Los videos de Aletheia." in videos and 'aria-current="page">Videos</a>' in videos
    assert "27 dic 2026" in videos or "27/12/2026" in videos or "27 de " in videos  # 02:00 UTC is still the 27th in Brazil
    # Nothing from YouTube loads with the page.
    assert "<iframe" not in cover and "ytimg.com" not in cover


def test_csp_allows_only_the_player():
    from fastapi.testclient import TestClient
    from app.main import app
    csp = TestClient(app).get("/healthz").headers["content-security-policy"]
    assert "frame-src https://www.youtube-nocookie.com;" in csp and "img-src 'self' data:;" in csp
