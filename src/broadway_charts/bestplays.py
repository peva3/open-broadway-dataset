"""Directors from Burns Mantle's *Best Plays* yearbooks.

The yearbook's "Plays Produced in New York" section lists every Broadway
production of the season: title, performance count, house, opening date, cast
and, for most entries, the director on a `Staged by ...` line. The scans are OCR
text; the cast columns are unreadable garbles, but the `Staged by` line is
clean and the name can be validated token by token against the corpus's own
first names.

This source is used for directors only. It is downloadable for 1926–1930,
where Playbill already supplies the cast, so measured cast gain was zero; the
five productions that gain a director are real but small.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .playbill_shows import CreditLine, Credits
from .playbill_shows import fill as fill_credits

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}

SECTION = "PLAYS PRODUCED IN NEW YORK"
SEASON = re.compile(
    r"(\d{4})\s*[—–-]\s*(?:[A-Za-z]+ \d{1,2}, )?(\d{4})"
)
PERF = re.compile(r"^\((\d+)\s+performances?\)", re.I)
PAGE = re.compile(r"^(THE BEST PLAYS OF \d{4}-\d{2}\b.*|\d{1,3})$")
TITLE = re.compile(r"^[A-Z0-9][A-Z0-9 ,'&!?.\-]{2,70}$")
DATE = re.compile(r"\b([A-Z][a-z]+) (\d{1,2}), (\d{4})")
VENUE = re.compile(r"\bat the ([A-Z][A-Za-z'’ .]+?(?:Theatre|Theater|Playhouse|Opera House|Hall|Garden))", re.I)
CREDIT_LINES = (
    ("Director", re.compile(r"^Staged by (.+)", re.I)),
    ("Settings", re.compile(r"^(?:Settings|Scenery)(?: and lighting)? by (.+)", re.I)),
    ("Costumes", re.compile(r"^Costumes by (.+)", re.I)),
    ("Lighting", re.compile(r"^Lighting by (.+)", re.I)),
    ("Choreographer", re.compile(r"^Dances(?: and musical numbers)? by (.+)", re.I)),
    ("Music", re.compile(r"^Music by (.+)", re.I)),
)
PARTICLES = {"de", "van", "von", "der", "la", "le", "di", "da", "du", "del"}
NAME = re.compile(r"[A-Z][A-Za-z'\u2019\-]+")


@dataclass(frozen=True)
class Entry:
    """One production as printed in the yearbook."""

    title: str
    opening: date | None
    credits: tuple[tuple[str, str], ...] = ()
    venue: str | None = None

    @property
    def director(self) -> str | None:
        for role, name in self.credits:
            if role == "Director":
                return name
        return None


@dataclass(frozen=True)
class Volume:
    """A parsed yearbook, keyed by its Internet Archive identifier."""

    identifier: str
    season: str
    entries: tuple[Entry, ...]


def norm(text: str) -> str:
    """Lower-case, strip punctuation, collapse spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", text.lower())).strip()


def _squeeze(text: str) -> str:
    """Collapse the double spaces OCR inserts between words in older scans."""
    return "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())


def _section_start(lines: list[str]) -> int | None:
    for index, line in enumerate(lines):
        if line.strip().upper() != SECTION:
            continue
        if SEASON.search(" ".join(lines[index + 1 : index + 8])):
            return index
    return None


def _is_title(text: str) -> bool:
    if not text or len(text) > 70 or PAGE.match(text) or text.startswith("PLAYS PRODUCED"):
        return False
    if not TITLE.match(text) or text.upper() != text:
        return False
    return sum(character.isalpha() for character in text) >= 3


def _entry_starts(lines: list[str], start: int) -> list[tuple[int, int]]:
    """Return (title index, performance-line index) pairs for the section."""
    marks: list[tuple[int, int]] = []
    for index in range(start, len(lines)):
        if not _is_title(lines[index].strip()):
            continue
        for offset in range(1, 9):
            if index + offset >= len(lines):
                break
            if PERF.match(lines[index + offset].strip()):
                marks.append((index, index + offset))
                break
    return marks


def _venue(text: str) -> str | None:
    match = VENUE.search(text)
    if not match:
        return None
    return re.sub(r"\s+", " ", match.group(1)).strip()


def _opening(text: str) -> date | None:
    for match in DATE.finditer(text):
        month = MONTHS.get(match.group(1).lower())
        if month is None:
            continue
        try:
            return date(int(match.group(3)), month, int(match.group(2)))
        except ValueError:
            continue
    return None


def _name_ok(tokens: list[str], given: set[str]) -> bool:
    """A credited name is 2–3 capitalised tokens with a known given name."""
    while tokens and tokens[0].lower() in PARTICLES:
        tokens = tokens[1:]
    if not 2 <= len(tokens) <= 4 or not tokens[0].lower() in given:
        return False
    return all(token[0].isupper() for token in tokens[1:])


def _clean_name(value: str, given: set[str]) -> str | None:
    """Trim a credit value at its first clause break and validate the name."""
    text = value.split(";")[0]
    text = re.split(r"\s+(?:and|with)\s+", text)[0]
    text = text.strip(" .,")
    words = text.split()
    if not 1 < len(words) <= 5:
        return None
    if not words[0].lower() in given:
        return None
    # OCR sometimes welds two credits together ("Lew Fields Seymour Felix").
    # Real names carry at most three substantial words; the rest are particles
    # or initials.
    substantial = [
        word
        for word in words
        if word.lower() not in PARTICLES and len(word.strip(".,()")) > 1
    ]
    if len(substantial) > 3:
        return None
    for word in words[1:]:
        clean = word.strip(".,()")
        if not clean:
            return None
        if clean.lower() in PARTICLES:
            continue
        if not clean[0].isupper():
            return None
    return " ".join(word.strip(".,") for word in words)


def _credits(block: list[str], given: set[str]) -> tuple[tuple[str, str], ...]:
    found: list[tuple[str, str]] = []
    for line in block:
        text = line.strip()
        for role, pattern in CREDIT_LINES:
            match = pattern.match(text)
            if not match:
                continue
            name = _clean_name(match.group(1), given)
            if name and (role, name) not in found:
                found.append((role, name))
    return tuple(found)


def parse_volume(text: str, identifier: str, given: set[str]) -> Volume:
    """Parse one yearbook's plays-produced section."""
    lines = _squeeze(text).splitlines()
    start = _section_start(lines)
    if start is None:
        return Volume(identifier, "", ())
    season_match = SEASON.search(" ".join(lines[start + 1 : start + 8]))
    season = f"{season_match.group(1)}-{season_match.group(2)[2:]}" if season_match else ""
    marks = _entry_starts(lines, start)
    entries = []
    for position, (title_at, perf_at) in enumerate(marks):
        end = marks[position + 1][0] if position + 1 < len(marks) else len(lines)
        block = lines[title_at:end]
        head = " ".join(line.strip() for line in lines[perf_at : perf_at + 8])
        entries.append(
            Entry(
                title=lines[title_at].strip().title(),
                opening=_opening(head),
                credits=_credits(block, given),
                venue=_venue(head),
            )
        )
    return Volume(identifier, season, tuple(entries))


def load_volumes(directory: Path, given: set[str]) -> list[Volume]:
    """Parse every `<identifier>.txt` scan in a cache directory."""
    volumes = []
    for path in sorted(directory.glob("*.txt")):
        volumes.append(parse_volume(path.read_text(errors="ignore"), path.stem, given))
    return volumes


def index(volumes: list[Volume]) -> dict[str, list[tuple[Entry, str]]]:
    """Index entries by normalized title, keeping the volume identifier."""
    by_title: dict[str, list[tuple[Entry, str]]] = {}
    for volume in volumes:
        for entry in volume.entries:
            by_title.setdefault(norm(entry.title), []).append((entry, volume.identifier))
    return by_title


def choose(entries: list[Entry], opening: date | None, venue: str | None = None) -> Entry | None:
    """Pick the entry whose printed opening date is closest to the corpus date."""
    if not entries or opening is None:
        return None
    dated = [entry for entry in entries if entry.opening is not None]
    if not dated:
        return None
    if venue:
        wanted = set(norm(venue).split()) - {""}
        wanted -= {"theatre", "theater", "playhouse"}
        same = [
            entry
            for entry in dated
            if entry.venue and (set(norm(entry.venue).split()) - {"theatre", "theater", "playhouse"}) & wanted
        ]
        if same:
            dated = same
        elif any(entry.venue for entry in dated):
            return None
    # Several scans of one season may describe the same opening; when their
    # dates tie, prefer the entry whose credits survived OCR.
    best = min(
        dated,
        key=lambda entry: (abs((entry.opening - opening).days), 0 if entry.credits else 1),
    )
    return best if abs((best.opening - opening).days) <= 120 else None


def fill(show, entry: Entry, people, by_name=None):
    """Add the yearbook's creative credits to a show that has none at all.

    Yearbook credits agree with the corpus's existing credits only about
    three times in four (director) and less for design roles, so the source is
    only trusted where the production has no creative credit to contradict it.
    """
    if not entry.credits:
        return [], []
    creative = ("direct", "staging", "setting", "scenic", "costume", "light",
                "choreograph", "music", "compose", "design")
    if any(
        any(key in (credit.role or "").lower() for key in creative)
        for credit in show.credits
    ):
        return [], []
    rows = []
    seen_director = False
    for role, name in entry.credits:
        if role == "Director":
            if seen_director:
                continue
            seen_director = True
        rows.append(CreditLine(name=name, playbill_id="", roles=(role,)))
    return fill_credits(show, Credits(production=tuple(rows)), people, by_name)
