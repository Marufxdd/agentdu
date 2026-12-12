"""Known agent directories per operating system.

Every location maps to (tool, category, path). Locations may nest (e.g.
~/.claude/projects inside ~/.claude); the scanner processes the deepest
locations first and excludes claimed subdirectories from shallower ones,
so nothing is double-counted and the leftover of ~/.claude is reported
as config (never-delete).

Windows is first-class: app-data locations resolve through %APPDATA% /
%LOCALAPPDATA% when scanning the real home, and through
<home>/AppData/Roaming|Local when a different home is supplied (tests).
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Location:
    tool: str
    category: str
    path: Path


def detect_platform() -> str:
    """Return 'windows', 'macos' or 'linux'."""
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _app_dirs(home: Path, platform: str, env: dict, home_overridden: bool):
    """Return (roaming_app_data, local_app_data, config_dir, data_dir, cache_dir)."""
    if platform == "windows":
        if home_overridden:
            roaming = home / "AppData" / "Roaming"
            local = home / "AppData" / "Local"
        else:
            roaming = Path(env.get("APPDATA") or home / "AppData" / "Roaming")
            local = Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        return roaming, local, roaming, local, local
    if platform == "macos":
        support = home / "Library" / "Application Support"
        caches = home / "Library" / "Caches"
        return support, support, home / ".config", support, caches
    # linux / other POSIX, XDG-aware
    if home_overridden:
        config = home / ".config"
        data = home / ".local" / "share"
        cache = home / ".cache"
    else:
        config = Path(env.get("XDG_CONFIG_HOME") or home / ".config")
        data = Path(env.get("XDG_DATA_HOME") or home / ".local" / "share")
        cache = Path(env.get("XDG_CACHE_HOME") or home / ".cache")
    return config, data, config, data, cache


def known_locations(
    home: Path,
    platform: str | None = None,
    env: dict | None = None,
    home_overridden: bool = False,
) -> list[Location]:
    """All candidate agent locations for this home/OS (may not exist)."""
    platform = platform or detect_platform()
    env = os.environ if env is None else env
    roaming, local, config, data, cache = _app_dirs(
        home, platform, env, home_overridden
    )

    locs: list[Location] = []

    def add(tool: str, category: str, path: Path) -> None:
        locs.append(Location(tool, category, Path(path)))

    # --- Claude Code -------------------------------------------------------
    claude = home / ".claude"
    add("Claude Code", "transcripts", claude / "projects")
    add("Claude Code", "transcripts", claude / "file-history")  # review (classify)
    add("Claude Code", "worktrees", claude / "worktrees")
    add("Claude Code", "caches", claude / "shell-snapshots")
    add("Claude Code", "caches", claude / "statsig")
    add("Claude Code", "caches", claude / "todos")
    add("Claude Code", "caches", claude / "paste-cache")
    add("Claude Code", "logs", claude / "debug")
    add("Claude Code", "config", claude)
    add("Claude Code", "config", home / ".claude.json")

    # --- Claude desktop app -------------------------------------------------
    claude_app = roaming / "Claude"
    add("Claude app", "caches", claude_app / "Cache")
    add("Claude app", "caches", claude_app / "Code Cache")
    add("Claude app", "caches", claude_app / "GPUCache")
    add("Claude app", "logs", claude_app / "logs")
    add("Claude app", "config", claude_app)

    # --- Codex --------------------------------------------------------------
    codex = home / ".codex"
    add("Codex", "transcripts", codex / "sessions")
    add("Codex", "transcripts", codex / "archived_sessions")
    add("Codex", "worktrees", codex / "worktrees")
    add("Codex", "logs", codex / "log")
    add("Codex", "logs", codex / "logs")
    add("Codex", "caches", codex / "cache")
    add("Codex", "caches", codex / ".tmp")
    add("Codex", "config", codex)

    # --- Cursor -------------------------------------------------------------
    cursor_home = home / ".cursor"
    add("Cursor", "transcripts", cursor_home / "projects")
    add("Cursor", "caches", cursor_home / "extensions")
    add("Cursor", "config", cursor_home)
    cursor_app = roaming / "Cursor"
    add("Cursor", "transcripts", cursor_app / "User" / "workspaceStorage")
    add("Cursor", "transcripts", cursor_app / "User" / "globalStorage")
    add("Cursor", "caches", cursor_app / "Cache")
    add("Cursor", "caches", cursor_app / "CachedData")
    add("Cursor", "caches", cursor_app / "GPUCache")
    add("Cursor", "logs", cursor_app / "logs")
    add("Cursor", "config", cursor_app)

    # --- Gemini CLI ---------------------------------------------------------
    gemini = home / ".gemini"
    add("Gemini CLI", "transcripts", gemini / "history")
    add("Gemini CLI", "caches", gemini / "tmp")
    add("Gemini CLI", "config", gemini)

    # --- GitHub Copilot -----------------------------------------------------
    copilot = home / ".copilot"
    add("Copilot", "transcripts", copilot / "session-state")
    add("Copilot", "logs", copilot / "logs")
    add("Copilot", "config", copilot)
    add("Copilot", "config", config / "github-copilot")
    if platform == "windows":
        add("Copilot", "config", local / "github-copilot")
    vscode = roaming / "Code" / "User" / "globalStorage"
    add("Copilot", "transcripts", vscode / "github.copilot-chat")
    add("Copilot", "transcripts", vscode / "github.copilot")

    # --- OpenCode -----------------------------------------------------------
    add("OpenCode", "transcripts", data / "opencode" / "storage")
    add("OpenCode", "logs", data / "opencode" / "log")
    add("OpenCode", "other", data / "opencode")
    add("OpenCode", "caches", cache / "opencode")
    add("OpenCode", "config", config / "opencode")
    if platform == "windows":
        add("OpenCode", "transcripts", local / "opencode" / "storage")
        add("OpenCode", "other", local / "opencode")

    # --- Aider --------------------------------------------------------------
    add("Aider", "caches", home / ".aider" / "caches")
    add("Aider", "config", home / ".aider")
    add("Aider", "config", home / ".aider.conf.yml")

    # --- Windsurf / Continue ------------------------------------------------
    add("Windsurf", "other", home / ".codeium" / "windsurf")
    add("Continue", "transcripts", home / ".continue" / "sessions")
    add("Continue", "config", home / ".continue")

    # --- Agent worktree managers -------------------------------------------
    add("Conductor", "worktrees", home / "conductor" / "workspaces")

    # --- Context databases (agent memory stores) ---------------------------
    add("Context Mode", "context-db", home / ".context-mode")
    add("Context Mode", "context-db", data / "context-mode")

    # --- Model files ---------------------------------------------------------
    hf_home = env.get("HF_HOME") if not home_overridden else None
    hf = Path(hf_home) if hf_home else cache / "huggingface"
    if platform == "windows" and not hf_home:
        hf = home / ".cache" / "huggingface"
    add("Hugging Face", "models", hf / "hub")
    add("Hugging Face", "caches", hf)
    add("Ollama", "models", home / ".ollama" / "models")
    add("Ollama", "config", home / ".ollama")
    add("LM Studio", "models", home / ".lmstudio" / "models")
    add("LM Studio", "models", cache / "lm-studio" / "models")

    return locs
