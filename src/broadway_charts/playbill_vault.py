"""Credits from archived Playbill Vault production pages.

Playbill's current site serves credits from a person-list endpoint that some
old productions never had. The Vault (retired in 2016) rendered the same
credits as structured HTML: one ``li.person`` per credit with ``div.name`` and
``div.role``, grouped under headings such as "Opening Night Cast" and "Opening
Night Production Credits". The Wayback Machine archived a subset of those
pages, which is the only remaining way to read them.

The page is parsed into rows, and rows are kept apart by section so the caller
can decide which buckets a production is missing. Matching is deliberately
strict: a page only belongs to a production when the title and the theatre from
its URL both agree, because revivals share titles and the archive holds pages
for productions the local corpus dates differently.
"""

from __future__ import annotations

import gzip
import html
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .obd import Person, Show
from .playbill_shows import CreditLine, Credits, person_index

PERSON = re.compile(r'<li class="person[^"]*">(.*?)</li>', re.S)
HEAD = re.compile(r"<h[1-3][^>]*>(.*?)</h[1-3]>", re.S)
NAME = re.compile(r'<div class="name">(.*?)</div>', re.S)
ROLE = re.compile(r'<div class="role">(.*?)</div>', re.S)
PERSON_LINK = re.compile(r'/Person/Detail/(\d+)/')
TAG = re.compile(r"<[^>]+>")

CAST = "Opening Night Cast"
REPLACEMENTS = "Replacements"
PRODUCTION = "Opening Night Production Credits"
MUSIC = "Opening Night Music Credits"
UNDERSTUDY_SUFFIX = re.compile(r"\s*\(understudy\)\s*$", re.I)


@dataclass(frozen=True)
class Row:
    name: str
    role: str
    section: str
    person_id: str | None


@dataclass(frozen=True)
class Page:
    slug: str
    title: str
    theatre: str
    rows: tuple[Row, ...]
    url: str = ""
    opening: date | None = None

    @property
    def cast(self) -> tuple[Row, ...]:
        return tuple(r for r in self.rows if r.section == CAST)

    @property
    def replacements(self) -> tuple[Row, ...]:
        return tuple(r for r in self.rows if r.section == REPLACEMENTS)

    @property
    def understudies(self) -> tuple[Row, ...]:
        return tuple(
            r
            for r in self.rows
            if "understud" in r.role.lower() or "understud" in r.section.lower()
        )

    @property
    def production(self) -> tuple[Row, ...]:
        return tuple(
            r for r in self.rows if r.section in (PRODUCTION, MUSIC)
        )


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", fragment))).strip()


def parse(html_text: str, slug: str = "") -> Page:
    """Parse a Vault cast page into sectioned credit rows."""
    title, theatre = split_slug(slug)
    rows: list[Row] = []
    section = ""
    events: list[tuple[int, str, str]] = []
    for match in HEAD.finditer(html_text):
        label = _text(match.group(1))
        events.append((match.start(), "head", label))
    for match in PERSON.finditer(html_text):
        events.append((match.start(), "person", match.group(1)))
    events.sort()
    for _, kind, payload in events:
        if kind == "head":
            label = payload
            if ":" in label:  # "Dracula: Opening Night Cast"
                label = label.split(":", 1)[1].strip()
            section = label
            continue
        name_match = NAME.search(payload)
        role_match = ROLE.search(payload)
        if not name_match or not role_match:
            continue
        name = _text(name_match.group(1))
        role = _text(role_match.group(1))
        if not name or not role:
            continue
        link = PERSON_LINK.search(payload)
        rows.append(
            Row(
                name=name,
                role=role,
                section=section,
                person_id=link.group(1) if link else None,
            )
        )
    return Page(slug=slug, title=title, theatre=theatre, rows=tuple(rows))


def split_slug(slug: str) -> tuple[str, str]:
    """Split "Dracula-at-Martin-Beck-Theatre" into title and theatre."""
    match = re.match(r"(.+?)-at-(.+)$", slug)
    if not match:
        return slug.replace("-", " "), ""
    return match.group(1).replace("-", " "), match.group(2).replace("-", " ")


def key(text: str) -> str:
    """Normalize a title or theatre name for comparison."""
    text = text.lower().replace("&", " and ")
    text = re.sub(r"\btheatre\b", "theater", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


OPENING_DATE = re.compile(
    r"Opening Date:\s*</strong>\s*<span>([^<]+)</span>", re.I
)


def show_opening(html_text: str) -> date | None:
    """Read the production's opening date from a Vault Show/Detail page."""
    match = OPENING_DATE.search(html_text)
    if not match:
        return None
    text = html.unescape(match.group(1)).strip()
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def matches(show: Show, page: Page) -> bool:
    """True when the archived page is this production, not a namesake.

    Revivals share both the title and the theatre, so when the archive page
    carries a printed opening date that date decides: the local production must
    open within 120 days of it. A production with no local opening date cannot
    be verified and is skipped rather than guessed.
    """
    if not page.title or key(page.title) != key(show.title):
        return False
    if not page.theatre or not show.theatre_name:
        return False
    if key(page.theatre) != key(show.theatre_name):
        return False
    if page.opening is not None:
        if show.opening_date is None:
            return False
        return abs((page.opening - show.opening_date).days) <= 120
    return True


def normalize_name(text: str) -> str:
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z ]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def overlap(show: Show, page: Page, people: dict[str, Person]) -> float:
    """Share of the page's cast that the local production also credits.

    Revivals of the same title at the same theatre are common, and the Vault
    page itself only sometimes prints an opening date. Agreeing cast is the
    cheapest independent check that the page is this production.
    """
    rows = tuple(r for r in page.cast if "understud" not in r.role.lower())
    if not rows:
        return 0.0
    names = {
        normalize_name(people[credit.person_id].name)
        for credit in show.credits
        if credit.person_id in people
    }
    hits = sum(1 for row in rows if normalize_name(row.name) in names)
    return hits / len(rows)


def _roles(row: Row) -> tuple[str, ...]:
    return (row.role,) if row.role else ()


def to_credits(page: Page) -> Credits:
    """Split the page into the buckets playbill_shows.fill understands."""
    cast = tuple(
        CreditLine(name=r.name, playbill_id=r.person_id or "", roles=_roles(r))
        for r in page.cast
        if "understud" not in r.role.lower()
    )
    replacements = tuple(
        CreditLine(name=r.name, playbill_id=r.person_id or "", roles=_roles(r))
        for r in page.replacements
        if "understud" not in r.role.lower()
    )
    understudies = tuple(
        CreditLine(
            name=r.name,
            playbill_id=r.person_id or "",
            roles=(UNDERSTUDY_SUFFIX.sub("", r.role).strip() or "Understudy",),
        )
        for r in page.rows
        if "understud" in r.role.lower()
    )
    production = tuple(
        CreditLine(name=r.name, playbill_id=r.person_id or "", roles=_roles(r))
        for r in page.production
    )
    return Credits(
        cast=cast,
        replacements=replacements,
        understudies=understudies,
        music=(),
        production=production,
    )


def cache_path(cache_dir: Path, vault_id: str) -> Path:
    return Path(cache_dir) / f"{vault_id}.json.gz"


def save(page: Page, cache_dir: Path, vault_id: str) -> Path:
    path = cache_path(cache_dir, vault_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "slug": page.slug,
        "title": page.title,
        "theatre": page.theatre,
        "url": page.url,
        "opening": page.opening.isoformat() if page.opening else None,
        "rows": [
            {"name": r.name, "role": r.role, "section": r.section, "person_id": r.person_id}
            for r in page.rows
        ],
    }
    path.write_bytes(gzip.compress(json.dumps(payload).encode("utf-8")))
    return path


def load(path: Path) -> Page:
    payload = json.loads(gzip.decompress(Path(path).read_bytes()))
    return Page(
        slug=payload["slug"],
        title=payload["title"],
        theatre=payload["theatre"],
        rows=tuple(Row(**row) for row in payload["rows"]),
        url=payload.get("url", ""),
        opening=date.fromisoformat(payload["opening"]) if payload.get("opening") else None,
    )


def cached(cache_dir: Path, vault_id: str) -> Page | None:
    path = cache_path(cache_dir, vault_id)
    return load(path) if path.is_file() else None


def fill(
    show: Show,
    page: Page,
    people: dict[str, Person],
    by_name: dict[str, str] | None = None,
) -> tuple[list, list[Person]]:
    """Add only the buckets the production is missing.

    Playbill's live site is the primary credit source, so a page never argues
    with a category that is already populated: cast is added only to shows with
    no cast, understudies only to shows with none, and production rows only for
    departments the show has no credit in yet.
    """
    from .playbill_shows import fill as fill_credits
    from .roles import department

    if by_name is None:
        by_name = person_index(people)
    credits = to_credits(page)
    have = {department(c.role) for c in show.credits}
    cast = credits.cast if "cast" not in have else ()
    under = credits.understudies if "understudies" not in have else ()
    # The Vault duplicates what Playbill's live site already supplies for
    # direction, design, music and producers. Its unique value for old
    # productions is the stage-management and crew block, so only crew rows are
    # taken and only when the production has no crew credit at all.
    production = (
        tuple(
            line
            for line in credits.production
            if any(department(role) == "crew" for role in line.roles)
        )
        if "crew" not in have
        else ()
    )
    if not (cast or under or production):
        return [], []
    return fill_credits(
        show,
        Credits(cast=cast, replacements=(), understudies=under, music=(), production=production),
        people,
        by_name,
    )
