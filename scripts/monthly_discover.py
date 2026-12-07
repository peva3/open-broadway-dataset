#!/usr/bin/env python3
"""Discover Broadway productions that opened since the last monthly run.

Dry-run by default. Uses the local Playbill and box-office caches, matches
candidates against ``data/shows`` by title + opening date/year + theatre, and
stages schema-valid records under ``data/cache/monthly/stage/discover``.
Pass ``--apply`` to write new files (never overwriting an existing record).

Usage:
    PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py
    PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py --since 2026-10-01 --json
    PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py --limit 5 --apply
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
    DEFAULT_SCHEMA,
    DEFAULT_SHOWS,
    run_discover,
)


def _date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got {value!r}") from exc


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Discover and stage records for productions that opened since a cutoff."
    )
    ap.add_argument(
        "--since",
        type=_date,
        default=None,
        help="discovery cutoff (default: last successful run, else 45 days ago)",
    )
    ap.add_argument(
        "--today",
        type=_date,
        default=None,
        help="override today's date (tests and reproducible runs)",
    )
    ap.add_argument("--limit", type=int, default=0, help="maximum new records to process")
    ap.add_argument(
        "--show",
        default=None,
        help="only candidates matching this id/title/slug fragment",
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
        help="seed CSV directory for people/theatres",
    )
    ap.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA, help="schema v4 JSON file")
    ap.add_argument(
        "--workers",
        type=int,
        default=4,
        help="parallel network workers when --fetch is used",
    )
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="allow bounded network fetches for missing Playbill credits/synopses/Wikipedia",
    )
    ap.add_argument(
        "--apply",
        action="store_true",
        help="write new records; without it nothing is applied",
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
    stage_dir = args.stage_dir
    if stage_dir is None and args.no_state:
        # Keep the same safe default; --no-state only affects run memory.
        stage_dir = args.cache / "monthly" / "stage" / "discover"
    report = run_discover(
        shows_dir=args.shows,
        cache=args.cache,
        data_dir=args.data,
        schema_path=args.schema,
        since=args.since,
        today=args.today,
        limit=args.limit,
        show_filter=args.show,
        apply=args.apply,
        fetch=args.fetch,
        workers=args.workers,
        state_path=args.state,
        stage_dir=stage_dir,
        backup_dir=args.backup_dir,
        json_output=args.json,
        report_path=args.report,
        use_state=not args.no_state,
    )
    return 0 if report["summary"]["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
