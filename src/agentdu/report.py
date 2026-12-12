"""Text table and JSON rendering of a scan."""

from __future__ import annotations

import json
import time

from .scanner import ScanResult

_SAFETY_LABEL = {"safe": "safe", "review": "review", "never": "never delete"}


def human_size(n: int) -> str:
    sign = "-" if n < 0 else ""
    n = abs(float(n))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            if unit == "B":
                return f"{sign}{int(n)} B"
            return f"{sign}{n:.1f} {unit}"
        n /= 1024
    return f"{sign}{n:.1f} TB"  # pragma: no cover


def _date(ts: float | None) -> str:
    if ts is None:
        return "-"
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def render_text(result: ScanResult, growth_info: dict | None = None) -> str:
    if result.empty:
        return (
            "No AI agent directories found on this machine.\n"
            "agentdu looks for Claude Code, Codex, Cursor, Gemini CLI, Copilot,\n"
            "OpenCode, Aider, Hugging Face cache and friends. Nothing to audit — yet."
        )

    lines: list[str] = []
    lines.append(f"Your agents are using {human_size(result.total)}")
    if growth_info:
        delta = growth_info["delta_bytes"]
        days = growth_info["days"]
        when = _date(growth_info["previous_ts"])
        if days < 1:
            lines.append(f"  ({human_size(delta)} since last run today)")
        else:
            rate = growth_info["bytes_per_day"]
            rate_txt = f", ~{human_size(int(rate))}/day" if rate is not None else ""
            lines.append(
                f"  ({'+' if delta >= 0 else ''}{human_size(delta)} since {when}, "
                f"{days:.0f} day{'s' if days >= 2 else ''} ago{rate_txt})"
            )
    lines.append("")

    header = ("Tool", "Category", "Size", "Files", "Oldest", "Newest", "Delete?")
    rows = [
        (
            s.tool,
            s.category,
            human_size(s.size),
            f"{s.files:,}",
            _date(s.oldest),
            _date(s.newest),
            _SAFETY_LABEL[s.safety],
        )
        for s in result.stats
        if s.files > 0 or s.size > 0
    ]
    widths = [
        max(len(header[i]), *(len(r[i]) for r in rows)) if rows else len(header[i])
        for i in range(len(header))
    ]

    def fmt(row) -> str:
        cells = []
        for i, cell in enumerate(row):
            if i in (2, 3):  # right-align numbers
                cells.append(cell.rjust(widths[i]))
            else:
                cells.append(cell.ljust(widths[i]))
        return "  ".join(cells).rstrip()

    lines.append(fmt(header))
    lines.append(fmt(tuple("-" * w for w in widths)))
    lines.extend(fmt(r) for r in rows)
    lines.append("")

    reclaimable = sum(s.size for s in result.stats if s.safety == "safe")
    review = sum(s.size for s in result.stats if s.safety == "review")
    lines.append(
        f"Safe to delete (old files): {human_size(reclaimable)}   "
        f"Review first: {human_size(review)}"
    )
    if result.stats:
        top = result.stats[0]
        pct = (100.0 * top.size / result.total) if result.total else 0.0
        lines.append(
            f"Biggest offender: {top.tool} {top.category} — "
            f"{human_size(top.size)} ({pct:.0f}% of the total)"
        )
    if result.errors:
        lines.append(f"({result.errors} entries could not be read and were skipped)")
    lines.append("")
    lines.append("Run `agentdu prune` to see what can be reclaimed (dry-run by default).")
    return "\n".join(lines)


def render_json(result: ScanResult, growth_info: dict | None = None) -> str:
    payload = {
        "total_bytes": result.total,
        "total_human": human_size(result.total),
        "scanned_at": result.scanned_at,
        "locations_found": result.locations_found,
        "errors": result.errors,
        "by_tool": result.by_tool(),
        "categories": [
            {
                "tool": s.tool,
                "category": s.category,
                "safety": s.safety,
                "size_bytes": s.size,
                "files": s.files,
                "oldest": s.oldest,
                "newest": s.newest,
                "paths": [str(p) for p in s.paths],
            }
            for s in result.stats
        ],
        "growth": growth_info,
    }
    return json.dumps(payload, indent=2)
