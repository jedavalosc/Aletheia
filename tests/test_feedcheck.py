"""The feed check accepts the international candidate list, which has no country profile yet."""
from datetime import datetime, timezone

from app.agents.feedcheck import check_source, source_list

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>x</title><item><title>Hecho</title>
<link>https://example.org/1</link><description>Resumen</description>
<pubDate>Mon, 28 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>"""


class FakeFetcher:
    def __init__(self, allowed=True):
        self.ok, self.hits = allowed, 0

    def allowed(self, url):
        return self.ok

    def get(self, url):
        self.hits += 1
        return type("R", (), {"content": RSS})()


def test_international_list_is_valid():
    conf, language = source_list("xw")
    feeds = [f for name, fs in conf.items() if not name.startswith("_") for f in fs]
    assert language and feeds
    assert all(f["tipo"] in ("rss", "news_sitemap") and f["url"].startswith("https://") for f in feeds)
    assert len({f["url"] for f in feeds}) == len(feeds)


def test_robots_refusal_means_no_request():
    f = FakeFetcher(allowed=False)
    assert check_source(f, "rss", "https://example.org/rss", datetime.now(timezone.utc))["ok"] is False
    assert f.hits == 0


def test_report_lists_the_headlines():
    res = check_source(FakeFetcher(), "rss", "https://example.org/rss", datetime(2026, 12, 28, 12, tzinfo=timezone.utc))
    assert res["ok"] and res["itens"][0]["titular"] == "Hecho"
