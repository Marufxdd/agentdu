# agentdu

**Your AI agents are eating your disk. agentdu shows you how much, what's
safe to delete, and how fast it's growing.**

Coding agents quietly accumulate gigabytes: session transcripts, git
worktrees, caches, context databases, downloaded model files. People have
measured `~/.codex` at 26 GB, agent worktrees bloating a workspace to
95 GB, and one context database hitting 1.2 GB in 22 days. agentdu is
`du` for that mess — one command, one headline number, and a clear
answer to "what can I delete?"

![agentdu demo](docs/demo.svg)

## Quick start

```sh
pipx install agentdu     # or: uvx agentdu
# or: pip install agentdu
```

Python 3.10+, standard library only, zero dependencies.
Windows, macOS and Linux.

```sh
agentdu                  # the audit (also records a growth snapshot)
agentdu prune            # dry-run: what could be reclaimed, deletes nothing
agentdu prune --apply    # delete old safe files (asks you to type DELETE)
agentdu prune --days 60  # only files older than 60 days (default: 30)
agentdu history          # past snapshots and growth
agentdu scan --json      # machine-readable output
```

## How it works

agentdu knows where the major agents keep their data on each OS
(`~/.claude`, `~/.codex`, `%APPDATA%`, `~/Library/Application Support`,
XDG dirs, …), walks those directories reading **sizes and timestamps
only — file contents are never opened** — and classifies everything:

- **safe** — caches, logs, transcripts. `prune` can delete these once
  they're older than `--days` (default 30).
- **review** — worktrees, model files, context databases, file-history
  snapshots. Deleting these can lose uncommitted work, expensive
  downloads, or agent memory, so prune never touches them automatically.
- **never delete** — config, credentials, settings, memory files.
  Well-known sensitive filenames (`auth.json`, `*.key`, `credentials*`, …)
  are protected wherever they appear, even inside a "safe" directory.

Nested locations are claimed deepest-first, so nothing is double-counted.
Symlinks are never followed. Unreadable entries are skipped and counted,
never fatal.

Each scan appends one small JSON snapshot to a local history file
(`%LOCALAPPDATA%\agentdu\` on Windows,
`~/Library/Application Support/agentdu/` on macOS,
`~/.local/share/agentdu/` on Linux), so the next run can show growth:
"+2.1 GB since 2026-12-05, ~307 MB/day". At most 365 snapshots are kept.

**Privacy:** no network calls, no telemetry, no API keys, no accounts.
Nothing leaves your machine. Read-only unless you run `prune --apply`
and type `DELETE` to confirm.

## Supported tools

Claude Code, Claude desktop app, Codex, Cursor, Gemini CLI, GitHub
Copilot (CLI + VS Code chat storage), OpenCode, Aider, Windsurf,
Continue, Conductor workspaces, Context Mode, Hugging Face cache
(`HF_HOME` honoured), Ollama, and LM Studio.

Missing your agent? Adding one is usually a few lines in
[`src/agentdu/paths.py`](src/agentdu/paths.py) — see
[CONTRIBUTING.md](CONTRIBUTING.md).

## Limitations

Honest ones:

- Sizes are apparent file sizes, not allocated disk blocks; sparse or
  compressed files may differ from what `du` reports.
- Only known agent locations are scanned. A custom `HF_HOME` is
  honoured; other custom data directories are not (yet). `--home DIR`
  audits a different home directory.
- `prune` deletes files only; empty directories are left behind.
- Worktrees, model files and context databases are never auto-deleted,
  even with `--include-review` — that flag only adds review-classified
  files in otherwise prunable categories (e.g. Claude Code file-history).
- Developed and tested on Linux; Windows and macOS paths are covered by
  unit tests and CI, but not yet verified on real Windows/macOS hardware.
  Reports from those platforms are very welcome.

## Roadmap

- More agents and locations via community PRs
- Custom data-directory support (config file or env overrides)
- Optional scheduled growth report
- A TUI, maybe — the `--json` output exists so others can build one

## License

MIT — see [LICENSE](LICENSE).
