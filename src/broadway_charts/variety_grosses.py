"""Read Variety's weekly Broadway gross reports as a box-office series.

From the late 1940s Variety ran an "Estimates for Last Week" list for every
Broadway production: title, house, week number, seat count, capacity gross and
the week's take, written as running prose rather than a table::

    "South Pacific," Majestic (56th wk) (M-$6; 1,659; $50,186). Every week
    the same, over $50,600.

The same heading also introduces road-city lists, and OCR puts line breaks
inside every phrase, so the text is flattened and each row is only accepted when
its title, printed week number and house agree with one production already in
the corpus. Playbill's gross table starts in 1985 and CORGIS in 1990, so this is
the only free source for the 1948-1961 box office.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .grosses import GrossDataset, Week, normalise_title

SOURCE = "variety-weekly"
# Variety is dated mid-week and reports the week that ended the Saturday before.
_PUBLICATION_WEEKDAY = 5  # Saturday
HEADER = re.compile(
    r"[“\"](?P<title>[^”\"]{2,60})[”\"]\s*[,.]?\s*"
    r"(?P<venue>[A-Z0-9][A-Za-z0-9'’.\- ]{1,34}?)\s*"
    r"\(\s*(?P<week>\d{1,3})[a-z]{0,3}[.,]?\s*(?:wk\b)?",
    re.IGNORECASE,
)
MONEY = re.compile(r"\$([\d][\d,.\-]{3,12})")
PAREN = re.compile(r"\(\s*[A-Z]{0,3}\s*[-–]?\s*[^)]{0,90}\)")
SEATS = re.compile(r"(?<!\$)\b(\d{1,3}(?:,\d{3})+|\d{2,5})\b")
POTENTIAL = re.compile(r"\$\s*([\d,]{4,10})\s*\)")
TAKE = (
    re.compile(r"last week[^$]{0,45}\$([\d][\d,.]{3,11})", re.I),
    re.compile(r"(?:total gross|grossed|takings|take of)[^$]{0,45}\$([\d][\d,.]{3,11})", re.I),
)
# A production's printed week number dates its opening; allow a few days of
# slack for a mid-week opening or a missed week in the printed count.
_WEEK_TOLERANCE = timedelta(days=21)


@dataclass(frozen=True)
class Row:
    title: str
    venue: str
    week_number: int
    gross: int | None
    seats: int | None = None
    potential: int | None = None


@dataclass(frozen=True)
class Report:
    issue: str
    week: date
    rows: tuple[Row, ...]


def flatten(text: str) -> str:
    """Collapse OCR line breaks so phrases and headings stay contiguous.

    Column breaks also split dollar figures at the page margin ("$33,- 300"),
    so the trailing dash is joined back onto the thousands.
    """
    flat = re.sub(r"\s*\n\s*", " ", text)
    return re.sub(r"(\d),-\s+(\d{3})", r"\1,\2", flat)


def week_ending(issue: date) -> date:
    """The Saturday whose grosses this issue reports."""
    delta = (issue.weekday() - _PUBLICATION_WEEKDAY) % 7
    return issue - timedelta(days=delta or 7)


def _money(value: str) -> int | None:
    text = value.replace(",", "").strip(".-")
    if re.fullmatch(r"\d{1,3}\.\d{3}", text):
        text = text.replace(".", "")
    try:
        return int(float(text))
    except ValueError:
        return None


def _figures(head: str) -> tuple[int | None, int | None]:
    """Seat count and capacity gross from the parenthetical after the house."""
    match = PAREN.search(head)
    if not match:
        return None, None
    body = match.group(0)
    seats = [int(value.replace(",", "")) for value in SEATS.findall(body)]
    potential = POTENTIAL.search(body)
    return (
        max((value for value in seats if 200 <= value <= 6000), default=None),
        _money(potential.group(1)) if potential else None,
    )


def _take(window: str) -> int | None:
    for pattern in TAKE:
        match = pattern.search(window)
        if match:
            value = _money(match.group(1))
            if value and value >= 1000:
                return value
    amounts = [_money(value) for value in MONEY.findall(window)]
    reported = [amount for amount in amounts if amount and amount >= 1000]
    return reported[-1] if reported else None


def parse(text: str) -> tuple[Row, ...]:
    """Every gross row printed in one issue, Broadway and road alike."""
    flat = flatten(text)
    heads = list(HEADER.finditer(flat))
    rows: list[Row] = []
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else head.end() + 400
        window = flat[head.end() : min(end, head.end() + 400)]
        gross = _take(window)
        if gross is None:
            continue
        seats, potential = _figures(window[:160])
        rows.append(
            Row(
                title=head.group("title").strip(" ,."),
                venue=head.group("venue").strip(" ,."),
                week_number=int(head.group("week")),
                gross=gross,
                seats=seats,
                potential=potential,
            )
        )
    return tuple(rows)


def venue_key(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value.strip().lower())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    folded = re.sub(r"\b(theatre|theater|the)\b", " ", folded)
    folded = re.sub(r"\bst\b", "street", folded)
    folded = re.sub(r"\bave\b|\bav\b", "avenue", folded)
    folded = re.sub(r"\bblvd\b", "boulevard", folded)
    return re.sub(r"[^a-z0-9]+", "", folded)


def _venue_agrees(row: Row, show_venue: str | None) -> bool:
    if not show_venue:
        return False
    left, right = venue_key(row.venue), venue_key(show_venue)
    if not left or not right:
        return False
    if left == right or left.startswith(right) or right.startswith(left):
        return True
    # "Miller" for Henry Miller's, "Shubert" for Sam S. Shubert.
    shorter = left if len(left) <= len(right) else right
    return len(shorter) >= 5 and (left in right or right in left)


def associate(
    report: Report,
    shows_by_title: dict[str, list],
    *,
    require_venue: bool = True,
) -> dict[str, Week]:
    """Map printed rows to corpus productions by title, week count and house.

    Revivals share titles and touring companies share titles, so a row only
    counts when its printed week number implies the production's own opening
    date and the printed house is the production's house.
    """
    matched: dict[str, Week] = {}
    for row in report.rows:
        expected = report.week - timedelta(weeks=row.week_number - 1)
        candidates = [
            show
            for show in shows_by_title.get(normalise_title(row.title), ())
            if getattr(show, "opening_date", None) is not None
            and abs(show.opening_date - expected) <= _WEEK_TOLERANCE
        ]
        if not candidates:
            continue
        if require_venue:
            # The printed house must be the production's house: road engagements
            # share titles and sometimes week counts, so a dated title match
            # alone is not enough.
            chosen = [show for show in candidates if _venue_agrees(row, getattr(show, "theatre_name", None))]
        else:
            chosen = candidates
        for show in chosen:
            matched.setdefault(
                show.id,
                Week(
                    week=report.week,
                    gross=row.gross,
                    attendance=None,
                    capacity_pct=None,
                    performances=None,
                ),
            )
    return matched


def dataset(pairs) -> GrossDataset:
    """Build a GrossDataset from ``(show, weeks)`` pairs."""
    by_title: dict[str, list[Week]] = {}
    for show, weeks in pairs:
        if weeks:
            by_title.setdefault(normalise_title(show.title), []).extend(weeks)
    all_weeks = [week for weeks in by_title.values() for week in weeks]
    if not all_weeks:
        raise ValueError("no Variety weeks were matched")
    for weeks in by_title.values():
        weeks.sort(key=lambda item: item.week)
    return GrossDataset(
        by_title=by_title,
        coverage_start=min(week.week for week in all_weeks),
        coverage_end=max(week.week for week in all_weeks),
        source=SOURCE,
    )


def dataset_from_cache(cache_dir: Path, shows) -> GrossDataset | None:
    """Associate every cached issue with the productions it reports on."""
    files = sorted(cache_dir.glob("*.json.gz")) if cache_dir.is_dir() else []
    if not files:
        return None
    shows_by_title: dict[str, list] = {}
    for show in shows:
        shows_by_title.setdefault(normalise_title(show.title), []).append(show)
    weeks: dict[str, list[Week]] = {}
    for path in files:
        report = load(path)
        for show_id, week in associate(report, shows_by_title).items():
            weeks.setdefault(show_id, []).append(week)
    if not weeks:
        return None
    by_id = {show.id: show for show in shows}
    return dataset((by_id[show_id], sorted(items, key=lambda item: item.week)) for show_id, items in weeks.items())


def cache_path(cache_dir: Path, issue: str) -> Path:
    return cache_dir / f"{issue}.json.gz"


def save(report: Report, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_path(cache_dir, report.issue)
    payload = {
        "issue": report.issue,
        "week": report.week.isoformat(),
        "rows": [
            [row.title, row.venue, row.week_number, row.gross, row.seats, row.potential]
            for row in report.rows
        ],
    }
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)
    return path


def load(path: Path) -> Report:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        payload = json.load(handle)
    return Report(
        issue=payload["issue"],
        week=date.fromisoformat(payload["week"]),
        rows=tuple(
            Row(
                title=row[0],
                venue=row[1],
                week_number=row[2],
                gross=row[3],
                seats=row[4] if len(row) > 4 else None,
                potential=row[5] if len(row) > 5 else None,
            )
            for row in payload["rows"]
        ),
    )


def cached(cache_dir: Path, issue: str) -> Report | None:
    path = cache_path(cache_dir, issue)
    return load(path) if path.exists() else None
