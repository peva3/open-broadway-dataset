"""Render one markdown data file per production.

The markdown file is the canonical record: YAML front matter holds the
machine-readable fields, the body holds the human-readable tables. Sections
with no data are omitted, and every omission is listed under "Data gaps" so a
blank is never mistaken for a zero.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date

from .obd import Person, Show, Theatre
from .roles import DEPARTMENTS, department

NEW_YORK_CITIES = {"new york", "new york city", "nyc", "manhattan"}

_DEPARTMENT_TITLES = {
    "cast": "Cast",
    "understudies": "Understudies, Standbys and Swings",
    "music": "Music",
    "direction": "Direction and Choreography",
    "design": "Design",
    "production": "Producing and Management",
    "crew": "Stage Crew",
    "orchestra": "Orchestra",
    "other": "Other Credits",
}


def slugify(value: str) -> str:
    normalised = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", normalised.lower()).strip("-")
    return slug or "untitled"


def file_slug(show: Show) -> str:
    year = show.opening_year
    return f"{slugify(show.title)}-{year}" if year else slugify(show.title)


def render_show(show: Show, people: dict[str, Person], theatres: dict[str, Theatre]) -> str:
    theatre = theatres.get(show.theatre_id)
    cast, other = _split_credits(show)
    flags = _flags(show, theatre, cast, other)
    lines: list[str] = []

    lines.extend(_front_matter(show, theatre, flags))
    lines.append(f"# {show.title}")
    lines.append("")
    lines.append(_subtitle(show, theatre))
    lines.append("")

    lines.extend(_run_section(show, theatre))
    lines.extend(_cast_table(cast, people))
    for key in DEPARTMENTS:
        if key == "cast":
            continue
        lines.extend(_credit_table(key, other.get(key, []), people))

    lines.extend(_gaps_section(show, theatre, cast, other, flags))
    lines.extend(_sources_section())
    return "\n".join(lines).rstrip() + "\n"


def _split_credits(show: Show) -> tuple[dict[str, list[str]], dict[str, list[tuple[str, str]]]]:
    cast: dict[str, list[str]] = {}
    other: dict[str, list[tuple[str, str]]] = {}
    for credit in show.credits:
        if department(credit.role) == "cast":
            character = credit.character or "Unnamed role"
            cast.setdefault(character, []).append(credit.person_id)
        else:
            other.setdefault(department(credit.role), []).append((credit.role, credit.person_id))
    return cast, other


def _front_matter(show: Show, theatre: Theatre | None, flags: list[str]) -> list[str]:
    data = {
        "schema_version": 1,
        "id": f"bway-{show.id}",
        "title": show.title,
        "slug": file_slug(show),
        "show_type": show.show_type.lower() or None,
        "production_type": show.production_type.lower() or None,
        "opening_date": _iso(show.opening_date),
        "closing_date": _iso(show.closing_date),
        "preview_date": _iso(show.preview_date),
        "performances": show.performances,
        "intermissions": show.intermissions,
        "run_minutes": show.run_minutes or None,
        "theatre": {
            "name": show.theatre_name or None,
            "city": theatre.city if theatre else None,
            "id": show.theatre_id or None,
            "verified": _theatre_is_new_york(theatre),
        },
        "flags": flags,
        "sources": ["obd-ibdb-2020"],
    }
    lines = ["---"]
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{key}:")
            for sub_key, sub_value in value.items():
                lines.append(f"  {sub_key}: {_yaml(sub_value)}")
        elif isinstance(value, list):
            if not value:
                lines.append(f"{key}: []")
            else:
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {_yaml(item)}")
        else:
            lines.append(f"{key}: {_yaml(value)}")
    lines.append("---")
    lines.append("")
    return lines


def _subtitle(show: Show, theatre: Theatre | None) -> str:
    kind = (show.show_type or "production").lower()
    production = show.production_type.lower()
    descriptor = f"{production} {kind}".strip() or kind
    venue = theatre.name if theatre else show.theatre_name
    city = f", {theatre.city}" if theatre and theatre.city else ""
    when = show.opening_date.strftime("%d %B %Y") if show.opening_date else "date unknown"
    return f"*{descriptor.capitalize()} · opened {when} at the {venue}{city}*"


def _run_section(show: Show, theatre: Theatre | None) -> list[str]:
    rows = [
        ("Opened", _iso(show.opening_date) or "unknown"),
        ("Previewed from", _iso(show.preview_date) or "—"),
        ("Closed", _iso(show.closing_date) or "open-ended"),
        ("Performances", _thousands(show.performances)),
        ("Theatre", f"{theatre.name if theatre else show.theatre_name}"),
        ("Status", show.status),
    ]
    lines = ["## Run", "", "| Field | Value |", "| --- | --- |"]
    lines.extend(f"| {label} | {value} |" for label, value in rows)
    lines.append("")
    if show.pre_broadway:
        lines.append("Pre-Broadway engagement recorded; the source date may be a tryout rather than the New York opening.")
        lines.append("")
    return lines


def _cast_table(cast: dict[str, list[str]], people: dict[str, Person]) -> list[str]:
    if not cast:
        return []
    lines = ["## Cast", "", "| Character | Performer |", "| --- | --- |"]
    for character in sorted(cast):
        names = sorted(_name(people, pid) for pid in cast[character])
        lines.append(f"| {_cell(character)} | {_cell(', '.join(names))} |")
    lines.append("")
    lines.append("Roles are listed alphabetically; the source does not preserve billing order.")
    lines.append("")
    return lines


def _credit_table(
    key: str, credits: list[tuple[str, str]], people: dict[str, Person]
) -> list[str]:
    if not credits:
        return []
    grouped: dict[str, list[str]] = {}
    for role, person_id in credits:
        grouped.setdefault(role, []).append(_name(people, person_id))
    lines = [f"## {_DEPARTMENT_TITLES.get(key, key.title())}", "", "| Role | Person |", "| --- | --- |"]
    for role in sorted(grouped):
        names = ", ".join(sorted(set(grouped[role])))
        lines.append(f"| {_cell(role)} | {_cell(names)} |")
    lines.append("")
    return lines


def _gaps_section(
    show: Show,
    theatre: Theatre | None,
    cast: dict[str, list[str]],
    other: dict[str, list[tuple[str, str]]],
    flags: list[str],
) -> list[str]:
    gaps: list[str] = []
    if not show.opening_date:
        gaps.append("No opening date in the seed source.")
    if not show.preview_date:
        gaps.append("No preview date recorded.")
    if not show.closing_date:
        gaps.append("No closing date recorded.")
    if not show.performances:
        gaps.append("No performance count recorded.")
    if not cast:
        gaps.append("No cast credits recorded.")
    if not other.get("understudies"):
        gaps.append("No understudies, standbys or swings recorded.")
    if not other.get("orchestra"):
        gaps.append("No orchestra players or instruments recorded.")
    if not other.get("crew"):
        gaps.append("No stage crew recorded.")
    if theatre and theatre.city and not _theatre_is_new_york(theatre):
        gaps.append(
            f"Listed theatre is in {theatre.city}, not New York; this is likely a "
            "pre-Broadway tryout venue and the Broadway house still needs verification."
        )
    if not theatre:
        gaps.append("Listed theatre is not in the theatre reference table.")
    gaps.append("Weekly grosses, ticket prices and attendance are not in the seed source.")
    gaps.append("Casting-change dates are not in the seed source.")
    gaps.append("Plot summary not yet imported.")
    if not show.credits:
        gaps.append("No credits at all in the seed source.")

    lines = ["## Data gaps", ""]
    lines.extend(f"- {gap}" for gap in gaps)
    lines.append("")
    if flags:
        lines.append(f"Flags: {', '.join(f'`{flag}`' for flag in flags)}")
        lines.append("")
    return lines


def _sources_section() -> list[str]:
    return [
        "## Sources",
        "",
        "- `obd-ibdb-2020` — Open Broadway Data database-use export (IBDB-derived snapshot, "
        "circa 2020). Unlicensed; see `docs/SOURCES.md` for provenance and constraints.",
        "",
    ]


def _flags(
    show: Show,
    theatre: Theatre | None,
    cast: dict[str, list[str]],
    other: dict[str, list[tuple[str, str]]],
) -> list[str]:
    flags: list[str] = []
    if show.never_opened:
        flags.append("never-opened")
    if show.pre_broadway:
        flags.append("pre-broadway-engagement")
    if not show.opening_date:
        flags.append("missing-opening-date")
    if theatre is None:
        flags.append("theatre-unknown")
    elif theatre.city and not _theatre_is_new_york(theatre):
        flags.append("theatre-outside-new-york")
    if not cast:
        flags.append("no-cast")
    if not show.credits:
        flags.append("no-credits")
    if not other.get("understudies"):
        flags.append("no-understudies")
    return flags


def _theatre_is_new_york(theatre: Theatre | None) -> bool:
    return bool(theatre and theatre.city.strip().lower() in NEW_YORK_CITIES)


def _name(people: dict[str, Person], person_id: str) -> str:
    person = people.get(person_id)
    return person.name if person else f"Unknown ({person_id})"


def _cell(value: str) -> str:
    return value.replace("|", "\\|").strip()


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _thousands(value: int | None) -> str:
    return f"{value:,}" if value else "unknown"


def _yaml(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)
