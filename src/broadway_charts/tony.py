"""Tony Awards nominations and wins from the official American Theatre Wing site.

The site publishes one page per ceremony year with every category, nominee and
winner. The records are facts rather than prose, so they are parsed into
structured entries and linked to the productions and people already in the
dataset. A nomination that cannot be linked is kept with its printed title but
no production id, which keeps the gap visible instead of guessing.
"""

from __future__ import annotations

import gzip
import html
import re
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .obd import Dataset, Person, Show

BASE_URL = (
    "https://www.tonyawards.com/nominees/year/{year}/category/any/show/any/"
)
USER_AGENT = (
    "broadway-charts/0.1 (+https://github.com/peva3/broadway-charts; "
    "dataset build; contact via repository issues)"
)
SOURCE = "tonyawards"
FIRST_YEAR = 1947

_CATEGORY = re.compile(r'<div class="category"[^>]*>(.*?)(?=<div class="category"|\Z)', re.S)
_ITEM = re.compile(r'<div class="item[^"]*"[^>]*>(.*?)(?=<div class="item |\Z)', re.S)
_CATEGORY_TITLE = re.compile(r'class="category_title">([^<]+)')
_H3 = re.compile(r"<h3>(.*?)</h3>", re.S)
_ITALIC = re.compile(r"<i>(.*?)</i>", re.S)
_ATTRIBUTE = re.compile(
    r'attribute-label">(.*?)</div>\s*<div class="attribute-name">(.*?)</div>', re.S
)
_TAGS = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"<br\s*/?>", re.I)

_SPECIAL = (
    "special tony",
    "isabelle stevenson",
    "honors for excellence",
    "regional theatre",
    "excellence in theatre education",
)
_SHOW_LEVEL = (
    "best musical",
    "best play",
    "best revival",
    "best book",
    "best original score",
    "original musical score",
    "best score",
)
_REVIVAL_SUFFIX = re.compile(
    r"\s*(?:[-–—]\s*revival|\((?:revival|musical|play)\)|\[(?:revival|musical|play)\])\s*$",
    re.I,
)


@dataclass
class Award:
    """One printed nomination line, after optional linking."""

    id: str
    year: int
    category: str
    result: str
    recipient: str
    recipient_type: str
    productions: tuple[str, ...] = ()
    note: str | None = None
    person_id: str | None = None
    production_ids: tuple[str, ...] = ()
    award: str = "tony"
    source: str = "tonyawards"
    source_url: str = ""

    @property
    def url(self) -> str:
        if self.source_url:
            return self.source_url
        return BASE_URL.format(year=self.year)


def _text(value: str) -> str:
    value = _BREAK.sub(" ", value)
    value = _TAGS.sub(" ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def _trim(value: str | None, limit: int = 400) -> str | None:
    if value is None:
        return None
    value = value.strip(" .,;:")
    if not value:
        return None
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _normalise(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value)
    ascii_text = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "", ascii_text.lower())


def _title_key(value: str) -> str:
    cleaned = value.strip()
    while True:
        match = _REVIVAL_SUFFIX.search(cleaned)
        if not match:
            break
        cleaned = cleaned[: match.start()]
    return _normalise(re.sub(r"^the\s+", "", cleaned, flags=re.I))


def _is_special(category: str) -> bool:
    lowered = category.lower()
    return any(hint in lowered for hint in _SPECIAL)


def _is_show_level(category: str) -> bool:
    lowered = category.lower()
    return any(hint in lowered for hint in _SHOW_LEVEL)


def _item_award(
    item: str, year: int, category: str, index: int
) -> Award | None:
    if "winner-globe" in item:
        result = "won"
    elif "recipient-globe" in item:
        result = "honored"
    else:
        result = "nominated"
    heading = _H3.search(item)
    raw = heading.group(1) if heading else ""
    title = _text(raw)
    attributes = [
        (_text(label), _text(value))
        for label, value in _ATTRIBUTE.findall(item)
        if _text(label)
    ]
    italics = [_text(value) for value in _ITALIC.findall(raw)]

    productions: tuple[str, ...] = ()
    note: str | None = None
    if italics and raw.lstrip().startswith("<i"):
        recipient = italics[0]
        recipient_type = "show"
        productions = (italics[0],)
        note = _trim(_text(_ITALIC.sub(" ", raw)))
    elif italics:
        recipient = _text(raw.split("<i", 1)[0]).rstrip(" ,")
        recipient_type = "person"
        productions = tuple(italics)
    else:
        recipient = title
        for_value = next((value for label, value in attributes if label.lower() == "for"), None)
        if for_value:
            recipient_type = "obscured"
            productions = (for_value,)
            note = _trim(
                "; ".join(
                    f"{label}: {value}" for label, value in attributes if label.lower() != "for"
                )
            )
        elif _is_special(category):
            recipient_type = "other"
            note = _trim(
                "; ".join(f"{label}: {value}" for label, value in attributes) or None
            )
        elif _is_show_level(category):
            recipient_type = "show"
            productions = (title,)
            note = _trim(
                "; ".join(f"{label}: {value}" for label, value in attributes)
            )
        else:
            recipient_type = "person"
            note = _trim(
                "; ".join(f"{label}: {value}" for label, value in attributes)
            )

    recipient = re.sub(r"\s+", " ", recipient).strip(" ,")
    productions = tuple(dict.fromkeys(p.strip() for p in productions if p.strip()))
    if not recipient and not productions:
        return None

    if recipient_type == "obscured":
        # A "For" attribute means the printed name is the person who was
        # nominated and the production is the show they were nominated for.
        recipient_type = "person"

    return Award(
        id=f"tony-{year}-{_slug(category)}-{index:02d}",
        year=year,
        category=category,
        result=result,
        recipient=recipient,
        recipient_type=recipient_type,
        productions=productions,
        note=note,
    )


def parse_year(page: str, year: int) -> list[Award]:
    """Parse one ceremony page into nomination records."""
    awards: list[Award] = []
    for block in _CATEGORY.findall(page):
        header = _CATEGORY_TITLE.search(block)
        if not header:
            continue
        label = header.group(1).strip()
        category = label.split(" / ", 1)[1] if " / " in label else label
        for index, item in enumerate(_ITEM.findall(block)):
            award = _item_award(item, year, category, index)
            if award is not None:
                awards.append(award)
    return awards


def cache_path(cache_dir: Path, year: int) -> Path:
    return cache_dir / f"{year}.html.gz"


def fetch_year(
    year: int,
    cache_dir: Path,
    *,
    refresh: bool = False,
    attempts: int = 5,
    timeout: int = 45,
) -> bool:
    """Download and cache one ceremony page. Returns True when it was fetched."""
    path = cache_path(cache_dir, year)
    if path.is_file() and not refresh:
        return False
    request = Request(
        BASE_URL.format(year=year),
        headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
    )
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=timeout) as response:
                body = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                cache_dir.mkdir(parents=True, exist_ok=True)
                with gzip.open(path, "wb") as handle:
                    handle.write(body)
                return True
        except HTTPError as error:
            if error.code == 404:
                raise OSError(f"Tony Awards page for {year} not found") from error
            if error.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise OSError(f"Tony Awards page for {year} failed: {error}") from error
            wait = float(error.headers.get("Retry-After") or 2 ** attempt)
        except URLError as error:
            if attempt == attempts - 1:
                raise OSError(f"Tony Awards page for {year} failed: {error}") from error
            wait = 2**attempt
        time.sleep(min(wait, 30))
    return False


def fetch_years(
    start: int,
    end: int,
    cache_dir: Path,
    *,
    delay: float = 0.4,
    refresh: bool = False,
    progress: bool = True,
) -> tuple[int, list[int]]:
    """Fetch every ceremony page in the range. Returns (downloaded, failures)."""
    downloaded = 0
    failures: list[int] = []
    years = list(range(start, end + 1))
    for position, year in enumerate(years, 1):
        try:
            if fetch_year(year, cache_dir, refresh=refresh):
                downloaded += 1
                time.sleep(delay)
        except OSError as error:
            failures.append(year)
            if progress:
                print(f"{year}: {error}")
        if progress and position % 10 == 0:
            print(f"{position}/{len(years)} ceremonies processed", flush=True)
    return downloaded, failures


def load(
    cache_dir: Path, start: int = FIRST_YEAR, end: int | None = None
) -> tuple[list[Award], list[int]]:
    """Parse every cached ceremony in the range, returning (awards, missing years)."""
    if end is None:
        cached = [
            int(path.name.split(".", 1)[0])
            for path in cache_dir.glob("*.html.gz")
            if path.name.split(".", 1)[0].isdigit()
        ]
        end = max(cached, default=start)
    awards: list[Award] = []
    missing: list[int] = []
    for year in range(start, end + 1):
        path = cache_path(cache_dir, year)
        if not path.is_file():
            missing.append(year)
            continue
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            awards.extend(parse_year(handle.read(), year))
    return awards, missing


def _show_start(show: Show) -> int | None:
    opened = show.opening_date or show.box_start
    return opened.year if opened else None


def _in_window(show: Show, year: int) -> bool:
    opened = _show_start(show)
    return opened is not None and year - 1 <= opened <= year


def _match_show(
    title: str,
    year: int,
    buckets: dict[str, list[tuple[str, Show]]],
    shows: list[tuple[str, Show]],
) -> Show | None:
    key = _title_key(title)
    if not key:
        return None
    pool = buckets.get(key[:6], shows) if len(key) >= 6 else shows
    candidates = [
        show
        for show_key, show in pool
        if show_key == key
        or (
            min(len(show_key), len(key)) >= 6
            and (key in show_key or show_key in key)
        )
    ]
    candidates = [show for show in candidates if _in_window(show, year)]
    if not candidates:
        return None
    return max(candidates, key=lambda show: (_show_start(show) or 0, show.id))


def _person_for(name: str, show: Show, people: dict[str, Person]) -> str | None:
    key = _normalise(name)
    if not key:
        return None
    matches: list[str] = []
    for credit in show.credits:
        person = people.get(credit.person_id)
        if person is None:
            continue
        if key == _normalise(person.name):
            matches.append(person.id)
    matches = list(dict.fromkeys(matches))
    return matches[0] if len(matches) == 1 else None


def link(awards: list[Award], dataset: Dataset) -> dict[str, list[Award]]:
    """Attach production and person ids, returning awards keyed by production id."""
    shows = [
        (key, show)
        for show in dataset.shows.values()
        if (key := _title_key(show.title))
    ]
    buckets: dict[str, list[tuple[str, Show]]] = {}
    for key, show in shows:
        buckets.setdefault(key[:6], []).append((key, show))

    by_show: dict[str, list[Award]] = {}
    for award in awards:
        matched: list[str] = []
        for title in award.productions:
            show = _match_show(title, award.year, buckets, shows)
            if show is not None and show.id not in matched:
                matched.append(show.id)
        award.production_ids = tuple(matched)
        if award.recipient_type == "person" and matched:
            award.person_id = _person_for(
                award.recipient, dataset.shows[matched[0]], dataset.people
            )
        for show_id in matched:
            by_show.setdefault(show_id, []).append(award)
    return by_show


def sort_awards(awards: list[Award]) -> list[Award]:
    """Newest ceremony first, then category order as printed."""
    return sorted(awards, key=lambda award: (-award.year, award.category, award.id))


def summary(awards: list[Award]) -> dict[str, int]:
    """Counts used by the CLI and coverage documentation."""
    return {
        "records": len(awards),
        "wins": sum(1 for award in awards if award.result == "won"),
        "nominated": sum(1 for award in awards if award.result == "nominated"),
        "honored": sum(1 for award in awards if award.result == "honored"),
        "linked": sum(1 for award in awards if award.production_ids),
        "people": sum(1 for award in awards if award.person_id),
    }
