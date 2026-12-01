"""Awards listed on Playbill production pages.

Playbill renders one table per awarding body (Tony, Drama Desk, Pulitzer,
Theatre World, ...).  Tony rows are skipped because the Tony Awards site is the
primary source for those records.
"""

from __future__ import annotations

import gzip
import html
import json
import re
import time
import urllib.error
from urllib.parse import quote
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .obd import Dataset
from .playbill_shows import SITE, ShowEntry
from .tony import Award
from .wikipedia import USER_AGENT

SOURCE = "playbill"
_TABLE = re.compile(
    r'<table[^>]*class="[^"]*playbill-awards[^"]*"[^>]*>(.*?)</table>', re.S
)
_HEAD = re.compile(r"<thead[^>]*>(.*?)</thead>", re.S)
_BODY = re.compile(r"<tbody[^>]*>(.*?)</tbody>", re.S)
_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
_CELL = re.compile(r'<td[^>]*data-label="([^"]+)"[^>]*>(.*?)</td>', re.S)
_TH = re.compile(r"<th[^>]*>(.*?)</th>", re.S)
_ANCHOR = re.compile(r'<a[^>]*title="([^"]+)"[^>]*>(.*?)</a>', re.S)
_TAGS = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")

_STATUS = {"winner": "won", "nominee": "nominated", "nomination": "nominated",
           "honoree": "honored", "honorary": "honored"}


def _text(value: str) -> str:
    return _SPACE.sub(" ", html.unescape(_TAGS.sub(" ", value))).strip()


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:60]


def parse_awards(page: str, show_id: str, show_title: str) -> list[dict]:
    rows: list[dict] = []
    counters: dict[str, int] = {}
    for table in _TABLE.findall(page):
        head = _HEAD.search(table)
        body = _BODY.search(table) or re.search(r"(.*)", table, re.S)
        body_name = _text(_TH.search(head.group(1)).group(1)) if head and _TH.search(head.group(1)) else ""
        for row in _ROW.findall(body.group(1)):
            cells = {label.lower(): value for label, value in _CELL.findall(row)}
            year = cells.get("year", "")
            if not year.isdigit():
                continue
            award_name = _text(cells.get("award", "")) or body_name
            if not award_name or "tony" in award_name.lower() or "tony" in body_name.lower():
                continue
            status = _STATUS.get(_text(cells.get("status", "")).lower())
            if not status:
                continue
            persons = [
                _text(name or label)
                for label, name in _ANCHOR.findall(cells.get("person", ""))
            ]
            # `award` is the awarding body (the table heading); the row's own
            # label is the category.  Tony tables are dropped so the official
            # Tony pages stay the single authority.
            body_label = body_name or "Playbill"
            base = f"playbill-{show_id}-{year}-{_slug(award_name)}"
            # The same award appears once per recipient, so the counter runs
            # across rows as well as across the people listed in one row.
            # Without it, three Theatre World winners would share one id.
            for person in persons or [None]:
                index = counters.get(base, 0)
                counters[base] = index + 1
                if person:
                    rows.append({
                        "id": f"{base}-{index:02d}",
                        "year": int(year), "award": body_label,
                        "category": award_name, "result": status,
                        "recipient": person, "recipient_type": "person",
                        "productions": (show_title,),
                    })
                else:
                    rows.append({
                        "id": f"{base}-{index:02d}", "year": int(year), "award": body_label,
                        "category": award_name, "result": status,
                        "recipient": show_title, "recipient_type": "show",
                        "productions": (show_title,),
                    })
    return rows


def fetch_page(uri: str, attempts: int = 5) -> str:
    url = f"{SITE}/{quote(uri.lstrip('/'), safe='/')}"
    last: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
        )
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                raw = response.read()
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            return raw.decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 404:
                break
            if exc.code == 429 or exc.code >= 500:
                time.sleep(float(exc.headers.get("Retry-After", 2 ** attempt)))
                continue
            break
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise OSError(f"could not fetch {url}: {last}")


def cache_path(cache_dir: Path, show_id: str) -> Path:
    return cache_dir / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', show_id)}.json.gz"


def fetch_awards(show_id: str, uri: str, title: str, cache_dir: Path) -> int:
    path = cache_path(cache_dir, show_id)
    if path.is_file():
        return 0
    rows = parse_awards(fetch_page(uri), show_id, title)
    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as handle:
        json.dump(rows, handle)
    tmp.replace(path)
    return len(rows)


def fetch_many(entries: dict[str, ShowEntry], cache_dir: Path, workers: int = 8,
               pause: float = 0.1) -> tuple[int, int]:
    found = failed = 0
    def task(item: tuple[str, ShowEntry]) -> None:
        nonlocal found, failed
        show_id, entry = item
        try:
            if fetch_awards(show_id, entry.uri, entry.title, cache_dir):
                found += 1
            time.sleep(pause)
        except OSError:
            failed += 1
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(task, entries.items()))
    return found, failed


def load(cache_dir: Path, entries: dict[str, ShowEntry], dataset: Dataset) -> list[Award]:
    awards: list[Award] = []
    names = {person_id: person.name.lower() for person_id, person in dataset.people.items()}
    for show_id, entry in entries.items():
        path = cache_path(cache_dir, show_id)
        if not path.is_file():
            continue
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            rows = json.load(handle)
        show = dataset.shows.get(show_id)
        if show is None:
            continue
        credit_names = {
            names[person_id]: person_id
            for person_id in {credit.person_id for credit in show.credits}
            if person_id in names
        }
        for row in rows:
            person_id = None
            if row["recipient_type"] == "person":
                person_id = next(
                    (pid for name, pid in credit_names.items()
                     if _key(name) == _key(row["recipient"])), None
                )
            awards.append(Award(
                id=row["id"], year=row["year"], category=row["category"],
                result=row["result"], recipient=row["recipient"],
                recipient_type=row["recipient_type"], productions=row["productions"],
                person_id=person_id, production_ids=(show_id,), award=row["award"],
                source=SOURCE, source_url=f"{SITE}/{entry.uri.lstrip('/')}",
            ))
    return awards


def _key(value: str) -> str:
    return _SPACE.sub("", value).lower()
