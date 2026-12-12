# Contributing to agentdu

Thanks for helping. The most useful contribution is usually teaching
agentdu about another agent's directories — or verifying its paths on
real Windows/macOS hardware.

## Setup

```sh
git clone https://github.com/Marufxdd/agentdu.git
cd agentdu
pip install -e ".[dev]"   # runtime is stdlib-only; dev extra is pytest
python -m pytest          # all tests must pass
```

## Adding a new agent's paths

Everything lives in [`src/agentdu/paths.py`](src/agentdu/paths.py).
`known_locations()` returns a list of `Location(tool, category, path)`.
Add your agent with the `add()` helper:

```python
# --- My Agent ----------------------------------------------------------
mine = home / ".myagent"
add("My Agent", "transcripts", mine / "sessions")
add("My Agent", "caches", mine / "cache")
add("My Agent", "config", mine)   # the leftover of ~/.myagent = config
```

Rules of thumb:

- **Categories** are one of: `transcripts`, `worktrees`, `caches`,
  `models`, `logs`, `context-db`, `config`, `other`
  (see `src/agentdu/classify.py`). Classification follows from the
  category: caches/logs/transcripts are *safe*, worktrees/models/
  context-db/other are *review*, config is *never delete*.
- **Always add the agent's root directory as `config`** (last, as above).
  Nested locations are claimed deepest-first, so the specific
  subdirectories get their own categories and whatever remains in the
  root — settings, credentials, memory — is reported as never-delete
  instead of being silently ignored or, worse, pruned.
- **Use the platform helpers**, not hardcoded paths: `home`, `roaming`,
  `local`, `config`, `data`, `cache` are already resolved per OS
  (Windows `%APPDATA%`/`%LOCALAPPDATA%`, macOS `~/Library/...`, Linux
  XDG). If a location only exists on one OS, guard it with
  `if platform == "windows":` etc., like the Copilot/OpenCode entries do.
- **When in doubt, classify conservatively.** If deleting a directory
  could lose work, downloads, or memory, it is not `caches`. A wrong
  "safe" is the worst bug this tool can have.
- If the agent stores credentials under a filename not already in
  `NEVER_FILENAMES` in `classify.py`, add it there too.

## Tests

- Add a fixture case: extend `tests/conftest.py`'s fake home (or build a
  small tree in your test) and assert the tool/category/size shows up in
  the scan, and that prune does **not** delete anything it shouldn't.
- Run the full suite before opening a PR: `python -m pytest`.
- CI runs the suite on Ubuntu, Windows and macOS × Python 3.10/3.13.

## Pull requests

- Keep it small and focused; one agent or one fix per PR.
- No new runtime dependencies — standard library only, always.
- No network calls, no telemetry, never read file contents. These are
  hard rules, not preferences.
- Explain in the PR where the paths come from (docs link, or "measured
  on my machine, Windows 11, agent version X").
