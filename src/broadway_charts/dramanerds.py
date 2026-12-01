"""Fill production facts from the Drama Nerds Database export.

The export is CC0 and mirrors IBDB-derived facts: dates, performance counts,
venue and a cast list of names (no characters).  It is used only to fill gaps
that the seed and Playbill leave empty.
"""

from __future__ import annotations

import gzip
import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .obd import Credit, Person, Show, Theatre
from .playbill_shows import _key
from .roles import department

NEW_YORK = {"new york", "new york city", "nyc", "manhattan"}


@dataclass
class Production:
    title: str
    opening: date | None
    closing: date | None
    previews: int | None
    performances: int | None
    venue: str
    cast: tuple[str, ...]


def _date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _int(value) -> int | None:
    return value if isinstance(value, int) else None


def load(cache_dir: Path) -> list[Production]:
    works: dict[str, str] = {}
    with gzip.open(cache_dir / "works-1-of-1.ndjson.gz", "rt") as handle:
        for line in handle:
            row = json.loads(line)
            works[row["id"]] = row["title"]
    productions: list[Production] = []
    for path in sorted(cache_dir.glob("productions-*-of-*.ndjson.gz")):
        with gzip.open(path, "rt") as handle:
            for line in handle:
                row = json.loads(line)
                if row.get("market") != "broadway":
                    continue
                opened = _date(row.get("openingDate"))
                title = works.get(row.get("workRef", ""), "")
                if not title or not opened or opened.year < 1927:
                    continue
                productions.append(
                    Production(
                        title=title,
                        opening=opened,
                        closing=_date(row.get("closingDate")),
                        previews=_int(row.get("previews")),
                        performances=_int(row.get("performances")),
                        venue=row.get("venueName") or "",
                        cast=tuple(
                            person.get("name", "")
                            for person in row.get("cast") or []
                            if person.get("name")
                        ),
                    )
                )
    return productions


def bucket(productions: list[Production]) -> dict[str, list[Production]]:
    grouped: dict[str, list[Production]] = {}
    for production in productions:
        grouped.setdefault(_key(production.title), []).append(production)
    return grouped


def choose(show: Show, productions: list[Production]) -> Production | None:
    base = _key(show.title)
    year = show.opening_date.year if show.opening_date else None
    ranked: list[tuple[int, Production]] = []
    for production in productions:
        if _key(production.title) != base:
            continue
        score = 0
        if year:
            delta = abs(production.opening.year - year)
            if delta == 0:
                score += 8
            elif delta <= 1:
                score += 4
            else:
                continue
        if show.theatre_name and _key(show.theatre_name) == _key(production.venue):
            score += 3
        if show.opening_date and production.opening == show.opening_date:
            score += 4
        if score:
            ranked.append((score, production))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (item[0], item[1].opening or date.min), reverse=True)
    return ranked[0][1]


def apply(
    show: Show,
    production: Production,
    people: dict[str, Person],
    theatres: dict[str, Theatre],
) -> tuple[bool, list[Person], list[Theatre]]:
    """Fill missing facts and a cast fallback; returns changes and new entities."""
    changed = False
    new_people: list[Person] = []
    new_theatres: list[Theatre] = []
    if not show.opening_date and production.opening:
        show.opening_date = production.opening
        changed = True
    if not show.closing_date and production.closing:
        show.closing_date = production.closing
        changed = True
    if not show.previews and production.previews:
        show.previews = production.previews
        changed = True
    if not show.performances and production.performances:
        show.performances = production.performances
        changed = True

    current = theatres.get(show.theatre_id)
    outside = current is not None and current.city.strip().lower() not in NEW_YORK
    if production.venue and (not show.theatre_name or outside):
        match = next(
            (theatre for theatre in theatres.values() if _key(theatre.name) == _key(production.venue)),
            None,
        )
        if match is None:
            match = Theatre(
                id=f"dn-theatre-{_key(production.venue)[:40]}",
                name=production.venue,
                city="New York",
                address="",
                capacity=None,
            )
            new_theatres.append(match)
        show.theatre_id = match.id
        show.theatre_name = match.name
        changed = True

    if not any(department(credit.role) == "cast" for credit in show.credits):
        by_name = {_key(person.name): person_id for person_id, person in people.items()}
        additions: list[tuple[str, str, str | None]] = []
        for name in production.cast:
            key = _key(name)
            person_id = by_name.get(key)
            if person_id is None:
                person_id = f"pbd-{key[:60]}"
                if person_id not in people and not any(p.id == person_id for p in new_people):
                    new_people.append(Person(id=person_id, name=name, url=""))
                by_name[key] = person_id
            if not any(c.person_id == person_id and c.role == "Performer" for c in show.credits):
                additions.append((person_id, "Performer", None))
        if additions:
            show.credits = show.credits + tuple(
                Credit(person_id, role, character) for person_id, role, character in additions
            )
            changed = True
    return changed, new_people, new_theatres
