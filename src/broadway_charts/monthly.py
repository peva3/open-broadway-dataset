"""Monthly discovery and backfill for the production corpus.

The corpus is a set of canonical Markdown records. Two local, repeatable jobs
maintain it between full rebuilds:

``discover``
    Find productions that have opened since a cutoff (the last successful run
    or the last 45 days), compare them with ``data/shows`` using title + opening
    date/year + theatre, and render authoritative records for genuinely new
    productions. Discovery is offline by default and uses the Playbill index,
    credit and weekly-gross caches already on disk. ``--fetch`` opts into the
    existing bounded network helpers for missing credit lists.

``backfill``
    Refresh records that are open-ended, have a future closing date or opened
    recently. Only defensible fills are applied: missing dates/counts, new
    weekly box-office rows, cast/understudy/replacement additions, and a missing
    official-site source. Existing values are never shortened, replaced or
    deleted; a second run over unchanged caches produces no diff.

Both jobs are dry-run by default. Proposed records are staged under
``data/cache/monthly/stage`` and changed canonical files are backed up before
``--apply`` writes them. Nothing in this module publishes the website or talks
to GitHub.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import tempfile
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import yaml

from .grosses import BoxOffice, GrossDataset, Week
from .grosses import load_playbill
from .grosses import match as match_box_office
from .grosses import normalise_title
from .obd import Credit, Dataset, Person, Show, Theatre
from .official_sites import OfficialSite, OfficialSiteIndex
from .official_sites import load as load_official_sites
from .playbill import WeeklyShow, cached_reports
from .playbill_shows import (
    Credits,
    ShowEntry,
    _NOTES_PERFS,
    _NOTES_PREVIEWS,
    _placeholder,
    cached_credits,
    fetch_credits,
    fill as fill_playbill,
    load_entries,
    person_index,
    person_key,
    theatre_for,
    title_key as _raw_title_key,
)
from .playbill_synopsis import cached as cached_synopsis
from .playbill_synopsis import fetch_many as fetch_synopses
from .render import (
    _box_office,
    _box_office_section,
    _cast_table,
    _gaps_section,
    _replacement_table,
    _run_section,
    _understudy_table,
    _yaml,
    VenueRun,
    file_slug,
    render_show,
)
from .roles import department
from .wikipedia import WikiMatch, load_index, resolve_all

DEFAULT_CACHE = Path("data/cache")
DEFAULT_SHOWS = Path("data/shows")
DEFAULT_DATA = Path("data/raw/obd")
DEFAULT_SCHEMA = Path("schema/show.schema.json")
DEFAULT_SINCE_DAYS = 45
DEFAULT_RECENT_DAYS = 120
DEFAULT_HORIZON_DAYS = 45
RUN_GAP = timedelta(days=180)
MATCH_WINDOW = timedelta(days=120)

_ID_RE = re.compile(r'^id:\s*"([^"]+)"', re.M)
_TITLE_RE = re.compile(r'^title:\s*"((?:[^"\\]|\\.)*)"', re.M)
_SLUG_RE = re.compile(r'^slug:\s*"([^"]+)"', re.M)
_STATUS_RE = re.compile(r'^status:\s*"([^"]+)"', re.M)
_OPEN_RE = re.compile(r'^  opening:\s*"(\d{4}-\d{2}-\d{2})"', re.M)
_CLOSE_RE = re.compile(r'^  closing:\s*"(\d{4}-\d{2}-\d{2})"', re.M)
_PREVIEW_RE = re.compile(r'^  preview_start:\s*"(\d{4}-\d{2}-\d{2})"', re.M)
_BROADWAY_RE = re.compile(r'^  broadway:\n(.*?)(?=^  pre_broadway:)', re.M | re.S)
_VENUE_RE = re.compile(r'^    - name:\s*"([^"]+)"', re.M)

_DATE_FORMAT = "%Y-%m-%d"

# Playbill prints short production-credit labels. The full build maps these to
# the corpus vocabulary on pages without a person list; do the same here so a
# "Book" credit is filed as writing rather than an unclassified crew row.
_PLAYBILL_ROLE = {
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


def _canonical_role(role: str) -> str:
    return _PLAYBILL_ROLE.get(role.strip().lower(), role)


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #


def _date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _iso_or_none(value: date | None) -> str | None:
    return value.isoformat() if value else None


@lru_cache(maxsize=65536)
def _fold(value: str | None) -> str:
    """Normalise a title or theatre the way the Playbill matcher does."""
    folded = unicodedata.normalize("NFKD", value or "")
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    return "".join(char for char in folded.casefold() if char.isalnum())


@lru_cache(maxsize=65536)
def title_key(value: str) -> str:
    return _raw_title_key(value)


@lru_cache(maxsize=65536)
def venue_key(value: str | None) -> str:
    text = _fold(value)
    text = text.replace("theater", "theatre")
    if text.startswith("the") and len(text) > 5:
        text = text[3:]
    return text


def _significant_variant(left: str, right: str) -> bool:
    """True when two normalised titles are merely worded differently.

    "Spamalot" / "Monty Python's Spamalot", "SIX" / "SIX: The Musical" and
    "Ain't Too Proud—..." / "Ain't Too Proud: ..." name the same production.
    A short string such as "Rent" must not match everything containing it.
    """
    if left == right:
        return True
    shorter, longer = sorted((left, right), key=len)
    return len(shorter) >= 6 and shorter in longer


def _int_from_notes(pattern: re.Pattern[str], notes: str) -> int | None:
    match = pattern.search(notes or "")
    if not match:
        return None
    try:
        return int(match.group(1).replace(",", ""))
    except ValueError:
        return None


def _combine_source(existing: str | None, new: str | None) -> str | None:
    if not new:
        return existing
    if not existing:
        return new
    parts = [part for part in existing.split("+") if part]
    if new not in parts:
        parts.append(new)
    return "+".join(parts)


def _combine_sources(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(sorted({value for value in values if value}))


# --------------------------------------------------------------------------- #
# Corpus scan (fast, front matter only)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class RecordRef:
    path: Path
    id: str
    title: str
    slug: str
    opening: date | None
    closing: date | None
    preview: date | None
    status: str
    theatre: str
    year: int | None

    @property
    def title_key(self) -> str:
        return title_key(self.title)


def read_front_matter_text(path: Path) -> str | None:
    """Read only the YAML block; never loads the record body."""
    try:
        with path.open(encoding="utf-8") as handle:
            if handle.readline().strip() != "---":
                return None
            lines: list[str] = []
            for line in handle:
                if line.rstrip("\r\n") == "---":
                    return "".join(lines)
                lines.append(line)
    except OSError:
        return None
    return None


def scan_records(shows_dir: Path = DEFAULT_SHOWS) -> list[RecordRef]:
    """Index every canonical record without parsing YAML for the whole corpus."""
    records: list[RecordRef] = []
    for path in sorted(shows_dir.glob("*/*.md")):
        front = read_front_matter_text(path)
        if front is None:
            continue
        identifier = _ID_RE.search(front)
        title = _TITLE_RE.search(front)
        slug = _SLUG_RE.search(front)
        if not identifier or not title:
            continue
        opening = _date(_OPEN_RE.search(front).group(1)) if _OPEN_RE.search(front) else None
        closing = _date(_CLOSE_RE.search(front).group(1)) if _CLOSE_RE.search(front) else None
        preview = _date(_PREVIEW_RE.search(front).group(1)) if _PREVIEW_RE.search(front) else None
        status_match = _STATUS_RE.search(front)
        broadway = _BROADWAY_RE.search(front)
        venue = _VENUE_RE.search(broadway.group(1)) if broadway else None
        folder = path.parent.name
        year = opening.year if opening else (int(folder) if folder.isdigit() else None)
        records.append(
            RecordRef(
                path=path,
                id=identifier.group(1),
                title=yaml.safe_load(f'"{title.group(1)}"'),
                slug=slug.group(1) if slug else path.stem,
                opening=opening,
                closing=closing,
                preview=preview,
                status=status_match.group(1) if status_match else "",
                theatre=venue.group(1) if venue else "",
                year=year,
            )
        )
    return records


def _same_year(left: int | None, right: int | None) -> bool:
    if left is None or right is None:
        return True
    return abs(left - right) <= 1


def find_existing_production(
    records: Iterable[RecordRef],
    title: str,
    opening: date | None,
    theatre: str,
) -> tuple[RecordRef | None, list[RecordRef]]:
    """Match title + opening year/date + theatre, never title alone.

    Returns ``(match, ambiguous)``. ``match`` is None when there is no record or
    when more than one record satisfies the title/year gate without a decisive
    theatre or exact-date tie-break.
    """
    key = title_key(title)
    considered: list[tuple[int, RecordRef]] = []
    for record in records:
        if not _significant_variant(key, record.title_key):
            continue
        if not _same_year(record.year, opening.year if opening else None):
            continue
        score = 0
        if record.title_key == key:
            score += 2
        if opening and record.opening and record.opening == opening:
            score += 8
        elif opening and record.opening and abs((record.opening - opening).days) <= 14:
            score += 5
        if theatre and record.theatre and venue_key(record.theatre) == venue_key(theatre):
            score += 4
        considered.append((score, record))
    if not considered:
        return None, []
    considered.sort(key=lambda item: (item[0], item[1].opening or date.min), reverse=True)
    best_score = considered[0][0]
    best = [record for score, record in considered if score == best_score]
    # A bare title + year is not an identity: it may be a different house, a
    # transfer, or two productions of the same play in one season. Require a
    # date or theatre agreement before treating the production as known.
    if best_score >= 4:
        if len(best) == 1:
            return best[0], []
        return None, best
    return None, [record for _, record in considered]


# --------------------------------------------------------------------------- #
# Discovery candidates
# --------------------------------------------------------------------------- #


@dataclass
class Candidate:
    title: str
    opening: date | None
    preview: date | None = None
    closing: date | None = None
    theatre: str = ""
    playbill_key: str | None = None
    uri: str | None = None
    categories: tuple[str, ...] = ()
    notes: str = ""
    first_week: date | None = None
    last_week: date | None = None
    sources: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def title_key(self) -> str:
        return title_key(self.title)

    @property
    def anchor(self) -> date | None:
        return self.opening or self.first_week


@dataclass(frozen=True)
class Skipped:
    title: str
    opening: date | None
    theatre: str
    reason: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "opening": _iso_or_none(self.opening),
            "theatre": self.theatre,
            "reason": self.reason,
        }


def _candidate_identity(candidate: Candidate) -> tuple[str, str, str]:
    anchor = candidate.anchor
    return (
        candidate.title_key,
        anchor.isoformat() if anchor else "",
        venue_key(candidate.theatre),
    )


def _entry_candidates(
    records: list[RecordRef],
    entries: dict[str, ShowEntry],
    since: date,
) -> tuple[list[Candidate], list[Skipped]]:
    candidates: list[Candidate] = []
    skipped: list[Skipped] = []
    for key, entry in entries.items():
        opening = entry.open_date
        if opening is None:
            # An undated archival entry is not a monthly discovery candidate.
            # Only report it when another date puts it inside the window.
            relevant = any(
                value and value >= since
                for value in (entry.preview_date, entry.close_date)
            )
            if relevant:
                skipped.append(
                    Skipped(entry.title, None, entry.venue, "no-playbill-opening-date")
                )
            continue
        if opening < since:
            continue
        found, ambiguous = find_existing_production(records, entry.title, opening, entry.venue)
        if found is not None:
            continue
        if ambiguous:
            skipped.append(
                Skipped(
                    entry.title,
                    opening,
                    entry.venue,
                    f"ambiguous-existing-record ({', '.join(r.slug for r in ambiguous[:3])})",
                )
            )
            continue
        candidates.append(
            Candidate(
                title=entry.title,
                opening=opening,
                preview=entry.preview_date,
                closing=entry.close_date,
                theatre=entry.venue,
                playbill_key=key,
                uri=entry.uri,
                categories=tuple(entry.categories),
                notes=entry.notes,
                sources=("playbill-index",),
            )
        )
    return candidates, skipped


def _runs(entries: list[tuple[date, WeeklyShow]]) -> list[list[tuple[date, WeeklyShow]]]:
    entries.sort(key=lambda item: item[0])
    runs: list[list[tuple[date, WeeklyShow]]] = []
    for week, row in entries:
        if runs and week - runs[-1][-1][0] <= RUN_GAP:
            runs[-1].append((week, row))
        else:
            runs.append([(week, row)])
    return runs


def _record_overlaps(
    records: Iterable[RecordRef], title: str, start: date, end: date
) -> list[RecordRef]:
    key = title_key(title)
    found: list[RecordRef] = []
    for record in records:
        if not _significant_variant(key, record.title_key):
            continue
        run_start = record.opening or date.min
        run_end = record.closing
        if run_end is None:
            # A missing closing date on an old record means the seed ended, not
            # that the production still runs. Do not let a 1928 play block 2024.
            run_end = (
                run_start + timedelta(days=365 * 40)
                if run_start < date.today() - timedelta(days=365 * 40)
                else date.max
            )
        if run_start <= end and run_end >= start:
            found.append(record)
    return found


def _box_candidates(
    records: list[RecordRef],
    cache_dir: Path,
    since: date,
) -> tuple[list[Candidate], list[Skipped]]:
    """Weekly runs that start near the cutoff and are absent from the corpus."""
    if not cache_dir.is_dir():
        return [], []
    try:
        reports = cached_reports(cache_dir)
    except (OSError, ValueError):
        return [], []
    if not reports:
        return [], []

    by_title: dict[str, list[tuple[date, WeeklyShow]]] = {}
    names: dict[str, dict[str, int]] = {}
    houses: dict[str, dict[str, int]] = {}
    for report in reports:
        for row in report.shows:
            if not row.show.strip():
                continue
            key = normalise_title(row.show)
            by_title.setdefault(key, []).append((report.week, row))
            names.setdefault(key, {})[row.show.strip()] = (
                names.setdefault(key, {}).get(row.show.strip(), 0) + 1
            )
            if row.theatre:
                houses.setdefault(key, {})[row.theatre.strip()] = (
                    houses.setdefault(key, {}).get(row.theatre.strip(), 0) + 1
                )

    candidates: list[Candidate] = []
    skipped: list[Skipped] = []
    for key, entries in by_title.items():
        for run in _runs(entries):
            first_week, last_week = run[0][0], run[-1][0]
            # A new production shows up at or shortly before the cutoff (its
            # first preview). Older runs are not "newly opened" jobs.
            if first_week < since - MATCH_WINDOW or last_week < since:
                continue
            title = max(names[key], key=lambda value: names[key][value])
            theatre = (
                max(houses[key], key=lambda value: houses[key][value])
                if houses.get(key)
                else ""
            )
            overlap = _record_overlaps(
                records,
                title,
                first_week - MATCH_WINDOW,
                last_week + MATCH_WINDOW,
            )
            if overlap:
                continue
            candidates.append(
                Candidate(
                    title=title,
                    opening=None,
                    theatre=theatre,
                    first_week=first_week,
                    last_week=last_week,
                    sources=("playbill-weekly",),
                )
            )
    return candidates, skipped


def _entry_for_run(
    entries: dict[str, ShowEntry], run: Candidate
) -> tuple[str, ShowEntry] | None:
    """Find the Playbill entry that anchors a box-office run."""
    opening = run.opening or run.first_week
    if opening is None:
        return None
    ranked: list[tuple[int, str, ShowEntry]] = []
    for key, entry in entries.items():
        if entry.open_date is None:
            continue
        if not _significant_variant(title_key(run.title), title_key(entry.title)):
            continue
        if not _same_year(entry.open_date.year, opening.year):
            continue
        score = 0
        if entry.open_date == opening:
            score += 8
        elif abs((entry.open_date - opening).days) <= 21:
            score += 5
        elif abs((entry.open_date - opening).days) <= 120:
            score += 2
        if run.theatre and entry.venue and venue_key(entry.venue) == venue_key(run.theatre):
            score += 4
        if score:
            ranked.append((score, key, entry))
    if not ranked:
        return None
    ranked.sort(key=lambda item: (item[0], item[2].open_date or date.min), reverse=True)
    if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        return None
    return ranked[0][1], ranked[0][2]


def merge_candidates(
    entries: dict[str, ShowEntry],
    candidates: list[Candidate],
) -> list[Candidate]:
    """Deduplicate overlapping Playbill and box-office evidence.

    The key is title + opening (or first reported week) + theatre. A box-office
    run that agrees with a Playbill entry is folded into that entry so the
    record gets one anchor and one set of dates.
    """
    merged: dict[tuple[str, str, str], Candidate] = {}
    for candidate in candidates:
        if candidate.playbill_key is None and candidate.first_week is not None:
            anchor = _entry_for_run(entries, candidate)
            if anchor:
                key, entry = anchor
                candidate = Candidate(
                    title=entry.title,
                    opening=entry.open_date,
                    preview=entry.preview_date,
                    closing=entry.close_date,
                    theatre=entry.venue or candidate.theatre,
                    playbill_key=key,
                    uri=entry.uri,
                    categories=tuple(entry.categories),
                    notes=entry.notes,
                    first_week=candidate.first_week,
                    last_week=candidate.last_week,
                    sources=_combine_sources((*candidate.sources, "playbill-index")),
                    warnings=candidate.warnings,
                )
        identity = _candidate_identity(candidate)
        existing = merged.get(identity)
        if existing is None:
            merged[identity] = candidate
            continue
        merged[identity] = Candidate(
            title=existing.title,
            opening=existing.opening or candidate.opening,
            preview=existing.preview or candidate.preview,
            closing=existing.closing or candidate.closing,
            theatre=existing.theatre or candidate.theatre,
            playbill_key=existing.playbill_key or candidate.playbill_key,
            uri=existing.uri or candidate.uri,
            categories=existing.categories or candidate.categories,
            notes=existing.notes or candidate.notes,
            first_week=min(
                value for value in (existing.first_week, candidate.first_week, date.max) if value
            ) if (existing.first_week or candidate.first_week) else None,
            last_week=max(
                value for value in (existing.last_week, candidate.last_week, date.min) if value
            ) if (existing.last_week or candidate.last_week) else None,
            sources=_combine_sources((*existing.sources, *candidate.sources)),
            warnings=_combine_sources((*existing.warnings, *candidate.warnings)),
        )
    return sorted(
        merged.values(),
        key=lambda candidate: (
            candidate.anchor or date.min,
            candidate.title.casefold(),
            candidate.theatre.casefold(),
        ),
    )


# --------------------------------------------------------------------------- #
# Rendering a discovered record
# --------------------------------------------------------------------------- #


@dataclass
class RenderedRecord:
    candidate: Candidate
    path: Path
    text: str
    warnings: list[str] = field(default_factory=list)


def _show_type(entry: ShowEntry | None, title: str) -> str:
    text = " ".join(entry.categories if entry else ()).casefold()
    if "musical" in text:
        return "musical"
    if "play" in text:
        return "play"
    if "revue" in text:
        return "revue"
    if "special" in text:
        return "special"
    return ""


def _is_revival(records: list[RecordRef], candidate: Candidate, entry: ShowEntry | None) -> bool:
    text = " ".join(entry.categories if entry else ()).casefold()
    if "revival" in text:
        return True
    key = candidate.title_key
    opening = candidate.anchor
    if opening is None:
        return False
    return any(
        _significant_variant(key, record.title_key)
        and record.opening is not None
        and record.opening < opening
        for record in records
    )


def _load_credits(
    cache_dir: Path,
    show_id: str,
    entry: ShowEntry | None,
    fetch: bool,
) -> Credits:
    credits = cached_credits(cache_dir, show_id)
    if credits is not None:
        return credits
    if fetch and entry is not None and entry.uri:
        try:
            return fetch_credits(entry, cache_dir, show_id)
        except OSError:
            pass
    return Credits()


def _official_for(
    index: OfficialSiteIndex, show: Show, slug: str
) -> OfficialSite | None:
    try:
        return index.match(show, slug)
    except (AttributeError, TypeError):
        return None


def _build_show(
    candidate: Candidate,
    entry: ShowEntry | None,
    records: list[RecordRef],
    people: dict[str, Person],
    theatres: dict[str, Theatre],
    credits: Credits,
) -> tuple[Show, list[Person]]:
    opening = candidate.opening
    closing = candidate.closing
    if closing and opening and (closing <= opening or _placeholder(closing)):
        closing = None
    theatre = theatre_for(candidate.theatre, theatres) if candidate.theatre else None
    show_id = candidate.playbill_key or (
        f"pb-{_fold(candidate.title)[:40]}-{opening.isoformat()}" if opening else ""
    )
    performances = _int_from_notes(_NOTES_PERFS, candidate.notes)
    previews = _int_from_notes(_NOTES_PREVIEWS, candidate.notes)
    revival = _is_revival(records, candidate, entry)
    show = Show(
        id=show_id,
        title=candidate.title,
        opening_date=opening,
        closing_date=closing,
        preview_date=(
            candidate.preview
            if candidate.preview and opening and candidate.preview <= opening
            else None
        ),
        theatre_id=theatre.id if theatre else "",
        theatre_name=theatre.name if theatre else candidate.theatre,
        show_type=_show_type(entry, candidate.title),
        production_type="revival" if revival else "original",
        revival=revival,
        performances=performances,
        intermissions=None,
        run_minutes=None,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=(),
        discovered=True,
        box_start=candidate.first_week,
        box_end=candidate.last_week,
        previews=previews,
    )
    by_name = person_index(people)
    new_credits, new_people = fill_playbill(show, credits, people, by_name)
    show.credits = tuple(
        Credit(credit.person_id, _canonical_role(credit.role), credit.character)
        for credit in new_credits
    )
    return show, new_people


def _validate_rendered(text: str, schema: dict[str, Any]) -> list[str]:
    front = read_front_matter_text_from_text(text)
    if front is None:
        return ["missing YAML front matter"]
    try:
        data = yaml.safe_load(front)
    except yaml.YAMLError as exc:
        return [f"invalid YAML: {exc}"]
    if not isinstance(data, dict):
        return ["front matter is not a mapping"]
    errors = validate_front_matter(data, schema)
    serialized = "\n".join(_yaml(data))
    if serialized != front.rstrip("\n"):
        errors.append("front matter does not round-trip through the renderer")
    return errors


def read_front_matter_text_from_text(text: str) -> str | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end < 0:
        return None
    return text[4:end]


def render_discovered_record(
    candidate: Candidate,
    entry: ShowEntry | None,
    records: list[RecordRef],
    people: dict[str, Person],
    theatres: dict[str, Theatre],
    cache_dir: Path,
    box_dataset: GrossDataset | None,
    wiki_index: dict[str, WikiMatch],
    official_index: OfficialSiteIndex,
    schema: dict[str, Any],
    fetch: bool = False,
    shows_dir: Path = DEFAULT_SHOWS,
) -> RenderedRecord:
    credits = _load_credits(
        cache_dir / "playbill_credits",
        candidate.playbill_key or "",
        entry,
        fetch,
    )
    show, new_people = _build_show(candidate, entry, records, people, theatres, credits)
    people.update({person.id: person for person in new_people})
    warnings: list[str] = []
    if not credits.cast:
        warnings.append("no-playbill-cast")

    box = match_box_office(show, box_dataset) if box_dataset else None
    wiki = wiki_index.get(show.id)
    if wiki is not None and not wiki.pageid:
        wiki = None
    if wiki is None and fetch:
        try:
            resolved = resolve_all(
                [show],
                cache_dir / "wikipedia" / "index.json",
                cache_dir / "wikipedia" / "pages",
                progress=False,
            )
            wiki = resolved.get(show.id)
        except OSError:
            wiki = None
    synopsis = cached_synopsis(cache_dir / "playbill_synopsis", candidate.playbill_key or show.id)
    slug = file_slug(show)
    official = _official_for(official_index, show, slug)
    text = render_show(
        show,
        people,
        theatres,
        wiki=wiki,
        box_office=box,
        synopsis=synopsis,
        official=official,
    )
    errors = _validate_rendered(text, schema)
    if errors:
        raise ValueError("; ".join(errors))
    if not wiki:
        warnings.append("no-wikipedia-match")
    if not official:
        warnings.append("no-official-site")
    if box is None:
        warnings.append("no-box-office")
    year = show.opening_year
    path = shows_dir / (str(year) if year else "undated") / f"{slug}.md"
    return RenderedRecord(candidate=candidate, path=path, text=text, warnings=warnings)


# --------------------------------------------------------------------------- #
# Front-matter validation (draft 2020-12 subset used by the schema)
# --------------------------------------------------------------------------- #


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _type_matches(value: Any, expected: str) -> bool:
    actual = _json_type(value)
    if expected == "number":
        return actual in {"number", "integer"}
    return actual == expected


def _resolve(pointer: str, schema: dict[str, Any]) -> dict[str, Any]:
    if not pointer.startswith("#/"):
        raise KeyError(pointer)
    node: Any = schema
    for part in pointer[2:].split("/"):
        node = node[part]
    if not isinstance(node, dict):
        raise KeyError(pointer)
    return node


def validate_front_matter(data: Any, schema: dict[str, Any]) -> list[str]:
    """Validate enough of JSON Schema draft 2020-12 for schema v4.

    The repository has no ``jsonschema`` dependency, and the schema only uses
    type, required, additionalProperties, const, enum, pattern, minLength,
    minimum, properties, items and local ``$ref``. This keeps the check honest
    without adding a package to the build.
    """
    errors: list[str] = []

    def walk(value: Any, node: dict[str, Any], path: str) -> None:
        if "$ref" in node:
            try:
                walk(value, _resolve(node["$ref"], schema), path)
            except KeyError:
                errors.append(f"{path}: unresolved $ref {node['$ref']}")
            return
        expected = node.get("type")
        if expected is not None:
            types = expected if isinstance(expected, list) else [expected]
            if not any(_type_matches(value, item) for item in types):
                errors.append(f"{path}: expected {'/'.join(types)}, got {_json_type(value)}")
                return
        if "const" in node and value != node["const"]:
            errors.append(f"{path}: expected {node['const']!r}")
        if "enum" in node and value not in node["enum"]:
            errors.append(f"{path}: {value!r} is not one of {node['enum']}")
        if isinstance(value, str):
            if "minLength" in node and len(value) < node["minLength"]:
                errors.append(f"{path}: shorter than {node['minLength']}")
            if "pattern" in node and re.search(node["pattern"], value) is None:
                errors.append(f"{path}: does not match {node['pattern']}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in node and value < node["minimum"]:
                errors.append(f"{path}: below minimum {node['minimum']}")
        if isinstance(value, dict):
            required = node.get("required", [])
            for key in required:
                if key not in value:
                    errors.append(f"{path}: missing required key {key}")
            properties = node.get("properties", {})
            if node.get("additionalProperties") is False:
                for key in value:
                    if key not in properties:
                        errors.append(f"{path}: unexpected key {key}")
            for key, item in value.items():
                if key in properties:
                    walk(item, properties[key], f"{path}.{key}" if path else key)
        if isinstance(value, list) and "items" in node:
            for index, item in enumerate(value):
                walk(item, node["items"], f"{path}[{index}]")

    walk(data, schema, "")
    return errors


# --------------------------------------------------------------------------- #
# Backfill: parsing and targeted updates
# --------------------------------------------------------------------------- #


@dataclass
class RecordDocument:
    path: Path
    reference: RecordRef
    front: dict[str, Any]
    body: str


def load_document(
    path: Path,
    shows_dir: Path = DEFAULT_SHOWS,
    reference: RecordRef | None = None,
) -> RecordDocument:
    text = path.read_text(encoding="utf-8")
    front_text = read_front_matter_text_from_text(text)
    if front_text is None:
        raise ValueError(f"{path}: missing YAML front matter")
    front = yaml.safe_load(front_text)
    if not isinstance(front, dict):
        raise ValueError(f"{path}: front matter is not a mapping")
    if reference is None:
        reference = _reference_from_front(path, front)
    body = text[text.find("\n---\n", 4) + len("\n---\n") :]
    return RecordDocument(path=path, reference=reference, front=front, body=body)


def _reference_from_front(path: Path, front: dict[str, Any]) -> RecordRef:
    dates = front.get("dates") or {}
    venues = (front.get("venues") or {}).get("broadway") or []
    opening = _date(dates.get("opening"))
    return RecordRef(
        path=path,
        id=str(front.get("id") or path.stem),
        title=str(front.get("title") or ""),
        slug=str(front.get("slug") or path.stem),
        opening=opening,
        closing=_date(dates.get("closing")),
        preview=_date(dates.get("preview_start")),
        status=str(front.get("status") or ""),
        theatre=str((venues[0] or {}).get("name") or "") if venues else "",
        year=(
            opening.year
            if opening
            else (int(path.parent.name) if path.parent.name.isdigit() else None)
        ),
    )


def select_backfill_targets(
    records: Iterable[RecordRef],
    today: date,
    recent_days: int = DEFAULT_RECENT_DAYS,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> list[RecordRef]:
    """Open-ended, future-closing or recently opened productions."""
    selected: list[RecordRef] = []
    recent_cutoff = today - timedelta(days=recent_days)
    for record in records:
        if record.status == "never-opened":
            continue
        if record.status == "open-ended" or record.closing is None:
            selected.append(record)
            continue
        if record.closing >= today - timedelta(days=horizon_days):
            selected.append(record)
            continue
        if record.opening and record.opening >= recent_cutoff:
            selected.append(record)
    return sorted(
        selected,
        key=lambda record: (record.opening or date.min, record.slug),
    )


def _show_for_match(front: dict[str, Any]) -> Show:
    dates = front.get("dates") or {}
    counts = front.get("counts") or {}
    venues = (front.get("venues") or {}).get("broadway") or []
    venue = venues[0] if venues else {}
    return Show(
        id=str(front.get("id") or ""),
        title=str(front.get("title") or ""),
        opening_date=_date(dates.get("opening")),
        closing_date=_date(dates.get("closing")),
        preview_date=_date(dates.get("preview_start")),
        theatre_id="",
        theatre_name=str(venue.get("name") or ""),
        show_type=str(front.get("show_type") or ""),
        production_type=str(front.get("production_type") or ""),
        revival=bool(front.get("is_revival")),
        performances=counts.get("performances"),
        intermissions=counts.get("intermissions"),
        run_minutes=front.get("runtime_minutes"),
        never_opened=front.get("status") == "never-opened",
        pre_broadway=bool((front.get("venues") or {}).get("pre_broadway", {}).get("flagged")),
        other_titles="; ".join(front.get("aliases") or []),
        credits=(),
        previews=counts.get("previews"),
    )


def _rank_entries_for_record(
    content: dict[str, Any], entries: dict[str, ShowEntry]
) -> list[tuple[int, str, ShowEntry]]:
    opening = _date((content.get("dates") or {}).get("opening"))
    title = str(content.get("title") or "")
    venues = (content.get("venues") or {}).get("broadway") or []
    theatre = str((venues[0] or {}).get("name") or "") if venues else ""
    ranked: list[tuple[int, str, ShowEntry]] = []
    for key, entry in entries.items():
        if entry.open_date is None or opening is None:
            continue
        if not _significant_variant(title_key(title), title_key(entry.title)):
            continue
        if not _same_year(entry.open_date.year, opening.year):
            continue
        score = 0
        if entry.open_date == opening:
            score += 8
        elif abs((entry.open_date - opening).days) <= 14:
            score += 5
        elif abs((entry.open_date - opening).days) <= 120:
            score += 2
        if theatre and entry.venue and venue_key(entry.venue) == venue_key(theatre):
            score += 4
        if score:
            ranked.append((score, key, entry))
    ranked.sort(key=lambda item: (item[0], item[2].open_date or date.min), reverse=True)
    return ranked


def _entry_for_record(
    content: dict[str, Any], entries: dict[str, ShowEntry]
) -> tuple[str, ShowEntry] | None:
    ranked = _rank_entries_for_record(content, entries)
    if not ranked:
        return None
    if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        return None
    return ranked[0][1], ranked[0][2]


def _people_from_front(front: dict[str, Any]) -> dict[str, Person]:
    people: dict[str, Person] = {}
    groups = (front.get("people") or {})
    for name_key, display_key in (
        ("cast", "performer"),
        ("understudies", "performer"),
        ("replacements", "name"),
        ("creative", "name"),
        ("producers", "name"),
        ("crew", "name"),
        ("orchestra", "performer"),
        ("guest_appearances", "name"),
    ):
        for row in groups.get(name_key) or []:
            person_id = row.get("person_id")
            name = row.get(display_key)
            if person_id and name:
                people.setdefault(str(person_id), Person(str(person_id), str(name), ""))
    return people


def _credits_from_front(front: dict[str, Any]) -> tuple[Credit, ...]:
    people = front.get("people") or {}
    rows: list[Credit] = []
    for row in people.get("cast") or []:
        rows.append(
            Credit(
                str(row.get("person_id") or ""),
                "Performer",
                row.get("character") or None,
            )
        )
    for row in people.get("understudies") or []:
        rows.append(
            Credit(
                str(row.get("person_id") or ""),
                "Understudy",
                row.get("character") or None,
            )
        )
    for row in people.get("replacements") or []:
        rows.append(
            Credit(
                str(row.get("person_id") or ""),
                str(row.get("role") or "Replacement Performer"),
                row.get("character") or None,
            )
        )
    for group in ("creative", "producers", "crew"):
        for row in people.get(group) or []:
            rows.append(Credit(str(row.get("person_id") or ""), str(row.get("role") or ""), None))
    for row in people.get("orchestra") or []:
        rows.append(Credit(str(row.get("person_id") or ""), str(row.get("instrument") or ""), None))
    return tuple(rows)


def _box_from_front(front: dict[str, Any]) -> BoxOffice | None:
    data = front.get("box_office") or {}
    weeks = data.get("weekly") or []
    if not weeks:
        return None
    return BoxOffice(
        source=str(data.get("source") or ""),
        weeks=tuple(
            Week(
                week=_date(row.get("week")),
                gross=row.get("gross"),
                attendance=row.get("attendance"),
                capacity_pct=row.get("capacity_pct"),
                performances=row.get("performances"),
            )
            for row in weeks
            if _date(row.get("week"))
        ),
        coverage_end=_date(data.get("coverage_end")),
    )


def _merge_box_office(existing: dict[str, Any], new: BoxOffice | None) -> dict[str, Any]:
    """Union weekly rows, preserving every existing value; add only new weeks."""
    if new is None or not new.weeks:
        return existing
    rows = list(existing.get("weekly") or [])
    known = {row.get("week") for row in rows}
    added = 0
    for week in new.weeks:
        if week.week.isoformat() in known:
            continue
        rows.append(
            {
                "week": week.week.isoformat(),
                "gross": week.gross,
                "attendance": week.attendance,
                "capacity_pct": week.capacity_pct,
                "performances": week.performances,
            }
        )
        added += 1
    if not added:
        return existing
    rows.sort(key=lambda row: row.get("week") or "")
    source = _combine_source(existing.get("source"), new.source)
    coverage = existing.get("coverage_end")
    if new.coverage_end and (coverage is None or new.coverage_end.isoformat() > coverage):
        coverage = new.coverage_end.isoformat()
    merged = BoxOffice(
        source=source or "",
        weeks=tuple(
            Week(
                week=_date(row["week"]),
                gross=row.get("gross"),
                attendance=row.get("attendance"),
                capacity_pct=row.get("capacity_pct"),
                performances=row.get("performances"),
            )
            for row in rows
            if _date(row.get("week"))
        ),
        coverage_end=_date(coverage),
    )
    return _box_office(merged)


def _official_source(front: dict[str, Any]) -> dict[str, Any] | None:
    for source in front.get("sources") or []:
        if source.get("id") == "official-site":
            return source
    return None


def _source_entry(front: dict[str, Any], source_id: str) -> dict[str, Any] | None:
    for source in front.get("sources") or []:
        if source.get("id") == source_id:
            return source
    return None


def _add_source_field(front: dict[str, Any], source_id: str, fields: list[str]) -> bool:
    source = _source_entry(front, source_id)
    if source is None:
        front.setdefault("sources", []).append({"id": source_id, "fields": list(fields)})
        return True
    changed = False
    for value in fields:
        if value not in source["fields"]:
            source["fields"].append(value)
            changed = True
    return changed


def _add_people_rows(
    front: dict[str, Any],
    credits: Credits,
    people: dict[str, Person],
    today: date,
    by_name: dict[str, str],
) -> list[str]:
    """Return human-readable additions and mutate the given front matter."""
    show = _show_for_match(front)
    show.credits = _credits_from_front(front)
    new_credits, new_people = fill_playbill(show, credits, people, by_name)
    people.update({person.id: person for person in new_people})
    names = (front.get("people") or {})
    cast = names.setdefault("cast", [])
    understudies = names.setdefault("understudies", [])
    replacements = names.setdefault("replacements", [])
    creative = names.setdefault("creative", [])
    producers = names.setdefault("producers", [])
    crew = names.setdefault("crew", [])
    orchestra = names.setdefault("orchestra", [])
    additions: list[str] = []

    def person_id_for(credit: Credit) -> str:
        return str(credit.person_id or "")

    def display(credit: Credit) -> str:
        person = people.get(person_id_for(credit))
        return person.name if person else person_id_for(credit)

    def already(
        rows: list[dict[str, Any]],
        person_id: str,
        name: str,
        key: str,
        value: str,
    ) -> bool:
        norm = person_key(name)
        for row in rows:
            row_id = str(row.get("person_id") or "")
            row_name = str(row.get("performer") or row.get("name") or "")
            if person_id and row_id == person_id:
                return True
            if norm and person_key(row_name) == norm:
                return True
            if row.get(key) == value and (person_id == row_id or person_key(row_name) == norm):
                return True
        return False

    for credit in new_credits:
        person_id = person_id_for(credit)
        name = display(credit)
        character = credit.character or "Unnamed role"
        if credit.role.lower() == "performer":
            if already(cast, person_id, name, "character", character):
                continue
            cast.append(
                {
                    "character": character,
                    "performer": name,
                    "person_id": person_id,
                    "billing": None,
                    "start": None,
                    "end": None,
                    "note": None,
                }
            )
            additions.append(f"cast: {name} as {character}")
        elif credit.role.lower().startswith("replacement"):
            if already(replacements, person_id, name, "character", character):
                continue
            replacements.append(
                {
                    "role": credit.role,
                    "name": name,
                    "person_id": person_id,
                    "character": character,
                }
            )
            additions.append(f"replacement: {name} as {character}")
        elif credit.role.lower().startswith("understud"):
            if already(understudies, person_id, name, "character", character):
                continue
            understudies.append(
                {
                    "character": character,
                    "performer": name,
                    "person_id": person_id,
                    "covers": None,
                    "start": None,
                    "end": None,
                }
            )
            additions.append(f"understudy: {name} for {character}")
        else:
            role = _canonical_role(credit.role)
            bucket = department(role)
            if bucket in {"music", "writing", "direction", "design"}:
                if already(creative, person_id, name, "role", role):
                    continue
                creative.append(
                    {
                        "department": bucket,
                        "role": role,
                        "name": name,
                        "person_id": person_id,
                    }
                )
                additions.append(f"creative: {name} — {role}")
            elif bucket == "production":
                if already(producers, person_id, name, "role", role):
                    continue
                producers.append({"role": role, "name": name, "person_id": person_id})
                additions.append(f"producer: {name} — {role}")
            elif bucket == "orchestra":
                if already(orchestra, person_id, name, "instrument", role):
                    continue
                orchestra.append(
                    {
                        "instrument": role,
                        "performer": name,
                        "person_id": person_id,
                        "chair": None,
                    }
                )
                additions.append(f"orchestra: {name} — {role}")
            else:
                if already(crew, person_id, name, "role", role):
                    continue
                crew.append({"role": role, "name": name, "person_id": person_id})
                additions.append(f"crew: {name} — {role}")
    return additions


def _remove_flag(front: dict[str, Any], flag: str) -> bool:
    flags = front.get("flags") or []
    if flag in flags:
        flags.remove(flag)
        return True
    return False


def _drop_gap(front: dict[str, Any], text: str) -> bool:
    gaps = front.get("gaps") or []
    if text in gaps:
        gaps.remove(text)
        return True
    return False


def _section_text(lines: list[str]) -> str:
    return "\n".join(lines) + "\n"


def _replace_section(body: str, heading: str, lines: list[str]) -> str:
    pattern = re.compile(rf"^## {re.escape(heading)}\s*$", re.M)
    match = pattern.search(body)
    if match is None:
        return body.rstrip("\n") + "\n\n" + _section_text(lines)
    next_match = re.search(r"^## ", body[match.end() :], re.M)
    end = match.end() + next_match.start() if next_match else len(body)
    return body[: match.start()] + _section_text(lines) + body[end:]


def _section(body: str, heading: str) -> str:
    pattern = re.compile(rf"^## {re.escape(heading)}\s*$", re.M)
    match = pattern.search(body)
    if match is None:
        return ""
    next_match = re.search(r"^## ", body[match.end() :], re.M)
    end = match.end() + next_match.start() if next_match else len(body)
    return body[match.start() : end]


def _understudy_labels(body: str) -> dict[tuple[str, str], str]:
    labels: dict[tuple[str, str], str] = {}
    section = _section(body, "Understudies, Standbys and Swings")
    for line in section.splitlines():
        if not line.startswith("|") or line.startswith("| ---") or line.startswith("| Character"):
            continue
        cells = [cell.strip().replace("\\|", "|") for cell in line.strip("|").split("|")]
        if len(cells) >= 3:
            labels[(cells[0], cells[1])] = cells[2]
    return labels


def _apply_official(body: str, official: OfficialSite | None) -> str:
    if official is None:
        return body
    line = f"**Official website:** [{official.label}]({official.url})"
    if official.archived_url:
        line += f" · [archived]({official.archived_url})"
    existing = re.search(r"^\*\*Official website:\*\*.*$", body, re.M)
    if existing:
        return body[: existing.start()] + line + body[existing.end() :]
    subtitle = re.search(r"^\*[^\n]*\*$", body, re.M)
    if subtitle:
        return body[: subtitle.end()] + "\n\n" + line + body[subtitle.end() :]
    return body


def _append_source_lines(body: str, lines: Iterable[str]) -> str:
    lines = [line for line in lines if line and line not in body]
    if not lines:
        return body
    section = _section(body, "Sources")
    addition = "\n".join(lines)
    if not section:
        return body.rstrip("\n") + "\n\n## Sources\n\n" + addition + "\n"
    start = body.find(section)
    end = start + len(section)
    stripped = section.rstrip("\n")
    new_section = stripped + "\n" + addition + "\n\n"
    return body[:start] + new_section + body[end:]


def _official_source_line(official: OfficialSite) -> str:
    line = f"- `official-site` — [Official website]({official.url})"
    if official.archived_url:
        line += f" ([archived]({official.archived_url}))"
    return line + "."


def _box_source_line(source: str) -> str:
    if "variety-weekly" in source:
        return (
            "- `variety-weekly` — Variety's weekly Broadway gross reports "
            "(Internet Archive scans, 1948-1961), merged with Playbill's later table."
        )
    if source == "playbill-weekly":
        return "- `playbill-weekly` — weekly Broadway box-office reports."
    return f"- `{source}` — weekly Broadway box-office reports."


def _render_sections(
    front: dict[str, Any],
    body: str,
    official: OfficialSite | None,
    new_source_lines: list[str],
) -> str:
    dates = front.get("dates") or {}
    counts = front.get("counts") or {}
    venues = front.get("venues") or {}
    broadway_rows = venues.get("broadway") or []
    pre_rows = (venues.get("pre_broadway") or {}).get("engagements") or []
    broadway = [
        VenueRun(
            name=row.get("name") or "",
            city=row.get("city"),
            start=_date(row.get("start")),
            end=_date(row.get("end")),
            note=row.get("note"),
        )
        for row in broadway_rows
    ]
    pre = [
        VenueRun(
            name=row.get("name") or "",
            city=row.get("city"),
            start=_date(row.get("start")),
            end=_date(row.get("end")),
            note=row.get("note"),
        )
        for row in pre_rows
    ]
    show = _show_for_match(front)
    show.opening_date = _date(dates.get("opening"))
    show.closing_date = _date(dates.get("closing"))
    show.preview_date = _date(dates.get("preview_start"))
    show.previews = counts.get("previews")
    show.performances = counts.get("performances")
    show.intermissions = counts.get("intermissions")
    show.run_minutes = front.get("runtime_minutes")

    people = _people_from_front(front)
    cast = [
        (row.get("character") or "Unnamed role", str(row.get("person_id") or ""), "Performer")
        for row in (front.get("people") or {}).get("cast") or []
    ]
    labels = _understudy_labels(body)
    understudies = [
        (
            row.get("character") or "Unnamed role",
            str(row.get("person_id") or ""),
            labels.get(
                (row.get("character") or "", row.get("performer") or ""),
                "Understudy/Swing",
            ),
        )
        for row in (front.get("people") or {}).get("understudies") or []
    ]
    replacements = [
        (
            row.get("character") or "Unnamed role",
            str(row.get("person_id") or ""),
            row.get("role") or "Replacement Performer",
        )
        for row in (front.get("people") or {}).get("replacements") or []
    ]
    box = _box_from_front(front)
    body = _replace_section(body, "Run", _run_section(show, broadway, pre))
    body = _replace_section(body, "Cast", _cast_table(cast, people))
    body = _replace_section(
        body, "Understudies, Standbys and Swings", _understudy_table(understudies, people)
    )
    body = _replace_section(body, "Cast Replacements", _replacement_table(replacements, people))
    body = _replace_section(body, "Box Office", _box_office_section(box))
    body = _replace_section(
        body,
        "Data Gaps",
        _gaps_section(front.get("gaps") or [], front.get("flags") or []),
    )
    body = _apply_official(body, official)
    return _append_source_lines(body, new_source_lines)


@dataclass
class BackfillUpdate:
    reference: RecordRef
    front: dict[str, Any]
    body: str
    text: str
    changes: list[dict[str, Any]] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.changes)


def _change(
    changes: list[dict[str, Any]], field_name: str, old: Any, new: Any, source: str
) -> None:
    if old == new:
        return
    changes.append({"field": field_name, "old": old, "new": new, "source": source})


def compute_backfill(
    document: RecordDocument,
    entries: dict[str, ShowEntry],
    box_dataset: GrossDataset | None,
    official_index: OfficialSiteIndex,
    seed_people: dict[str, Person],
    credits_cache: Path,
    today: date,
    fetch: bool = False,
    by_name: dict[str, str] | None = None,
) -> BackfillUpdate:
    front = copy.deepcopy(document.front)
    reference = document.reference
    changes: list[dict[str, Any]] = []
    people = seed_people
    if by_name is None:
        by_name = person_index(people)
    for person in _people_from_front(front).values():
        people.setdefault(person.id, person)
        by_name.setdefault(person_key(person.name), person.id)
    new_source_lines: list[str] = []

    if front.get("status") == "never-opened":
        return BackfillUpdate(reference=reference, front=front, body=document.body, text="")

    anchor = _entry_for_record(front, entries)
    entry = anchor[1] if anchor else None
    credit_key = anchor[0] if anchor else None

    dates = front.setdefault("dates", {})
    opening = _date(dates.get("opening"))
    old_closing = _date(dates.get("closing"))
    preview = _date(dates.get("preview_start"))

    # Opening and preview dates: fill only when unknown.
    if opening is None and entry and entry.open_date:
        if not _placeholder(entry.open_date):
            dates["opening"] = entry.open_date.isoformat()
            opening = entry.open_date
            _change(changes, "dates.opening", None, dates["opening"], "playbill")
            _remove_flag(front, "missing-opening-date")
            _drop_gap(front, "No opening date in the seed source.")
    if preview is None and entry and entry.preview_date:
        if (opening is None or entry.preview_date <= opening) and not _placeholder(
            entry.preview_date
        ):
            dates["preview_start"] = entry.preview_date.isoformat()
            _change(changes, "dates.preview_start", None, dates["preview_start"], "playbill")
            _drop_gap(front, "No preview start recorded; the preview count is also unknown.")

    # Closing date: fill a missing value, or extend a date that has already
    # passed. Never shorten a run and never overwrite a future announcement.
    if entry and entry.close_date and opening:
        candidate_close = entry.close_date
        if candidate_close > opening and not _placeholder(candidate_close):
            if old_closing is None:
                dates["closing"] = candidate_close.isoformat()
                _change(changes, "dates.closing", None, dates["closing"], "playbill")
            elif candidate_close > old_closing and old_closing <= today:
                dates["closing"] = candidate_close.isoformat()
                _change(
                    changes,
                    "dates.closing",
                    old_closing.isoformat(),
                    dates["closing"],
                    "playbill-extended",
                )
                old_closing = candidate_close
    closing = _date(dates.get("closing"))

    # Status follows the recorded dates; never-opened remains untouched.
    desired_status = "closed" if closing else "open-ended"
    if front.get("status") != desired_status:
        _change(changes, "status", front.get("status"), desired_status, "dates")
        front["status"] = desired_status

    # The Broadway run end mirrors a newly established closing date.
    broadway = (front.get("venues") or {}).get("broadway") or []
    if broadway and closing:
        first = broadway[0]
        old_end = _date(first.get("end"))
        if old_end is None or (old_closing and old_end == old_closing) or old_end < closing:
            if first.get("end") != closing.isoformat():
                _change(
                    changes,
                    "venues.broadway[0].end",
                    first.get("end"),
                    closing.isoformat(),
                    "dates",
                )
                first["end"] = closing.isoformat()

    # Counts printed in Playbill's notes are safe fills when the field is null.
    counts = front.setdefault("counts", {})
    if entry:
        performances = _int_from_notes(_NOTES_PERFS, entry.notes)
        previews = _int_from_notes(_NOTES_PREVIEWS, entry.notes)
        if counts.get("performances") is None and performances:
            counts["performances"] = performances
            _change(changes, "counts.performances", None, performances, "playbill-notes")
            _drop_gap(front, "No performance count recorded.")
        if counts.get("previews") is None and previews:
            counts["previews"] = previews
            _change(changes, "counts.previews", None, previews, "playbill-notes")
            _drop_gap(front, "Preview start is known but the number of previews is not recorded.")

    # Weekly box office: append only weeks the record does not already have.
    show = _show_for_match(front)
    new_box = match_box_office(show, box_dataset) if box_dataset else None
    old_box = front.get("box_office") or {}
    merged_box = _merge_box_office(old_box, new_box)
    if merged_box != old_box:
        old_weeks = int(old_box.get("weeks") or 0)
        new_weeks = int(merged_box.get("weeks") or 0)
        _change(
            changes,
            "box_office.weeks",
            old_weeks,
            new_weeks,
            new_box.source if new_box else "box-office",
        )
        front["box_office"] = merged_box
        _remove_flag(front, "no-box-office")
        _drop_gap(front, "No weekly grosses, ticket prices or attendance recorded.")
        if new_box:
            source_id = new_box.source
            if _add_source_field(front, source_id, ["box_office"]):
                new_source_lines.append(_box_source_line(source_id))

    # Credits: use the same Playbill helper as the full build so person ids stay
    # stable and new ids are only ever pbp- ids.
    credits = None
    if credit_key:
        credits = cached_credits(credits_cache, credit_key)
        if credits is None and fetch and entry is not None:
            try:
                credits = fetch_credits(entry, credits_cache, credit_key)
            except OSError:
                credits = None
    if credits is not None:
        additions = _add_people_rows(front, credits, people, today, by_name)
        if additions:
            for field_name, label in (
                ("people.cast", "cast"),
                ("people.understudies", "understudies"),
                ("people.replacements", "replacements"),
                ("people.creative", "creative"),
            ):
                bucket = [item for item in additions if item.startswith(label + ":")]
                if bucket:
                    _change(changes, field_name, "existing", f"{len(bucket)} added", "playbill")
            if _add_source_field(front, "playbill", ["credits"]):
                new_source_lines.append(
                    "- `playbill` — [Playbill production records](https://playbill.com/): "
                    "cast, understudies and production credits."
                )
            if (front.get("people") or {}).get("cast"):
                _remove_flag(front, "no-cast")
                _drop_gap(front, "No cast credits recorded.")
            if (front.get("people") or {}).get("understudies"):
                _remove_flag(front, "no-understudies")
                _drop_gap(front, "No understudies, standbys or swings recorded.")
            if front.get("people"):
                _remove_flag(front, "no-credits")

    # Official site: fill only when absent; a differing URL with a newer
    # registry retrieval date is also accepted, so manual edits are preserved
    # when the registry has no newer evidence.
    official = _official_for(official_index, show, str(front.get("slug") or reference.slug))
    existing_official = _official_source(front)
    if official is not None:
        if existing_official is None:
            source = {
                "id": "official-site",
                "fields": ["website"],
                "title": official.title,
                "url": official.url,
            }
            if official.archived_url:
                source["archived_url"] = official.archived_url
            if official.retrieved:
                source["retrieved"] = official.retrieved
            front.setdefault("sources", []).append(source)
            _change(changes, "sources.official-site", None, official.url, "official-site")
            new_source_lines.append(_official_source_line(official))
        elif existing_official.get("url") != official.url:
            old_retrieved = str(existing_official.get("retrieved") or "")
            new_retrieved = str(official.retrieved or "")
            if new_retrieved and (not old_retrieved or new_retrieved > old_retrieved):
                old_url = existing_official.get("url")
                existing_official["url"] = official.url
                existing_official["title"] = official.title
                existing_official["retrieved"] = official.retrieved
                if official.archived_url:
                    existing_official["archived_url"] = official.archived_url
                _change(
                    changes,
                    "sources.official-site.url",
                    old_url,
                    official.url,
                    "official-site",
                )

    if not changes:
        return BackfillUpdate(reference=reference, front=front, body=document.body, text="")

    changes.sort(key=lambda item: (item["field"], str(item["old"]), str(item["new"])))
    body = _render_sections(front, document.body, official, new_source_lines)
    front_text = "\n".join(_yaml(front)) + "\n"
    text = f"---\n{front_text}---\n{body}"
    return BackfillUpdate(reference=reference, front=front, body=body, text=text, changes=changes)


# --------------------------------------------------------------------------- #
# Safe writing and reports
# --------------------------------------------------------------------------- #


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    )
    try:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        os.replace(handle.name, path)
    finally:
        if not handle.closed:
            handle.close()
        if os.path.exists(handle.name):
            os.unlink(handle.name)


def _backup(path: Path, root: Path, backup_dir: Path, stamp: str) -> Path:
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = Path(path.name)
    destination = backup_dir / stamp / relative
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    return destination


def _stage(path: Path, root: Path, stage_dir: Path, text: str) -> Path:
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = Path(path.name)
    destination = stage_dir / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    return destination


def _write_report(report: dict[str, Any], json_output: bool, report_path: Path | None) -> None:
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(text + "\n", encoding="utf-8")
    if json_output:
        print(text)
    else:
        summary = report.get("summary") or {}
        if report["command"] == "discover":
            print(
                f"discover: {summary.get('candidates', 0)} candidate(s), "
                f"{summary.get('skipped', 0)} skipped, {summary.get('applied', 0)} applied, "
                f"{summary.get('staged', 0)} staged"
            )
            for row in report.get("candidates") or []:
                state = "would add" if row.get("status") == "planned" else row.get("status")
                print(
                    f"  {state}: {row['title']} ({row['opening'] or 'undated'}) "
                    f"at {row['theatre']}"
                )
            for row in report.get("skipped") or []:
                print(f"  skipped: {row['title']} — {row['reason']}")
        else:
            print(
                f"backfill: {summary.get('targets', 0)} target(s), "
                f"{summary.get('changed', 0)} changed, {summary.get('applied', 0)} applied, "
                f"{summary.get('skipped', 0)} skipped"
            )
            unchanged = 0
            for row in report.get("targets") or []:
                if row.get("changes"):
                    fields = ", ".join(change["field"] for change in row["changes"])
                    print(f"  {row['status']}: {row['title']} [{fields}]")
                elif row.get("status") == "unchanged":
                    unchanged += 1
            if unchanged:
                print(f"  {unchanged} target(s) unchanged")
            for row in report.get("skipped") or []:
                print(f"  skipped: {row['title']} — {row['reason']}")


def _state_path(base: Path, override: Path | None) -> Path:
    return override if override else base / "monthly" / "state.json"


def _load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _last_success(state: dict[str, Any], command: str) -> date | None:
    candidates = [
        (state.get(command) or {}).get("last_success"),
        state.get("last_success"),
    ]
    for value in candidates:
        parsed = _date(value)
        if parsed:
            return parsed
    return None


def _save_state(path: Path, command: str, when: date, count: int) -> None:
    state = _load_state(path)
    state.setdefault("version", 1)
    state["last_success"] = when.isoformat()
    state[command] = {"last_success": when.isoformat(), "count": count}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _reset_stage(stage_dir: Path) -> None:
    """Create the staging directory without deleting anything already there.

    A caller can point ``--stage-dir`` at an arbitrary scratch directory; the
    monthly jobs must never remove files they did not create. Proposed files
    are written by relative path, so a rerun overwrites its own previous
    proposal in place.
    """
    stage_dir.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- #
# Command implementations
# --------------------------------------------------------------------------- #


def _load_seed(data_dir: Path) -> tuple[dict[str, Person], dict[str, Theatre]]:
    try:
        dataset = Dataset.load(data_dir)
    except (FileNotFoundError, ValueError, OSError):
        return {}, {}
    return dict(dataset.people), dict(dataset.theatres)


def _load_box_dataset(cache: Path) -> GrossDataset | None:
    directory = cache / "playbill"
    if not directory.is_dir():
        return None
    try:
        return load_playbill(directory)
    except (OSError, ValueError):
        return None


def _load_schema(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _prefetch_credits(
    items: Iterable[tuple[str, ShowEntry]], cache_dir: Path, workers: int
) -> None:
    """Fetch missing credit lists in a bounded pool; failures are left uncached."""
    pending = [
        (key, entry)
        for key, entry in items
        if entry.uri and cached_credits(cache_dir, key) is None
    ]
    if not pending:
        return

    def task(item: tuple[str, ShowEntry]) -> None:
        key, entry = item
        try:
            fetch_credits(entry, cache_dir, key)
        except OSError:
            pass

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(task, pending))


def run_discover(
    *,
    shows_dir: Path = DEFAULT_SHOWS,
    cache: Path = DEFAULT_CACHE,
    data_dir: Path = DEFAULT_DATA,
    schema_path: Path = DEFAULT_SCHEMA,
    since: date | None = None,
    today: date | None = None,
    limit: int = 0,
    show_filter: str | None = None,
    apply: bool = False,
    fetch: bool = False,
    workers: int = 4,
    state_path: Path | None = None,
    stage_dir: Path | None = None,
    backup_dir: Path | None = None,
    json_output: bool = False,
    report_path: Path | None = None,
    use_state: bool = True,
) -> dict[str, Any]:
    today = today or date.today()
    state_file = _state_path(cache, state_path)
    state = _load_state(state_file) if use_state else {}
    since = (
        since
        or _last_success(state, "discover")
        or (today - timedelta(days=DEFAULT_SINCE_DAYS))
    )
    since = min(since, today)

    records = scan_records(shows_dir)
    entries_file = cache / "playbill_shows" / "entries.json"
    entries = load_entries(entries_file) if entries_file.is_file() else {}
    entry_candidates, entry_skipped = _entry_candidates(records, entries, since)
    box_candidates, box_skipped = _box_candidates(records, cache / "playbill", since)
    merged = merge_candidates(entries, entry_candidates + box_candidates)

    skipped = list(entry_skipped) + list(box_skipped)
    ready: list[Candidate] = []
    for candidate in merged:
        if candidate.playbill_key is None:
            skipped.append(
                Skipped(candidate.title, candidate.anchor, candidate.theatre, "no-playbill-anchor")
            )
            continue
        if candidate.opening is None:
            skipped.append(
                Skipped(candidate.title, None, candidate.theatre, "no-playbill-opening-date")
            )
            continue
        if candidate.opening < since:
            skipped.append(
                Skipped(candidate.title, candidate.opening, candidate.theatre, "opened-before-since")
            )
            continue
        ready.append(candidate)
    if show_filter:
        needle = show_filter.casefold()
        ready = [
            candidate
            for candidate in ready
            if needle in candidate.title.casefold()
            or needle in (candidate.playbill_key or "").casefold()
            or needle in candidate.theatre.casefold()
        ]
    ready.sort(
        key=lambda candidate: (
            candidate.anchor or date.min,
            candidate.title.casefold(),
            candidate.theatre.casefold(),
        )
    )
    if limit > 0:
        ready = ready[:limit]

    schema = _load_schema(schema_path)
    seed_people, theatres = _load_seed(data_dir)
    box_dataset = _load_box_dataset(cache)
    wiki_index = (
        load_index(cache / "wikipedia" / "index.json")
        if (cache / "wikipedia" / "index.json").is_file()
        else {}
    )
    official_index = load_official_sites(cache / "official_sites" / "registry.json")

    stage = stage_dir or (cache / "monthly" / "stage" / "discover")
    backup = backup_dir or (cache / "monthly" / "backup")
    _reset_stage(stage)

    if fetch:
        usable = [
            (candidate.playbill_key, entries[candidate.playbill_key])
            for candidate in ready
            if candidate.playbill_key and candidate.playbill_key in entries
        ]
        _prefetch_credits(usable, cache / "playbill_credits", workers)
        synopsis_entries = {
            key: entry
            for key, entry in usable
            if cached_synopsis(cache / "playbill_synopsis", key) is None
        }
        if synopsis_entries:
            fetch_synopses(synopsis_entries, cache / "playbill_synopsis", workers=workers)

    report_candidates: list[dict[str, Any]] = []
    errors = 0
    applied = 0
    staged = 0
    for candidate in ready:
        entry = entries.get(candidate.playbill_key) if candidate.playbill_key else None
        try:
            rendered = render_discovered_record(
                candidate,
                entry,
                records,
                seed_people,
                theatres,
                cache,
                box_dataset,
                wiki_index,
                official_index,
                schema,
                fetch=fetch,
                shows_dir=shows_dir,
            )
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors += 1
            skipped.append(
                Skipped(
                    candidate.title,
                    candidate.anchor,
                    candidate.theatre,
                    f"render-error: {exc}",
                )
            )
            continue
        front_text = read_front_matter_text_from_text(rendered.text) or ""
        identifier = _ID_RE.search(front_text)
        row = {
            "title": candidate.title,
            "id": identifier.group(1) if identifier else "",
            "opening": _iso_or_none(candidate.opening),
            "theatre": candidate.theatre,
            "path": str(rendered.path),
            "sources": list(candidate.sources),
            "warnings": rendered.warnings,
            "status": "planned",
        }
        if rendered.path.exists():
            row["status"] = "exists"
            row["warnings"].append("target-file-exists")
            skipped.append(
                Skipped(candidate.title, candidate.anchor, candidate.theatre, "target-file-exists")
            )
        else:
            stage_path = _stage(rendered.path, shows_dir, stage, rendered.text)
            row["staged_path"] = str(stage_path)
            staged += 1
            if apply:
                if rendered.path.exists():
                    skipped.append(
                        Skipped(
                            candidate.title,
                            candidate.anchor,
                            candidate.theatre,
                            "target-file-exists",
                        )
                    )
                else:
                    _atomic_write(rendered.path, rendered.text)
                    applied += 1
                    row["status"] = "applied"
        report_candidates.append(row)

    skipped.sort(key=lambda item: (item.title.casefold(), item.reason))
    report = {
        "command": "discover",
        "dry_run": not apply,
        "since": since.isoformat(),
        "today": today.isoformat(),
        "shows_dir": str(shows_dir),
        "candidates": report_candidates,
        "skipped": [item.as_dict() for item in skipped],
        "summary": {
            "candidates": len(report_candidates),
            "skipped": len(skipped),
            "staged": staged,
            "applied": applied,
            "errors": errors,
        },
    }
    if use_state and apply and errors == 0:
        _save_state(state_file, "discover", today, applied)
    _write_report(report, json_output, report_path)
    return report


def run_backfill(
    *,
    shows_dir: Path = DEFAULT_SHOWS,
    cache: Path = DEFAULT_CACHE,
    data_dir: Path = DEFAULT_DATA,
    schema_path: Path = DEFAULT_SCHEMA,
    today: date | None = None,
    limit: int = 0,
    show_filter: str | None = None,
    apply: bool = False,
    fetch: bool = False,
    workers: int = 4,
    state_path: Path | None = None,
    stage_dir: Path | None = None,
    backup_dir: Path | None = None,
    json_output: bool = False,
    report_path: Path | None = None,
    recent_days: int = DEFAULT_RECENT_DAYS,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    use_state: bool = True,
) -> dict[str, Any]:
    today = today or date.today()
    schema = _load_schema(schema_path)
    records = scan_records(shows_dir)
    targets = select_backfill_targets(records, today, recent_days, horizon_days)
    if show_filter:
        needle = show_filter.casefold()
        targets = [
            record
            for record in targets
            if needle in record.title.casefold()
            or needle in record.slug.casefold()
            or needle in record.id.casefold()
        ]
    targets.sort(key=lambda record: (record.opening or date.min, record.slug))
    if limit > 0:
        targets = targets[:limit]

    entries_file = cache / "playbill_shows" / "entries.json"
    entries = load_entries(entries_file) if entries_file.is_file() else {}
    box_dataset = _load_box_dataset(cache)
    official_index = load_official_sites(cache / "official_sites" / "registry.json")
    seed_people, _theatres = _load_seed(data_dir)
    people = dict(seed_people)
    by_name = person_index(people)
    credits_cache = cache / "playbill_credits"

    stage = stage_dir or (cache / "monthly" / "stage" / "backfill")
    backup = backup_dir or (cache / "monthly" / "backup")
    _reset_stage(stage)

    if fetch:
        anchors: list[tuple[str, ShowEntry]] = []
        for record in targets:
            front_text = read_front_matter_text(record.path)
            if front_text is None:
                continue
            try:
                front = yaml.safe_load(front_text)
            except yaml.YAMLError:
                continue
            if not isinstance(front, dict):
                continue
            anchor = _entry_for_record(front, entries)
            if anchor is not None:
                anchors.append(anchor)
        _prefetch_credits(anchors, credits_cache, workers)

    report_targets: list[dict[str, Any]] = []
    skipped: list[Skipped] = []
    applied = changed = staged = errors = 0
    for record in targets:
        try:
            document = load_document(record.path, shows_dir, reference=record)
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors += 1
            skipped.append(
                Skipped(record.title, record.opening, record.theatre, f"read-error: {exc}")
            )
            continue
        ranked = _rank_entries_for_record(document.front, entries)
        if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
            skipped.append(
                Skipped(
                    record.title,
                    record.opening,
                    record.theatre,
                    "ambiguous-playbill-match (" + ", ".join(item[1] for item in ranked[:3]) + ")",
                )
            )
            report_targets.append(
                {
                    "id": record.id,
                    "title": record.title,
                    "path": str(record.path),
                    "changes": [],
                    "status": "skipped",
                }
            )
            continue
        try:
            update = compute_backfill(
                document,
                entries,
                box_dataset,
                official_index,
                people,
                credits_cache,
                today,
                fetch=fetch,
                by_name=by_name,
            )
        except (OSError, ValueError, yaml.YAMLError) as exc:
            errors += 1
            skipped.append(
                Skipped(
                    record.title,
                    record.opening,
                    record.theatre,
                    f"backfill-error: {exc}",
                )
            )
            continue
        row = {
            "id": record.id,
            "title": record.title,
            "path": str(record.path),
            "changes": update.changes,
            "status": "unchanged",
        }
        if update.changed:
            changed += 1
            errors_here = validate_front_matter(update.front, schema)
            if errors_here:
                errors += 1
                skipped.append(
                    Skipped(record.title, record.opening, record.theatre, "; ".join(errors_here))
                )
                row["status"] = "invalid"
                report_targets.append(row)
                continue
            stage_path = _stage(record.path, shows_dir, stage, update.text)
            row["staged_path"] = str(stage_path)
            row["status"] = "planned"
            staged += 1
            if apply:
                _backup(record.path, shows_dir, backup, today.isoformat())
                _atomic_write(record.path, update.text)
                _atomic_write(stage_path, update.text)
                applied += 1
                row["status"] = "applied"
        report_targets.append(row)

    skipped.sort(key=lambda item: (item.title.casefold(), item.reason))
    report = {
        "command": "backfill",
        "dry_run": not apply,
        "today": today.isoformat(),
        "shows_dir": str(shows_dir),
        "targets": report_targets,
        "skipped": [item.as_dict() for item in skipped],
        "summary": {
            "targets": len(report_targets),
            "changed": changed,
            "staged": staged,
            "applied": applied,
            "skipped": len(skipped),
            "errors": errors,
        },
    }
    if use_state and apply and errors == 0:
        state_file = _state_path(cache, state_path)
        _save_state(state_file, "backfill", today, applied)
    _write_report(report, json_output, report_path)
    return report
