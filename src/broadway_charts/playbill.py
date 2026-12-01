"""Ingest Playbill's weekly Broadway gross reports.

Playbill publishes one table per week from 1985 to the present: production,
theatre, gross, potential gross, average and top ticket, seats sold, seats in
the theatre, performances, previews and capacity. That is a superset of the
CORGIS extract (1990–2016), so this module is the primary box-office source and
CORGIS stays as a pinned fallback.

Pages are cached one file per week under ``data/cache/playbill``. The cache is
the parsed table, not the HTML, so a rerun never needs the network and the
repository stays small.
"""

from __future__ import annotations

import gzip
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from html import unescape
from pathlib import Path

WEEKLY_URL = "https://playbill.com/grosses?week={week}"
SOURCE = "playbill-weekly"
USER_AGENT = (
    "broadway-charts/0.1 (+https://github.com/peva3/broadway-charts; "
    "dataset build; contact via repository issues)"
)

_TABLE_START = re.compile(r'<table class="bsp-table[^"]*"[^>]*>')
_CELL = re.compile(r'<td\b([^>]*)>(.*?)</td>', re.DOTALL)
_VALUE = re.compile(r'<span class="data-value">(.*?)</span>', re.DOTALL)
_SUBTEXT = re.compile(r'<span class="subtext">(.*?)</span>', re.DOTALL)
_TAG = re.compile(r"<[^>]+>")
_LABEL = re.compile(r'data-label="([^"]*)"')


@dataclass(frozen=True)
class WeeklyShow:
    show: str
    theatre: str | None
    gross: int | None
    potential_gross: int | None
    average_ticket: float | None
    top_ticket: float | None
    attendance: int | None
    seats_in_theatre: int | None
    performances: int | None
    previews: int | None
    capacity_pct: float | None


@dataclass(frozen=True)
class WeekReport:
    week: date
    shows: tuple[WeeklyShow, ...]


def week_dates(start: date, end: date) -> list[date]:
    """Return every week-ending Sunday in the inclusive range."""
    dates: list[date] = []
    current = start
    while current <= end:
        dates.append(current)
        current += timedelta(days=7)
    return dates


def fetch_week(week: date, attempts: int = 5) -> WeekReport:
    url = WEEKLY_URL.format(week=week.isoformat())
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
    )
    delay = 1.0
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    payload = gzip.decompress(payload)
                html = payload.decode("utf-8", "replace")
            return parse_week(html, week)
        except urllib.error.HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise
            retry_after = error.headers.get("Retry-After") if error.headers else None
            time.sleep(float(retry_after) if retry_after else delay)
            delay = min(delay * 2, 30)
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == attempts - 1:
                raise OSError(f"playbill request failed: {error}") from error
            time.sleep(delay)
            delay = min(delay * 2, 30)
    raise OSError("playbill request exhausted retries")


def parse_week(html: str, week: date) -> WeekReport:
    start = _TABLE_START.search(html)
    if start is None:
        raise ValueError(f"no grosses table on {week.isoformat()}")
    body = html[start.end() : html.find("</table>", start.end())]
    shows: list[WeeklyShow] = []
    for _row in body.split("<tr")[1:]:
        cells: dict[str, tuple[str, str]] = {}
        for attributes, value in _CELL.findall(_row):
            label = _LABEL.search(attributes)
            if label:
                cells[label.group(1)] = (attributes, value)
        if "Show" not in cells:
            continue
        show_name, theatre = _text(cells["Show"][1])
        if not show_name:
            continue
        shows.append(
            WeeklyShow(
                show=show_name,
                theatre=theatre or None,
                gross=_money(cells.get("This Week Gross")),
                potential_gross=_money(cells.get("This Week Gross"), secondary=True),
                average_ticket=_number(cells.get("Avg Ticket")),
                top_ticket=_number(cells.get("Avg Ticket"), secondary=True),
                attendance=_int(cells.get("Seats Sold")),
                seats_in_theatre=_int(cells.get("Seats Sold"), secondary=True),
                performances=_int(cells.get("Perfs")),
                previews=_int(cells.get("Perfs"), secondary=True),
                capacity_pct=_percent(cells.get("% Cap")),
            )
        )
    return WeekReport(week=week, shows=tuple(shows))


def fetch_range(
    start: date,
    end: date,
    cache_dir: Path,
    delay: float = 0.75,
    progress: bool = True,
    workers: int = 4,
) -> int:
    """Fetch every missing week in the range; returns the number downloaded."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    dates = list(week_dates(start, end))
    missing = [week for week in dates if not cache_path(cache_dir, week).is_file()]

    def download(week: date) -> None:
        time.sleep(delay)
        write_cache(cache_dir, fetch_week(week))

    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(download, week): week for week in missing}
        for number, future in enumerate(as_completed(futures), start=1):
            try:
                future.result()
            except (OSError, ValueError) as error:
                failed += 1
                print(f"  playbill week {futures[future]} failed: {error}", flush=True)
            if progress and number % 50 == 0:
                print(f"  playbill weeks: {number}/{len(missing)}", flush=True)
    if failed:
        print(f"  playbill weeks: {failed} failed", flush=True)
    return len(missing) - failed


def cache_path(cache_dir: Path, week: date) -> Path:
    return cache_dir / f"{week.isoformat()}.json.gz"


def write_cache(cache_dir: Path, report: WeekReport) -> None:
    payload = {
        "week": report.week.isoformat(),
        "shows": [asdict(show) for show in report.shows],
    }
    blob = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    cache_path(cache_dir, report.week).write_bytes(gzip.compress(blob))


def read_cache(path: Path) -> WeekReport:
    payload = json.loads(gzip.decompress(path.read_bytes()))
    return WeekReport(
        week=date.fromisoformat(payload["week"]),
        shows=tuple(WeeklyShow(**show) for show in payload["shows"]),
    )


def cached_reports(cache_dir: Path, start: date | None = None, end: date | None = None) -> list[WeekReport]:
    if not cache_dir.is_dir():
        return []
    reports = []
    for path in sorted(cache_dir.glob("*.json.gz")):
        week = date.fromisoformat(path.name.removesuffix(".json.gz"))
        if start and week < start:
            continue
        if end and week > end:
            continue
        reports.append(read_cache(path))
    return reports


def _clean(value: str) -> str:
    return unescape(_TAG.sub("", value)).strip()


def _text(cell: str) -> tuple[str, str]:
    values = [_clean(value) for value in _VALUE.findall(cell)]
    subtexts = [_clean(value) for value in _SUBTEXT.findall(cell)]
    return (values[0] if values else "", subtexts[0] if subtexts else "")


def _money(cell: tuple[str, str] | None, secondary: bool = False) -> int | None:
    if cell is None:
        return None
    primary, other = _text(cell[1])
    return _to_int(_strip_money(other if secondary else primary))


def _number(cell: tuple[str, str] | None, secondary: bool = False) -> float | None:
    if cell is None:
        return None
    primary, other = _text(cell[1])
    return _to_float(_strip_money(other if secondary else primary))


def _int(cell: tuple[str, str] | None, secondary: bool = False) -> int | None:
    value = _number(cell, secondary)
    return int(value) if value is not None else None


def _percent(cell: tuple[str, str] | None) -> float | None:
    if cell is None:
        return None
    text = _text(cell[1])[0].rstrip("%")
    return _to_float(text)


def _strip_money(value: str) -> str:
    return value.replace("$", "").replace(",", "").strip()


def _to_int(value: str) -> int | None:
    number = _to_float(value)
    return int(number) if number is not None else None


def _to_float(value: str) -> float | None:
    try:
        return float(value.replace(",", "").strip())
    except (AttributeError, ValueError):
        return None
