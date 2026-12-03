#!/usr/bin/env python3
"""Harvest live IBDB production pages with a real browser.

The site answers Cloudflare's fingerprint check for Chromium but not for curl,
so the fetch goes through Playwright with a normal browser context, throttled
to roughly one request per second. Pages are cached so a rerun resumes.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from broadway_charts import ibdb_wayback as ibdb  # noqa: E402
from broadway_charts.obd import Dataset  # noqa: E402
from broadway_charts.roles import department  # noqa: E402

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
BUCKETS = ("cast", "creative", "producers", "crew", "understudies", "orchestra")
MIN_DELAY = 1.1
RETRIES = 5


def log(message: str) -> None:
    print(message, flush=True)


def load_cdx(cache: Path) -> dict[str, list[tuple[str, str]]]:
    path = cache / "cdx.json"
    rows = json.loads(path.read_text())
    grouped: dict[str, list[tuple[str, str]]] = {}
    for row in rows[1:]:
        match = ibdb.URL_PATTERN.search(row[0])
        if match:
            grouped.setdefault(match.group(2), []).append((match.group(3), row[0]))
    return grouped


def calibration(cache: Path) -> list[tuple[int, int]]:
    pairs: list[tuple[int, int]] = []
    for path in cache.glob("*.html.gz"):
        head = path.name.split(".")[0]
        if not head.isdigit():
            continue
        try:
            body = gzip.decompress(path.read_bytes()).decode("utf-8", "replace")
        except OSError:
            continue
        opening = ibdb.page_opening(body)
        if opening and 1850 <= opening.year <= 2026:
            pairs.append((int(head), opening.year))
    pairs.sort()
    return pairs


def expected_id(year: int, pairs: list[tuple[int, int]]) -> int:
    if not pairs:
        return 0
    if year <= pairs[0][1]:
        return pairs[0][0]
    if year >= pairs[-1][1]:
        return pairs[-1][0]
    for (low_id, low_year), (high_id, high_year) in zip(pairs, pairs[1:]):
        if low_year <= year <= high_year:
            share = (year - low_year) / max(1, high_year - low_year)
            return int(low_id + share * (high_id - low_id))
    return pairs[-1][0]


def gaps(show) -> list[str]:
    present = {department(credit.role) for credit in show.credits}
    return [bucket for bucket in BUCKETS if bucket not in present]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    parser.add_argument("--cdx", type=Path, default=Path("data/cache/ibdb_wayback"))
    parser.add_argument("--cache", type=Path, default=Path("data/cache/ibdb_live"))
    parser.add_argument("--min-year", type=int, default=1927)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-candidates", type=int, default=3)
    parser.add_argument(
        "--gaps-only",
        action="store_true",
        help="Only shows that are missing at least one credit bucket",
    )
    args = parser.parse_args()

    args.cache.mkdir(parents=True, exist_ok=True)
    raw = args.cache / "raw"
    raw.mkdir(exist_ok=True)
    pages = args.cache / "pages"
    pages.mkdir(exist_ok=True)

    grouped = load_cdx(args.cdx)
    pairs = calibration(args.cdx)
    dataset = Dataset.load(args.data)
    log(f"cdx slugs {len(grouped)}, calibration pairs {len(pairs)}")

    shows = [
        show
        for show in dataset.shows.values()
        if show.opening_date
        and show.opening_date.year >= args.min_year
        and not show.never_opened
        and ibdb.slug(show.title) in grouped
    ]
    if args.gaps_only:
        shows = [show for show in shows if gaps(show)]
    # Modern first: a 2010s page prints 60-80 credit rows against 3 for a
    # 1940s page, and the older rows mostly duplicate what the seed already
    # has. Within an era, the shows with the most empty buckets go first.
    shows.sort(key=lambda show: (-show.opening_date.toordinal(), -len(gaps(show))))
    pending = [show for show in shows if not (pages / f"{show.id}.json.gz").is_file()]
    if args.limit:
        pending = pending[: args.limit]
    log(f"shows with a slug {len(shows)}, pending {len(pending)}")
    if not pending:
        return 0

    from playwright.sync_api import sync_playwright

    stats = {"matched": 0, "unmatched": 0, "fetched": 0, "failed": 0, "deferred": 0}
    last = [0.0]

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(user_agent=UA, viewport={"width": 1440, "height": 900})
        page = context.new_page()

        def get(url: str) -> str | None:
            wait = MIN_DELAY - (time.time() - last[0])
            if wait > 0:
                time.sleep(wait)
            for attempt in range(RETRIES):
                last[0] = time.time()
                try:
                    response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    body = page.content()
                except Exception:
                    time.sleep(4 + attempt * 4)
                    continue
                if response is None:
                    time.sleep(4 + attempt * 4)
                    continue
                if response.status == 429:
                    stats["throttled"] = stats.get("throttled", 0) + 1
                    time.sleep(15 + attempt * 10)
                    continue
                if response.status != 200:
                    return None
                return body
            return None

        done = 0
        for show in pending:
            target = expected_id(show.opening_date.year, pairs)
            candidates = sorted(
                grouped[ibdb.slug(show.title)], key=lambda row: abs(int(row[0]) - target)
            )
            fetched = False
            matched = False
            for ibdb_id, url in candidates[: args.max_candidates]:
                cache_path = raw / f"{ibdb_id}.html.gz"
                if cache_path.is_file():
                    body = gzip.decompress(cache_path.read_bytes()).decode("utf-8", "replace")
                else:
                    body = get(f"https://www.ibdb.com/broadway-production/{url.rsplit('/', 1)[-1]}")
                    if body is None:
                        stats["failed"] += 1
                        continue
                    cache_path.write_bytes(gzip.compress(body.encode("utf-8")))
                fetched = True
                stats["fetched"] += 1
                parsed = ibdb.parse(body, ibdb_id, url)
                if ibdb.matches(show, parsed):
                    ibdb.save_page(pages, show.id, parsed)
                    stats["matched"] += 1
                    matched = True
                    done += 1
                    log(
                        f"{time.strftime('%H:%M:%S')} {done}/{len(pending)} "
                        f"({show.id},{ibdb_id},{len(parsed.staff)},{len(parsed.cast)},"
                        f"{len(parsed.understudies)})"
                    )
                    break
            if matched:
                continue
            done += 1
            if fetched:
                ibdb.save_page(pages, show.id, None)
                stats["unmatched"] += 1
            else:
                stats["deferred"] += 1
            if done % 25 == 0:
                log(
                    f"{time.strftime('%H:%M:%S')} {done}/{len(pending)} matched "
                    f"{stats['matched']} unmatched {stats['unmatched']} deferred "
                    f"{stats['deferred']} failed {stats['failed']}"
                )
        browser.close()

    log(f"finished {len(pending)}: {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
