"""Weekly grosses printed on IBDB production pages.

The Broadway League supplies IBDB with a per-production weekly table that runs
from the 1980-81 season to the present, older than Playbill's weekly reports
(1985+) and newer than Variety's 1948-1961 run. Every season's rows are
embedded in the production page as a JavaScript object, ``var grossdata = {0:
[...], 1: [...]}``, keyed by the order of the ``<option>`` elements in the
season selector, so one page read yields the whole run.

The join is by production, not by title: the page was already matched to the
seed show by date and house, which is a stronger identity than any title key.
"""

from __future__ import annotations

import ast
import gzip
import json
import re
from datetime import date, datetime
from pathlib import Path

from .grosses import BoxOffice, Week
from .obd import Show

SOURCE = "ibdb-grosses"

_GROSSDATA = "var grossdata = "
_DICT_KEY = re.compile(r"([{,]\s*)(\d+):")
_MONTH_DAY = "%b %d, %Y"


def _object(html: str) -> dict | None:
    """Read the balanced JavaScript object literal that follows ``grossdata``."""
    start = html.find(_GROSSDATA)
    if start < 0:
        return None
    index = start + len(_GROSSDATA)
    depth = 0
    end = None
    while index < len(html):
        char = html[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                end = index + 1
                break
        index += 1
    if end is None:
        return None
    literal = _DICT_KEY.sub(r'\1"\2":', html[start + len(_GROSSDATA) : end])
    try:
        parsed = ast.literal_eval(literal)
    except (ValueError, SyntaxError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _money(text: str) -> int | None:
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else None


def _percent(text: str) -> float | None:
    digits = re.sub(r"[^\d.]", "", text or "")
    return float(digits) if digits else None


def parse(html: str) -> tuple[Week, ...]:
    """Return every weekly row the page prints, oldest first, de-duplicated."""
    data = _object(html)
    if not data:
        return ()
    by_week: dict[date, Week] = {}
    for rows in data.values():
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, list) or len(row) < 12:
                continue
            try:
                week = datetime.strptime(str(row[0]).strip(), _MONTH_DAY).date()
            except ValueError:
                continue
            by_week[week] = Week(
                week=week,
                gross=_money(str(row[1])),
                attendance=_money(str(row[3])),
                capacity_pct=_percent(str(row[4])),
                performances=_money(str(row[11])),
            )
    return tuple(by_week[week] for week in sorted(by_week))


def save_cache(directory: Path, show_id: str, weeks: tuple[Week, ...]) -> None:
    """Store one production's parsed weeks so generate does not re-parse HTML."""
    directory.mkdir(parents=True, exist_ok=True)
    payload = [
        [w.week.isoformat(), w.gross, w.attendance, w.capacity_pct, w.performances]
        for w in weeks
    ]
    with gzip.open(directory / f"{show_id}.json.gz", "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)


def load_cache(directory: Path) -> dict[str, tuple[Week, ...]]:
    """Read the parsed per-production cache built by scripts/build_ibdb_grosses.py."""
    result: dict[str, tuple[Week, ...]] = {}
    for path in sorted(directory.glob("*.json.gz")):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                rows = json.load(handle)
        except (OSError, ValueError):
            continue
        weeks = []
        for row in rows:
            try:
                weeks.append(
                    Week(
                        week=date.fromisoformat(row[0]),
                        gross=row[1],
                        attendance=row[2],
                        capacity_pct=row[3],
                        performances=row[4],
                    )
                )
            except (TypeError, ValueError, IndexError):
                continue
        if weeks:
            result[path.name[: -len(".json.gz")]] = tuple(weeks)
    return result


def merge(existing: BoxOffice | None, weeks: tuple[Week, ...]) -> BoxOffice | None:
    """Add the weeks the seed does not already report, keeping its values.

    Where both sources cover a week they agree to the dollar in 98.9% of cases
    (Playbill truncates cents), so the existing row wins and IBDB only extends
    the run backwards to 1980 or fills weeks Playbill never reported.
    """
    if not weeks:
        return existing
    if existing is None:
        return BoxOffice(source=SOURCE, weeks=tuple(weeks))
    known = {week.week for week in existing.weeks}
    extra = [week for week in weeks if week.week not in known]
    if not extra:
        return existing
    merged = tuple(sorted((*existing.weeks, *extra), key=lambda item: item.week))
    return BoxOffice(
        source=f"{existing.source}+{SOURCE}",
        weeks=merged,
        coverage_end=existing.coverage_end,
    )


def attach(shows: list[Show], cache: dict[str, tuple[Week, ...]]) -> int:
    """Attach cached weeks to shows in place; return how many gained a week."""
    gained = 0
    for show in shows:
        weeks = cache.get(show.id)
        if not weeks:
            continue
        merged = merge(show.box_office, weeks)
        if merged is not show.box_office:
            show.box_office = merged
            gained += 1
    return gained
