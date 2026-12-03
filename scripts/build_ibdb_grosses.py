"""Build the per-production weekly-gross cache from harvested IBDB pages.

Reads the raw HTML already downloaded by ``fetch_ibdb_live.py`` and writes one
parsed file per production, so ``generate`` never touches HTML. Run it after a
harvest, then regenerate the corpus.
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path

from broadway_charts.ibdb_grosses import parse, save_cache


def page_index(directory: Path) -> dict[str, str]:
    """Map show id to IBDB id using the matched page files."""
    result: dict[str, str] = {}
    for path in sorted(directory.glob("*.json.gz")):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            continue
        if not payload.get("matched"):
            continue
        ibdb_id = str(payload.get("ibdb_id") or "")
        if ibdb_id:
            result[path.name[: -len(".json.gz")]] = ibdb_id
    return result


def raw_pages(directory: Path) -> dict[str, Path]:
    """Map IBDB id to its raw HTML file, ignoring stamp-suffixed fallbacks."""
    result: dict[str, Path] = {}
    for path in sorted(directory.glob("*.html.gz")):
        stem = path.name[: -len(".html.gz")]
        if stem.isdigit():
            result[stem] = path
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=Path, default=Path("data/cache/ibdb_live/pages"))
    parser.add_argument("--raw", type=Path, default=Path("data/cache/ibdb_live/raw"))
    parser.add_argument(
        "--out", type=Path, default=Path("data/cache/ibdb_grosses")
    )
    args = parser.parse_args()

    shows = page_index(args.pages)
    raw = raw_pages(args.raw)
    print(f"matched pages {len(shows)}, raw pages {len(raw)}")

    written = weeks = 0
    for show_id, ibdb_id in sorted(shows.items()):
        path = raw.get(ibdb_id)
        if path is None:
            continue
        try:
            with gzip.open(path, "rb") as handle:
                html = handle.read().decode("utf-8", "replace")
        except OSError:
            continue
        rows = parse(html)
        if not rows:
            continue
        save_cache(args.out, show_id, rows)
        written += 1
        weeks += len(rows)
    print(f"wrote {written} productions, {weeks} weeks under {args.out}")


if __name__ == "__main__":
    main()
