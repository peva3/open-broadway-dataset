"""Credits from archived IBDB production pages.

IBDB still prints the fullest opening-night credits of any public source: the
production staff block carries general managers, press representatives, casting
and advertising alongside direction and design, and modern productions also get
a complete orchestra roster and an understudy list. The live site is behind
Cloudflare, but the Wayback Machine holds a page for most productions.

Two generations of markup are archived. The classic site (roughly 2018-2022)
uses ``id="ProductionStuff_<n>"`` with one ``div.col.s12`` per credit row; the
modern site uses ``id="ProductionStaff"`` and table rows. Both print the same
text grammar ("Directed by <a>Name</a>; Lyrics by <a>Name</a>"), so the parser
reads the de-tagged segments rather than the markup.

Matching is strict. IBDB ids are not stored in the seed, so a page is located by
title slug and belongs to a production only when the printed opening date is
within 120 days of the local date (or, with an identical theatre, within 800
days for runs the archive dates from a different engagement).
"""

from __future__ import annotations

import gzip
import html
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .obd import Credit, Person, Show
from .playbill_shows import person_index, person_key
from .roles import department

SOURCE = "ibdb-wayback"
STAMP = "2019"
CDX_URL = (
    "http://web.archive.org/cdx/search/cdx"
    "?url=ibdb.com/broadway-production/*&output=json&collapse=urlkey"
    "&fl=original,statuscode&filter=statuscode:200"
)
URL_PATTERN = re.compile(r"ibdb\.com(:80)?/broadway-production/([^/?#]+?)-(\d+)/?$")
SECTION = re.compile(
    r'id="(ProductionStuff|ProductionStaff|OpeningNightCast|Replacements)(?:_\d+)?"'
)
ANCHOR = re.compile(r'<a[^>]*href="(/broadway-cast-staff/[^"]+)"[^>]*>(.*?)</a>', re.S)
TAG = re.compile(r"<[^>]+>")
CAST_ROW = re.compile(
    r'<div class="row mobile-a-align[^"]*">(.*?)</div>\s*</div>\s*</div>', re.S
)
CAST_TABLE_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
UNDER = re.compile(
    r"(Understudies|Standby|Swings?|Covers?)\s*:\s*(.*?)(?:</div>|</td>|$)", re.S | re.I
)
UNDER_ANCHOR = re.compile(r"<a[^>]*>(.*?)</a>\s*(?:\(([^)]*)\))?", re.S)
DATE_RANGE = re.compile(
    r"[A-Z][a-z]{2} \d{1,2}, \d{4}\s*(?:-\s*(?:[A-Z][a-z]{2} \d{1,2}, \d{4}|Present|Current))?",
    re.I,
)
OPENING_TXT = re.compile(r"Opening Date:?\s*([A-Z][a-z]{2} \d{1,2}, \d{4})")
THEATRE_TXT = re.compile(
    r"\b([A-Z][^(){}\n]{2,60}?(?:Theatre|Theater|Garden|Opera House|Music Hall|Hall|"
    r"Playhouse|Auditorium))\b"
)

# Labels the block prints as verb phrases become the noun the renderer expects.
_VERBS = {
    "directed": "Director",
    "staged": "Director",
    "choreographed": "Choreographer",
    "produced": "Producer",
    "written": "Writer",
    "book": "Book Writer",
    "composed": "Composer",
    "conducted": "Conductor",
    "arranged": "Arranger",
    "adapted": "Adapter",
    "translated": "Translator",
    "designed": "Designer",
    "music": "Composer",
    "lyrics": "Lyricist",
    "scenic design": "Scenic Designer",
    "costume design": "Costume Designer",
    "lighting design": "Lighting Designer",
    "sound design": "Sound Designer",
    "projection design": "Projection Designer",
    "hair design": "Hair Designer",
    "wig design": "Wig Designer",
    "make-up design": "Make-up Designer",
    "makeup design": "Make-up Designer",
    "musical direction": "Musical Director",
    "musical staging": "Musical Staging",
    "orchestrated": "Orchestrator",
    "music orchestrated": "Orchestrator",
    "hair and wig design": "Hair and Wig Designer",
}
_ABBREVIATIONS = (
    (r"\bmgr\.?\b", "Manager"),
    (r"\basst\.?\b", "Assistant"),
    (r"\bco\.\b", "Company"),
    (r"\bdir\.\b", "Director"),
    (r"\belec\.?\b", "Electrician"),
    (r"\btech\.?\b", "Technical"),
    (r"\bsupv\.?\b", "Supervisor"),
    (r"\bdept\.?\b", "Department"),
)
# The block describes the venue, not the production.
_VENUE_LABELS = ("theatre owned", "theater owned", "operated by", "theatre operator")
_DEPARTMENTS = {"production", "crew", "music", "writing", "direction", "design", "orchestra"}


@dataclass(frozen=True)
class Row:
    name: str
    role: str
    character: str | None = None


@dataclass(frozen=True)
class Page:
    ibdb_id: str
    url: str
    opening: date | None
    theatre: str
    staff: tuple[Row, ...] = ()
    cast: tuple[Row, ...] = ()
    understudies: tuple[Row, ...] = ()


def slug(title: str) -> str:
    """IBDB's URL slug for a production title."""
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    text = text.replace("'", "").replace("\u2019", "").replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def key(text: str) -> str:
    """Normalize a title, name or theatre for comparison."""
    text = text.lower().replace("&", " and ")
    text = re.sub(r"\btheatre\b", "theater", text)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text)).strip()


def text_of(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub("", fragment))).strip()


def canon(label: str) -> str:
    """Turn an IBDB credit label into the role name stored in the corpus."""
    text = re.sub(r"\([^)]*\)", " ", label)
    text = re.sub(r"\s+", " ", text).strip(" ;,:.-")
    for pattern, replacement in _ABBREVIATIONS:
        text = re.sub(pattern, replacement, text, flags=re.I)
    lowered = re.sub(r"\s+", " ", text.lower()).strip()
    lowered = re.sub(r"\s+by$", "", lowered)
    if lowered in _VERBS:
        return _VERBS[lowered]
    return text


def is_venue(label: str) -> bool:
    lowered = label.lower()
    return any(marker in lowered for marker in _VENUE_LABELS)


def sections(body: str) -> dict[str, str]:
    """Slice the page into its credit tabs, keeping the first copy only."""
    found = [(match.group(1), match.start()) for match in SECTION.finditer(body)]
    out: dict[str, str] = {}
    for index, (name, position) in enumerate(found):
        stop = found[index + 1][1] if index + 1 < len(found) else len(body)
        out.setdefault(name, body[position:stop])
    return out


def staff_segments(block: str) -> list[str]:
    """Split a credit block into one segment per printed label.

    Rows are separated by the ``div.col.s12`` (classic) or ``tr`` (modern)
    boundary; labels within one row are separated by semicolons. Parenthesised
    semicolons (organisation officers) stay inside the segment.
    """
    prepared = block.replace('<div class="col s12">', ";;")
    prepared = re.sub(r"<tr[ >]", lambda match: ";;" + match.group(0), prepared)
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    in_tag = False
    for char in prepared:
        if char == "<":
            in_tag = True
        elif char == ">":
            in_tag = False
        if not in_tag:
            if char == "(":
                depth += 1
            elif char == ")":
                depth = max(0, depth - 1)
            if char == ";" and depth == 0:
                parts.append("".join(current))
                current = []
                continue
        current.append(char)
    parts.append("".join(current))
    return [part for part in parts if part.strip()]


def staff_rows(body: str) -> tuple[Row, ...]:
    block = sections(body).get("ProductionStuff") or sections(body).get("ProductionStaff") or ""
    rows: list[Row] = []
    seen: set[tuple[str, str]] = set()
    for segment in staff_segments(block):
        names = [text_of(anchor[1]) for anchor in ANCHOR.findall(segment)]
        if not names:
            continue
        first = segment.find("<a ")
        label = text_of(segment[:first] if first != -1 else segment)
        if label.startswith('id="'):
            label = label.split(">", 1)[-1]
        label = re.sub(r"^(?:and|,)\s+", "", label).strip(" ;,:")
        if not label or is_venue(label):
            continue
        role = canon(label)
        if not role or department(role) not in _DEPARTMENTS:
            continue
        for name in names:
            marker = (role, name)
            if name and marker not in seen:
                seen.add(marker)
                rows.append(Row(name=name, role=role))
    return tuple(rows)


def clean_character(text: str) -> str | None:
    value = DATE_RANGE.sub(" ", text)
    value = re.sub(r"\s*/\s*", " / ", re.sub(r"\s+", " ", value)).strip(" /;,-")
    return value or None


def cast_rows(body: str) -> tuple[Row, ...]:
    block = sections(body).get("OpeningNightCast", "")
    chunks = re.split(r'<div class="row mobile-a-align[^"]*">', block)[1:]
    if chunks:
        # A mobile cast row ends where the next plain row (divider, standby or
        # understudy line) starts; without this cut the last row swallows them.
        chunks = [chunk.split('<div class="row"', 1)[0] for chunk in chunks]
    else:
        chunks = CAST_TABLE_ROW.findall(block)
    rows: list[Row] = []
    seen: set[tuple[str, str]] = set()
    for chunk in chunks:
        anchors = ANCHOR.findall(chunk)
        if not anchors:
            continue
        name = text_of(anchors[0][1])
        rest = text_of(ANCHOR.sub("\n", chunk))
        parts = [part.strip() for part in rest.split("\n") if part.strip()]
        character = clean_character(" / ".join(parts))
        if not name or not character:
            continue
        marker = (name, character)
        if marker not in seen:
            seen.add(marker)
            rows.append(Row(name=name, role="Performer", character=character))
    return tuple(rows)


def understudy_rows(body: str) -> tuple[Row, ...]:
    blocks = sections(body)
    block = blocks.get("OpeningNightCast", "") + blocks.get("Replacements", "")
    rows: list[Row] = []
    seen: set[str] = set()
    for match in UNDER.finditer(block):
        for anchor in UNDER_ANCHOR.findall(match.group(2)):
            name = text_of(anchor[0])
            character = clean_character(text_of(anchor[1])) if anchor[1] else None
            if name and name not in seen:
                seen.add(name)
                rows.append(Row(name=name, role="Understudy/Swing", character=character))
    return tuple(rows)


def page_opening(body: str) -> date | None:
    match = OPENING_TXT.search(text_of(body))
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%b %d, %Y").date()
    except ValueError:
        return None


def page_theatre(body: str) -> str:
    position = body.find('id="venues"')
    if position != -1:
        segment = body[position:position + 2000]
        for pattern in (r'href="/theatre/[^"]*"[^>]*>(.*?)</a>', r'<a[^>]*>(.*?)</a>'):
            anchor = re.search(pattern, segment, re.S)
            if anchor:
                name = text_of(anchor.group(1))
                if name:
                    return name
        heading = re.search(r"<h3[^>]*>(.*?)</h3>", segment, re.S)
        if heading:
            name = text_of(heading.group(1))
            if name:
                return name
    for match in re.finditer(r"<h3[^>]*>(.*?)</h3>", body, re.S):
        label = text_of(match.group(1))
        if re.search(r"\(\w{3} \d{1,2}, \d{4}", label):
            return re.sub(r"\(.*?\)", "", label).strip(" ,")
    return ""


def parse(body: str, ibdb_id: str, url: str) -> Page:
    return Page(
        ibdb_id=ibdb_id,
        url=url,
        opening=page_opening(body),
        theatre=page_theatre(body),
        staff=staff_rows(body),
        cast=cast_rows(body),
        understudies=understudy_rows(body),
    )


def matches(show: Show, page: Page) -> bool:
    """True when the archived page is this production, not a namesake revival."""
    if page.opening is None:
        return False
    if show.opening_date is None:
        return False
    gap = abs((page.opening - show.opening_date).days)
    if gap <= 3:
        # The same opening date is decisive on its own: venues get renamed
        # (National became the Hilton; the Cort became the Friedman) and the
        # seed and IBDB then disagree on the name while describing one run.
        return True
    if not show.theatre_name or not page.theatre:
        return False
    left = key(page.theatre)
    right = key(show.theatre_name)
    # IBDB prints "Circle in the Square Theatre" where the seed has "Circle in
    # the Square", and "Helen Hayes Theatre" where the seed has "Hayes Theatre".
    if left != right and left not in right and right not in left:
        return False
    return gap <= 120 or gap <= 800


_ORG_PARENTHETICAL = re.compile(r"\s*\([^()]*[:;][^()]*\)$")


def _without_org_parenthetical(name: str) -> str:
    """Drop a staff list jammed into an organisation's name.

    IBDB writes "The Shubert Organization (Philip J. Smith: Chairman; Robert E.
    Wankel: President)"; the company is the credit, the officers are not.
    """
    return _ORG_PARENTHETICAL.sub("", name).strip()


def fill(
    show: Show,
    page: Page,
    people: dict[str, Person],
    by_name: dict[str, str] | None = None,
) -> tuple[list[Credit], list[Person]]:
    """Return new credits and new people for a show without mutating inputs."""
    if by_name is None:
        by_name = person_index(people)
    new_people: list[Person] = []
    new_credits: list[Credit] = []

    def person_for(name: str) -> str:
        name = _without_org_parenthetical(name)
        normalized = person_key(name)
        existing = by_name.get(normalized)
        if existing:
            return existing
        person_id = f"ibdbp-{normalized[:60]}"
        if person_id not in people and not any(p.id == person_id for p in new_people):
            new_people.append(Person(id=person_id, name=name, url=""))
        by_name[normalized] = person_id
        return person_id

    def add(name: str, role: str, character: str | None = None) -> None:
        person_id = person_for(name)
        if any(
            credit.person_id == person_id
            and credit.role.lower() == role.lower()
            and credit.character == character
            for credit in (*show.credits, *new_credits)
        ):
            return
        new_credits.append(Credit(person_id, role, character))

    # IBDB and Playbill word characters differently ("Lizzie" vs "Lizzie
    # Curry"), so a second row for a person already in the bucket would render
    # the same performer twice under two spellings.
    def credited(person_id: str, bucket: str) -> bool:
        return any(
            credit.person_id == person_id and department(credit.role) == bucket
            for credit in show.credits
        )

    for row in page.staff:
        add(row.name, row.role)
    for row in page.cast:
        if credited(person_for(row.name), "cast"):
            continue
        add(row.name, row.role, row.character)
    for row in page.understudies:
        if credited(person_for(row.name), "understudies"):
            continue
        add(row.name, row.role, row.character)
    return new_credits, new_people


def load_pages(directory: Path) -> dict[str, Page]:
    """Load parsed pages keyed by the local production id."""
    pages: dict[str, Page] = {}
    for path in sorted(directory.glob("*.json.gz")):
        try:
            payload = json.loads(gzip.decompress(path.read_bytes()))
        except (OSError, ValueError):
            continue
        if not payload.get("matched"):
            continue
        try:
            pages[payload["show_id"]] = Page(
                ibdb_id=payload["ibdb_id"],
                url=payload["url"],
                opening=date.fromisoformat(payload["opening"]),
                theatre=payload["theatre"],
                staff=tuple(Row(*row) for row in payload["staff"]),
                cast=tuple(Row(*row) for row in payload["cast"]),
                understudies=tuple(Row(*row) for row in payload["understudies"]),
            )
        except (KeyError, TypeError, ValueError):
            continue
    return pages


def save_page(directory: Path, show_id: str, page: Page | None) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    if page is None:
        payload: dict = {"show_id": show_id, "matched": False}
    else:
        payload = {
            "show_id": show_id,
            "matched": True,
            "ibdb_id": page.ibdb_id,
            "url": page.url,
            "opening": page.opening.isoformat(),
            "theatre": page.theatre,
            "staff": [[row.name, row.role, row.character] for row in page.staff],
            "cast": [[row.name, row.role, row.character] for row in page.cast],
            "understudies": [
                [row.name, row.role, row.character] for row in page.understudies
            ],
        }
    path = directory / f"{show_id}.json.gz"
    path.write_bytes(gzip.compress(json.dumps(payload, ensure_ascii=False).encode("utf-8")))
