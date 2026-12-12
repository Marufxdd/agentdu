import time
from pathlib import Path

from agentdu.history import growth, history_path, load_history, record_snapshot


def test_snapshot_roundtrip(tmp_path):
    path = tmp_path / "h/history.json"
    record_snapshot(path, 1000, {"Codex": 1000}, ts=1_000_000)
    record_snapshot(path, 2500, {"Codex": 2500}, ts=1_000_000 + 86400)
    history = load_history(path)
    assert [h["total"] for h in history] == [1000, 2500]


def test_growth_math():
    now = 2_000_000.0
    history = [{"ts": now - 7 * 86400, "total": 10_000, "by_tool": {}}]
    g = growth(history, 17_000, now=now)
    assert g["delta_bytes"] == 7000
    assert g["days"] == 7.0
    assert g["bytes_per_day"] == 1000.0


def test_growth_same_day_no_rate():
    now = time.time()
    g = growth([{"ts": now - 3600, "total": 100, "by_tool": {}}], 150, now=now)
    assert g["delta_bytes"] == 50 and g["bytes_per_day"] is None


def test_growth_no_history():
    assert growth([], 123) is None


def test_corrupt_history_is_empty(tmp_path):
    path = tmp_path / "history.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_history(path) == []
    assert load_history(tmp_path / "missing.json") == []


def test_history_paths_per_platform(tmp_path):
    home = Path("/home/u")
    assert history_path(home, "linux", {}, True) == home / ".local/share/agentdu/history.json"
    assert history_path(home, "macos", {}, True) == (
        home / "Library/Application Support/agentdu/history.json"
    )
    assert history_path(home, "windows", {}, True) == (
        home / "AppData/Local/agentdu/history.json"
    )
    # env override wins (tests)
    assert history_path(home, "linux", {"AGENTDU_HISTORY": "/tmp/x.json"}, True) == Path("/tmp/x.json")
