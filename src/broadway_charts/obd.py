"""Reader for the Open Broadway Data CSV export.

The export is a normalised, IBDB-derived snapshot: one row per production, plus
person, role, theatre and credit-link tables. It is unlicensed, so every value
read here is tagged with its source in the rendered files and treated as a seed
rather than an authority (see docs/SOURCES.md).
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import unquote

REQUIRED_FILES = ("shows.csv", "person.csv", "role.csv", "theatres.csv", "shows_roles_link.csv")

# The seed's person row 80 is a malformed organisation record ("Ltd. 101
# Productions ...") whose URL is empty. It leaks into thousands of credits as a
# performer, producer and theatre owner, so it is dropped at load time.
CORRUPT_PERSON_IDS = frozenset({"80"})

_APOSTROPHE_START = re.compile(r"(^|[\s'-])([a-z])")


@dataclass(frozen=True)
class Theatre:
    id: str
    name: str
    city: str
    address: str
    capacity: int | None


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    url: str


@dataclass(frozen=True)
class Credit:
    person_id: str
    role: str
    character: str


@dataclass(frozen=True)
class GuestAppearance:
    """A documented limited appearance, never part of the principal company."""

    name: str
    role: str
    person_id: str | None = None
    character: str | None = None
    start: date | None = None
    end: date | None = None
    note: str | None = None
    source: str | None = None


@dataclass
class Show:
    id: str
    title: str
    opening_date: date | None
    closing_date: date | None
    preview_date: date | None
    theatre_id: str
    theatre_name: str
    show_type: str
    production_type: str
    revival: bool
    performances: int | None
    intermissions: int | None
    run_minutes: int | None
    never_opened: bool
    pre_broadway: bool
    other_titles: str
    credits: tuple[Credit, ...] = ()
    guests: tuple[GuestAppearance, ...] = ()
    discovered: bool = False
    # Run window reported by a box-office series, used only to match weeks when
    # the opening date is unknown (discovered runs).
    box_start: date | None = None
    box_end: date | None = None
    previews: int | None = None
    returning: bool = False

    @property
    def opening_year(self) -> int | None:
        return self.opening_date.year if self.opening_date else None

    @property
    def status(self) -> str:
        if self.never_opened:
            return "never-opened"
        return "closed" if self.closing_date else "open-ended"


@dataclass(frozen=True)
class Dataset:
    shows: dict[str, Show]
    people: dict[str, Person]
    theatres: dict[str, Theatre]

    @classmethod
    def load(cls, directory: Path) -> Dataset:
        missing = [name for name in REQUIRED_FILES if not (directory / name).is_file()]
        if missing:
            raise FileNotFoundError(
                f"{directory} is missing {', '.join(missing)}. "
                "Run `python scripts/fetch_sources.py` first."
            )

        roles = {
            row["id"]: row["name"]
            for row in _rows(directory / "role.csv")
        }
        people = {
            row["id"]: Person(id=row["id"], name=display_name(row), url=row["url"])
            for row in _rows(directory / "person.csv")
        }
        theatres = {
            row["id"]: Theatre(
                id=row["id"],
                name=row["name"],
                city=row["address_locality"],
                address=row["street_address"],
                capacity=_to_int(row["capacity"]),
            )
            for row in _rows(directory / "theatres.csv")
        }

        credits: dict[str, list[Credit]] = {}
        for row in _rows(directory / "shows_roles_link.csv"):
            role_name = roles.get(row["role_id"], "").strip().lower()
            credits.setdefault(row["show_id"], []).append(
                Credit(
                    person_id=row["person_id"],
                    role=role_name,
                    character=row["extra_data"].strip(),
                )
            )

        people.pop("80", None)

        shows: dict[str, Show] = {}
        for row in _rows(directory / "shows.csv"):
            shows[row["id"]] = Show(
                id=row["id"],
                title=row["title"].strip(),
                opening_date=_to_date(row["opening_date"]),
                closing_date=_to_date(row["closing_date"]),
                preview_date=_to_date(row["previews_date"]),
                theatre_id=row["theatre_id"],
                theatre_name=row["theatre_name"].strip(),
                show_type=row["show_type_simple"].strip() or row["show_type"].strip(),
                production_type=row["production_type_simple"].strip(),
                revival=row["revival"] == "1",
                performances=_to_int(row["n_performances"]),
                intermissions=_to_int(row["intermissions"]),
                run_minutes=_to_int(row["run_time"]),
                never_opened=row["show_never_opened"] == "1",
                pre_broadway=row["pre_broadway"] == "1",
                other_titles=row["other_titles"].strip(),
                credits=dedupe_credits(credits.get(row["id"], ())),
            )

        return cls(shows=shows, people=people, theatres=theatres)


def dedupe_credits(credits: Iterable[Credit]) -> tuple[Credit, ...]:
    """Drop corrupt seed rows and exact duplicates, preserving source order."""
    seen: set[tuple[str, str, str]] = set()
    kept: list[Credit] = []
    for credit in credits:
        if credit.person_id in CORRUPT_PERSON_IDS:
            continue
        key = (credit.person_id, credit.role, credit.character)
        if key in seen:
            continue
        seen.add(key)
        kept.append(credit)
    return tuple(kept)


def display_name(row: dict[str, str]) -> str:
    """Recover the source's capitalisation from the person URL when possible."""
    first = row["f_name"].strip()
    middle = row["m_name"].strip()
    last = row["l_name"].strip()
    nickname = row["name_nickname"].strip()
    suffix = row["name_suffix"].strip()

    parts = [part for part in (first, middle, last) if part]
    if not parts and nickname:
        parts = [nickname]
    if not parts:
        return "Unknown"

    candidate = " ".join(parts)
    url_name = _name_from_url(row["url"])
    if url_name and _alnum(url_name) == _alnum(candidate):
        candidate = url_name
    else:
        candidate = _APOSTROPHE_START.sub(lambda m: m.group(1) + m.group(2).upper(), candidate)

    if nickname and nickname.lower() not in candidate.lower():
        candidate = f'"{nickname}" {candidate}'
    if suffix and suffix.lower() not in candidate.lower():
        candidate = f"{candidate} {suffix}"
    return candidate


def _name_from_url(url: str) -> str:
    path = unquote(url).strip("/")
    if not path:
        return ""
    last = path.rsplit("/", 1)[-1]
    return last.replace("-", " ").replace('"', "").strip()


def _alnum(value: str) -> str:
    normalised = unicodedata.normalize("NFKD", value).casefold()
    return "".join(ch for ch in normalised if ch.isalnum())


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle, delimiter=";"))


def _to_date(value: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value.split()[0])
    except ValueError:
        return None


def _to_int(value: str) -> int | None:
    value = value.strip()
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None
