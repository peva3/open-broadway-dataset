"""Download the Burns Mantle *Best Plays* yearbooks the parser reads.

The free (non-lending) scans run from 1926-27 to 1946-47. Everything from
1947-48 on is restricted, so it cannot be read here, and the 1932-33 and
1933-34 volumes have no accessible scan at all. Several seasons are held twice
or three times under different identifiers; one scan per season is listed and
the duplicates already in the cache are left in place because `load_volumes`
reads every `*.txt` file and more scans means more surviving credits.

The text files are cached under `data/cache/bestplays/` and are not committed.
"""

from __future__ import annotations

from pathlib import Path

import requests

VOLUMES = {
    "bwb_S0-CNC-473": "1926-27",
    "bestplaysof192710000burn": "1927-28",
    "bwb_T4-AQP-683": "1928-29",
    "bestplaysof192930000burn": "1929-30",
    "bestplaysof1930100mant": "1930-31",
    "bestplaysof1931300mant": "1931-32",
    "bestplaysyearboo1934unse": "1934-35",
    "bestplaysyearboo1935unse": "1935-36",
    "bestplaysyearboo1936unse": "1936-37",
    "bestplaysyearboo1937unse": "1937-38",
    "bestplaysyearboo1938unse": "1938-39",
    "bestplaysyearboo1939unse": "1939-40",
    "bestplaysyearboo1940unse_w0u7": "1940-41",
    "bestplaysyearboo1941unse_g6n9": "1941-42",
    "bestplaysyearboo1942unse_z1z8": "1942-43",
    "bestplaysyearboo1943unse_v4e3": "1943-44",
    "bestplaysyearboo1944unse_a5t0": "1944-45",
    "bestplaysyearboo1945unse_p2f1": "1945-46",
    "bestplaysyearboo1946unse_q7u2": "1946-47",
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
