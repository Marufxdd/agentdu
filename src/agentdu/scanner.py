"""Filesystem walking and size aggregation.

Only metadata is read (size, mtime) — file contents are never opened.
Symlinks are never followed (avoids loops and double-counting targets
outside the agent dirs); a symlink contributes its own link size.
Unreadable entries are skipped and counted, never fatal.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from .classify import classify
from .paths import Location, known_locations


@dataclass
class FileEntry:
    path: Path
    size: int
    mtime: float
    is_symlink: bool = False


@dataclass
class CategoryStat:
    tool: str
    category: str
    safety: str
    paths: list[Path] = field(default_factory=list)
    size: int = 0
    files: int = 0
    oldest: float | None = None
    newest: float | None = None
    errors: int = 0

    def absorb(self, other: "CategoryStat") -> None:
        self.paths.extend(other.paths)
        self.size += other.size
        self.files += other.files
        self.errors += other.errors
        if other.oldest is not None:
            self.oldest = other.oldest if self.oldest is None else min(self.oldest, other.oldest)
        if other.newest is not None:
            self.newest = other.newest if self.newest is None else max(self.newest, other.newest)


@dataclass
class ScanResult:
    stats: list[CategoryStat]  # aggregated by (tool, category), size desc
    total: int
    errors: int
    scanned_at: float
    locations_found: int

    @property
    def empty(self) -> bool:
        return self.locations_found == 0

    def by_tool(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for s in self.stats:
            out[s.tool] = out.get(s.tool, 0) + s.size
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def iter_files(root: Path, exclude: set[Path] | None = None):
    """Yield (FileEntry, error_count_delta) walking root without following links.

    `exclude` holds absolute directory paths claimed by deeper locations;
    they are not descended into.
    """
    exclude = exclude or set()
    errors = 0
    stack: list[Path] = [root]
    while stack:
        current = stack.pop()
        try:
            st = current.lstat()
        except OSError:
            errors += 1
            continue
        if current.is_symlink() or not current.is_dir():
            yield FileEntry(current, st.st_size, st.st_mtime, current.is_symlink()), errors
            errors = 0
            continue
        try:
            with os.scandir(current) as it:
                entries = list(it)
        except OSError:
            errors += 1
            continue
        for entry in entries:
            p = Path(entry.path)
            try:
                if entry.is_dir(follow_symlinks=False):
                    if p in exclude:
                        continue
                    stack.append(p)
                else:
                    st = entry.stat(follow_symlinks=False)
                    yield FileEntry(
                        p, st.st_size, st.st_mtime, entry.is_symlink()
                    ), errors
                    errors = 0
            except OSError:
                errors += 1
    if errors:
        yield None, errors


def scan_locations(locations: list[Location]) -> ScanResult:
    """Scan existing locations, deepest first, no double-counting."""
    existing = [loc for loc in locations if loc.path.exists() or loc.path.is_symlink()]
    # Deepest paths first so nested locations claim their subtree.
    existing.sort(key=lambda loc: len(loc.path.parts), reverse=True)

    claimed: set[Path] = set()
    aggregated: dict[tuple[str, str, str], CategoryStat] = {}
    total_errors = 0

    for loc in existing:
        if loc.path in claimed:
            continue
        stat = CategoryStat(
            tool=loc.tool,
            category=loc.category,
            safety=classify(loc.tool, loc.category, loc.path),
            paths=[loc.path],
        )
        for entry, errs in iter_files(loc.path, exclude=claimed):
            stat.errors += errs
            if entry is None:
                continue
            stat.size += entry.size
            stat.files += 1
            stat.oldest = entry.mtime if stat.oldest is None else min(stat.oldest, entry.mtime)
            stat.newest = entry.mtime if stat.newest is None else max(stat.newest, entry.mtime)
        total_errors += stat.errors
        claimed.add(loc.path)
        key = (stat.tool, stat.category, stat.safety)
        if key in aggregated:
            aggregated[key].absorb(stat)
        else:
            aggregated[key] = stat

    stats = sorted(aggregated.values(), key=lambda s: -s.size)
    return ScanResult(
        stats=stats,
        total=sum(s.size for s in stats),
        errors=total_errors,
        scanned_at=time.time(),
        locations_found=len(existing),
    )


def scan(
    home: Path,
    platform: str | None = None,
    env: dict | None = None,
    home_overridden: bool = False,
) -> ScanResult:
    return scan_locations(
        known_locations(home, platform=platform, env=env, home_overridden=home_overridden)
    )
