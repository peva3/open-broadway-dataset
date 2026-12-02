"""Download the scanned Playbill programmes named in data/scans/manifest.json."""

import json
import urllib.parse
from pathlib import Path

import requests

MANIFEST = Path("data/scans/manifest.json")
CACHE = Path("data/cache/playbill_scans")
URL = "https://archive.org/download/{identifier}/{name}"
META = "https://archive.org/metadata/{identifier}"
HEADERS = {"User-Agent": "Mozilla/5.0 broadway-charts/1.0"}


def djvu_name(identifier: str) -> str | None:
    meta = requests.get(META.format(identifier=identifier), headers=HEADERS, timeout=60).json()
    for item in meta.get("files", []):
        if item["name"].endswith("_djvu.txt"):
            return item["name"]
    return None


def fetch(identifier: str, cache: Path = CACHE) -> Path | None:
    target = cache / f"{identifier}.txt"
    if target.exists() and target.stat().st_size > 10_000:
        return target
    cache.mkdir(parents=True, exist_ok=True)
    name = djvu_name(identifier)
    if not name:
        print(f"{identifier}: no djvu text")
        return None
    response = requests.get(
        URL.format(identifier=identifier, name=urllib.parse.quote(name)), headers=HEADERS, timeout=180
    )
    if response.status_code != 200 or len(response.text) < 10_000:
        print(f"{identifier}: download failed ({response.status_code})")
        return None
    target.write_text(response.text)
    print(f"{identifier}: {len(response.text):,} bytes")
    return target


def main() -> None:
    entries = json.loads(MANIFEST.read_text())
    stored = 0
    for entry in entries:
        if fetch(entry["identifier"]):
            stored += 1
    print(f"stored {stored} of {len(entries)} scans")


if __name__ == "__main__":
    main()
