"""Read the front-of-house staff block printed in scanned Broadway Playbills.

The live Playbill pages carry cast, replacements, understudies and production
credits, but never the house staff block (company manager, stage manager,
master carpenter, wardrobe mistress, orchestra personnel manager) that the
printed programme carried. Scanned Playbills on the Internet Archive do print
it, so this module extracts those rows for the productions the corpus still
lists as crew-less.

Rows are printed as ``Name .......... Role`` or ``Role .......... Name`` with
OCR'd dot leaders, sometimes several to a line. A row is kept only when one
cell is a known staff role and the other is a plausible 2-3 word personal name;
anything else is dropped rather than guessed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .obd import Person, Show
from .playbill_shows import CreditLine, Credits
from .playbill_shows import fill as fill_credits

LEADERS = re.compile(r"[.\u2026·\u00b7]{3,}")
ROLES = (
    "General Stage Manager",
    "Production Stage Manager",
    "Assistant Stage Manager",
    "Stage Manager",
    "Company Manager",
    "General Manager",
    "Production Manager",
    "House Manager",
    "Technical Director",
    "Master Carpenter",
    "Master of Properties",
    "Wardrobe Mistress",
    "Wardrobe Master",
    "Press Representative",
    "General Press Representative",
    "Casting Director",
    "Orchestra Personnel Manager",
    "Advertising Representative",
    "Production Assistant",
    "Musical Coordinator",
    "Associate Press Representative",
    "Assistant Treasurer",
    "Treasurer",
    "Superintendent",
    "Master Electrician",
    "Chief of Ushers",
    "Head Usher",
    "Manager",
)
ROLE = re.compile("|".join(re.escape(role) for role in sorted(ROLES, key=len, reverse=True)), re.I)
DROP = re.compile(r"^(?:the|and|inc|co|corp|ltd)$", re.I)


@dataclass(frozen=True)
class Row:
    role: str
    name: str


@dataclass(frozen=True)
class Page:
    identifier: str
    rows: tuple[Row, ...]


def _cells(line: str) -> list[str]:
    return [cell.strip(" .,'\"|!-–—") for cell in LEADERS.split(line) if cell.strip(" .,'\"|!-–—")]


def _name(cell: str) -> str | None:
    words = cell.split()
    while words and DROP.match(words[-1]):
        words.pop()
    if not 2 <= len(words) <= 3:
        return None
    for word in words:
        letters = word.replace(".", "").replace("'", "").replace("-", "")
        if not letters.isalpha() or not word[:1].isupper():
            return None
    if ROLE.search(cell):
        return None
    if len(" ".join(words)) < 5:
        return None
    return " ".join(word.strip(".") for word in words)


def parse(text: str, identifier: str = "") -> Page:
    """Return every staff row the page prints, in printed order."""
    rows: list[Row] = []
    seen: set[tuple[str, str]] = set()
    for raw in text.splitlines():
        line = re.sub(r"\s{2,}", "  ", raw).strip()
        if not LEADERS.search(line):
            continue
        for role_cell, name_cell in _pairs(_cells(line)):
            role = ROLE.search(role_cell)
            name = _name(name_cell)
            if not role or not name:
                continue
            key = (role.group(0).lower(), name.lower())
            if key in seen:
                continue
            seen.add(key)
            rows.append(Row(role=_canonical(role.group(0)), name=name))
    return Page(identifier=identifier, rows=tuple(rows))


def _canonical(role: str) -> str:
    """Return the role as spelled in :data:`ROLES`, whatever case OCR produced."""
    for known in ROLES:
        if known.lower() == role.lower():
            return known
    return role.title()


def _pairs(cells: list[str]):
    """Yield the two readings of a clean two-column row.

    Lines that hold three or more cells put a role and a name in the same cell
    (``Company Manager Philip Mathias``) or fuse two credits together, and the
    reading order cannot be recovered without guessing, so they are skipped.
    """
    if len(cells) != 2:
        return
    left, right = cells
    if ROLE.search(right) and not ROLE.search(left):
        yield right, left
    elif ROLE.search(left) and not ROLE.search(right):
        yield left, right


def fill(show: Show, page: Page, people: dict[str, Person], by_name: dict[str, str] | None = None):
    """Add the scanned staff rows to a production that has no crew credit."""
    if not page.rows or department_of(show) == "crew":
        return [], []
    lines = tuple(CreditLine(name=row.name, playbill_id="", roles=(row.role,)) for row in page.rows)
    if not lines:
        return [], []
    return fill_credits(show, Credits(production=lines), people, by_name)


def department_of(show: Show) -> str | None:
    """Return ``crew`` when the production already credits a crew member."""
    from .roles import department

    for credit in show.credits:
        if department(credit.role) == "crew":
            return "crew"
    return None
