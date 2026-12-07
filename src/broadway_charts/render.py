"""Render one markdown data file per production.

The markdown file is the canonical record: YAML front matter holds every
machine-readable field, the body holds the human-readable tables. Every field
is present in the front matter even when no source has supplied a value yet, so
a later pass can fill it without changing the schema. Omissions are repeated
under "Data gaps" so a blank is never mistaken for a zero.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

from .grosses import BoxOffice
from .obd import GuestAppearance, Person, Show, Theatre
from .official_sites import OfficialSite
from .roles import DEPARTMENTS, department
from .tony import Award
from .playbill_synopsis import Synopsis
from .wikipedia import WikiMatch

NEW_YORK_CITIES = {"new york", "new york city", "nyc", "manhattan"}

_DEPARTMENT_TITLES = {
    "music": "Music",
    "direction": "Direction and Choreography",
    "design": "Design",
    "production": "Producing and Management",
    "crew": "Stage Crew",
    "orchestra": "Orchestra",
    "other": "Other Credits",
}
_DEPARTMENT_ORDER = ("music", "direction", "design", "production", "crew", "orchestra", "other")


@dataclass(frozen=True)
class VenueRun:
    name: str
    city: str | None
    start: date | None
    end: date | None
    note: str | None


def slugify(value: str) -> str:
    normalised = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", normalised.lower()).strip("-")
    return slug or "untitled"


def file_slug(show: Show) -> str:
    year = show.opening_year
    return f"{slugify(show.title)}-{year}" if year else slugify(show.title)


def render_show(
    show: Show,
    people: dict[str, Person],
    theatres: dict[str, Theatre],
    wiki: WikiMatch | None = None,
    box_office: BoxOffice | None = None,
    awards: list[Award] | None = None,
    synopsis: Synopsis | None = None,
    variety: tuple[str, str] | None = None,
    bestplays: str | None = None,
    vault: str | None = None,
    scan: str | None = None,
    ibdb: str | None = None,
    official: OfficialSite | None = None,
) -> str:
    awards = awards or []
    theatre = theatres.get(show.theatre_id)
    broadway, pre_broadway = _venues(show, theatre)
    cast, understudies, replacements, other = _split_credits(show, people)
    flags = _flags(show, theatre, broadway, cast, understudies, other, box_office, wiki)
    gaps = _gaps(
        show, theatre, broadway, cast, understudies, other, box_office, wiki, awards, synopsis
    )
    lines: list[str] = []

    lines.extend(
        _front_matter(
            show,
            theatre,
            broadway,
            pre_broadway,
            cast,
            understudies,
            replacements,
            other,
            flags,
            gaps,
            wiki,
            box_office,
            people,
            awards,
            synopsis,
            variety,
            bestplays,
            vault,
            scan,
            ibdb,
            official,
        )
    )
    lines.append(f"# {show.title}")
    lines.append("")
    lines.append(_subtitle(show, theatre))
    lines.append("")
    if official:
        website = f"**Official website:** [{official.label}]({official.url})"
        if official.archived_url:
            website += f" · [archived]({official.archived_url})"
        lines.extend([website, ""])

    if wiki and wiki.summary:
        lines.extend(["## Summary", "", _paragraph(wiki.summary), ""])

    lines.extend(_run_section(show, broadway, pre_broadway))
    lines.extend(_pre_broadway_section(show, pre_broadway))
    lines.extend(_cast_table(cast, people))
    lines.extend(_understudy_table(understudies, people))
    lines.extend(_replacement_table(replacements, people))
    lines.extend(_guest_table(show.guests, people))
    for key in _DEPARTMENT_ORDER:
        lines.extend(_credit_table(key, other.get(key, []), people))
    lines.extend(_box_office_section(box_office))
    lines.extend(_awards_section(awards))
    lines.extend(_adaptations_section())
    lines.extend(_plot_section(wiki, synopsis))
    lines.extend(_gaps_section(gaps, flags))
    lines.extend(
        _sources_section(
            show, wiki, box_office, awards, synopsis, variety, bestplays, vault, scan, ibdb, official
        )
    )
    return "\n".join(lines).rstrip() + "\n"


def _venues(
    show: Show, theatre: Theatre | None
) -> tuple[list[VenueRun], list[VenueRun]]:
    """Separate the New York house from any non-New York tryout venue."""
    name = theatre.name if theatre else show.theatre_name
    city = theatre.city if theatre else None
    if not name:
        return [], []

    run = VenueRun(
        name=name,
        city=city or None,
        start=show.opening_date,
        end=show.closing_date,
        note=None,
    )
    if city and city.strip().lower() not in NEW_YORK_CITIES:
        run = VenueRun(
            name=name,
            city=city,
            start=show.opening_date,
            end=show.closing_date,
            note=(
                "Recorded as the production's venue in the seed source; treated as a "
                "pre-Broadway engagement because it is outside New York."
            ),
        )
        return [], [run]
    return [run], []


def _split_credits(
    show: Show,
    people: dict[str, Person],
) -> tuple[
        list[tuple[str, str, str]],
        list[tuple[str, str, str]],
        list[tuple[str, str, str]],
        dict[str, list[tuple[str, str]]],
    ]:
    cast: list[tuple[str, str, str]] = []
    understudies: list[tuple[str, str, str]] = []
    replacements: list[tuple[str, str, str]] = []
    other: dict[str, list[tuple[str, str]]] = {}
    seen: set[tuple[str, str, str, str]] = set()
    for credit in show.credits:
        bucket = department(credit.role)
        name = people.get(credit.person_id).name if credit.person_id in people else credit.person_id
        replacement = credit.role.lower().startswith("replacement")
        # Duplicate identities can carry separate ids for the same person. A
        # repeated name in the same show and character is the same cast credit;
        # cast rows do not render the seed role label, so two labels for one
        # character would otherwise become identical rows. Replacement rows keep
        # their role because they render it.
        key = (
            bucket,
            name.casefold(),
            credit.role if replacement or bucket != "cast" else "",
            credit.character or "",
        )
        if key in seen:
            continue
        seen.add(key)
        if replacement:
            replacements.append((credit.character or "Unnamed role", credit.person_id, credit.role))
        elif bucket == "cast":
            cast.append((credit.character or "Unnamed role", credit.person_id, credit.role))
        elif bucket == "understudies":
            understudies.append((credit.character or credit.role, credit.person_id, credit.role))
        else:
            other.setdefault(bucket, []).append((credit.role, credit.person_id))
    return cast, understudies, replacements, other


def _public_id(show_id: str) -> str:
    """Render the stable identifier used in files; seed ids gain a bway- prefix."""
    return show_id if show_id.startswith("pb-") else f"bway-{show_id}"


def _front_matter(
    show: Show,
    theatre: Theatre | None,
    broadway: list[VenueRun],
    pre_broadway: list[VenueRun],
    cast: list[tuple[str, str, str]],
    understudies: list[tuple[str, str, str]],
    replacements: list[tuple[str, str, str]],
    other: dict[str, list[tuple[str, str]]],
    flags: list[str],
    gaps: list[str],
    wiki: WikiMatch | None,
    box_office: BoxOffice | None,
    people: dict[str, Person],
    awards: list[Award],
    synopsis: Synopsis | None = None,
    variety: tuple[str, str] | None = None,
    bestplays: str | None = None,
    vault: str | None = None,
    scan: str | None = None,
    ibdb: str | None = None,
    official: OfficialSite | None = None,
) -> list[str]:
    data = {
        "schema_version": 4,
        "id": _public_id(show.id),
        "title": show.title,
        "slug": file_slug(show),
        "aliases": _aliases(show.other_titles),
        "show_type": show.show_type.lower() or None,
        "production_type": show.production_type.lower() or None,
        "is_revival": show.revival,
        "status": show.status,
        "dates": {
            "preview_start": _iso(show.preview_date),
            "opening": _iso(show.opening_date),
            "closing": _iso(show.closing_date),
        },
        "counts": {
            "previews": show.previews,
            "performances": show.performances,
            "intermissions": show.intermissions,
        },
        "runtime_minutes": show.run_minutes or None,
        "venues": {
            "broadway": [_venue(venue) for venue in broadway],
            "pre_broadway": {
                "flagged": show.pre_broadway or bool(pre_broadway),
                "engagements": [_venue(venue) for venue in pre_broadway],
            },
            "tours": [],
        },
        "people": {
            "cast": [
                {
                    "character": character,
                    "performer": _name(people, person_id),
                    "person_id": person_id,
                    "billing": None,
                    "start": None,
                    "end": None,
                    "note": None,
                }
                for character, person_id, _role in cast
            ],
            "understudies": [
                {
                    "character": character,
                    "performer": _name(people, person_id),
                    "person_id": person_id,
                    "covers": None,
                    "start": None,
                    "end": None,
                }
                for character, person_id, _role in understudies
            ],
            "swings": [],
            "standbys": [],
            "creative": _creative(other, people),
            "producers": _producers(other, people),
            "crew": _raw_credits(other.get("crew", []), people),
            "orchestra": [
                {
                    "instrument": role,
                    "performer": _name(people, person_id),
                    "person_id": person_id,
                    "chair": None,
                }
                for role, person_id in other.get("orchestra", [])
            ],
            "replacements": [
                {
                    "role": role,
                    "name": _name(people, person_id),
                    "person_id": person_id,
                    "character": character,
                }
                for character, person_id, role in sorted(replacements)
            ],
            "guest_appearances": [
                {
                    "name": _name(people, guest.person_id) if guest.person_id else guest.name,
                    "person_id": guest.person_id,
                    "role": guest.role,
                    "character": guest.character,
                    "start": _iso(guest.start),
                    "end": _iso(guest.end),
                    "note": guest.note,
                    "source": guest.source,
                }
                for guest in show.guests
            ],
        },
        "box_office": _box_office(box_office),
        "wikipedia": {
            "title": wiki.title if wiki else None,
            "url": wiki.url if wiki else None,
            "pageid": wiki.pageid if wiki else None,
            "match_score": wiki.score if wiki else None,
            "summary": wiki.summary if wiki else None,
            "plot": wiki.plot if wiki else None,
            "awards_text": wiki.awards if wiki else None,
        },
        "synopsis": {
            "text": synopsis.text if synopsis else None,
            "source": synopsis.source if synopsis else None,
            "url": synopsis.url if synopsis else None,
        },
        "awards": [
            {
                # A shared ceremony record (for example a designer win credited
                # to several productions) needs a per-production identity so
                # award ids stay unique across the corpus.
                "id": (
                    award.id
                    if len(award.production_ids) <= 1
                    else f"{award.id}-{_public_id(show.id)}"
                ),
                "award": award.award,
                "year": award.year,
                "category": award.category,
                "result": award.result,
                "recipient": award.recipient,
                "recipient_type": award.recipient_type,
                "person_id": award.person_id,
                "productions": list(award.productions),
                "production_ids": [_public_id(pid) for pid in award.production_ids],
                "note": award.note,
                "source": award.source,
                "url": award.url,
            }
            for award in awards
        ],
        "source_material": {"work": None, "author": None},
        "adaptations": [],
        "recordings": [],
        "flags": flags,
        "gaps": gaps,
        "sources": _sources(
            show, wiki, box_office, awards, synopsis, variety, bestplays, vault, scan, ibdb, official
        ),
    }
    lines = ["---"]
    lines.extend(_yaml(data))
    lines.append("---")
    lines.append("")
    return lines


def _creative(
    other: dict[str, list[tuple[str, str]]], people: dict[str, Person]
) -> list[dict]:
    result = []
    for key in ("music", "writing", "direction", "design"):
        for role, person_id in other.get(key, []):
            result.append(
                {
                    "department": key,
                    "role": role,
                    "name": _name(people, person_id),
                    "person_id": person_id,
                }
            )
    return result


def _producers(
    other: dict[str, list[tuple[str, str]]], people: dict[str, Person]
) -> list[dict]:
    result = []
    for role, person_id in other.get("production", []):
        lowered = role.lower()
        if "producer" in lowered or "presenter" in lowered:
            result.append(
                {
                    "role": role,
                    "name": _name(people, person_id),
                    "person_id": person_id,
                }
            )
    return result


def _raw_credits(
    credits: list[tuple[str, str]], people: dict[str, Person]
) -> list[dict]:
    return [
        {
            "role": role,
            "name": _name(people, person_id),
            "person_id": person_id,
        }
        for role, person_id in credits
    ]


def _box_office(box_office: BoxOffice | None) -> dict:
    if not box_office:
        return {
            "source": None,
            "first_week": None,
            "last_week": None,
            "weeks": 0,
            "total_gross": None,
            "total_attendance": None,
            "total_performances": None,
            "average_ticket": None,
            "average_capacity_pct": None,
            "best_week": None,
            "best_week_gross": None,
            "coverage_end": None,
            "weekly": [],
        }
    best = box_office.best_week
    return {
        "source": box_office.source,
        "first_week": _iso(box_office.first_week),
        "last_week": _iso(box_office.last_week),
        "weeks": len(box_office.weeks),
        "total_gross": box_office.total_gross,
        "total_attendance": box_office.total_attendance,
        "total_performances": box_office.total_performances,
        "average_ticket": box_office.average_ticket,
        "average_capacity_pct": box_office.average_capacity_pct,
        "best_week": _iso(best.week) if best else None,
        "best_week_gross": best.gross if best else None,
        "coverage_end": _iso(box_office.coverage_end),
        "weekly": [
            {
                "week": _iso(week.week),
                "gross": week.gross,
                "attendance": week.attendance,
                "capacity_pct": week.capacity_pct,
                "performances": week.performances,
            }
            for week in box_office.weeks
        ],
    }


def _sources(
    show: Show,
    wiki: WikiMatch | None,
    box_office: BoxOffice | None,
    awards: list[Award],
    synopsis: Synopsis | None = None,
    variety: tuple[str, str] | None = None,
    bestplays: str | None = None,
    vault: str | None = None,
    scan: str | None = None,
    ibdb: str | None = None,
    official: OfficialSite | None = None,
) -> list[dict]:
    sources: dict[str, list[str]] = {}
    if show.discovered:
        sources["playbill-weekly"] = ["discovery", "venues", "performances"]
    else:
        sources["obd-ibdb-2020"] = [
            "dates", "venues", "production_type", "credits", "performances",
        ]
    if wiki:
        sources["wikipedia"] = ["summary", "plot", "awards_text"]
    if any(credit.person_id.startswith("pbp-") for credit in show.credits):
        sources["playbill"] = ["credits"]
    if synopsis and synopsis.text:
        fields = sources.setdefault("playbill", [])
        if "synopsis" not in fields:
            fields.append("synopsis")
    if variety:
        sources["variety"] = ["cast"]
    if bestplays:
        sources["bestplays"] = ["credits"]
    if vault:
        sources["playbill-vault"] = ["credits"]
    if scan:
        sources["playbill-scan"] = ["crew"]
    if ibdb:
        sources["ibdb-wayback"] = ["credits"]
    if official:
        sources["official-site"] = ["website"]
    if box_office:
        fields = sources.setdefault(box_office.source, [])
        if "box_office" not in fields:
            fields.append("box_office")
    for source in {award.source for award in awards}:
        sources.setdefault(source, ["awards"])
    result = []
    for key, value in sources.items():
        entry: dict = {"id": key, "fields": value}
        if key == "official-site" and official:
            entry["title"] = official.title
            entry["url"] = official.url
            if official.archived_url:
                entry["archived_url"] = official.archived_url
            if official.retrieved:
                entry["retrieved"] = official.retrieved
        result.append(entry)
    return result


def _subtitle(show: Show, theatre: Theatre | None) -> str:
    kind = (show.show_type or "production").lower()
    production = show.production_type.lower()
    descriptor = f"{production} {kind}".strip() or kind
    venue = theatre.name if theatre else show.theatre_name or "venue unknown"
    city = f", {theatre.city}" if theatre and theatre.city else ""
    when = show.opening_date.strftime("%d %B %Y") if show.opening_date else "date unknown"
    return f"*{descriptor.capitalize()} · opened {when} at the {venue}{city}*"


def _run_section(
    show: Show, broadway: list[VenueRun], pre_broadway: list[VenueRun]
) -> list[str]:
    venue = ", ".join(
        f"{run.name}{f', {run.city}' if run.city else ''}" for run in broadway
    ) or ("pre-Broadway venue only" if pre_broadway else "unknown")
    rows = [
        ("Opened", _iso(show.opening_date) or "unknown"),
        ("Previewed from", _iso(show.preview_date) or "—"),
        ("Previews", _thousands(show.previews)),
        ("Closed", _iso(show.closing_date) or "open-ended"),
        ("Performances", _thousands(show.performances)),
        ("Intermissions", str(show.intermissions) if show.intermissions is not None else "unknown"),
        ("Runtime", f"{show.run_minutes} minutes" if show.run_minutes else "unknown"),
        ("Broadway theatre", venue),
        ("Status", show.status),
    ]
    lines = ["## Run", "", "| Field | Value |", "| --- | --- |"]
    lines.extend(f"| {label} | {value} |" for label, value in rows)
    lines.append("")
    if pre_broadway and not broadway:
        lines.append(
            "The seed source lists only a non-New York venue; the Broadway house and "
            "opening date still need verification."
        )
        lines.append("")
    return lines


def _pre_broadway_section(show: Show, pre_broadway: list[VenueRun]) -> list[str]:
    lines = ["## Pre-Broadway", ""]
    if not pre_broadway:
        if show.pre_broadway:
            lines.append(
                "The source flags a pre-Broadway engagement, but no venue or dates are recorded."
            )
        else:
            lines.append("No pre-Broadway engagement recorded.")
        lines.append("")
        return lines
    lines.extend(["| Venue | City | Start | End | Note |", "| --- | --- | --- | --- | --- |"])
    for run in pre_broadway:
        lines.append(
            f"| {_cell(run.name)} | {_cell(run.city or 'unknown')} | "
            f"{_iso(run.start) or '—'} | {_iso(run.end) or '—'} | {_cell(run.note or '')} |"
        )
    lines.append("")
    return lines


def _cast_table(cast: list[tuple[str, str, str]], people: dict[str, Person]) -> list[str]:
    if not cast:
        return ["## Cast", "", "No cast credits recorded.", ""]
    lines = ["## Cast", "", "| Character | Performer |", "| --- | --- |"]
    for character, person_id, _role in sorted(cast, key=lambda row: (row[0].lower(), row[1])):
        lines.append(f"| {_cell(character)} | {_cell(_name(people, person_id))} |")
    lines.append("")
    lines.append("Roles are alphabetical; the source does not preserve billing order.")
    lines.append("")
    return lines


def _replacement_table(
    replacements: list[tuple[str, str, str]], people: dict[str, Person]
) -> list[str]:
    lines = ["## Cast Replacements", ""]
    if not replacements:
        lines.extend(["No cast replacements recorded.", ""])
        return lines
    lines.extend(["| Character | Performer | Credit |", "| --- | --- | --- |"])
    for character, person_id, role in sorted(replacements):
        lines.append(f"| {character} | {_name(people, person_id)} | {role} |")
    lines.append("")
    return lines


def _understudy_table(
    understudies: list[tuple[str, str, str]], people: dict[str, Person]
) -> list[str]:
    lines = ["## Understudies, Standbys and Swings", ""]
    if not understudies:
        lines.append("No understudies, standbys or swings recorded.")
        lines.append("")
        return lines
    lines.extend(["| Character | Performer | Credit |", "| --- | --- | --- |"])
    for character, person_id, role in sorted(understudies):
        lines.append(
            f"| {_cell(character)} | {_cell(_name(people, person_id))} | {_cell(role)} |"
        )
    lines.append("")
    return lines


def _guest_table(guests: tuple[GuestAppearance, ...], people: dict[str, Person]) -> list[str]:
    lines = ["## Guest Appearances", ""]
    if not guests:
        lines.extend(["No guest appearances recorded.", ""])
        return lines
    lines.extend(
        [
            "Documented limited appearances only. Guests are not part of the principal "
            "company and do not count toward the cast coverage of this production.",
            "",
            "| Date | Role | Performer | Character | Note | Source |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for guest in guests:
        when = _iso(guest.start) or "unknown"
        if guest.end and guest.end != guest.start:
            when = f"{when} to {_iso(guest.end)}"
        name = _name(people, guest.person_id) if guest.person_id else guest.name
        source = f"[source]({guest.source})" if guest.source else ""
        lines.append(
            f"| {_cell(when)} | {_cell(guest.role)} | {_cell(name)} | "
            f"{_cell(guest.character or '')} | {_cell(guest.note or '')} | {_cell(source)} |"
        )
    lines.append("")
    return lines


def _credit_table(
    key: str, credits: list[tuple[str, str]], people: dict[str, Person]
) -> list[str]:
    title = _DEPARTMENT_TITLES.get(key, key.title())
    lines = [f"## {title}", ""]
    if not credits:
        lines.append(f"No {title.lower()} credits recorded.")
        lines.append("")
        return lines
    grouped: dict[str, list[str]] = {}
    for role, person_id in credits:
        grouped.setdefault(role, []).append(_name(people, person_id))
    lines.extend(["| Role | Person |", "| --- | --- |"])
    for role in sorted(grouped):
        names = ", ".join(sorted(set(grouped[role])))
        lines.append(f"| {_cell(role)} | {_cell(names)} |")
    lines.append("")
    return lines


def _box_office_section(box_office: BoxOffice | None) -> list[str]:
    lines = ["## Box Office", ""]
    if not box_office:
        lines.append(
            "No weekly grosses recorded. Playbill's table begins in 1985 and Variety's "
            "printed reports only cover 1948-1961, so productions outside those windows "
            "need newspaper sourcing."
        )
        lines.append("")
        return lines
    rows = [
        ("Reported weeks", str(len(box_office.weeks))),
        ("First report", _iso(box_office.first_week)),
        ("Last report", _iso(box_office.last_week)),
        ("Total gross", f"${box_office.total_gross:,}"),
        (
            "Paid attendance",
            f"{box_office.total_attendance:,}" if box_office.total_attendance else "unknown",
        ),
        (
            "Reported performances",
            f"{box_office.total_performances:,}" if box_office.total_performances else "unknown",
        ),
        (
            "Average ticket",
            f"${box_office.average_ticket:,.2f}" if box_office.average_ticket else "unknown",
        ),
        (
            "Average capacity",
            f"{box_office.average_capacity_pct}%" if box_office.average_capacity_pct else "unknown",
        ),
    ]
    best = box_office.best_week
    if best:
        rows.append(("Best week", f"{_iso(best.week)} · ${best.gross:,}"))
    lines.extend(["| Field | Value |", "| --- | --- |"])
    lines.extend(f"| {label} | {value} |" for label, value in rows)
    lines.append("")
    lines.append("The full weekly series is embedded in `box_office.weekly` in the front matter.")
    if box_office.coverage_end and (box_office.coverage_end - box_office.last_week).days > 60:
        lines.append(
            f"The weekly source ends on {_iso(box_office.coverage_end)}; later weeks are not recorded."
        )
    lines.append("")
    return lines


def _awards_section(awards: list[Award]) -> list[str]:
    lines = ["## Awards", ""]
    if not awards:
        lines.append("No award nominations or wins recorded for this production.")
        lines.append("")
        return lines
    wins = sum(1 for award in awards if award.result == "won")
    nominations = sum(1 for award in awards if award.result == "nominated")
    honours = sum(1 for award in awards if award.result == "honored")
    summary = [f"{wins} win{'s' if wins != 1 else ''}"]
    summary.append(f"{nominations} nomination{'s' if nominations != 1 else ''}")
    if honours:
        summary.append(f"{honours} honorary award{'s' if honours != 1 else ''}")
    only_tony = all(award.award == "tony" for award in awards)
    lines.append(("Tony Awards: " if only_tony else "Awards: ") + ", ".join(summary) + ".")
    lines.append("")
    lines.extend(
        ["| Year | Award | Recipient | Result |", "| --- | --- | --- | --- |"]
    )
    for award in awards:
        label = award.category if award.award == "tony" else award.award
        lines.append(
            f"| {award.year} | {_cell(label)} | {_cell(award.recipient)} | "
            f"{award.result} |"
        )
    lines.append("")
    lines.append("Award data comes from the Tony Awards site and Playbill production pages.")
    lines.append("")
    return lines


def _adaptations_section() -> list[str]:
    return [
        "## Adaptations and Recordings",
        "",
        "No cast recordings, film or television adaptations recorded yet.",
        "",
    ]


def _plot_section(wiki: WikiMatch | None, synopsis: Synopsis | None = None) -> list[str]:
    lines = ["## Plot", ""]
    if wiki and wiki.plot:
        lines.append(_paragraph(wiki.plot))
        lines.append("")
        return lines
    if synopsis and synopsis.text:
        lines.append(_paragraph(synopsis.text))
        lines.append("")
        source = f"[Playbill]({synopsis.url})" if synopsis.url else "Playbill"
        lines.append(f"*Synopsis from {source}.*")
        lines.append("")
        return lines
    lines.append("No plot summary recorded.")
    lines.append("")
    return lines


def _gaps_section(gaps: list[str], flags: list[str]) -> list[str]:
    lines = ["## Data Gaps", ""]
    lines.extend(f"- {gap}" for gap in gaps)
    lines.append("")
    if flags:
        lines.append(f"Flags: {', '.join(f'`{flag}`' for flag in flags)}")
        lines.append("")
    return lines


def _sources_section(
    show: Show,
    wiki: WikiMatch | None,
    box_office: BoxOffice | None,
    awards: list[Award],
    synopsis: Synopsis | None = None,
    variety: tuple[str, str] | None = None,
    bestplays: str | None = None,
    vault: str | None = None,
    scan: str | None = None,
    ibdb: str | None = None,
    official: OfficialSite | None = None,
) -> list[str]:
    lines = ["## Sources", ""]
    if show.discovered:
        lines.append(
            "- `playbill-weekly` — weekly Broadway box-office reports; the run was "
            "discovered from these reports because it is missing from the seed dataset."
        )
    else:
        lines.append(
            "- `obd-ibdb-2020` — Open Broadway Data database-use export (IBDB-derived "
            "snapshot, circa 2020). Treated as a seed, not an authority."
        )
    if wiki:
        lines.append(f"- `wikipedia` — [{wiki.title}]({wiki.url}) (CC BY-SA).")
    if synopsis and synopsis.text:
        lines.append(
            f"- `playbill` — [Playbill production page]({synopsis.url or 'https://playbill.com/'}): "
            "production synopsis."
        )
    if bestplays:
        lines.append(
            f"- `bestplays` — [The Best Plays yearbook]"
            f"(https://archive.org/details/{bestplays}): cast, production credit "
            "or director from the season's play list."
        )
    if scan:
        lines.append(
            f"- `playbill-scan` — [Playbill programme scan](https://archive.org/details/{scan}): "
            "house and stage staff from the printed programme."
        )
    if vault:
        lines.append(
            f"- `playbill-vault` — [Playbill Vault cast page, archived]({vault}): "
            "cast, understudies and production credits."
        )
    if ibdb:
        lines.append(
            f"- `ibdb-wayback` — [IBDB production page, archived]({ibdb}): "
            "opening-night credits, orchestra and understudies."
        )
    if official:
        line = f"- `official-site` — [Official website]({official.url})"
        if official.archived_url:
            line += f" ([archived]({official.archived_url}))"
        lines.append(line + ".")
    if variety:
        stamp = variety[0].removeprefix("sim_variety_").split("_")[0]
        lines.append(
            f"- `variety` — [Variety, {stamp}]({variety[1]}): "
            "cast from the opening review (Internet Archive scan)."
        )
    if box_office:
        if "variety-weekly" in box_office.source:
            lines.append(
                "- `variety-weekly` — Variety's weekly Broadway gross reports "
                "(Internet Archive scans, 1948-1961), merged with Playbill's later table."
            )
        elif box_office.source not in ("playbill-weekly",):
            lines.append(
                f"- `{box_office.source}` — weekly Broadway box-office reports."
            )
    if awards:
        if any(award.source == "tonyawards" for award in awards):
            lines.append(
                "- `tonyawards` — [American Theatre Wing Tony Awards]"
                "(https://www.tonyawards.com/nominees/): nominations and wins by ceremony year."
            )
        if any(award.source == "playbill" for award in awards):
            lines.append(
                "- `playbill` — [Playbill production records](https://playbill.com/): "
                "awards from Drama Desk, Pulitzer, Theatre World and other bodies."
            )
    lines.append("")
    return lines


def _flags(
    show: Show,
    theatre: Theatre | None,
    broadway: list[VenueRun],
    cast: list[tuple[str, str, str]],
    understudies: list[tuple[str, str, str]],
    other: dict[str, list[tuple[str, str]]],
    box_office: BoxOffice | None,
    wiki: WikiMatch | None,
) -> list[str]:
    flags: list[str] = []
    if show.never_opened:
        flags.append("never-opened")
    if not show.opening_date:
        flags.append("missing-opening-date")
    if theatre is None and not broadway:
        flags.append("theatre-unknown")
    if theatre and theatre.city and theatre.city.strip().lower() not in NEW_YORK_CITIES:
        flags.append("non-new-york-venue")
    if show.pre_broadway:
        flags.append("pre-broadway-engagement")
    if not cast:
        flags.append("no-cast")
    if not show.credits:
        flags.append("no-credits")
    if not understudies:
        flags.append("no-understudies")
    if not box_office:
        flags.append("no-box-office")
    if not wiki:
        flags.append("no-wikipedia-match")
    if show.discovered:
        flags.append("discovered-from-box-office")
    if show.production_type.lower() == "return engagement":
        flags.append("return-engagement")
    return flags


def _gaps(
    show: Show,
    theatre: Theatre | None,
    broadway: list[VenueRun],
    cast: list[tuple[str, str, str]],
    understudies: list[tuple[str, str, str]],
    other: dict[str, list[tuple[str, str]]],
    box_office: BoxOffice | None,
    wiki: WikiMatch | None,
    awards: list[Award],
    synopsis: Synopsis | None = None,
) -> list[str]:
    gaps: list[str] = []
    if not show.opening_date:
        gaps.append("No opening date in the seed source.")
    if not show.closing_date:
        gaps.append("No closing date recorded.")
    if show.preview_date is None:
        gaps.append("No preview start recorded; the preview count is also unknown.")
    elif show.previews is None:
        gaps.append("Preview start is known but the number of previews is not recorded.")
    if show.performances is None:
        gaps.append("No performance count recorded.")
    if not broadway:
        gaps.append("No verified New York theatre recorded.")
    if not cast:
        gaps.append("No cast credits recorded.")
    if not understudies:
        gaps.append("No understudies, standbys or swings recorded.")
    if not other.get("orchestra"):
        gaps.append("No orchestra players or instruments recorded.")
    if not other.get("crew"):
        gaps.append("No stage crew recorded.")
    if not box_office:
        gaps.append("No weekly grosses, ticket prices or attendance recorded.")
    if not wiki:
        if not (synopsis and synopsis.text):
            gaps.append("No Wikipedia article matched, so no summary or plot is recorded.")
    elif not wiki.plot and not (synopsis and synopsis.text):
        gaps.append("No plot section found in the matched article.")
    gaps.append("Casting-change dates and replacement timelines are not recorded.")
    gaps.append("Source material, adaptations and recordings are not imported yet.")
    if not awards:
        gaps.append("No Tony Award nominations or wins recorded for this production.")
    if theatre and theatre.city and theatre.city.strip().lower() not in NEW_YORK_CITIES:
        gaps.append(
            "The only recorded venue is outside New York; the Broadway house and "
            "opening date need verification."
        )
    if show.production_type.lower() == "return engagement":
        gaps.append(
            "This run is a return engagement of an earlier production with the same "
            "title, not a new staging; confirm whether it should share that production's record."
        )
    if show.discovered:
        gaps.append(
            "This run was discovered from weekly box-office reports, not the seed "
            "dataset; credits, awards and opening-night details still need verification."
        )
        if (
            show.closing_date
            and show.box_end
            and show.closing_date <= show.box_end + timedelta(days=7)
        ):
            # Only say this when the date really was inferred from the last
            # reported week. A Playbill-anchored closing date is verified.
            gaps.append(
                "The closing date is the last week with a box-office report, not a "
                "verified closing date."
            )
    return gaps


def _name(people_map: dict[str, Person], person_id: str) -> str:
    person = people_map.get(person_id)
    return person.name if person else f"Unknown ({person_id})"


def _cell(value: str) -> str:
    return value.replace("|", "\\|").strip()


def _paragraph(value: str) -> str:
    return re.sub(r"\n{2,}", "\n\n", value.strip())


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _thousands(value: int | None) -> str:
    return f"{value:,}" if value else "unknown"


def _aliases(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"[;|]", value or "") if part.strip()]


def _venue(venue: VenueRun) -> dict:
    return {
        "name": venue.name,
        "city": venue.city,
        "start": _iso(venue.start),
        "end": _iso(venue.end),
        "note": venue.note,
    }


def _yaml(value: object, indent: int = 0) -> list[str]:
    pad = "  " * indent
    if isinstance(value, dict):
        if not value:
            return [f"{pad}{{}}"]
        lines: list[str] = []
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                if item:
                    lines.append(f"{pad}{key}:")
                    lines.extend(_yaml(item, indent + 1))
                else:
                    lines.append(f"{pad}{key}: {'{}' if isinstance(item, dict) else '[]'}")
            else:
                lines.append(f"{pad}{key}: {_scalar(item)}")
        return lines
    if isinstance(value, list):
        if not value:
            return [f"{pad}[]"]
        lines = []
        for item in value:
            if isinstance(item, dict):
                if not item:
                    lines.append(f"{pad}- {{}}")
                    continue
                first = True
                for key, sub in item.items():
                    prefix = f"{pad}- " if first else f"{pad}  "
                    if isinstance(sub, (dict, list)):
                        if sub:
                            lines.append(f"{prefix}{key}:")
                            lines.extend(_yaml(sub, indent + 2))
                        else:
                            lines.append(
                                f"{prefix}{key}: {'{}' if isinstance(sub, dict) else '[]'}"
                            )
                    else:
                        lines.append(f"{prefix}{key}: {_scalar(sub)}")
                    first = False
            elif isinstance(item, list) and item:
                lines.append(f"{pad}-")
                lines.extend(_yaml(item, indent + 1))
            else:
                lines.append(f"{pad}- {_scalar(item)}")
        return lines
    return [f"{pad}{_scalar(value)}"]


def _scalar(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return json.dumps(value)
    return json.dumps(str(value), ensure_ascii=False)
