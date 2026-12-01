"""Fetch and verify the third-party source extracts used by the pipeline.

Raw extracts are not committed. Each source is pinned to a URL and SHA-256 so a
re-run either produces identical bytes or fails loudly.
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

SOURCES = {
    "obd": {
        "url": (
            "https://raw.githubusercontent.com/Open-Broadway-Data/static-website/"
            "master/assets/data/all_open_broadway_data_database_use.zip"
        ),
        "sha256": "d994a4c27f3bca5d8b9e8ae7c79110710f23675ad2f94dbd34a918ea8b6ff4fd",
        "kind": "zip",
        "target": RAW / "obd",
    },
    "corgis": {
        "url": "https://corgis-edu.github.io/corgis/datasets/csv/broadway/broadway.csv",
        "sha256": "b390044d44c97cb226582934c6449657b408af48b76027134d7324552588e260",
        "kind": "file",
        "target": RAW / "corgis" / "broadway.csv",
    },
}

USER_AGENT = "broadway-charts/0.1 (+https://github.com/peva3/broadway-charts)"


def fetch(name: str) -> None:
    source = SOURCES[name]
    request = urllib.request.Request(source["url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=180) as response:
        payload = response.read()

    digest = hashlib.sha256(payload).hexdigest()
    if digest != source["sha256"]:
        raise SystemExit(f"{name}: checksum mismatch\n  expected {source['sha256']}\n  got      {digest}")

    target = source["target"]
    target.parent.mkdir(parents=True, exist_ok=True)
    if source["kind"] == "zip":
        archive = RAW / f"{name}.zip"
        archive.write_bytes(payload)
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.namelist():
                if member.endswith(".csv") and "__MACOSX" not in member:
                    (target / Path(member).name).write_bytes(bundle.read(member))
    else:
        target.write_bytes(payload)
    print(f"{name}: verified {digest[:12]}… and wrote {target.relative_to(ROOT)}")


if __name__ == "__main__":
    for requested in sys.argv[1:] or list(SOURCES):
        if requested not in SOURCES:
            raise SystemExit(f"unknown source {requested!r}; choose from {', '.join(SOURCES)}")
        fetch(requested)
