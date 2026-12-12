from pathlib import Path

from agentdu.classify import NEVER, REVIEW, SAFE, classify, is_never_file


def test_config_always_never():
    for tool in ("Claude Code", "Codex", "Cursor", "Copilot"):
        assert classify(tool, "config", Path("/home/u/.claude")) == NEVER


def test_safe_categories():
    assert classify("Codex", "transcripts", Path("/h/.codex/sessions")) == SAFE
    assert classify("Cursor", "caches", Path("/h/.cursor/extensions")) == SAFE
    assert classify("Claude Code", "logs", Path("/h/.claude/debug")) == SAFE


def test_review_categories():
    assert classify("Codex", "worktrees", Path("/h/.codex/worktrees")) == REVIEW
    assert classify("Hugging Face", "models", Path("/h/.cache/huggingface/hub")) == REVIEW
    assert classify("Context Mode", "context-db", Path("/h/.context-mode")) == REVIEW
    assert classify("OpenCode", "other", Path("/h/.local/share/opencode")) == REVIEW


def test_file_history_is_review():
    assert classify("Claude Code", "transcripts", Path("/h/.claude/file-history")) == REVIEW


def test_never_filenames():
    for name in ("auth.json", "settings.json", "config.toml", "credentials.json",
                 ".credentials.json", "mcp.json", "memory.md", "key.pem", "id.key",
                 "credentials.backup"):
        assert is_never_file(Path("/h/.codex") / name), name
    for name in ("session.jsonl", "cache.bin", "rollout.jsonl"):
        assert not is_never_file(Path("/h/.codex") / name), name
