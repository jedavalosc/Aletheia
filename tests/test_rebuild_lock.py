"""Two rebuilds must not share the temporary folder: on 28/12 the site was left with one country (D78)."""
import threading
import time


def test_rebuilds_never_overlap_and_the_sync_skips_finished_work(demo_db, monkeypatch):
    from app import main
    from app.site import build
    running, overlaps, calls = [], [], []

    def slow_build(s, out=None):
        overlaps.append(len(running))
        running.append(1)
        calls.append(1)
        time.sleep(0.2)
        running.pop()

    monkeypatch.setattr(build, "build_site", slow_build)
    monkeypatch.setattr(main, "_built_marker", {"v": "before"})
    monkeypatch.setattr(main, "_publication_marker", lambda: "now")
    approval = threading.Thread(target=main.rebuild_site)
    approval.start()
    time.sleep(0.05)
    assert main.rebuild_site(only_if_stale=True) is False  # waits, then finds the work done
    approval.join()
    assert calls == [1] and overlaps == [0]
    assert main.rebuild_site() is True
