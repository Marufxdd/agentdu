"""Retention-based pruning.

Safety contract:
- Dry-run is the default; deletion needs an explicit --apply plus an
  interactive confirmation (handled in cli.py).
- Only "safe" categories are eligible (caches, logs, transcripts).
- Worktrees, model files, context DBs and config are NEVER pruned,
  even with --include-review (that flag only adds review *files* in
  safe-adjacent categories such as file-history).
- Individual never-delete filenames are skipped wherever they appear.
- Symlinks are skipped entirely — we never delete through a link.
- Age rule: only files older than --days (default 30) are eligible.
  --days 0 makes every eligible file a candidate.
- Locked / permission-denied files are skipped and reported.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from .classify import NEVER, REVIEW, SAFE, classify, is_never_file
from .paths import Location, known_locations
from .scanner import iter_files

# Categories prune may ever touch. Worktrees/models/context-db/config: never.
_PRUNABLE_CATEGORIES = {"caches", "logs", "transcripts"}


@dataclass
class PruneItem:
    path: Path
    size: int
    mtime: float
    tool: str
    category: str


@dataclass
class PrunePlan:
    items: list[PruneItem] = field(default_factory=list)
    skipped_never: int = 0
    skipped_young: int = 0
    errors: int = 0

    @property
    def total_bytes(self) -> int:
        return sum(i.size for i in self.items)


@dataclass
class PruneResult:
    deleted: int = 0
    deleted_bytes: int = 0
    failed: list[tuple[Path, str]] = field(default_factory=list)


def plan_prune(
    locations: list[Location],
    days: int = 30,
    include_review: bool = False,
    now: float | None = None,
) -> PrunePlan:
    now = time.time() if now is None else now
    cutoff = now - days * 86400.0
    plan = PrunePlan()

    existing = [loc for loc in locations if loc.path.exists()]
    existing.sort(key=lambda loc: len(loc.path.parts), reverse=True)
    claimed: set[Path] = set()

    for loc in existing:
        safety = classify(loc.tool, loc.category, loc.path)
        eligible = (
            loc.category in _PRUNABLE_CATEGORIES
            and safety != NEVER
            and (safety == SAFE or (include_review and safety == REVIEW))
        )
        if not eligible:
            # Still claim the subtree so a shallower eligible location
            # cannot descend into e.g. a worktrees dir inside ~/.claude.
            claimed.add(loc.path)
            continue
        if loc.path in claimed:
            continue
        for entry, errs in iter_files(loc.path, exclude=claimed):
            plan.errors += errs
            if entry is None or entry.is_symlink:
                continue
            if is_never_file(entry.path):
                plan.skipped_never += 1
                continue
            if entry.mtime > cutoff:
                plan.skipped_young += 1
                continue
            plan.items.append(
                PruneItem(entry.path, entry.size, entry.mtime, loc.tool, loc.category)
            )
        claimed.add(loc.path)

    plan.items.sort(key=lambda i: -i.size)
    return plan


def plan_for_home(
    home: Path,
    days: int = 30,
    include_review: bool = False,
    platform: str | None = None,
    env: dict | None = None,
    home_overridden: bool = False,
    now: float | None = None,
) -> PrunePlan:
    return plan_prune(
        known_locations(home, platform=platform, env=env, home_overridden=home_overridden),
        days=days,
        include_review=include_review,
        now=now,
    )


def execute_prune(plan: PrunePlan) -> PruneResult:
    """Delete planned files. Failures are collected, never raised."""
    result = PruneResult()
    for item in plan.items:
        try:
            item.path.unlink()
            result.deleted += 1
            result.deleted_bytes += item.size
        except OSError as exc:  # locked, permission denied, vanished...
            result.failed.append((item.path, str(exc)))
    return result
