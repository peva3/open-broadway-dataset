"""BroadwayWorld cast and production-team pages.

BroadwayWorld reuses IBDB's production ids, so a seed record can be addressed
directly.  Its cast page is the useful part: a production's original cast with
characters, plus the production team (director, designers, producers, stage
management).  Coverage is uneven — many obscure productions have no page at
all — so this is a supplement for records Playbill left empty, never a
replacement for Playbill's full run history.
"""

from __future__ import annotations

import gzip
import html
import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .obd import Credit, Person, Show
from .playbill_shows import _key
from .roles import department
from .wikipedia import USER_AGENT

BASE = "https://www.broadwayworld.com"
SOURCE = "broadwayworld"

_CARD = re.compile(r'class="[^"]*\bperson cast-b\b[^"]*"')
_NAME = re.compile(r'<div class="name">\s*<a href="([^"]+)">([^<]+)</a>', re.S)
_CHARACTER = re.compile(r'<div class="role">\s*(?:<a[^>]*>)?([^<]+)', re.S)
_STAFF_BLOCK = re.compile(r"<h2>Production Team</h2>(.*?)(?:<h2>|$)", re.S)
_STAFF = re.compile(
    r'<span class="left">\s*<a href="([^"]+)">\s*<strong>(.*?)</strong>\s*</a>.*?'
    r'<span class="right">\s*<strong>(.*?)</strong>\s*(?:<br>\s*<i>\((.*?)\)</i>)?',
    re.S,
)
_TAGS = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class CastCard:
    name: str
    character: str
    url: str


@dataclass(frozen=True)
class StaffLine:
    name: str
    role: str
    note: str
    url: str


@dataclass(frozen=True)
class Credits:
    cast: tuple[CastCard, ...]
    staff: tuple[StaffLine, ...]


def _text(value: str) -> str:
    return " ".join(html.unescape(_TAGS.sub(" ", value)).split())


def _display(slug: str) -> str:
    """Recover a readable name from a /people/First-Last/ URL."""
    tail = slug.rstrip("/").rsplit("/", 1)[-1]
    return tail.replace("-", " ").replace("_", " ").strip()


def parse_cast_page(page: str) -> Credits | None:
    starts = [match.start() for match in _CARD.finditer(page)]
    cast: list[CastCard] = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(page)
        block = page[start:end]
        name_match = _NAME.search(block)
        if not name_match:
            continue
        url, name = name_match.group(1), _text(name_match.group(2))
        character_match = _CHARACTER.search(block)
        character = _text(character_match.group(1)) if character_match else ""
        if name:
            cast.append(CastCard(name=name, character=character, url=url))

    staff: list[StaffLine] = []
    block_match = _STAFF_BLOCK.search(page)
    if block_match:
        for match in _STAFF.finditer(block_match.group(1)):
            url, name, role, note = match.groups()
            role = _text(role)
            if name.strip() and role:
                staff.append(
                    StaffLine(
                        name=_text(name),
                        role=role,
                        note=_text(note or ""),
                        url=url,
                    )
                )
    if not cast and not staff:
        return None
    return Credits(cast=tuple(cast), staff=tuple(staff))


def cache_path(cache_dir: Path, show_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", show_id)
    return cache_dir / f"{safe}.json"


def fetch(show_id: str, cache_dir: Path, refresh: bool = False) -> Credits | None:
    """Download one cast page, returning None when BroadwayWorld has no data."""
    path = cache_path(cache_dir, show_id)
    if path.is_file() and not refresh:
        return load(path)
    url = f"{BASE}/shows/x-{show_id}/cast"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            final = response.geturl()
            compressed = response.headers.get("Content-Encoding") == "gzip"
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if compressed or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    page = raw.decode("utf-8", "replace")
    credits = parse_cast_page(page)
    # A production without credits redirects to its history page, which also
    # has no /cast suffix.  Cache the miss so reruns stay cheap.
    if credits is None and not final.rstrip("/").endswith("/cast"):
        credits = None
    save(path, credits)
    return credits


def save(path: Path, credits: Credits | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if credits is None:
        payload = {"cast": [], "staff": []}
    else:
        payload = {
            "cast": [
                {"name": card.name, "character": card.character, "url": card.url}
                for card in credits.cast
            ],
            "staff": [
                {"name": line.name, "role": line.role, "note": line.note, "url": line.url}
                for line in credits.staff
            ],
        }
    path.write_text(json.dumps(payload))


def load(path: Path) -> Credits | None:
    payload = json.loads(path.read_text())
    cast = tuple(
        CastCard(name=card["name"], character=card.get("character", ""), url=card.get("url", ""))
        for card in payload.get("cast", [])
    )
    staff = tuple(
        StaffLine(
            name=line["name"],
            role=line["role"],
            note=line.get("note", ""),
            url=line.get("url", ""),
        )
        for line in payload.get("staff", [])
    )
    if not cast and not staff:
        return None
    return Credits(cast=cast, staff=staff)


def cached(cache_dir: Path, show_id: str) -> Credits | None:
    path = cache_path(cache_dir, show_id)
    return load(path) if path.is_file() else None


def fetch_many(
    show_ids: list[str],
    cache_dir: Path,
    workers: int = 8,
    refresh: bool = False,
    pause: float = 0.1,
) -> tuple[int, int]:
    """Fetch pages concurrently.  Returns (pages with data, failures)."""
    from concurrent.futures import ThreadPoolExecutor

    def one(show_id: str) -> bool:
        time.sleep(pause)
        try:
            return fetch(show_id, cache_dir, refresh=refresh) is not None
        except (OSError, ValueError):
            return False

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, show_ids))
    return sum(results), len(results) - sum(results)


def apply(
    show: Show,
    credits: Credits,
    people: dict[str, Person],
    by_name: dict[str, str],
) -> tuple[list[Credit], list[Person]]:
    """Add BroadwayWorld credits that the production does not already have."""
    added: list[Credit] = []
    new_people: list[Person] = []
    has_cast = any(department(credit.role) == "cast" for credit in show.credits)
    existing = {
        (credit.person_id, credit.role.strip().lower(), (credit.character or "").strip().lower())
        for credit in show.credits
    }

    def person_id(name: str, url: str) -> str:
        key = _key(name)
        found = by_name.get(key)
        if found:
            return found
        identifier = f"bww-{key}"
        if identifier not in people:
            new_people.append(Person(id=identifier, name=name, url=url))
            by_name[key] = identifier
        return identifier

    if not has_cast:
        for card in credits.cast:
            pid = person_id(card.name, card.url)
            signature = (pid, "performer", card.character.strip().lower())
            if signature not in existing:
                existing.add(signature)
                added.append(Credit(person_id=pid, role="Performer", character=card.character))
    for line in credits.staff:
        pid = person_id(line.name, line.url)
        signature = (pid, line.role.strip().lower(), "")
        if signature in existing:
            continue
        existing.add(signature)
        added.append(Credit(person_id=pid, role=line.role, character=line.note))
    return added, new_people
