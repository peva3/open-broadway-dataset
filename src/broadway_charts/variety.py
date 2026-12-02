"""Conservative cast extraction from Variety reviews on the Internet Archive.

Variety printed a review credit block for most openings from the 1920s onward:
a heading with the title, a production line with the house and date, then
dot-leader rows pairing a role with a performer. The OCR is noisy and the
post-1940 pages set the block in two columns, so this module extracts only what
measured clean: the dot-leader rows inside a block that is confirmed by title,
venue and opening date, with first and last names that look like names.

Measured against Playbill-backed casts, the loose mode lands at 0.70 precision
for role-bearing rows and 0.26 for name-only rows over 24 sampled productions,
so only strict mode is ingested: it keeps dot-leader rows whose title, house and
printed date all confirm the block, and rejects OCR fragments that do not look
like names. On 14 sampled productions that rule produced 5 names, all correct;
on the cast-gap pool it recovers rows for roughly 5% of shows. Creative credits
are never attempted, because OCR truncation made them wrong more often than
right. See docs/SOURCES.md for the samples and hit rates.
"""

from __future__ import annotations

import gzip
import json
import re
import socket
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .playbill_shows import CreditLine, Credits
from .playbill_shows import fill as fill_credits

UA = {
    "User-Agent": "broadway-charts/0.1 (+https://github.com/peva3/broadway-charts; dataset build)"
}
FTS = "https://archive.org/services/search/beta/page_production/"
DOWNLOAD = "https://archive.org/download"
SOURCE = "variety"

GENRE = re.compile(
    r"\b(one-act|two-act|three-act|drama|comedy|musical|play|revue|operetta|farce|"
    r"melodrama|sketch|pantomime|dramatic|musical comedy|legit)\b",
    re.I,
)
DATE = re.compile(
    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})\b", re.I
)
FILM = re.compile(
    r"\b(film|films|picture|pictures|cinema|M-G-M|Paramount|Warner|Columbia|RKO|"
    r"Universal|UA|20th-Fox)\b"
)
DOTS = re.compile(r"[.\u2026·\u00b7]{3,}|(?:\s{3,}|\t)")
# Only literal leaders count as a column break in strict mode: three-spaces
# splits are what produced most of the false rows (`Miller Eddie Albert`).
STRICT_DOTS = re.compile(r"[.\u2026·\u00b7]{3,}")
TOKEN = re.compile(r"[a-z0-9]+")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
STOP = {
    "and", "the", "with", "for", "production", "presented", "directed", "by", "at",
    "in", "of", "a", "an", "to", "from", "new", "york", "city", "theatre", "theater",
    "inc", "co", "company", "week", "show", "play", "stars", "featuring", "top",
}


@dataclass(frozen=True)
class Review:
    """One review block: the issue it came from and the cast rows it printed."""

    show_id: str
    issue: str
    url: str
    cast: tuple[tuple[str | None, str], ...]  # (role as printed or None, performer name)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip().lower()


def alnum(text: str) -> str:
    return " ".join(TOKEN.findall(norm(text)))


def _edit(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 2:
        return 3
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def title_match(line: str, title: str) -> float:
    """0 when the line is not the title, else 1.0 exact / 0.7-0.8 OCR-tolerant."""
    line_clean = alnum(line)
    want = alnum(title)
    if not want or not line_clean:
        return 0.0
    if line_clean == want:
        return 1.0
    if len(line_clean) > len(want) + 12 or len(line) > 90:
        return 0.0
    if line_clean.startswith(want + " ") or line_clean.startswith('" ' + want):
        return 0.75
    a, b = line_clean.split(), want.split()
    if len(a) != len(b):
        return 0.0
    distance = sum(_edit(x, y) for x, y in zip(a, b))
    if distance <= 1 and len(want) >= 5:
        return 0.7
    return 0.0


def search_issues(title: str, year: int, limit: int = 8) -> list[str]:
    """Candidate issue ids for the title in that year and the next.

    The FTS filter accepts exactly one value per key, so a range is impossible;
    two single-year queries cover an opening late in the year.
    """
    ids: list[str] = []
    for want in (year, year + 1):
        params = {
            "user_query": f'"{title}"',
            "hits_per_page": limit,
            "page": 1,
            "service_backend": "fts",
            "filter_map": json.dumps(
                {"collection": {"pub_variety": ["inc"]}, "year": {str(want): ["inc"]}}
            ),
        }
        url = FTS + "?" + urllib.parse.urlencode(params)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
        except (urllib.error.URLError, OSError, ValueError):
            continue
        for hit in data["response"]["body"]["hits"].get("hits", []):
            ident = hit.get("fields", {}).get("identifier") or ""
            ident = re.sub(r"^sim_variety_variety_", "sim_variety_", ident)
            if ident and ident not in ids:
                ids.append(ident)
    return ids


def issue_text(identifier: str, cache_dir: Path) -> str | None:
    """Download (and cache) the OCR text of one issue; None when it is dark."""
    path = cache_dir / "texts" / f"{identifier}.txt"
    if path.is_file():
        return path.read_text()
    url = f"{DOWNLOAD}/{identifier}/{identifier}_djvu.txt"
    socket.setdefaulttimeout(90)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
            raw = r.read()
    except (urllib.error.URLError, OSError):
        return None
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8", "replace")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return text


def _clean_name(name: str) -> bool:
    tokens = name.split()
    if not 1 <= len(tokens) <= 4:
        return False
    for token in tokens:
        if not token[:1].isalpha():
            return False
        if not token.replace("-", "").replace("'", "").isalpha():
            return False
        if token.lower() in STOP:
            return False
    return tokens[0][:1].isupper()


def _clean_role(role: str) -> bool:
    if not role or len(role) < 3 or len(role) > 32:
        return False
    if any(ch.isdigit() for ch in role):
        return False
    words = role.replace("-", " ").split()
    if not 1 <= len(words) <= 4:
        return False
    if all(word.isupper() and len(word) > 2 for word in words):
        return False
    return bool(re.match(r"^[A-Za-z][A-Za-z .'\-]*$", role))


def _venue_hit(joined: str, venue: str) -> bool:
    if not venue:
        return False
    words = [w for w in alnum(venue).split() if w not in {"theatre", "theater", "playhouse"}]
    return any(w and len(w) > 3 and w in alnum(joined) for w in words)


def _block_score(
    lines: list[str], index: int, venue: str, opening: date, exact: bool = False
) -> float:
    window = [line.strip() for line in lines[index : index + 25]]
    joined = " ".join(window)
    if FILM.search(joined):
        return 0.0
    want = MONTHS[opening.month - 1]
    dated = False
    for match in DATE.finditer(joined):
        if match.group(1)[:3].lower() == want and abs(int(match.group(2)) - opening.day) <= 60:
            dated = True
            break
    if not dated and not exact:
        return 0.0
    score = 1.0
    if GENRE.search(joined):
        score += 1.0
    venue_hit = _venue_hit(joined, venue)
    presented = bool(
        re.search(r"\b(presented at|presented by|presentation|at the|opened)\b|\bAt\s+[A-Z]", joined)
    )
    # "Presented by" wording alone is not confirmation: a wrong house with the
    # right title still reads as a review of this production, so require the
    # printed house or the opening date before any score is returned.
    if not (venue_hit or dated):
        return 0.0
    if venue_hit:
        score += 1.0
    elif re.search(r"\b(New York|N\.?\s?Y\.?|Broadway)\b", joined, re.I):
        score += 0.5
    if presented:
        score += 0.3
    return score


def _pick_block(
    text: str, title: str, venue: str, opening: date, strict: bool = False
) -> int | None:
    lines = text.split("\n")
    best, best_score = None, 0.0
    for index, line in enumerate(lines):
        match = title_match(line, title)
        if match < 0.7:
            continue
        if strict:
            window = " ".join(part.strip() for part in lines[index : index + 25])
            want = MONTHS[opening.month - 1]
            dated = any(
                m.group(1)[:3].lower() == want and abs(int(m.group(2)) - opening.day) <= 60
                for m in DATE.finditer(window)
            )
            if not (dated and _venue_hit(window, venue)):
                continue
        score = _block_score(lines, index, venue, opening, exact=match >= 0.995)
        if score > best_score:
            best, best_score = index, score
    # A printed date plus a house is the strong case. A verbatim title with a
    # genre word but no date line is accepted only when a venue or "presented"
    # wording still appears, otherwise any headline would qualify.
    threshold = 3.0 if strict else 2.3
    return best if best_score >= threshold else None


def _strict_name(name: str) -> bool:
    """Reject OCR fragments that survive the loose cleanup.

    ``Lee wman`` (Lee Bowman) and ``Charles Quig-`` are truncations: a real
    printed name capitalises every token and never ends in a hyphen.
    """
    tokens = name.split()
    if len(tokens) < 2:
        return False
    if name.endswith("-"):
        return False
    return all(token[:1].isupper() for token in tokens)


def _trailing_name(line: str) -> str | None:
    """The performer name at the end of a garbled OCR row, if it is clean.

    Pre-1930 issues print the dot leaders as letter noise (``rrr rrr Reba
    Garden``), so the row cannot be split by punctuation. Only the trailing
    capitalised name survives OCR reliably; the role is dropped rather than
    guessed.
    """
    tokens = line.split()
    if not 4 <= len(tokens) <= 14:
        return None
    for width in (3, 2, 1):
        if len(tokens) <= width:
            continue
        candidate = " ".join(tokens[-width:])
        if not _clean_name(candidate):
            continue
        prefix = " ".join(tokens[:-width])
        if len(prefix) < 6:
            continue
        # The role text must still look like words: at least one lowercase run
        # of four letters. Pure punctuation or caps noise is OCR damage.
        if not re.search(r"[a-z]{4,}", prefix):
            continue
        if FILM.search(candidate) or GENRE.search(candidate):
            return None
        return candidate
    return None


def parse_review(
    text: str,
    title: str,
    venue: str,
    opening: date,
    known_first_names: set[str] | None = None,
    strict: bool = False,
) -> tuple[tuple[str | None, str], ...]:
    """Return the cast rows of a confirmed review block.

    Rows with dot leaders keep their role; rows where OCR destroyed the leaders
    contribute the performer name alone, and only when the first name is a known
    performer given name (when the caller supplies the corpus list).
    """
    index = _pick_block(text, title, venue, opening, strict=strict)
    if index is None:
        return ()
    lines = text.split("\n")
    cast: list[tuple[str | None, str]] = []
    seen: set[str] = set()
    window = lines[index + 1 : index + 45]
    for raw in window:
        line = raw.strip()
        if not line:
            continue
        parts = (STRICT_DOTS if strict else DOTS).split(line)
        if len(parts) >= 2:
            role, name = parts[0].strip(" ."), parts[1].strip(" .")
            # OCR often throws punctuation at the seam: "+- Denis Gurney".
            name = re.sub(r"^[^A-Za-z]+", "", name)
            name = re.sub(r"[^A-Za-z.'\- ]+$", "", name).strip()
            if not _clean_role(role) or not _clean_name(name):
                continue
            if strict and not _strict_name(name):
                continue
            if GENRE.search(role):
                continue
            key = norm(name)
            if key and key not in seen:
                seen.add(key)
                cast.append((role, name))
    if strict:
        return tuple(cast)
    for raw in window:
        line = raw.strip()
        if not line or len(DOTS.split(line)) >= 2:
            continue
        name = _trailing_name(line)
        if name is None:
            continue
        key = norm(name)
        if not key or key in seen:
            continue
        if known_first_names is not None and norm(name.split()[0]) not in known_first_names:
            continue
        seen.add(key)
        cast.append((None, name))
    return tuple(cast)


def cache_path(cache_dir: Path, show_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", show_id)
    return cache_dir / f"{safe}.json.gz"


def save(path: Path, review: Review | None) -> None:
    payload = (
        {"issue": review.issue, "url": review.url, "cast": [list(row) for row in review.cast]}
        if review is not None
        else {"issue": None, "url": None, "cast": []}
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as handle:
        json.dump(payload, handle)


def load(path: Path, show_id: str) -> Review | None:
    with gzip.open(path, "rt") as handle:
        payload = json.load(handle)
    if not payload.get("cast"):
        return None
    return Review(
        show_id=show_id,
        issue=payload["issue"],
        url=payload["url"],
        cast=tuple((role or None, name) for role, name in payload["cast"]),
    )


def cached(cache_dir: Path, show_id: str) -> Review | None:
    path = cache_path(cache_dir, show_id)
    return load(path, show_id) if path.is_file() else None


def fetch(
    show_id: str,
    title: str,
    venue: str,
    opening: date,
    cache_dir: Path,
    refresh: bool = False,
    strict: bool = True,
) -> Review | None:
    path = cache_path(cache_dir, show_id)
    if path.is_file() and not refresh:
        return load(path, show_id)
    review = None
    for issue in search_issues(title, opening.year):
        text = issue_text(issue, cache_dir)
        if text is None:
            continue
        cast = parse_review(text, title, venue, opening, strict=strict)
        if cast:
            review = Review(
                show_id=show_id,
                issue=issue,
                url=f"https://archive.org/details/{issue}",
                cast=cast,
            )
            break
    save(path, review)
    return review


def fetch_many(
    entries: list[tuple[str, str, str, date]],
    cache_dir: Path,
    workers: int = 8,
) -> tuple[int, int]:
    """Fetch reviews for (show_id, title, venue, opening) tuples."""
    from concurrent.futures import ThreadPoolExecutor

    found = 0

    def one(entry: tuple[str, str, str, date]) -> bool:
        try:
            return fetch(*entry, cache_dir) is not None
        except (urllib.error.URLError, OSError) as exc:
            print(f"  variety error {entry[0]}: {exc}")
            return False

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index, hit in enumerate(pool.map(one, entries), 1):
            found += bool(hit)
            if index % 100 == 0:
                print(f"  {index}/{len(entries)} shows checked, {found} reviews with cast", flush=True)
    return found, len(entries)


def fill(
    show,
    review: "Review",
    people,
    by_name: dict[str, str] | None = None,
):
    """Return new credits and people for a review, using Playbill's rules."""
    rows = tuple(
        CreditLine(name=name, playbill_id="", roles=(role,) if role else ())
        for role, name in review.cast
    )
    return fill_credits(show, Credits(cast=rows), people, by_name)
