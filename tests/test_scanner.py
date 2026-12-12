import json
import os
from pathlib import Path

from agentdu.cli import main
from agentdu.report import human_size, render_json, render_text
from agentdu.scanner import scan


def stat(result, tool, category, safety=None):
    for s in result.stats:
        if s.tool == tool and s.category == category and (safety is None or s.safety == safety):
            return s
    raise AssertionError(f"no stat for {tool}/{category}/{safety}: {result.stats}")


def test_aggregation_exact_sizes(fake_home):
    result = scan(fake_home, platform="linux", home_overridden=True)
    assert stat(result, "Claude Code", "transcripts", "safe").size == 1500
    assert stat(result, "Claude Code", "transcripts", "safe").files == 2
    assert stat(result, "Claude Code", "transcripts", "review").size == 300  # file-history
    assert stat(result, "Claude Code", "caches").size == 200
    assert stat(result, "Claude Code", "config").size == 100  # settings only, no double count
    assert stat(result, "Codex", "transcripts").size == 2000
    assert stat(result, "Codex", "worktrees").size == 4000
    assert stat(result, "Codex", "config").size == 50
    assert stat(result, "Hugging Face", "models").size == 8000
    assert stat(result, "Hugging Face", "caches").size == 10
    assert result.total == 1500 + 300 + 200 + 100 + 2000 + 4000 + 50 + 8000 + 10
    assert result.errors == 0


def test_oldest_newest(fake_home):
    result = scan(fake_home, platform="linux", home_overridden=True)
    s = stat(result, "Claude Code", "transcripts", "safe")
    assert s.newest - s.oldest > 58 * 86400


def test_empty_home(tmp_path):
    result = scan(tmp_path, platform="linux", home_overridden=True)
    assert result.empty and result.total == 0
    assert "No AI agent directories found" in render_text(result)


def test_cli_empty_home_exit_0(tmp_path, capsys):
    assert main(["--home", str(tmp_path), "--platform", "linux"]) == 0
    assert "No AI agent directories" in capsys.readouterr().out


def test_symlink_not_followed(fake_home, tmp_path):
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"y" * 99999)
    link = fake_home / ".claude/projects/link.bin"
    try:
        os.symlink(outside, link)
    except (OSError, NotImplementedError):
        return  # platform without symlink permission
    result = scan(fake_home, platform="linux", home_overridden=True)
    s = stat(result, "Claude Code", "transcripts", "safe")
    assert s.size < 1500 + 1000  # link size only, not the 99999-byte target


def test_windows_layout(tmp_path):
    home = tmp_path / "winhome"
    p = home / "AppData/Roaming/Cursor/Cache/data.bin"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"x" * 1234)
    (home / ".codex/sessions").mkdir(parents=True)
    (home / ".codex/sessions/s.jsonl").write_bytes(b"x" * 100)
    result = scan(home, platform="windows", home_overridden=True)
    assert stat(result, "Cursor", "caches").size == 1234
    assert stat(result, "Codex", "transcripts").size == 100


def test_json_shape(fake_home):
    result = scan(fake_home, platform="linux", home_overridden=True)
    payload = json.loads(render_json(result))
    assert payload["total_bytes"] == result.total
    assert payload["by_tool"]["Hugging Face"] == 8010
    cats = {(c["tool"], c["category"]) for c in payload["categories"]}
    assert ("Codex", "worktrees") in cats
    for c in payload["categories"]:
        assert c["safety"] in ("safe", "review", "never")
        assert isinstance(c["paths"], list) and c["paths"]


def test_cli_json(fake_home, capsys):
    rc = main(["scan", "--home", str(fake_home), "--platform", "linux", "--json", "--no-history"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["total_bytes"] == 16160


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(512) == "512 B"
    assert human_size(1536) == "1.5 KB"
    assert human_size(41_200_000_000).endswith("GB")
    assert human_size(-2048) == "-2.0 KB"
