#!/usr/bin/env python3
"""Submit the published sitemap to IndexNow (Bing, Yandex and partners).

This is a manual post-publish step, not a GitHub Action. It reads the live
sitemap, batches its URLs, and reports the HTTP response.

Usage:
    python3 scripts/ping_indexnow.py
    python3 scripts/ping_indexnow.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request

KEY = "8f4c2e7a91b6d053e8a7c4f1b2d6e903"
HOST = "peva3.github.io"
SITEMAP = "https://peva3.github.io/open-broadway-dataset/sitemap.xml"
KEY_LOCATION = f"https://{HOST}/open-broadway-dataset/{KEY}.txt"
ENDPOINT = "https://api.indexnow.org/indexnow"
BATCH = 1_000


def fetch_urls() -> list[str]:
    with urllib.request.urlopen(SITEMAP, timeout=30) as response:
        xml = response.read().decode("utf-8")
    return re.findall(r"<loc>([^<]+)</loc>", xml)


def post(urls: list[str]) -> int:
    payload = {
        "host": HOST,
        "key": KEY,
        "keyLocation": KEY_LOCATION,
        "urlList": urls,
    }
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "open-broadway-dataset-indexnow/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    urls = fetch_urls()
    print(f"IndexNow: {len(urls):,} URLs from {SITEMAP}")
    if args.dry_run:
        print("Dry run; no request sent.")
        return 0

    failures = 0
    for start in range(0, len(urls), BATCH):
        batch = urls[start : start + BATCH]
        try:
            status = post(batch)
        except Exception as exc:  # report the batch and continue
            failures += 1
            print(f"  {start + 1:,}–{start + len(batch):,}: {exc}")
            continue
        print(f"  {start + 1:,}–{start + len(batch):,}: HTTP {status}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
