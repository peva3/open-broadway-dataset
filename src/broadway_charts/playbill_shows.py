"""Resolve productions to Playbill Vault entries and import full credits.

The public Playbill search index exposes every production's title, dates and
theatre.  The person-list endpoint behind a production page then returns the
cast, standbys, music credits and production team with role labels, which the
seed database largely lacks (understudies in particular are absent there).
"""

from __future__ import annotations

import gzip
import html as html_module
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from .obd import Credit, Person, Show, Theatre
from .wikipedia import USER_AGENT

SOURCE = "playbill-vault"
SEARCH_URL = "https://QCDH3SSWM9-dsn.algolia.net/1/indexes/*/queries"
APP_ID = "QCDH3SSWM9"
API_KEY = "cb114466ef2ba94687598379d6761ca8"
INDEX = "playbillcraft-beta"
SITE = "https://playbill.com"
BATCH = 40
HITS = 100

_HEADING = re.compile(r'<h3 class="bsp-component-title">(.*?)</h3>', re.S)
_ENTRY = re.compile(r'<ul class="bsp-unstyled-list cast-list[^"]*">(.*?)</ul>', re.S)
_LIST_ITEM = re.compile(r"<li[^>]*>(.*?)</li>", re.S)
_ANCHOR = re.compile(r'<a href="([^"]*)" title="([^"]*)"', re.S)
_TAGS = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"<br\s*/?>", re.I)
_SHOW_LINK = re.compile(r'href="(?:https://playbill\.com)?(/production/[^"]+)"')
_PERSON_LIST = re.compile(r"/personlistpage/person-list\?production=([0-9a-f-]+)&(?:amp;)?type=\w+")
# Modern and vault-era production pages print a short top-line credit block
# ("Book:", "Music:", "Lyrics:", "Playwright:") even when they expose no
# person-list endpoint. Only whole-credit labels are accepted; anything else on
# the page (running time, dates, prices) is not a person.
_PAGE_CREDIT = re.compile(
    r"<li[^>]*>\s*<span[^>]*>(?P<label>[^<]{2,40})</span>\s*"
    r'<a[^>]*href="https://playbill\.com/person/(?P<slug>[^"]+)"[^>]*>(?P<name>[^<]{2,60})</a>',
    re.S,
)
_NON_CREDIT = re.compile(r"time|date|price|opening|closing|preview|gross|capacity|seat|year", re.I)
_NOTES_PERFS = re.compile(r"([\d,]+)\s+performances?", re.I)
_NOTES_PREVIEWS = re.compile(r"([\d,]+)\s+previews?", re.I)
_DAY = re.compile(r"^[A-Z][a-z]{2} \d{2}, \d{4}$")


@dataclass
class CreditLine:
    name: str
    playbill_id: str
    roles: tuple[str, ...]
    note: str | None = None


@dataclass
class Credits:
    cast: tuple[CreditLine, ...] = ()
    replacements: tuple[CreditLine, ...] = ()
    understudies: tuple[CreditLine, ...] = ()
    music: tuple[CreditLine, ...] = ()
    production: tuple[CreditLine, ...] = ()


@dataclass
class ShowEntry:
    title: str
    uri: str
    open_date: date | None
    close_date: date | None
    preview_date: date | None
    venue: str
    categories: tuple[str, ...] = ()
    notes: str = ""
    uuid: str = ""
    credits: Credits | None = field(default=None)


def _text(value: str) -> str:
    value = _BREAK.sub("\n", value)
    value = _TAGS.sub("\n", value)
    value = html_module.unescape(value)
    lines = [re.sub(r"[ \t]+", " ", line).strip(" \xa0") for line in value.splitlines()]
    return "\n".join(line for line in lines if line)


def _date(value) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _int(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(value.replace(",", ""))
    except ValueError:
        return None


def _key(value: str | None) -> str:
    import unicodedata

    value = value or ""

    folded = unicodedata.normalize("NFKD", value)
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return "".join(ch for ch in folded.lower() if ch.isalnum())


def title_key(title: str) -> str:
    return _key(_base(title))


def _base(title: str | None) -> str:
    value = re.sub(r"\s*[\[(]\d{4}[\])]\s*$", "", title)
    value = re.sub(r"\s+-\s+(revival|musical|play)$", "", value, flags=re.I)
    return value.strip()


def search(titles: list[str], cache_path: Path) -> dict[str, list[ShowEntry]]:
    """Search the Playbill index for every title, caching the raw hits.

    Returns a mapping of the query title to its candidate productions.
    """
    # A previous build cached only the newest 15 hits per title, which hid the
    # 1930s and 1940s productions behind long modern runs of the same title.
    if cache_path.is_file():
        cached = json.loads(cache_path.read_text())
    else:
        cached = {}
    raw = cached.get("titles", {}) if cached.get("version") == HITS else {}
    pending = [title for title in titles if _key(_base(title)) not in raw]
    if pending:
        for start in range(0, len(pending), BATCH):
            chunk = pending[start : start + BATCH]
            batch = [
                {
                    "indexName": INDEX,
                    "query": _base(title),
                    "filters": "section:Shows AND venueType:broadway",
                    "hitsPerPage": HITS,
                }
                for title in chunk
            ]
            payload = json.dumps({"requests": batch}).encode()
            request = urllib.request.Request(
                SEARCH_URL,
                data=payload,
                headers={
                    "X-Algolia-Application-Id": APP_ID,
                    "X-Algolia-API-Key": API_KEY,
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
            )
            result = json.load(urllib.request.urlopen(request, timeout=60))
            for title, answer in zip(chunk, result["results"]):
                raw[_key(_base(title))] = [
                    {
                        "title": hit.get("title") or "",
                        "uri": hit.get("uri", ""),
                        "openDate": hit.get("openDate"),
                        "closeDate": hit.get("closeDate"),
                        "previewDate": hit.get("previewDate"),
                        "venueName": hit.get("venueName") or "",
                        "showCategories": hit.get("showCategories") or [],
                        "notes": hit.get("notes") or "",
                    }
                    for hit in answer.get("hits", [])
                ]
            print(f"searched {min(start + BATCH, len(pending))}/{len(pending)}", flush=True)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps({"version": HITS, "titles": raw}))
    return {
        title_key(title): [
            ShowEntry(
                title=hit["title"],
                uri=hit["uri"],
                open_date=_date(hit.get("openDate")),
                close_date=_date(hit.get("closeDate")),
                preview_date=_date(hit.get("previewDate")),
                venue=hit.get("venueName", ""),
                categories=tuple(hit.get("showCategories") or ()),
                notes=hit.get("notes", ""),
            )
            for hit in raw[_key(_base(title))]
        ]
        for title in titles
        if _key(_base(title)) in raw
    }


def choose(show: Show, entries: list[ShowEntry]) -> ShowEntry | None:
    """Pick the Playbill production that corresponds to a local show."""
    base = title_key(show.title)
    year = show.opening_date.year if show.opening_date else None
    theatre = _key(show.theatre_name or "")
    exact = [entry for entry in entries if title_key(entry.title) == base]
    if not exact:
        if not (year or show.box_start):
            return None
        # Playbill sometimes expands a short title ("SIX" -> "SIX: The
        # Musical"). Only accept that when a date or reported run anchors it.
        exact = [
            entry
            for entry in entries
            if len(base) >= 3
            and (
                base in title_key(entry.title)
                or title_key(entry.title) in base
            )
        ]
    if not exact:
        return None
    ranked: list[tuple[int, ShowEntry]] = []
    for entry in exact:
        score = 0
        if entry.open_date and show.box_start and not year:
            # A discovered run's first reported week anchors its production.
            # Without this gate a shared theatre would match a decades-old
            # revival of the same title (Death of a Salesman 1999 vs 2022).
            window_end = show.box_end or date.max
            if not (
                show.box_start - timedelta(days=120)
                <= entry.open_date
                <= window_end + timedelta(days=120)
            ):
                continue
        if entry.open_date and year:
            delta = abs(entry.open_date.year - year)
            if delta > 1:
                continue
            score += 6 if delta == 0 else 3
        elif entry.open_date and show.box_start:
            start = show.box_start
            end = show.box_end or date.max
            if start <= entry.open_date <= end:
                score += 3
        if theatre and _key(entry.venue) == theatre:
            score += 4
        if show.opening_date and entry.open_date == show.opening_date:
            score += 5
        if score == 0 and len(exact) == 1 and not year and not show.box_start:
            if entry.open_date is None or entry.open_date.year >= 1927:
                score = 1
        if score:
            ranked.append((score, entry))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (item[0], item[1].open_date or date.min), reverse=True)
    return ranked[0][1]


def cache_path(cache_dir: Path, show_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", show_id)
    return cache_dir / f"{safe}.json.gz"


def _entries(block: str) -> list[CreditLine]:
    lines: list[CreditLine] = []
    for item in _ENTRY.findall(block):
        parts = _LIST_ITEM.findall(item)
        if len(parts) < 3:
            continue
        anchor = _ANCHOR.search(parts[1])
        if not anchor:
            continue
        href, label = anchor.groups()
        name = html_module.unescape(label.split(" (")[0]).strip()
        playbill_id = href.rstrip("/").rsplit("/", 1)[-1]
        role_text = _text(parts[2])
        roles = tuple(line for line in role_text.splitlines() if line and not _DAY.match(line))
        note = _text(parts[3]) if len(parts) > 3 else ""
        lines.append(
            CreditLine(
                name=name,
                playbill_id=playbill_id,
                roles=roles,
                note=note.splitlines()[0] if note else None,
            )
        )
    return lines


def parse_person_list(page: str) -> Credits:
    """Parse the four credit groups from a Playbill person-list page."""
    headings = list(_HEADING.finditer(page))
    groups: dict[str, CreditLine] = {}
    buckets: dict[str, list[CreditLine]] = {
        "cast": [],
        "replacements": [],
        "understudies": [],
        "music": [],
        "production": [],
    }
    for index, heading in enumerate(headings):
        label = _text(heading.group(1)).lower()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(page)
        block = page[heading.end() : end]
        if "replacement" in label and "cast" in label:
            bucket = "replacements"
        elif "standby" in label or "understud" in label:
            bucket = "understudies"
        elif "music" in label:
            bucket = "music"
        elif "production" in label or "team" in label:
            bucket = "production"
        elif "cast" in label:
            bucket = "cast"
        else:
            continue
        for line in _entries(block):
            identity = (line.playbill_id, line.roles)
            if identity in groups:
                continue
            groups[identity] = line
            buckets[bucket].append(line)
    return Credits(
        cast=tuple(buckets["cast"]),
        replacements=tuple(buckets["replacements"]),
        understudies=tuple(buckets["understudies"]),
        music=tuple(buckets["music"]),
        production=tuple(buckets["production"]),
    )


def _fetch(url: str, attempts: int = 5) -> str:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
    )
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    payload = gzip.decompress(payload)
                return payload.decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise
            if exc.code != 429 and exc.code < 500:
                raise
            delay = float(exc.headers.get("Retry-After") or 0) or min(2**attempt, 30)
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError):
            time.sleep(min(2**attempt, 30))
    raise OSError(f"could not fetch {url}")


# Playbill prints composers as "Music", which the role classifier reads as an
# unclassified bucket, so page labels are mapped to the corpus vocabulary.
_CANONICAL = {
    "music": "Composer",
    "music and lyrics": "Composer and Lyricist",
    "lyrics": "Lyricist",
    "lyrics and music": "Composer and Lyricist",
    "songs": "Composer",
    "book": "Book Writer",
    "book adaptation": "Book Writer",
    "libretto": "Librettist",
    "play adaptation": "Adapter",
    "adaptation": "Adapter",
    "original story": "Source Material",
}


def parse_page_credits(page: str) -> Credits:
    """Top-line credits printed on a production page that has no person list."""
    from .roles import department

    rows: list[CreditLine] = []
    seen: set[tuple[str, str]] = set()
    for match in _PAGE_CREDIT.finditer(page):
        label = _text(match.group("label")).rstrip(":").strip()
        name = _text(match.group("name")).strip()
        if not label or not name or _NON_CREDIT.search(label):
            continue
        role = _CANONICAL.get(label.lower(), label)
        if department(role) not in {"direction", "design", "music", "production"}:
            continue
        key = (role.lower(), name.lower())
        if key in seen:
            continue
        seen.add(key)
        rows.append(CreditLine(name=name, playbill_id="", roles=(role,)))
    return Credits(cast=(), replacements=(), understudies=(), music=(), production=tuple(rows))


def fetch_credits(
    entry: ShowEntry, cache_dir: Path, show_id: str, refresh: bool = False
) -> Credits:
    """Download and parse a production's full credit history, using the on-disk cache."""
    path = cache_path(cache_dir, show_id)
    if path.is_file() and not refresh:
        payload = json.loads(gzip.decompress(path.read_bytes()))
        return Credits(
            cast=tuple(CreditLine(**line) for line in payload["cast"]),
            replacements=tuple(CreditLine(**line) for line in payload.get("replacements", [])),
            understudies=tuple(CreditLine(**line) for line in payload["understudies"]),
            music=tuple(CreditLine(**line) for line in payload["music"]),
            production=tuple(CreditLine(**line) for line in payload["production"]),
        )
    page = _fetch(f"{SITE}/{entry.uri}")
    match = _PERSON_LIST.search(page)
    if not match:
        # No full run history on this production page, but it may still print
        # the writing and design credits, which is what the gap productions lack.
        credits = parse_page_credits(page)
        payload = {
            group: [line.__dict__ for line in getattr(credits, group)]
            for group in ("cast", "replacements", "understudies", "music", "production")
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps(payload).encode()))
        return credits
    uuid = match.group(1)
    # "op" carries the original cast plus every replacement, while "cp" only
    # lists whoever is currently in the show. Reproducible production history
    # needs the former for every run.
    listing = _fetch(f"{SITE}/personlistpage/person-list?production={uuid}&type=op")
    credits = parse_person_list(listing)
    payload = {
        group: [line.__dict__ for line in getattr(credits, group)]
        for group in ("cast", "replacements", "understudies", "music", "production")
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(payload).encode()))
    return credits


def cached_credits(cache_dir: Path, show_id: str) -> Credits | None:
    path = cache_path(cache_dir, show_id)
    if not path.is_file():
        return None
    payload = json.loads(gzip.decompress(path.read_bytes()))
    return Credits(
        cast=tuple(CreditLine(**line) for line in payload["cast"]),
        replacements=tuple(CreditLine(**line) for line in payload.get("replacements", [])),
        understudies=tuple(CreditLine(**line) for line in payload["understudies"]),
        music=tuple(CreditLine(**line) for line in payload["music"]),
        production=tuple(CreditLine(**line) for line in payload["production"]),
    )


def save_entries(entries: dict[str, ShowEntry], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        show_id: {
            "title": entry.title,
            "uri": entry.uri,
            "openDate": entry.open_date.isoformat() if entry.open_date else None,
            "closeDate": entry.close_date.isoformat() if entry.close_date else None,
            "previewDate": entry.preview_date.isoformat() if entry.preview_date else None,
            "venueName": entry.venue,
            "showCategories": list(entry.categories),
            "notes": entry.notes,
        }
        for show_id, entry in entries.items()
    }
    path.write_text(json.dumps(payload))


def load_entries(path: Path) -> dict[str, ShowEntry]:
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text())
    return {
        show_id: ShowEntry(
            title=row["title"],
            uri=row["uri"],
            open_date=_date(row.get("openDate")),
            close_date=_date(row.get("closeDate")),
            preview_date=_date(row.get("previewDate")),
            venue=row.get("venueName", ""),
            categories=tuple(row.get("showCategories") or ()),
            notes=row.get("notes", ""),
        )
        for show_id, row in payload.items()
    }


def person_key(name: str) -> str:
    """Normalised key used to match a printed name to a person record."""
    return _key(name)


def person_index(people: dict[str, Person]) -> dict[str, str]:
    """Map normalised names to person ids once for a whole generate run."""
    return {_key(person.name): person_id for person_id, person in people.items()}


def fill(
    show: Show,
    credits: Credits,
    people: dict[str, Person],
    by_name: dict[str, str] | None = None,
) -> tuple[list[Credit], list[Person]]:
    """Return new credits and new people for a show without mutating inputs."""
    if by_name is None:
        by_name = person_index(people)
    new_people: list[Person] = []
    new_credits: list[Credit] = []

    def person_for(line: CreditLine) -> str:
        key = _key(line.name)
        existing = by_name.get(key)
        if existing:
            return existing
        person_id = f"pbp-{key[:60]}"
        if person_id not in people and not any(p.id == person_id for p in new_people):
            new_people.append(Person(id=person_id, name=line.name, url=""))
        by_name[key] = person_id
        return person_id

    def add(person_id: str, role: str, character: str | None = None) -> None:
        role_key = role.lower()
        if any(
            c.person_id == person_id
            and c.role.lower() == role_key
            and c.character == character
            for c in show.credits
        ) or any(
            c.person_id == person_id and c.role.lower() == role_key and c.character == character
            for c in new_credits
        ):
            return
        new_credits.append(Credit(person_id, role, character))

    for line in credits.cast:
        add(person_for(line), "Performer", "; ".join(line.roles) or None)
    for line in credits.replacements:
        add(person_for(line), "Replacement Performer", "; ".join(line.roles) or None)
    for line in credits.understudies:
        add(person_for(line), "Understudy/Swing", "; ".join(line.roles) or None)
    for line in credits.music:
        for role in line.roles or ("Musician",):
            add(person_for(line), role)
    for line in credits.production:
        for role in line.roles or ("Production Staff",):
            add(person_for(line), role)
    return new_credits, new_people


_NEW_YORK = {"new york", "new york city", "nyc", "manhattan"}


def theatre_for(name: str, theatres: dict[str, Theatre]) -> Theatre:
    key = _key(name)
    for theatre in theatres.values():
        if _key(theatre.name) == key and theatre.city.strip().lower() in _NEW_YORK:
            return theatre
    theatre_id = f"pb-theatre-{key[:40]}"
    existing = theatres.get(theatre_id)
    if existing:
        return existing
    theatre = Theatre(id=theatre_id, name=name, city="New York", address="", capacity=None)
    theatres[theatre.id] = theatre
    return theatre


def _placeholder(value: date) -> bool:
    """Playbill uses January 1 as an unknown date on some archival records."""
    return value.month == 1 and value.day == 1


def apply(
    show: Show,
    entry: ShowEntry,
    theatres: dict[str, Theatre],
) -> bool:
    """Attach Playbill dates, venue and counts to a show; returns True on change."""
    changed = False
    if entry.open_date and not show.opening_date and not show.never_opened:
        show.opening_date = entry.open_date
        changed = True
    opening = show.opening_date or entry.open_date
    if (
        entry.close_date
        and not show.closing_date
        and opening
        and entry.close_date > opening
        and not _placeholder(entry.close_date)
    ):
        show.closing_date = entry.close_date
        changed = True
    if (
        entry.preview_date
        and not show.preview_date
        and (not opening or entry.preview_date <= opening)
        and not _placeholder(entry.preview_date)
    ):
        show.preview_date = entry.preview_date
        changed = True
    if entry.venue:
        theatre = theatre_for(entry.venue, theatres)
        if show.theatre_id != theatre.id or show.theatre_name != theatre.name:
            show.theatre_id = theatre.id
            show.theatre_name = theatre.name
            changed = True
    performances = _int(_NOTES_PERFS.search(entry.notes).group(1)) if _NOTES_PERFS.search(entry.notes) else None
    previews = _int(_NOTES_PREVIEWS.search(entry.notes).group(1)) if _NOTES_PREVIEWS.search(entry.notes) else None
    if performances and not show.performances:
        show.performances = performances
        changed = True
    if previews and not show.previews:
        show.previews = previews
        changed = True
    return changed
