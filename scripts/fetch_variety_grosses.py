"""Cache Variety's weekly gross reports for 1948-1961.

Playbill's gross table starts in 1985 and CORGIS in 1990, so Variety's weekly
"Estimates for Last Week" listing is the only free source for the box office of
productions that opened or played before then. This script enumerates the
`pub_variety` issues on the Internet Archive, downloads the OCR text of each one
and stores the parsed rows under `data/cache/variety_grosses/`.

    python scripts/fetch_variety_grosses.py --start 1948 --end 1961

A file is skipped when it is already cached, so the script can be rerun after an
interruption. Scans that are missing or dark are reported and skipped.
"""

from __future__ import annotations

import argparse
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests

from broadway_charts import variety_grosses

SEARCH = "https://archive.org/advancedsearch.php"
DOWNLOAD = "https://archive.org/download"
METADATA = "https://archive.org/metadata"
PAGE_SIZE = 100
ISSUE = re.compile(r"^sim_variety_(\d{4})-(\d{2})-(\d{2})_")
HEADERS = {"User-Agent": "Mozilla/5.0 broadway-charts/1.0"}


def issues(session: requests.Session, start: int, end: int) -> list[tuple[str, date]]:
    """Every `pub_variety` issue inside the year range, oldest first."""
    found: dict[str, date] = {}
    page = 1
    while True:
        response = session.get(
            SEARCH,
            params=[
                ("q", "collection:pub_variety"),
                ("fl[]", "identifier"),
                ("rows", PAGE_SIZE),
                ("page", page),
                ("sort[]", "date asc"),
                ("output", "json"),
            ],
            headers=HEADERS,
            timeout=60,
        )
        response.raise_for_status()
        body = response.json()["response"]
        for doc in body["docs"]:
            identifier = doc["identifier"]
            match = ISSUE.match(identifier)
            if not match:
                continue
            issued = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            if start <= issued.year <= end:
                found[identifier] = issued
        if len(body["docs"]) < PAGE_SIZE or page * PAGE_SIZE >= body["numFound"]:
            break
        page += 1
    return sorted(found.items(), key=lambda item: item[1])


def text_url(session: requests.Session, identifier: str) -> str | None:
    """The OCR text file of an issue, which the item does not always name.

    A handful of issues answer 404 on the shared /download/ path even though the
    metadata lists a text file; their own node still serves it, so ask the
    metadata for the node address before giving up.
    """
    direct = f"{DOWNLOAD}/{identifier}/{identifier}_djvu.txt"
    if session.head(direct, headers=HEADERS, timeout=60, allow_redirects=True).status_code == 200:
        return direct
    body = session.get(f"{METADATA}/{identifier}", headers=HEADERS, timeout=60)
    if body.status_code != 200:
        return None
    payload = body.json()
    server, directory = payload.get("server"), payload.get("dir")
    if server and directory:
        node = f"https://{server}{directory}/{identifier}_djvu.txt"
        if session.head(node, headers=HEADERS, timeout=60).status_code == 200:
            return node
    for entry in payload.get("files", []):
        if entry.get("name", "").endswith("_djvu.txt"):
            return f"{DOWNLOAD}/{identifier}/{entry['name']}"
    return None


def fetch(cache: Path, identifier: str, issued: date) -> str:
    if variety_grosses.cache_path(cache, identifier).exists():
        return "cached"
    session = requests.Session()
    for attempt in range(3):
        try:
            url = text_url(session, identifier)
            if not url:
                return "missing"
            response = session.get(url, headers=HEADERS, timeout=120)
            if response.status_code != 200 or len(response.content) < 20_000:
                return "missing"
            text = response.content.decode("utf-8", errors="replace")
            report = variety_grosses.Report(
                issue=identifier,
                week=variety_grosses.week_ending(issued),
                rows=variety_grosses.parse(text),
            )
            variety_grosses.save(report, cache)
            return f"{len(report.rows)} rows"
        except (requests.RequestException, ValueError):
            time.sleep(2 * (attempt + 1))
    return "failed"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=1948)
    parser.add_argument("--end", type=int, default=1961)
    parser.add_argument("--cache", type=Path, default=Path("data/cache/variety_grosses"))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    with requests.Session() as session:
        listing = issues(session, args.start, args.end)
    if args.limit:
        listing = listing[: args.limit]
    print(f"fetching grosses for {len(listing)} Variety issues", flush=True)

    results: list[str] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(fetch, args.cache, identifier, issued) for identifier, issued in listing]
        for index, future in enumerate(futures, start=1):
            results.append(future.result())
            if index % 50 == 0:
                print(f"{index}/{len(listing)} issues cached", flush=True)

    parsed = sum(1 for result in results if result.endswith("rows"))
    rows = sum(int(result.split()[0]) for result in results if result.endswith("rows"))
    missing = sum(1 for result in results if result == "missing")
    print(
        f"stored {len(results) - missing} of {len(results)} issues "
        f"({parsed} parsed, {rows} gross rows, {missing} missing)"
    )


if __name__ == "__main__":
    main()
