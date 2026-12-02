"""Download the scripts listed in data/scripts/manifest.json.

Usage: PYTHONPATH=src .venv/bin/python scripts/fetch_scripts.py [--manifest PATH]
Each entry must name a public-domain edition; the store refuses anything else.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from broadway_charts.script_text import (  # noqa: E402
    Script,
    fetch_text,
    looks_like_script,
    save,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default=str(ROOT / "data" / "scripts" / "manifest.json"))
    parser.add_argument("--out", default=str(ROOT / "data" / "scripts"))
    args = parser.parse_args()

    entries = json.loads(Path(args.manifest).read_text())
    stored = 0
    for entry in entries:
        script = Script(
            show_id=entry["show_id"],
            title=entry["title"],
            slug=entry["slug"],
            year=int(entry["opening_year"]),
            identifier=entry["identifier"],
            edition_year=int(entry["edition_year"]),
            url=f"https://archive.org/details/{entry['identifier']}",
            kind=entry.get("kind", "markdown"),
            note=entry.get("note"),
        )
        if script.kind == "markdown":
            text = fetch_text(script.identifier)
            if not looks_like_script(text):
                print(f"skip {script.title}: no act/scene headings in {script.identifier}")
                continue
            script = Script(**{**script.__dict__, "text": text})
        path = save(Path(args.out), script)
        stored += 1
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")
    print(f"stored {stored} of {len(entries)} scripts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
