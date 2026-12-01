"""Resolve productions to English Wikipedia articles and extract usable prose.

The seed dataset carries credits and dates but no synopsis. Wikipedia is the
cheapest broad source for a plot summary and a canonical article link, so this
module resolves a production to one article and stores only the text we render:
the lead section and, when a full article is fetched, the plot and awards
sections.

Resolution is deliberately conservative. A production title is ambiguous often
enough ("Company", "Chicago", "Rent") that a bare title lookup is unsafe, so the
resolver tries musical/play/year-qualified titles first and scores each candidate
against the production's year, type and Broadway context. Anything below the
acceptance threshold is left unmatched rather than attached to the wrong show.
"""

from __future__ import annotations

import gzip
import json
import re
import unicodedata
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from .obd import Show

API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = (
    "broadway-charts/0.1 (+https://github.com/peva3/broadway-charts; "
    "dataset build; contact via repository issues)"
)
BATCH_SIZE = 20
ACCEPT_SCORE = 4

_PERSON_RE = re.compile(
    r"\bis an? (american|british|canadian|australian|irish|english)?\s*"
    r"(actor|actress|singer|songwriter|composer|lyricist|director|producer|playwright)\b",
    re.IGNORECASE,
)
_SMALL_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "nor",
    "of", "on", "or", "the", "to", "with",
}
_YEAR_SUFFIX_RE = re.compile(r"\s*[\[(]\s*(?:19|20)\d{2}\s*[\])]\s*$")


@dataclass(frozen=True)
class WikiMatch:
    pageid: int
    title: str
    url: str
    score: int
    summary: str
    plot: str | None = None
    awards: str | None = None

    @property
    def has_plot(self) -> bool:
        return bool(self.plot)


def candidate_titles(show: Show) -> list[str]:
    """Return lookup candidates in priority order, without duplicates."""
    base = _YEAR_SUFFIX_RE.sub("", show.title).strip()
    year = show.opening_year
    kind = _kind(show)
    candidates: list[str] = []
    if kind:
        candidates.append(f"{base} ({kind})")
        if year:
            candidates.append(f"{base} ({year} {kind})")
    candidates.append(base)
    if year:
        candidates.append(f"{base} ({year})")
    for alias in _aliases(show.other_titles):
        candidates.append(alias)
    stem = base.split(":", 1)[0].strip()
    if stem and stem != base:
        if kind:
            candidates.append(f"{stem} ({kind})")
        candidates.append(stem)
    candidates.extend(_fix_case(candidate) for candidate in list(candidates))
    return _unique(candidates)


def _fix_case(title: str) -> str:
    """Lowercase small words between the ends; IBDB capitalises titles oddly."""
    words = title.split(" ")
    return " ".join(
        word.lower() if 0 < index < len(words) - 1 and word.lower() in _SMALL_WORDS else word
        for index, word in enumerate(words)
    )


def best_match(show: Show, pages: dict[str, dict]) -> WikiMatch | None:
    """Score already-fetched pages against one production, keeping the best."""
    best: WikiMatch | None = None
    for title in candidate_titles(show):
        page = pages.get(title)
        if page is None:
            continue
        match = _score(show, page)
        if match and (best is None or match.score > best.score):
            best = match
    return best


def resolve_all(
    shows: list[Show],
    cache_path: Path,
    pages_dir: Path,
    refresh: bool = False,
    progress: bool = True,
) -> dict[str, WikiMatch]:
    """Resolve productions to articles, reusing and updating an on-disk index."""
    index = {} if refresh else load_index(cache_path)
    pending = [show for show in shows if show.id not in index]

    if pending:
        depth = max(len(candidate_titles(show)) for show in pending)
        for attempt in range(depth):
            if not pending:
                break
            titles = [candidate_titles(show)[attempt] for show in pending if len(candidate_titles(show)) > attempt]
            lookups = _unique(titles)
            pages = fetch_intros(lookups, progress=progress)
            still_pending: list[Show] = []
            for show in pending:
                candidates = candidate_titles(show)
                if len(candidates) <= attempt:
                    still_pending.append(show)
                    continue
                page = pages.get(candidates[attempt])
                if page is None:
                    still_pending.append(show)
                    continue
                match = _score(show, page)
                if match is None:
                    still_pending.append(show)
                else:
                    index[show.id] = match
            pending = still_pending
            save_index(cache_path, index)

    if pending:
        for show in pending:
            index[show.id] = UNMATCHED
        save_index(cache_path, index)

    _fetch_full_articles(index, pages_dir, progress=progress, refresh=refresh)
    save_index(cache_path, index)
    return {show_id: match for show_id, match in index.items() if match.pageid}


UNMATCHED = WikiMatch(pageid=0, title="", url="", score=0, summary="")


def load_index(path: Path) -> dict[str, WikiMatch]:
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        show_id: WikiMatch(
            pageid=entry["pageid"],
            title=entry["title"],
            url=entry["url"],
            score=entry["score"],
            summary=entry.get("summary", ""),
            plot=entry.get("plot"),
            awards=entry.get("awards"),
        )
        for show_id, entry in raw.items()
    }


def save_index(path: Path, index: dict[str, WikiMatch]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        show_id: {
            "pageid": match.pageid,
            "title": match.title,
            "url": match.url,
            "score": match.score,
            "summary": match.summary,
            "plot": match.plot,
            "awards": match.awards,
        }
        for show_id, match in sorted(index.items())
    }
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def fetch_intros(titles: list[str], progress: bool = True) -> dict[str, dict]:
    """Fetch lead sections for up to 20 titles per request."""
    found: dict[str, dict] = {}
    batches = [titles[i : i + BATCH_SIZE] for i in range(0, len(titles), BATCH_SIZE)]
    for number, batch in enumerate(batches, start=1):
        data = _api(
            {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "redirects": "1",
                "prop": "extracts",
                "exintro": "1",
                "explaintext": "1",
                "exlimit": "max",
                "titles": "|".join(batch),
            }
        )
        query = data.get("query", {})
        pages_by_title = {
            page["title"]: page
            for page in query.get("pages", [])
            if not page.get("missing")
        }
        alias = {
            item["from"]: item["to"]
            for item in query.get("normalized", []) + query.get("redirects", [])
        }
        for requested in batch:
            target = alias.get(requested, requested)
            page = pages_by_title.get(target)
            if page is not None:
                found[requested] = page
        if progress and number % 25 == 0:
            print(f"  wikipedia intros: {number}/{len(batches)} batches", flush=True)
    return found


def fetch_page(pageid: int) -> dict:
    """Fetch one article's lead, plot and awards sections."""
    data = _api(
        {
            "action": "query",
            "format": "json",
            "formatversion": "2",
            "prop": "extracts",
            "explaintext": "1",
            "exsectionformat": "wiki",
            "exlimit": "1",
            "pageids": str(pageid),
        }
    )
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        raise LookupError(f"wikipedia page {pageid} disappeared")
    text = pages[0].get("extract", "")
    sections = _sections(text)
    return {
        "summary": _lead(text, sections),
        "plot": _pick_section(sections, ("plot", "synopsis", "story", "premise", "plot summary")),
        "awards": _pick_section(sections, ("awards and nominations", "awards", "accolades")),
    }


def _fetch_full_articles(
    index: dict[str, WikiMatch], pages_dir: Path, progress: bool, refresh: bool
) -> None:
    wanted: dict[int, list[str]] = {}
    for show_id, match in index.items():
        if match.pageid:
            wanted.setdefault(match.pageid, []).append(show_id)

    missing = [
        pageid
        for pageid in wanted
        if refresh or not (pages_dir / f"{pageid}.json.gz").is_file()
    ]
    if not missing:
        _apply_page_cache(index, wanted, pages_dir)
        return

    pages_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_page, pageid): pageid for pageid in missing}
        for future in as_completed(futures):
            pageid = futures[future]
            try:
                payload = future.result()
            except (LookupError, OSError) as error:
                print(f"  wikipedia page {pageid} failed: {error}", flush=True)
                continue
            blob = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            (pages_dir / f"{pageid}.json.gz").write_bytes(gzip.compress(blob))
            written += 1
            if progress and written % 100 == 0:
                print(f"  wikipedia articles: {written}/{len(missing)}", flush=True)
    _apply_page_cache(index, wanted, pages_dir)


def _apply_page_cache(
    index: dict[str, WikiMatch], wanted: dict[int, list[str]], pages_dir: Path
) -> None:
    for pageid, show_ids in wanted.items():
        path = pages_dir / f"{pageid}.json.gz"
        if not path.is_file():
            continue
        payload = json.loads(gzip.decompress(path.read_bytes()))
        for show_id in show_ids:
            match = index[show_id]
            index[show_id] = WikiMatch(
                pageid=match.pageid,
                title=match.title,
                url=match.url,
                score=match.score,
                summary=payload.get("summary") or match.summary,
                plot=payload.get("plot"),
                awards=payload.get("awards"),
            )


def _api(params: dict[str, str], attempts: int = 6) -> dict:
    query = urllib.parse.urlencode({**params, "maxlag": "5"})
    request = urllib.request.Request(
        f"{API}?{query}",
        headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
    )
    delay = 1.0
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    payload = gzip.decompress(payload)
            data = json.loads(payload)
            if "error" in data and data["error"].get("code") in {"maxlag", "ratelimited"}:
                raise urllib.error.HTTPError(API, 429, "rate limited", {}, None)
            return data
        except urllib.error.HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == attempts - 1:
                raise
            retry_after = error.headers.get("Retry-After") if error.headers else None
            time.sleep(float(retry_after) if retry_after else delay)
            delay = min(delay * 2, 30)
        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == attempts - 1:
                raise OSError(f"wikipedia request failed: {error}") from error
            time.sleep(delay)
            delay = min(delay * 2, 30)
    raise OSError("wikipedia request exhausted retries")


def _score(show: Show, page: dict) -> WikiMatch | None:
    title = page.get("title", "")
    extract = (page.get("extract") or "").strip()
    if len(extract) < 30:
        return None

    score = 0
    base = _normalise(_YEAR_SUFFIX_RE.sub("", show.title))
    stem = base.split(":", 1)[0]
    candidate = _normalise(title)
    if candidate in {base, stem}:
        score += 2
    elif candidate.startswith(base) or (len(stem) >= 4 and candidate.startswith(stem)):
        score += 3
    else:
        score -= 5
    lowered_title = title.lower()
    if "(musical)" in lowered_title or "(play)" in lowered_title:
        score += 3
    lowered = extract.lower()
    if "broadway" in lowered:
        score += 3
    if show.opening_year and str(show.opening_year) in lowered:
        score += 2
    if "musical" in lowered[:400] or "play" in lowered[:400]:
        score += 2
    if _PERSON_RE.search(lowered[:300]):
        score -= 8
    if lowered_title.startswith(("list of", "timeline of")):
        score -= 8
    if "(disambiguation)" in lowered_title or "may refer to" in lowered[:200]:
        score -= 8

    if score < ACCEPT_SCORE:
        return None
    return WikiMatch(
        pageid=page["pageid"],
        title=title,
        url="https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
        score=score,
        summary=_trim(extract, 1200),
    )


def _sections(text: str) -> list[tuple[int, str, str]]:
    sections: list[tuple[int, str, str]] = []
    heading: str | None = None
    level = 2
    buffer: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("==") and stripped.endswith("=="):
            if heading is not None:
                sections.append((level, heading, "\n".join(buffer).strip()))
            marks = len(stripped) - len(stripped.lstrip("="))
            level = max(2, marks)
            heading = stripped.strip("= ").strip()
            buffer = []
        elif heading is not None:
            buffer.append(line)
    if heading is not None:
        sections.append((level, heading, "\n".join(buffer).strip()))
    return sections


def _lead(text: str, sections: list[tuple[int, str, str]]) -> str:
    if not sections:
        return _trim(text, 1200)
    first = text.split("==", 1)[0]
    return _trim(first, 1200)


def _pick_section(sections: list[tuple[int, str, str]], names: tuple[str, ...]) -> str | None:
    wanted = [name.casefold() for name in names]
    for name in wanted:
        for index, (level, heading, body) in enumerate(sections):
            if heading.casefold() != name:
                continue
            if body:
                return _trim(body, 4000)
            nested: list[str] = []
            for child_level, _child_heading, child_body in sections[index + 1 :]:
                if child_level <= level:
                    break
                if child_body:
                    nested.append(child_body)
            if nested:
                return _trim("\n\n".join(nested), 4000)
    return None


def _trim(text: str, limit: int) -> str:
    cleaned = re.sub(r"\n{3,}", "\n\n", text.strip())
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit].rsplit(" ", 1)[0]
    return f"{cut} …"


def _kind(show: Show) -> str | None:
    lowered = show.show_type.lower()
    if "musical" in lowered or "revue" in lowered or "operetta" in lowered:
        return "musical"
    if "play" in lowered or "drama" in lowered or "comedy" in lowered:
        return "play"
    return None


def _aliases(value: str) -> list[str]:
    if not value:
        return []
    return [part.strip() for part in re.split(r"[;|]", value) if part.strip()]


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _normalise(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", _fold(value).lower())


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
