"""Videos of Aletheia's YouTube channel on the site (D86).

The channel's public RSS feed gives its latest 15 videos without a key. The web process reads it at start and every
hour (app/main.py) and keeps the result in memory: no database, no file to edit. The thumbnails are copied to the
site, so a reader's browser contacts YouTube only after pressing play."""
from __future__ import annotations

import calendar
import datetime as dt
import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path

import feedparser
import httpx
from jinja2 import Environment

from ..config import LANGS, get_settings
from ..countries import Profile
from ..i18n import fmt_date

log = logging.getLogger("aletheia")
FEED = "https://www.youtube.com/feeds/videos.xml"
SUB = "videos/"
ON_COVER = 3
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
CHANNEL_ID = re.compile(r"UC[A-Za-z0-9_-]{22}")
DEADLINE = 15          # seconds for the feed and all the thumbnails; what is missing is tried again next time
MAX_THUMB = 400_000


@dataclass(frozen=True)
class Video:
    id: str
    title: str
    published: dt.datetime
    thumb: bytes | None = None

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.id}"

    @property
    def img(self) -> str | None:
        return f"/videos-img/{self.id}.jpg" if self.thumb else None


_videos: tuple[Video, ...] = ()


def current() -> tuple[Video, ...]:
    return _videos


def parse(content: bytes) -> list[Video]:
    """The feed's videos, newest first. Raises ValueError if this is not a YouTube feed."""
    f = feedparser.parse(content)
    if not f.version or "yt" not in f.namespaces:
        raise ValueError("the answer is not a YouTube feed")
    out = {}
    for e in f.entries:
        vid, title, when = e.get("yt_videoid", ""), " ".join(e.get("title", "").split()), e.get("published_parsed")
        if VIDEO_ID.fullmatch(vid) and title and when:
            out[vid] = Video(vid, title, dt.datetime.fromtimestamp(calendar.timegm(when), dt.UTC))
    return sorted(out.values(), key=lambda v: v.published, reverse=True)


def _thumb(client: httpx.Client, vid: str) -> bytes | None:
    try:
        r = client.get(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg")
        if r.status_code == 200 and r.content.startswith(b"\xff\xd8") and len(r.content) <= MAX_THUMB:
            return r.content
    except httpx.HTTPError:
        pass
    return None


def refresh(client: httpx.Client | None = None) -> None:
    """Read the channel again. If YouTube does not answer, the videos already known stay."""
    global _videos
    channel = get_settings().youtube_channel_id
    if not CHANNEL_ID.fullmatch(channel):
        _videos = ()
        return
    end = time.monotonic() + DEADLINE
    own = client is None
    client = client or httpx.Client(timeout=5, follow_redirects=True)
    try:
        r = client.get(FEED, params={"channel_id": channel})
        r.raise_for_status()
        known = {v.id: v.thumb for v in _videos}
        _videos = tuple(
            Video(v.id, v.title, v.published,
                  known.get(v.id) or (_thumb(client, v.id) if time.monotonic() < end else None))
            for v in parse(r.content))
    except (httpx.HTTPError, ValueError) as e:
        log.warning("YouTube channel not read, keeping %d known videos: %s", len(_videos), e)
    finally:
        if own:
            client.close()


def build_videos(env: Environment, tmp: Path, videos: tuple[Video, ...], profiles: list[Profile], common_for) -> None:
    """/pe/es/videos/index.html in every country, and the thumbnails."""
    from .build import _write
    if not videos:
        return
    (tmp / "videos-img").mkdir()
    for v in videos:
        if v.thumb:
            (tmp / "videos-img" / f"{v.id}.jpg").write_bytes(v.thumb)
    for p in profiles:
        for lang in LANGS:
            _write(tmp / p.slug / lang / "videos" / "index.html", env.get_template("videos.html").render(
                **common_for(p, lang), path=SUB + "index.html"))


def date_label(v: Video, p_zone, lang: str) -> str:
    return fmt_date(v.published.astimezone(p_zone), lang)
