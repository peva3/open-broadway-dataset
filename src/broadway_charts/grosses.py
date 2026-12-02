"""Load weekly Broadway box-office reports and attach them to productions.

CORGIS publishes the Broadway League's weekly gross table from 1990 onward:
one row per production per week with gross, paid attendance, reported capacity
percentage and the number of performances that week. The table has no
production id and sometimes uses a generic theatre name, so matching is done on
normalised title plus the production's run window. A revival and an original of
the same title are separated by their dates, not by an extra source field.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .obd import Show
from .playbill import SOURCE as PLAYBILL_SOURCE
from .playbill import cached_reports

CORGIS_SOURCE = "corgis-broadway-weekly"
# A running show can go dark for a season or more (the 2020-21 shutdown lasted
# 553 days) without ending. Only a multi-year gap means the seed's open-ended
# record has actually been superseded by a later run of the same title.
_OPEN_ENDED_GAP = timedelta(days=730)
_MATCH_LEAD = timedelta(days=60)
_MATCH_TAIL = timedelta(days=45)


@dataclass(frozen=True)
class Week:
    week: date
    gross: int | None
    attendance: int | None
    capacity_pct: float | None
    performances: int | None


@dataclass(frozen=True)
class BoxOffice:
    source: str
    weeks: tuple[Week, ...]
    coverage_end: date | None = None

    @property
    def first_week(self) -> date:
        return self.weeks[0].week

    @property
    def last_week(self) -> date:
        return self.weeks[-1].week

    @property
    def total_gross(self) -> int:
        return sum(week.gross or 0 for week in self.weeks)

    @property
    def total_attendance(self) -> int | None:
        reported = [week.attendance for week in self.weeks if week.attendance]
        return sum(reported) if reported else None

    @property
    def total_performances(self) -> int | None:
        reported = [week.performances for week in self.weeks if week.performances]
        return sum(reported) if reported else None

    @property
    def average_ticket(self) -> float | None:
        if not self.total_attendance:
            return None
        return round(self.total_gross / self.total_attendance, 2)

    @property
    def average_capacity_pct(self) -> float | None:
        values = [week.capacity_pct for week in self.weeks if week.capacity_pct]
        if not values:
            return None
        return round(sum(values) / len(values), 1)

    @property
    def best_week(self) -> Week | None:
        reported = [week for week in self.weeks if week.gross is not None]
        return max(reported, key=lambda week: week.gross or 0) if reported else None


@dataclass(frozen=True)
class GrossDataset:
    by_title: dict[str, list[Week]]
    coverage_start: date
    coverage_end: date
    source: str = CORGIS_SOURCE


def load_corgis(path: Path) -> GrossDataset:
    """Group the weekly table by normalised production name."""
    grouped: dict[str, list[Week]] = {}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            name = (row.get("Show.Name") or "").strip()
            week = _date(row.get("Date.Full", ""))
            if not name or week is None:
                continue
            grouped.setdefault(normalise_title(name), []).append(
                Week(
                    week=week,
                    gross=_int(row.get("Statistics.Gross")),
                    attendance=_int(row.get("Statistics.Attendance")),
                    capacity_pct=_float(row.get("Statistics.Capacity")),
                    performances=_int(row.get("Statistics.Performances")),
                )
            )
    weeks = [week for items in grouped.values() for week in items]
    if not weeks:
        raise ValueError(f"{path} contains no weekly gross rows")
    for items in grouped.values():
        items.sort(key=lambda item: item.week)
    return GrossDataset(
        by_title=grouped,
        coverage_start=min(week.week for week in weeks),
        coverage_end=max(week.week for week in weeks),
    )


def load_playbill(cache_dir: Path) -> GrossDataset:
    """Group Playbill's cached weekly reports by normalised production name."""
    reports = cached_reports(cache_dir)
    if not reports:
        raise ValueError(f"{cache_dir} contains no Playbill week caches")
    grouped: dict[str, dict[date, Week]] = {}
    for report in reports:
        for show in report.shows:
            grouped.setdefault(normalise_title(show.show), {})[report.week] = Week(
                week=report.week,
                gross=show.gross,
                attendance=show.attendance,
                capacity_pct=show.capacity_pct,
                performances=show.performances,
            )
    by_title = {
        title: sorted(weeks.values(), key=lambda item: item.week)
        for title, weeks in grouped.items()
    }
    all_weeks = [week for items in by_title.values() for week in items]
    return GrossDataset(
        by_title=by_title,
        coverage_start=min(week.week for week in all_weeks),
        coverage_end=max(week.week for week in all_weeks),
        source=PLAYBILL_SOURCE,
    )


def merge(primary: GrossDataset, fallback: GrossDataset) -> GrossDataset:
    """Union two weekly datasets, preferring the primary source per week."""
    merged: dict[str, dict[date, Week]] = {}
    for dataset in (fallback, primary):
        for title, weeks in dataset.by_title.items():
            bucket = merged.setdefault(title, {})
            for week in weeks:
                bucket[week.week] = week
    by_title = {
        title: sorted(weeks.values(), key=lambda item: item.week)
        for title, weeks in merged.items()
    }
    all_weeks = [week for items in by_title.values() for week in items]
    return GrossDataset(
        by_title=by_title,
        coverage_start=min(week.week for week in all_weeks),
        coverage_end=max(week.week for week in all_weeks),
        source=f"{primary.source}+{fallback.source}",
    )


def match(show: Show, dataset: GrossDataset) -> BoxOffice | None:
    """Return the weekly run that overlaps this production's dates."""
    keys = [normalise_title(show.title)]
    keys.extend(normalise_title(alias) for alias in _aliases(show.other_titles))
    candidates: dict[date, Week] = {}
    for key in keys:
        for week in dataset.by_title.get(key, []):
            candidates.setdefault(week.week, week)
    if not candidates:
        return None
    if (
        show.opening_date
        and not show.closing_date
        and show.opening_date < dataset.coverage_start - _MATCH_LEAD
    ):
        # A pre-coverage production with no closing date could otherwise borrow a
        # later revival's weeks. Only accept when its reported performance count
        # shows a run long enough to reach the first reported week.
        if not show.performances:
            return None
        expected_end = show.opening_date + timedelta(weeks=show.performances / 8)
        if min(candidates) > expected_end + _MATCH_TAIL:
            return None

    weeks = sorted(candidates.values(), key=lambda item: item.week)
    if show.opening_date:
        weeks = [week for week in weeks if week.week >= show.opening_date - _MATCH_LEAD]
    elif show.box_start:
        weeks = [week for week in weeks if week.week >= show.box_start - _MATCH_LEAD]
    if show.closing_date:
        weeks = [week for week in weeks if week.week <= show.closing_date + _MATCH_TAIL]
    elif show.box_end:
        weeks = [week for week in weeks if week.week <= show.box_end + _MATCH_TAIL]
    else:
        weeks = _first_run(weeks)
    if not weeks:
        return None
    if all(week.gross in (None, 0) for week in weeks):
        return None
    return BoxOffice(source=dataset.source, weeks=tuple(weeks), coverage_end=dataset.coverage_end)


def normalise_title(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value.strip().lower())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    stripped = re.sub(r"^the\s+", "", folded)
    return re.sub(r"[^a-z0-9]+", "", stripped)


def _first_run(weeks: list[Week]) -> list[Week]:
    if not weeks:
        return []
    run = [weeks[0]]
    for week in weeks[1:]:
        if week.week - run[-1].week > _OPEN_ENDED_GAP:
            break
        run.append(week)
    return run


def _aliases(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"[;|]", value or "") if part.strip()]


def _date(value: str) -> date | None:
    try:
        return datetime.strptime(value.strip(), "%m/%d/%Y").date()
    except ValueError:
        return None


def _int(value: str | None) -> int | None:
    try:
        return int(float(value.replace(",", "")))  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        return None


def _float(value: str | None) -> float | None:
    try:
        return float(value.replace(",", ""))  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        return None
