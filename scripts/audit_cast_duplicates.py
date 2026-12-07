#!/usr/bin/env python3
"""Audit and clean same-person duplicate cast credits using Playbill evidence.

The default is a dry-run report.  Nothing is written unless ``--apply`` is
given, and a production is changed only when its cached Playbill credits
support the decision.

Examples::

    PYTHONPATH=src python3 scripts/audit_cast_duplicates.py
    PYTHONPATH=src python3 scripts/audit_cast_duplicates.py --show sunday-in-the-park
    PYTHONPATH=src python3 scripts/audit_cast_duplicates.py --report reports/cast_duplicates.json
    PYTHONPATH=src python3 scripts/audit_cast_duplicates.py --apply
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from broadway_charts.cast_dedupe import (  # noqa: E402
    apply_audit,
    audit_shows,
    group_examples,
    report_payload,
    unresolved_examples,
    unresolved_reasons,
)

DEFAULT_SHOWS = ROOT / "data" / "shows"
DEFAULT_CACHE = ROOT / "data" / "cache" / "playbill_credits"
DEFAULT_OFFICIAL = ROOT / "data" / "cache" / "official_sites" / "playbill"
DEFAULT_SCHEMA = ROOT / "schema" / "show.schema.json"


def _fmt(number: int) -> str:
    return f"{number:,}"


def print_summary(result, *, examples: int) -> None:
    before = result.total_cast_rows
    after = result.after_cast_rows
    print("Cast duplicate audit (Playbill-backed)")
    print(f"  productions scanned:   {_fmt(result.total_shows)}")
    print(f"  cast rows before:      {_fmt(before)}")
    print(f"  affected productions:  {_fmt(result.affected_shows)}")
    print(f"  duplicate groups:      {_fmt(result.duplicate_groups)}")
    for category, count in result.category_groups.items():
        shows = result.category_shows.get(category, 0)
        print(f"    {category:<8} groups {_fmt(count):>7}  productions {_fmt(shows):>5}")
    print()
    print(f"  changed productions:   {_fmt(result.changed_shows)}")
    print(f"  resolved groups:       {_fmt(result.resolved_groups)}")
    print(f"  rows removed:          {_fmt(result.dropped_rows)}")
    print(f"  cast rows after:       {_fmt(after)}")
    print(f"  unresolved groups:     {_fmt(result.unresolved_groups)}")

    reasons = unresolved_reasons(result)
    if reasons:
        print("\n  Unresolved reasons:")
        for reason, count in list(reasons.items())[:12]:
            print(f"    {_fmt(count):>5}  {reason}")
        if len(reasons) > 12:
            print(f"    ... {len(reasons) - 12} more reason types in the report")

    if examples:
        print("\n  Examples of applied decisions:")
        for example in group_examples(result, examples):
            print(f"    {example['show']} — {example['performer']}")
            print(f"      keep: {example['kept']}")
            print(f"      drop: {example['dropped']}")
            print(f"      source: {example['playbill_roles']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--shows-dir", type=Path, default=DEFAULT_SHOWS)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--official-dir", type=Path, default=DEFAULT_OFFICIAL)
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA)
    parser.add_argument("--show", help="only audit paths containing this text")
    parser.add_argument("--limit", type=int, help="limit the number of productions scanned")
    parser.add_argument("--apply", action="store_true", help="write the resolved cleanup")
    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="skip YAML/schema validation before writing (not recommended)",
    )
    parser.add_argument("--report", type=Path, help="write a detailed JSON report")
    parser.add_argument(
        "--examples",
        type=int,
        default=5,
        help="number of applied decisions to print (default: 5)",
    )
    parser.add_argument(
        "--unresolved-examples",
        type=int,
        default=0,
        help="number of unresolved groups to print",
    )
    args = parser.parse_args(argv)

    result = audit_shows(
        args.shows_dir,
        args.cache_dir,
        args.official_dir,
        show_filter=args.show,
        limit=args.limit,
    )
    print_summary(result, examples=args.examples)

    if args.unresolved_examples:
        print("\n  Unresolved examples:")
        for example in unresolved_examples(result, args.unresolved_examples):
            print(f"    {example['show']} — {example['performer']}: {example['rows']}")
            print(f"      {example['reason']}")

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report_payload(result, ROOT), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"\n  report written: {args.report}")

    if not args.apply:
        print("\nDry run only. Re-run with --apply to write these source-backed changes.")
        return 0

    changed = apply_audit(
        result,
        dry_run=False,
        validate=not args.no_validate,
        schema_path=args.schema,
    )
    print(f"\nApplied {len(changed)} production file(s).")
    for path, before, after in changed[:20]:
        print(f"  {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: {before} -> {after}")
    if len(changed) > 20:
        print(f"  ... and {len(changed) - 20} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
