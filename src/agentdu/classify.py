"""Safety classification: safe / review / never-delete.

Rules, in order:
1. Config category is ALWAYS never-delete (settings, credentials, memory).
2. Well-known sensitive filenames are never-delete wherever they appear.
3. Caches, logs and old transcripts are safe (prune applies an age rule).
4. Worktrees, model files and context databases are review-first:
   deleting them can lose uncommitted work, expensive downloads, or
   agent memory, so prune never touches them automatically.
5. Anything unknown is review-first.
"""

from __future__ import annotations

from pathlib import Path

SAFE = "safe"
REVIEW = "review"
NEVER = "never"

CATEGORIES = (
    "transcripts",
    "worktrees",
    "caches",
    "models",
    "logs",
    "context-db",
    "config",
    "other",
)

# Filenames that must never be deleted, wherever they are found.
NEVER_FILENAMES = {
    "auth.json",
    "credentials.json",
    "credentials",
    ".credentials.json",
    "settings.json",
    "settings.local.json",
    "config.json",
    "config.toml",
    "config.yaml",
    "config.yml",
    ".claude.json",
    "claude_desktop_config.json",
    "mcp.json",
    ".mcp.json",
    "memory.md",
    "claude.md",
    "agents.md",
    ".aider.conf.yml",
    "oauth_creds.json",
    "google_accounts.json",
}

_NEVER_SUFFIXES = (".key", ".pem", ".token")


def is_never_file(path: Path) -> bool:
    """True if this individual file must never be deleted."""
    name = path.name.lower()
    if name in NEVER_FILENAMES:
        return True
    if name.startswith("credentials"):
        return True
    if name.endswith(_NEVER_SUFFIXES):
        return True
    return False


def classify(tool: str, category: str, path: Path) -> str:
    """Return SAFE, REVIEW or NEVER for a tool/category location."""
    if category == "config":
        return NEVER
    # Claude Code file-history snapshots can be the only copy of an edit.
    if "file-history" in path.parts:
        return REVIEW
    if category in ("caches", "logs", "transcripts"):
        return SAFE
    # worktrees, models, context-db, other
    return REVIEW
