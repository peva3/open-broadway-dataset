#!/usr/bin/env python3
"""Find Playbill credit caches that duplicate another production's cast.

A stale cache can carry an earlier revival's cast while being filed under the
newer production. The audit compares cast-name sets across caches more than
five years apart. With --refresh it refetches the newer production's credits.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from broadway_charts.playbill_shows import cached_credits, fetch_credits, load_entries

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"


def key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def opening_year(value: str | None) -> int | None:
    match = re.search(r"(19|20)\d{2}", value or "")
    return int(match.group()) if match else None


def cast_names(show_id: str) -> set[str]:
    credits = cached_credits(CACHE / "playbill_credits", show_id)
    if not credits:
        return set()
    return {key(row.name) for row in credits.cast if len(key(row.name).split()) >= 2}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="refetch newer suspect productions")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--threshold", type=float, default=0.8)
    args = parser.parse_args()

    entries = load_entries(CACHE / "playbill_shows" / "entries.json")
    casts: dict[str, set[str]] = {}
    meta: dict[str, tuple[str, int | None]] = {}
    for path in (CACHE / "playbill_credits").glob("*.json.gz"):
        show_id = path.name[:-8]
        names = cast_names(show_id)
        if len(names) < 4:
            continue
        casts[show_id] = names
        meta[show_id] = (entries[show_id].title if show_id in entries else "", opening_year(entries[show_id].open_date.isoformat()) if show_id in entries and entries[show_id].open_date else None)

    inverted: dict[str, list[str]] = defaultdict(list)
    for show_id, names in casts.items():
        for name in names:
            inverted[name].append(show_id)
    shared: dict[tuple[str, str], int] = defaultdict(int)
    for show_ids in inverted.values():
        for index, left in enumerate(show_ids):
            for right in show_ids[index + 1:]:
                shared[(left, right)] += 1

    suspects: list[tuple[float, int, str, str, str, int | None, str, int | None]] = []
    for (left, right), count in shared.items():
        if count < 4:
            continue
        yl, yr = meta[left][1], meta[right][1]
        if not yl or not yr or abs(yl - yr) < 5:
            continue
        overlap = count / len(casts[left] | casts[right])
        if overlap >= args.threshold:
            suspects.append((overlap, count, left, right, meta[left][0], yl, meta[right][0], yr))
    suspects.sort(reverse=True)
    for overlap, count, left, right, tl, yl, tr, yr in suspects:
        print(f"{overlap:.2f} {count:3} | {yl} {tl[:40]:40} {left:38} | {yr} {tr[:40]:40} {right}")

    if args.refresh:
        newer = set()
        for overlap, count, left, right, tl, yl, tr, yr in suspects:
            newer.add(left if (yl or 0) > (yr or 0) else right)
        newer = {show_id for show_id in newer if show_id in entries and (meta[show_id][1] or 0) >= 1990}
        print(f"refreshing {len(newer)} newer production caches", flush=True)
        def refresh(show_id: str) -> tuple[str, int]:
            entry = entries[show_id]
            credits = fetch_credits(entry, CACHE / "playbill_credits", show_id, refresh=True)
            return show_id, len(credits.cast) if credits else 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for show_id, count in pool.map(refresh, sorted(newer)):
                print(f"  {show_id}: {count} cast", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
