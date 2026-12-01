"""Discover productions missing from the seed dataset from box-office reports.

The Open Broadway Data export stops in 2020. Playbill's weekly grosses continue
past that point, so a run that appears there and has no matching seed
production is a candidate. A title can name several productions (revivals), so
runs are separated by long gaps and compared against the seed's own run dates.
Discovery stays conservative: a candidate needs a reported week after ``since``,
and only gets an opening date when a Wikipedia article confirms one close to
the first reported week.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .grosses import normalise_title
from .obd import Dataset, Show, Theatre
from .playbill import WeeklyShow, cached_reports
from .wikipedia import WikiMatch, best_match, fetch_intros

_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}
_DATE_RE = re.compile(
    r"\b(" + "|".join(_MONTHS) + r")\s+(\d{1,2}),?\s+(\d{4})\b", re.IGNORECASE
)
_OPENING_CONTEXT = re.compile(
    r"\b(opened|opening|premiered)\b[^.]{0,80}\b(broadway|theatre|theater)\b"
    r"|\bbegan previews\b|\bfirst preview\b",
    re.IGNORECASE,
)
_RUN_GAP = timedelta(days=180)
_RETURN_GAP = timedelta(days=3 * 365)
_WINDOW_BEFORE = timedelta(days=120)
_WINDOW_AFTER = timedelta(days=120)
_CLOSED_AFTER = timedelta(days=45)


@dataclass(frozen=True)
class Candidate:
    title: str
    theatre: str
    first_week: date
    last_week: date
    weeks: int
    performances: int | None
    revival: bool
    returning: bool


def normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def _known(dataset: Dataset) -> dict[str, list[Show]]:
    known: dict[str, list[Show]] = defaultdict(list)
    for show in dataset.shows.values():
        known[normalise_title(show.title)].append(show)
        for alias in show.other_titles.split(";"):
            if alias.strip():
                known[normalise_title(alias)].append(show)
    return dict(known)


def _variant_shows(key: str, known: dict[str, list[Show]]) -> list[Show]:
    """Known productions whose titles merely add or drop wording around this one.

    Playbill prints variants such as "Moulin Rouge! The Musical" for a show the
    seed calls "Moulin Rouge!". A variant only suppresses a candidate while the
    known production is still running or recently closed; otherwise the new run
    is a separate engagement (for example a 2024 revival of a 1928 play).
    """
    matches: list[Show] = []
    for title, shows in known.items():
        shorter, longer = sorted((key, title), key=len)
        if len(shorter) >= 8 and shorter in longer:
            matches.extend(shows)
    return matches


def _overlaps(known: list[Show], start: date, end: date) -> bool:
    for show in known:
        if show.never_opened:
            # A production that never opened has no run to overlap. The seed
            # frequently marks a COVID-cancelled production this way even when
            # it later opened under the same title.
            continue
        run_start = show.opening_date or date.min
        run_end = show.closing_date or show.box_end
        if run_end is None:
            # A missing closing date usually means the run was still open when
            # the seed was cut. For a production that opened more than forty
            # years ago, treat it as closed; otherwise a 1928 play with no
            # recorded closing date would block a same-titled 2024 revival.
            run_end = (
                run_start + timedelta(days=365 * 40)
                if show.opening_date and run_start < date.today() - timedelta(days=365 * 40)
                else date.max
            )
        if run_start <= end and run_end >= start:
            return True
    return False


def _recently_closed(known: list[Show], start: date) -> bool:
    """A title that closed within three years is a return engagement, not a revival."""
    closed = [show.closing_date for show in known if show.closing_date]
    return bool(closed) and start - max(closed) <= _RETURN_GAP


def _runs(entries: list[tuple[date, WeeklyShow]]) -> list[list[tuple[date, WeeklyShow]]]:
    entries.sort(key=lambda item: item[0])
    runs: list[list[tuple[date, WeeklyShow]]] = []
    for week, entry in entries:
        if runs and week - runs[-1][-1][0] <= _RUN_GAP:
            runs[-1].append((week, entry))
        else:
            runs.append([(week, entry)])
    return runs


def candidates(
    dataset: Dataset, cache_dir: Path, since: date = date(2021, 1, 1)
) -> list[Candidate]:
    """Return runs in the box-office cache that the seed dataset lacks."""
    known = _known(dataset)
    by_title: dict[str, list[tuple[date, WeeklyShow]]] = defaultdict(list)
    names: dict[str, Counter[str]] = defaultdict(Counter)
    houses: dict[str, Counter[str]] = defaultdict(Counter)
    for report in cached_reports(cache_dir):
        for entry in report.shows:
            key = normalise_title(entry.show)
            if not key:
                continue
            by_title[key].append((report.week, entry))
            if entry.show.strip():
                names[key][entry.show.strip()] += 1
            if entry.theatre:
                houses[key][entry.theatre.strip()] += 1

    found: list[Candidate] = []
    for key, entries in by_title.items():
        for run in _runs(entries):
            first_week, last_week = run[0][0], run[-1][0]
            if last_week < since:
                continue
            returning = False
            if key in known:
                if _overlaps(known[key], first_week - _RUN_GAP, last_week + _RUN_GAP):
                    continue
                returning = _recently_closed(known[key], first_week)
            elif (variants := _variant_shows(key, known)) and _overlaps(
                variants, first_week - _RUN_GAP, last_week + _RUN_GAP
            ):
                continue
            performances = sum(entry.performances or 0 for _, entry in run)
            found.append(
                Candidate(
                    title=names[key].most_common(1)[0][0],
                    theatre=houses[key].most_common(1)[0][0] if houses[key] else "",
                    first_week=first_week,
                    last_week=last_week,
                    weeks=len({week for week, _ in run}),
                    performances=performances or None,
                    revival=key in known and not returning,
                    returning=returning,
                )
            )
    return sorted(found, key=lambda candidate: (candidate.first_week, candidate.title))


def opening_from_text(text: str, first_week: date) -> date | None:
    """Pick a plausible opening date from a Wikipedia lead.

    Only dates near the first reported box-office week are accepted, and only
    when the sentence mentions an opening or premiere. Anything else is left
    null rather than guessed.
    """
    for match in _DATE_RE.finditer(text):
        sentence_start = max(text.rfind(".", 0, match.start()), text.rfind("\n", 0, match.start()))
        sentence_end = text.find(".", match.end())
        sentence = text[sentence_start + 1 : sentence_end if sentence_end > 0 else len(text)]
        if not _OPENING_CONTEXT.search(sentence):
            continue
        month = _MONTHS[match.group(1).lower()]
        try:
            value = date(int(match.group(3)), month, int(match.group(2)))
        except ValueError:
            continue
        if first_week - _WINDOW_BEFORE <= value <= first_week + _WINDOW_AFTER:
            return value
    return None


def _kind_from_match(match: WikiMatch) -> str:
    lowered = match.title.lower()
    if "(musical)" in lowered or "musical" in match.summary.lower():
        return "musical"
    if "(play)" in lowered or "play" in match.summary.lower():
        return "play"
    return ""


def _theatre_for(name: str, theatres: dict[str, Theatre]) -> tuple[str, str]:
    key = normalise(name)
    for theatre in theatres.values():
        if normalise(theatre.name) == key:
            return theatre.id, theatre.name
    return "", name


def merge_cancelled(dataset: Dataset, discovered: dict[str, Show]) -> int:
    """Fold a discovered run back into the seed record it supersedes.

    The 2020 seed marks productions cancelled by the shutdown as never opened.
    Several of them opened later under the same title, so discovery finds the
    real run. Keeping both would render the same production twice.
    """
    pending: dict[str, list[Show]] = {}
    for show in dataset.shows.values():
        if show.never_opened:
            pending.setdefault(normalise_title(show.title), []).append(show)
    merged = 0
    for key, candidate in list(discovered.items()):
        title_key = normalise_title(candidate.title)
        targets = pending.get(title_key)
        if not targets:
            # Playbill often expands a short title ("SIX" became "SIX: The
            # Musical"), so accept a containment match when no exact one exists.
            targets = next(
                (
                    shows
                    for known_key, shows in pending.items()
                    if len(known_key) >= 3
                    and (known_key in title_key or title_key in known_key)
                ),
                None,
            )
        if not targets:
            continue
        seed = targets.pop(0)
        seed.never_opened = False
        seed.opening_date = candidate.opening_date
        seed.closing_date = candidate.closing_date
        seed.preview_date = candidate.preview_date
        seed.theatre_id = candidate.theatre_id
        seed.theatre_name = candidate.theatre_name
        seed.show_type = candidate.show_type or seed.show_type
        seed.production_type = candidate.production_type or seed.production_type
        seed.revival = candidate.revival
        seed.performances = candidate.performances or seed.performances
        seed.box_start = candidate.box_start
        seed.box_end = candidate.box_end
        del discovered[key]
        merged += 1

    # A long-running show that shut down in 2020 and reopened is the same
    # production, not a revival.  Discovery splits the weekly series at the
    # shutdown gap, so fold the returning run back into the seed record instead
    # of rendering Beetlejuice three times.
    for key, candidate in list(discovered.items()):
        if not candidate.returning or candidate.box_start is None:
            continue
        title_key = normalise_title(candidate.title)
        targets = [
            show
            for show in dataset.shows.values()
            if show.closing_date
            and not show.never_opened
            and normalise_title(show.title) == title_key
            and candidate.box_start - _RETURN_GAP
            <= show.closing_date
            < candidate.box_start
        ]
        if not targets:
            continue
        seed = max(targets, key=lambda show: show.closing_date)
        seed.closing_date = candidate.closing_date
        seed.box_end = candidate.box_end
        if candidate.performances:
            seed.performances = (seed.performances or 0) + candidate.performances
        del discovered[key]
        merged += 1
    return merged


def build(
    dataset: Dataset,
    cache_dir: Path,
    since: date = date(2021, 1, 1),
    resolve_wikipedia: bool = True,
) -> tuple[dict[str, Show], dict[str, Theatre]]:
    """Return synthetic shows and any theatres added for them."""
    found = candidates(dataset, cache_dir, since)
    matches = _wiki_matches(found) if resolve_wikipedia else {}
    shows: dict[str, Show] = {}
    added_theatres: dict[str, Theatre] = {}
    for candidate in found:
        match = matches.get(candidate.title)
        opening = opening_from_text(match.summary, candidate.first_week) if match else None
        closing = candidate.last_week if candidate.last_week < date.today() - _CLOSED_AFTER else None
        theatre_id, theatre_name = _theatre_for(candidate.theatre, dataset.theatres)
        if theatre_name and not theatre_id:
            theatre_id = f"pb-theatre-{normalise(theatre_name)}"
            added_theatres[theatre_id] = Theatre(
                id=theatre_id, name=theatre_name, city="New York", address="", capacity=None
            )
        show_id = f"pb-{normalise(candidate.title)[:40]}-{candidate.first_week.isoformat()}"
        shows[show_id] = Show(
            id=show_id,
            title=candidate.title,
            opening_date=opening,
            closing_date=closing,
            preview_date=None,
            theatre_id=theatre_id,
            theatre_name=theatre_name,
            show_type=_kind_from_match(match) if match else "",
            production_type=(
                "return engagement" if candidate.returning
                else "revival" if candidate.revival
                else "original"
            ),
            revival=candidate.revival,
            returning=candidate.returning,
            performances=candidate.performances,
            intermissions=None,
            run_minutes=None,
            never_opened=False,
            pre_broadway=False,
            other_titles="",
            credits=(),
            discovered=True,
            box_start=candidate.first_week,
            box_end=candidate.last_week,
        )
    return shows, added_theatres


def _wiki_matches(found: list[Candidate]) -> dict[str, WikiMatch]:
    if not found:
        return {}
    probes: dict[str, Show] = {}
    for candidate in found:
        for kind in ("musical", "play"):
            probe_id = f"{candidate.title}::{kind}"
            probes[probe_id] = Show(
                id=probe_id,
                title=candidate.title,
                opening_date=None,
                closing_date=None,
                preview_date=None,
                theatre_id="",
                theatre_name=candidate.theatre,
                show_type=kind,
                production_type="",
                revival=False,
                performances=None,
                intermissions=None,
                run_minutes=None,
                never_opened=False,
                pre_broadway=False,
                other_titles="",
            )
    titles = sorted({candidate.title for candidate in found})
    pages = fetch_intros(
        sorted(
            set(titles)
            | {f"{title} (musical)" for title in titles}
            | {f"{title} (play)" for title in titles}
        )
    )
    best: dict[str, WikiMatch] = {}
    for probe in probes.values():
        match = best_match(probe, pages)
        if match and (probe.title not in best or match.score > best[probe.title].score):
            best[probe.title] = match
    return best
