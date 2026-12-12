import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


def write_file(path: Path, size: int, age_days: float = 0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    if age_days:
        ts = time.time() - age_days * 86400
        os.utime(path, (ts, ts))
    return path


@pytest.fixture
def fake_home(tmp_path):
    """A home with known-size agent dirs. Sizes chosen for exact asserts."""
    home = tmp_path / "home"
    # Claude Code: transcripts 1000 (old) + 500 (new), config 100, cache 200
    write_file(home / ".claude/projects/p1/session.jsonl", 1000, age_days=60)
    write_file(home / ".claude/projects/p1/recent.jsonl", 500, age_days=1)
    write_file(home / ".claude/settings.json", 100)
    write_file(home / ".claude/statsig/cache.bin", 200, age_days=60)
    write_file(home / ".claude/file-history/edit1.txt", 300, age_days=60)
    # Codex: transcripts 2000 old, auth (never) inside config, worktree 4000
    write_file(home / ".codex/sessions/2026/rollout.jsonl", 2000, age_days=90)
    write_file(home / ".codex/auth.json", 50)
    write_file(home / ".codex/worktrees/wt1/main.py", 4000, age_days=90)
    # Hugging Face models 8000
    write_file(home / ".cache/huggingface/hub/model.bin", 8000, age_days=90)
    write_file(home / ".cache/huggingface/token", 10)
    return home
