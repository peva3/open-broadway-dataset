#!/usr/bin/env python3
"""Refresh currently open or recently opened productions from local caches.

Dry-run by default. Only defensible fills are staged: missing dates/counts, new
weekly box-office rows, new Playbill cast/understudy/replacement credits and a
missing official-site source. Existing values are preserved; a second run with
unchanged caches makes no changes. ``--apply`` backs up each canonical file
under ``data/cache/monthly/backup`` before writing it atomically.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py
    PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --limit 25 --json
    PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --show outsiders --apply
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from broadway_charts.monthly import (  # noqa: E402
    DEFAULT_CACHE,
    DEFAULT_DATA,
    DEFAULT_HORIZON_DAYS,
    DEFAULT_RECENT_DAYS,
    DEFAULT_SCHEMA,
    DEFAULT_SHOWS,
    run_backfill,
)


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got {value!r}") from exc


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Refresh open-ended, future-closing or recently opened productions."
    )
    ap.add_argument(
        "--today",
        type=_date,
        default=None,
        help="override today's date (tests and reproducible runs)",
    )
    ap.add_argument("--limit", type=int, default=0, help="maximum productions to scan")
    ap.add_argument(
        "--show",
        default=None,
        help="only records matching this id/title/slug fragment",
    )
    ap.add_argument(
        "--shows",
        type=Path,
        default=DEFAULT_SHOWS,
        help="canonical data/shows directory",
    )
    ap.add_argument(
        "--cache",
        type=Path,
        default=DEFAULT_CACHE,
        help="cache root (default: data/cache)",
    )
    ap.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="seed CSV directory for person ids",
    )
    ap.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA, help="schema v4 JSON file")
    ap.add_argument(
        "--workers",
        type=int,
        default=4,
        help="parallel network workers when --fetch is used",
    )
    ap.add_argument(
        "--recent-days",
        type=int,
        default=DEFAULT_RECENT_DAYS,
        help="also refresh productions that opened within this many days",
    )
    ap.add_argument(
        "--horizon-days",
        type=int,
        default=DEFAULT_HORIZON_DAYS,
        help="also refresh productions that closed within this many days",
    )
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="allow bounded network fetches for missing Playbill credit lists",
    )
    ap.add_argument(
        "--apply",
        action="store_true",
        help="write changed records; without it nothing is applied",
    )
    ap.add_argument("--json", action="store_true", help="print a deterministic JSON report")
    ap.add_argument(
        "--report",
        type=Path,
        default=None,
        help="also write the JSON report to this path",
    )
    ap.add_argument("--state", type=Path, default=None, help="state file path")
    ap.add_argument(
        "--no-state",
        action="store_true",
        help="ignore and do not write the state file",
    )
    ap.add_argument("--stage-dir", type=Path, default=None, help="staging directory")
    ap.add_argument("--backup-dir", type=Path, default=None, help="backup directory")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.limit < 0:
        parser().error("--limit must be >= 0")
    if args.workers < 1:
        parser().error("--workers must be >= 1")
    report = run_backfill(
        shows_dir=args.shows,
        cache=args.cache,
        data_dir=args.data,
        schema_path=args.schema,
        today=args.today,
        limit=args.limit,
        show_filter=args.show,
        apply=args.apply,
        fetch=args.fetch,
        workers=args.workers,
        state_path=args.state,
        stage_dir=args.stage_dir,
        backup_dir=args.backup_dir,
        json_output=args.json,
        report_path=args.report,
        recent_days=args.recent_days,
        horizon_days=args.horizon_days,
        use_state=not args.no_state,
    )
    return 0 if report["summary"]["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
