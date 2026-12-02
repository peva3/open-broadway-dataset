"""Full-text scripts for public-domain productions.

Scripts are kept out of the show files: a play can run to 200 KB of text and
would swamp a record that is mostly structured credits.  Each script lives at
``data/scripts/<opening-year>/<show-slug>.md`` (or ``.pdf`` when the only good
copy is a scan) with front matter naming the show and the exact source edition.

Only editions published in 1930 or earlier are accepted, because a US work is
public domain once 95 years have passed since publication (1930 + 95 = 2025,
so 1930 editions are free to redistribute from 2026 on).  Anything later is
rejected by ``check_public_domain`` rather than stored.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

BASE = "https://archive.org"
SOURCE = "internetarchive"
PD_CUTOFF = 1930
UA = {"User-Agent": "broadway-charts/0.1 (+https://github.com/peva3/broadway-charts)"}

_MARKER = re.compile(
    r"\b(act\s+[ivxl1]+|characters|scene\s*:?\s*[ivxl\d]|dramatis personae)\b",
    re.I,
)


@dataclass(frozen=True)
class Script:
    """A stored script: either OCR text or a PDF scan."""

    show_id: str
    title: str
    slug: str
    year: int
    identifier: str
    edition_year: int
    url: str
    kind: str  # "markdown" | "pdf"
    text: str | None = None
    note: str | None = None


def check_public_domain(edition_year: int) -> None:
    if edition_year > PD_CUTOFF:
        raise ValueError(
            f"edition year {edition_year} is after {PD_CUTOFF}; not public domain in the US"
        )


def looks_like_script(text: str) -> bool:
    """A play's text repeats act/scene headings; front matter alone should not pass."""
    return len(_MARKER.findall(text)) >= 3


def fetch_text(identifier: str) -> str:
    url = f"{BASE}/download/{identifier}/{identifier}_djvu.txt"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as response:
        raw = response.read()
    return raw.decode("utf-8", "replace")


def metadata(identifier: str) -> dict:
    url = f"{BASE}/metadata/{identifier}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as response:
        return json.loads(response.read().decode("utf-8", "replace"))


def pdf_url(identifier: str) -> str:
    return f"{BASE}/download/{identifier}/{identifier}.pdf"


def destination(root: Path, script: Script) -> Path:
    suffix = ".md" if script.kind == "markdown" else ".pdf"
    return root / str(script.year) / f"{script.slug}{suffix}"


def render_markdown(script: Script) -> str:
    note = f"\nnote: {json.dumps(script.note)}\n" if script.note else ""
    body = script.text or ""
    return (
        "---\n"
        f"show_id: {json.dumps(script.show_id)}\n"
        f"title: {json.dumps(script.title)}\n"
        f"slug: {json.dumps(script.slug)}\n"
        f"opening_year: {script.year}\n"
        f"script_kind: {json.dumps(script.kind)}\n"
        f"source: {json.dumps(SOURCE)}\n"
        f"source_identifier: {json.dumps(script.identifier)}\n"
        f"source_url: {json.dumps(script.url)}\n"
        f"edition_year: {script.edition_year}\n"
        "public_domain: true\n"
        f"{note}"
        "---\n\n"
        f"# {script.title}\n\n"
        f"Public-domain script, edition {script.edition_year}, from "
        f"[{script.identifier}]({script.url}). OCR text, not corrected against "
        "the page images.\n\n"
        f"{body.strip()}\n"
    )


def save(root: Path, script: Script) -> Path:
    check_public_domain(script.edition_year)
    path = destination(root, script)
    path.parent.mkdir(parents=True, exist_ok=True)
    if script.kind == "markdown":
        path.write_text(render_markdown(script))
    else:
        with urllib.request.urlopen(
            urllib.request.Request(script.url, headers=UA), timeout=300
        ) as response:
            path.write_bytes(response.read())
    return path
