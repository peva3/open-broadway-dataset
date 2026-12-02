#!/usr/bin/env python3
"""Harvest archived IBDB production pages for the published corpus.

IBDB ids are absent from the seed, so each production is located by the slug of
its title. Revivals share a slug, so the candidates are ordered by the id IBDB
would have assigned in that production's year (ids increase with the opening
date), and a page is accepted only when its printed opening date agrees.

Run with a small --limit first to confirm the archive is reachable, then let it
finish in the background; it resumes where it stopped.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from broadway_charts import ibdb_wayback as ibdb  # noqa: E402
from broadway_charts.obd import Dataset  # noqa: E402

USER_AGENT = "broadway-charts-research/0.1 (+https://github.com/peva3/broadway-charts)"
ATTEMPTS = 12


def log(message: str) -> None:
    print(message, flush=True)


def load_cdx(cache: Path) -> dict[str, list[tuple[str, str]]]:
    path = cache / "cdx.json"
    if path.is_file():
        rows = json.loads(path.read_text())
    else:
        log("fetching CDX index")
        request = urllib.request.Request(ibdb.CDX_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=300) as response:
            rows = json.loads(response.read())
        cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows))
    grouped: dict[str, list[tuple[str, str]]] = {}
    for row in rows[1:]:
        match = ibdb.URL_PATTERN.search(row[0])
        if match:
            grouped.setdefault(match.group(2), []).append((match.group(3), row[0]))
    return grouped


def _decode(raw: bytes) -> str:
    """Unwrap every gzip layer the archive and the cache added."""
    for _ in range(3):
        if raw[:2] != b"\x1f\x8b":
            break
        try:
            raw = gzip.decompress(raw)
        except OSError:
            break
    return raw.decode("utf-8", "replace")


def _usable(body: str) -> bool:
    """True when the payload is a decoded IBDB page, not an archive artefact."""
    if len(body) < 5000 or "\ufffd" in body[:5000]:
        return False
    head = body[:2000].lower()
    return "<html" in head or "<!doctype" in head


def fetch(cache: Path, ibdb_id: str, url: str, stamp: str) -> str | None:
    name = f"{ibdb_id}.html.gz" if stamp == ibdb.STAMP else f"{ibdb_id}-{stamp}.html.gz"
    path = cache / name
    if path.is_file():
        body = _decode(path.read_bytes())
        if _usable(body):
            return body
        path.unlink()
    target = f"http://web.archive.org/web/{stamp}id_/" + url
    for attempt in range(ATTEMPTS):
        try:
            request = urllib.request.Request(target, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=120) as response:
                raw = response.read()
            body = _decode(raw)
            if _usable(body):
                cache.mkdir(parents=True, exist_ok=True)
                path.write_bytes(gzip.compress(body.encode("utf-8")))
                return body
        except Exception:  # the archive refuses connections at random; retry fast
            pass
        time.sleep(min(0.4 + attempt * 0.4, 3.0))
    return None


def calibration(cache: Path) -> list[tuple[int, int]]:
    """(ibdb id, opening year) pairs read from pages already cached."""
    pairs: list[tuple[int, int]] = []
    for path in cache.glob("*.html.gz"):
        # Fallback snapshots are cached as <id>-<stamp>.html.gz, so only the
        # default-stamp files carry a bare numeric name.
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/raw/obd"))
    parser.add_argument("--cache", type=Path, default=Path("data/cache/ibdb_wayback"))
    parser.add_argument("--min-year", type=int, default=1927)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--stamp", default=ibdb.STAMP)
    parser.add_argument("--max-candidates", type=int, default=3)
    parser.add_argument(
        "--retry-unmatched",
        action="store_true",
        help="Delete matched:false markers so those productions are searched again",
    )
    args = parser.parse_args()

    pages = args.cache / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    if args.retry_unmatched:
        removed = 0
        for path in pages.glob("*.json.gz"):
            try:
                payload = json.loads(gzip.decompress(path.read_bytes()))
            except (OSError, ValueError):
                payload = {}
            if not payload.get("matched", True):
                path.unlink()
                removed += 1
        log(f"cleared {removed} unmatched markers")
    grouped = load_cdx(args.cache)
    dataset = Dataset.load(args.data)
    pairs = calibration(args.cache)
    log(f"cdx slugs {len(grouped)}, calibration pairs {len(pairs)}")

    shows = [
        show
        for show in dataset.shows.values()
        if show.opening_date
        and show.opening_date.year >= args.min_year
        and not show.never_opened
        and ibdb.slug(show.title) in grouped
    ]
    shows.sort(key=lambda show: show.opening_date, reverse=True)
    pending = [show for show in shows if not (pages / f"{show.id}.json.gz").is_file()]
    if args.limit:
        pending = pending[: args.limit]
    log(f"shows with a slug {len(shows)}, pending {len(pending)}")

    stats = {"matched": 0, "unmatched": 0, "fetched": 0, "failed": 0, "deferred": 0}

    def work(show):
        target = expected_id(show.opening_date.year, pairs)
        candidates = sorted(grouped[ibdb.slug(show.title)], key=lambda row: abs(int(row[0]) - target))
        # A 2019 snapshot that parses to nothing is either a page the archive
        # stored badly or a production the site had not filled in yet; the
        # modern snapshot is the second chance for the same candidate.
        for stamp in (args.stamp, "2026"):
            fetched = False
            empty = True
            for ibdb_id, url in candidates[: args.max_candidates]:
                body = fetch(args.cache, ibdb_id, url, stamp)
                if body is None:
                    stats["failed"] += 1
                    continue
                fetched = True
                stats["fetched"] += 1
                page = ibdb.parse(body, ibdb_id, url)
                if page.staff or page.cast or page.understudies:
                    empty = False
                if ibdb.matches(show, page):
                    ibdb.save_page(pages, show.id, page)
                    stats["matched"] += 1
                    return show.id, ibdb_id, len(page.staff), len(page.cast), len(page.understudies)
            if not fetched or not empty:
                break
        if not fetched:
            # Every candidate request failed; leave the show pending for a
            # later pass instead of recording a match that was never checked.
            stats["deferred"] += 1
            return None
        ibdb.save_page(pages, show.id, None)
        stats["unmatched"] += 1
        return None

    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(work, pending):
            done += 1
            if result:
                log(f"{time.strftime('%H:%M:%S')} {done}/{len(pending)} {result}")
            elif done % 50 == 0:
                log(
                    f"{time.strftime('%H:%M:%S')} {done}/{len(pending)} "
                    f"matched {stats['matched']} unmatched {stats['unmatched']} "
                    f"deferred {stats['deferred']} failed {stats['failed']}"
                )
    log(f"finished {done}: {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
