"""Playbill production-page synopses.

Playbill prints a short synopsis in a ``bsp-bio-text`` block on many production
pages.  It is the only structured plot text available for productions that have
no Wikipedia article, so it fills part of that gap.  The text is stored verbatim
with its source page so a reader can check it.
"""

from __future__ import annotations

import gzip
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from .playbill_shows import SITE, _fetch

SOURCE = "playbill"

_BIO = re.compile(r'<div class="bsp-bio-text">(.*?)</div>', re.S)
_MARK = re.compile(r"<b>\s*SYNOPSIS:\s*</b>", re.I)
_TAG = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class Synopsis:
    text: str
    source: str
    url: str | None = None


def _clean(value: str) -> str:
    text = _TAG.sub(" ", value)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&#39;", "'")
    text = text.replace("&quot;", '"').replace("&mdash;", "—")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return text.strip()


def parse_synopsis(page: str) -> str | None:
    """Return the synopsis text printed on a Playbill production page."""
    for block in _BIO.findall(page):
        mark = _MARK.search(block)
        if not mark:
            continue
        text = _clean(block[mark.end():])
        if text:
            return text
    return None


def cache_path(cache_dir: Path, show_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", show_id)
    return cache_dir / f"{safe}.json.gz"


def save(path: Path, synopsis: Synopsis | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (
        {"text": synopsis.text, "source": synopsis.source, "url": synopsis.url}
        if synopsis
        else {"text": None}
    )
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)


def load(path: Path) -> Synopsis | None:
    if not path.is_file():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        payload = json.load(handle)
    text = payload.get("text")
    if not text:
        return None
    return Synopsis(text=text, source=payload.get("source", SOURCE), url=payload.get("url"))


def cached(cache_dir: Path, show_id: str) -> Synopsis | None:
    """Return the cached synopsis for a production, if one was found."""
    return load(cache_path(cache_dir, show_id))


def url_for(uri: str) -> str:
    return f"{SITE}/{quote(uri.lstrip('/'), safe='/')}"


def fetch(show_id: str, uri: str, cache_dir: Path, refresh: bool = False) -> Synopsis | None:
    """Download one production page and cache the synopsis (or the miss)."""
    path = cache_path(cache_dir, show_id)
    if path.is_file() and not refresh:
        return load(path)
    url = url_for(uri)
    page = _fetch(url)
    text = parse_synopsis(page)
    synopsis = Synopsis(text=text, source=SOURCE, url=url) if text else None
    save(path, synopsis)
    return synopsis


def fetch_many(
    entries: dict, cache_dir: Path, workers: int = 8, pause: float = 0.1
) -> tuple[int, int]:
    """Fetch every entry; cached pages are skipped. Returns (found, failed)."""
    import time
    from concurrent.futures import ThreadPoolExecutor

    found = failed = 0
    total = len(entries)

    def task(item: tuple[str, object]) -> None:
        nonlocal found, failed
        show_id, entry = item
        try:
            uri = getattr(entry, "uri", None) or entry["uri"]
            if fetch(show_id, uri, cache_dir):
                found += 1
            time.sleep(pause)
        except OSError:
            failed += 1

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index, _ in enumerate(pool.map(task, entries.items()), 1):
            if index % 500 == 0:
                print(f"  {index}/{total}", flush=True)
    return found, failed
