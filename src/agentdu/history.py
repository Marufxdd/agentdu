"""Local snapshot history for growth tracking.

One small JSON file in a platform-appropriate user data directory.
Nothing leaves the machine. AGENTDU_HISTORY overrides the path (tests).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .paths import detect_platform

_MAX_SNAPSHOTS = 365


def history_path(
    home: Path,
    platform: str | None = None,
    env: dict | None = None,
    home_overridden: bool = False,
) -> Path:
    env = os.environ if env is None else env
    override = env.get("AGENTDU_HISTORY")
    if override:
        return Path(override)
    platform = platform or detect_platform()
    if platform == "windows":
        base = (
            home / "AppData" / "Local"
            if home_overridden
            else Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        )
        return base / "agentdu" / "history.json"
    if platform == "macos":
        return home / "Library" / "Application Support" / "agentdu" / "history.json"
    base = (
        home / ".local" / "share"
        if home_overridden
        else Path(env.get("XDG_DATA_HOME") or home / ".local" / "share")
    )
    return base / "agentdu" / "history.json"


def load_history(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(data, list):
        return [d for d in data if isinstance(d, dict) and "total" in d and "ts" in d]
    return []


def record_snapshot(path: Path, total: int, by_tool: dict, ts: float | None = None) -> list[dict]:
    """Append a snapshot and return the full history. Best-effort: a
    read-only home must not break the scan, so write errors are swallowed
    by the caller-facing wrapper in cli.py; here they propagate."""
    history = load_history(path)
    history.append({"ts": ts if ts is not None else time.time(), "total": total, "by_tool": by_tool})
    history = history[-_MAX_SNAPSHOTS:]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(history, indent=1), encoding="utf-8")
    return history


def growth(history: list[dict], current_total: int, now: float | None = None) -> dict | None:
    """Delta vs the most recent previous snapshot, or None if no history."""
    if not history:
        return None
    now = time.time() if now is None else now
    prev = history[-1]
    delta = current_total - int(prev["total"])
    days = max((now - float(prev["ts"])) / 86400.0, 0.0)
    per_day = delta / days if days >= 1.0 else None
    return {
        "previous_total": int(prev["total"]),
        "previous_ts": float(prev["ts"]),
        "delta_bytes": delta,
        "days": days,
        "bytes_per_day": per_day,
    }
