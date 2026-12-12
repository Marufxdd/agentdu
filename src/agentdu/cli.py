"""Command line interface.

  agentdu              scan (default) — the audit
  agentdu scan --json  machine-readable audit
  agentdu prune        dry-run: what could be reclaimed
  agentdu prune --apply   delete, after typing DELETE to confirm
  agentdu history      past snapshots and growth

--home DIR (or AGENTDU_HOME) audits a different home directory.
Read-only by default; no network, no telemetry.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from . import __version__
from .history import growth, history_path, load_history, record_snapshot
from .prune import execute_prune, plan_for_home
from .report import human_size, render_json, render_text
from .scanner import scan

_COMMANDS = ("scan", "prune", "history")


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--home", help="home directory to audit (default: yours)")
    p.add_argument(
        "--platform",
        choices=("windows", "macos", "linux"),
        help=argparse.SUPPRESS,  # testing / cross-checking path layouts
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentdu",
        description="du for your AI agents: how much disk they ate, "
        "what's safe to delete, how fast it's growing.",
    )
    parser.add_argument("--version", action="version", version=f"agentdu {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_scan = sub.add_parser("scan", help="audit agent disk usage (default)")
    _add_common(p_scan)
    p_scan.add_argument("--json", action="store_true", help="JSON output")
    p_scan.add_argument(
        "--no-history", action="store_true", help="do not record a growth snapshot"
    )

    p_prune = sub.add_parser("prune", help="reclaim space (dry-run by default)")
    _add_common(p_prune)
    p_prune.add_argument(
        "--days",
        type=int,
        default=30,
        help="only files older than this many days (default: 30; 0 = all)",
    )
    p_prune.add_argument(
        "--include-review",
        action="store_true",
        help="also include review-first files (never worktrees/models/config)",
    )
    p_prune.add_argument(
        "--apply",
        action="store_true",
        help="actually delete (asks you to type DELETE to confirm)",
    )
    p_prune.add_argument(
        "--yes",
        action="store_true",
        help="with --apply, skip the typed confirmation (for scripts)",
    )

    p_hist = sub.add_parser("history", help="show past snapshots")
    _add_common(p_hist)
    return parser


def _resolve_home(args) -> tuple[Path, bool]:
    raw = getattr(args, "home", None) or os.environ.get("AGENTDU_HOME")
    if raw:
        return Path(raw).expanduser(), True
    return Path.home(), False


def _cmd_scan(args) -> int:
    home, overridden = _resolve_home(args)
    result = scan(home, platform=args.platform, home_overridden=overridden)
    hist_file = history_path(home, platform=args.platform, home_overridden=overridden)
    previous = load_history(hist_file)
    growth_info = growth(previous, result.total) if not result.empty else None

    if args.json:
        print(render_json(result, growth_info))
    else:
        print(render_text(result, growth_info))

    if not args.no_history and not result.empty:
        try:
            record_snapshot(hist_file, result.total, result.by_tool())
        except OSError:
            pass  # read-only home etc. — the audit still stands
    return 0


def _cmd_prune(args) -> int:
    if args.days < 0:
        print("--days must be >= 0", file=sys.stderr)
        return 2
    home, overridden = _resolve_home(args)
    plan = plan_for_home(
        home,
        days=args.days,
        include_review=args.include_review,
        platform=args.platform,
        home_overridden=overridden,
    )
    if not plan.items:
        print(
            f"Nothing to prune: no safe files older than {args.days} day(s) found."
        )
        return 0

    verb = "Deleting" if args.apply else "Would delete (dry-run)"
    print(f"{verb} {len(plan.items)} file(s), reclaiming {human_size(plan.total_bytes)}:")
    for item in plan.items[:20]:
        age_days = (time.time() - item.mtime) / 86400.0
        print(f"  {human_size(item.size):>10}  {age_days:5.0f}d old  {item.path}")
    if len(plan.items) > 20:
        print(f"  ... and {len(plan.items) - 20} more")
    if plan.skipped_never:
        print(f"({plan.skipped_never} protected file(s) skipped — never deleted)")

    if not args.apply:
        print("\nDry-run only. Re-run with --apply to delete these files.")
        return 0

    if not args.yes:
        try:
            answer = input(
                f"\nType DELETE to permanently remove {len(plan.items)} file(s) "
                f"({human_size(plan.total_bytes)}): "
            )
        except EOFError:
            answer = ""
        if answer.strip() != "DELETE":
            print("Aborted. Nothing deleted.")
            return 1

    result = execute_prune(plan)
    print(
        f"Deleted {result.deleted} file(s), reclaimed {human_size(result.deleted_bytes)}."
    )
    for path, err in result.failed:
        print(f"  could not delete {path}: {err}")
    return 0 if not result.failed else 1


def _cmd_history(args) -> int:
    home, overridden = _resolve_home(args)
    hist_file = history_path(home, platform=args.platform, home_overridden=overridden)
    history = load_history(hist_file)
    if not history:
        print("No snapshots yet. Run `agentdu` to record the first one.")
        return 0
    prev = None
    for snap in history:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(snap["ts"]))
        delta = "" if prev is None else f"  ({human_size(snap['total'] - prev)})"
        print(f"{when}  {human_size(snap['total']):>10}{delta}")
        prev = snap["total"]
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # `agentdu`, `agentdu --json`, `agentdu --home X` all mean scan.
    if not argv or (argv[0] not in _COMMANDS and argv[0] not in ("-h", "--help", "--version")):
        argv = ["scan", *argv]
    args = build_parser().parse_args(argv)
    if args.command == "prune":
        return _cmd_prune(args)
    if args.command == "history":
        return _cmd_history(args)
    return _cmd_scan(args)


if __name__ == "__main__":
    raise SystemExit(main())
