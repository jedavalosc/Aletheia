"""The periodic site check must leave the database idle long enough to suspend (D82)."""
from app.config import Settings


def test_site_sync_is_hourly_by_default(monkeypatch):
    monkeypatch.delenv("SITE_SYNC_SECONDS", raising=False)
    assert Settings().site_sync_seconds == 3600


def test_site_sync_has_a_floor(monkeypatch):
    monkeypatch.setenv("SITE_SYNC_SECONDS", "0")
    assert Settings().site_sync_seconds == 60
