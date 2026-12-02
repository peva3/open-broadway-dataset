"""Download the Burns Mantle *Best Plays* yearbooks the parser reads.

Only the 1926–27 to 1929–30 volumes are both free (no lending restriction) and
complete enough to hold the "Plays Produced in New York" section. Later
volumes are either restricted or scanned without that section, so they are not
listed. The text files are cached under `data/cache/bestplays/` and are not
committed.
"""

from __future__ import annotations

from pathlib import Path

import requests

VOLUMES = {
    "bwb_S0-CNC-473": "1926-27",
    "bestplaysof192710000burn": "1927-28",
    "bwb_T4-AQP-683": "1928-29",
    "bestplaysof192930000burn": "1929-30",
}
CACHE = Path("data/cache/bestplays")
URL = "https://archive.org/download/{identifier}/{identifier}_djvu.txt"
HEADERS = {"User-Agent": "Mozilla/5.0 broadway-charts/1.0"}


def fetch(identifier: str, cache: Path = CACHE) -> Path:
    """Download one volume's OCR text unless it is already cached."""
    destination = cache / f"{identifier}.txt"
    if destination.is_file() and destination.stat().st_size > 100_000:
        return destination
    cache.mkdir(parents=True, exist_ok=True)
    response = requests.get(URL.format(identifier=identifier), headers=HEADERS, timeout=120)
    response.raise_for_status()
    destination.write_bytes(response.content)
    return destination


def main() -> None:
    for identifier, season in VOLUMES.items():
        path = fetch(identifier)
        print(f"{season}: {identifier} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
