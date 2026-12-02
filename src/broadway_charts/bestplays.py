"""Credits from Burns Mantle's *Best Plays* yearbooks.

The yearbook's "Plays Produced in New York" section lists every Broadway
production of the season: title, performance count, house, opening date, cast
and production credits. The scans are OCR text. Cast columns are noisy, so a
name is accepted only when its first token appears in the corpus's own given-name
set; the same rule keeps producer names from swallowing OCR fragments.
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
CAST_MARK = re.compile(
    r"^(cast of characters|the cast\s*:|cast\s*:|principals engaged|the players|players\s*:)",
    re.I,
)
CAST_STOP = re.compile(
    r"^(staged|directed|settings|scenery|costumes|lighting|dances|music|act\s|"
    r"synopsis|principal musical|production|the action|time|place)",
    re.I,
)
PRODUCED = re.compile(
    r"(?:produced|presented|returned)\s+by\s+(.+?)\s+(?:at|to)\s+the\b", re.I
)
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
    cast: tuple[tuple[str, str], ...] = ()
    producers: tuple[str, ...] = ()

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


def title_key(text: str) -> str:
    """Normalize a title and drop a leading article.

    Yearbooks are inconsistent about ``The Streets of Paris`` versus ``Streets
    of Paris``; the production is the same entry either way.
    """
    key = norm(text)
    return re.sub(r"^(?:the|a|an) ", "", key)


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


def _header(block: list[str]) -> str:
    """Join the production paragraph, which ends at the cast list."""
    out: list[str] = []
    for line in block[1:]:
        text = line.strip()
        if CAST_MARK.match(text):
            break
        out.append(text)
        if len(out) >= 40:
            break
    return " ".join(out)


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
    if not 2 <= len(tokens) <= 4 or tokens[0].lower() not in given:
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
    if words[0].lower() not in given:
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


def _cast(block: list[str], given: set[str]) -> tuple[tuple[str, str], ...]:
    """Parse a cast list, accepting only names validated against the corpus.

    The OCR interleaves the role and actor columns. Dotted rows (``Role ... Name``)
    and names-only ``Principals engaged`` lists are the two reliable shapes. When
    an older volume prints the roles first and the actors below them, the actor
    lines carry a leading dot and the two ordered lists can be paired.
    """
    start = None
    marker = ""
    for index, line in enumerate(block):
        match = CAST_MARK.match(line.strip())
        if match:
            start = index + 1
            marker = match.group(1).lower()
            break
    if start is None:
        return ()
    stop = len(block)
    for index in range(start, len(block)):
        if CAST_STOP.match(block[index].strip()):
            stop = index
            break
    found: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    principals = "principal" in marker
    for line in block[start:stop]:
        text = re.sub(r"\s+", " ", line).strip(" .")
        if not text or text.isdigit() or text.startswith("THE BEST PLAYS"):
            continue
        if "." in text:
            left, right = re.split(r"\s*(?:\.\s*){1,}\s*", text, maxsplit=1)
            left = left.strip(" .")
            right = right.strip(" .")
            if not left or len(left) > 60 or not _is_person_name(right, given):
                continue
            if "," in left or "," in right:
                continue
            key = (left.lower(), right.lower())
            if key not in seen:
                seen.add(key)
                found.append((left, right))
        elif principals:
            for part in re.split(r",| and ", text):
                part = part.strip(" .")
                if _is_person_name(part, given):
                    key = ("", part.lower())
                    if key not in seen:
                        seen.add(key)
                        found.append(("", part))
    # Older volumes often print the role column first and the actor column
    # below it, with the actor lines marked by a leading dot. Pair those two
    # ordered lists only when they line up closely; otherwise the columns have
    # been interleaved by OCR and are not safe.
    roles: list[str] = []
    names: list[str] = []
    for line in block[start:stop]:
        stripped_line = line.strip()
        leading_dot = stripped_line.startswith(".")
        text = re.sub(r"\s+", " ", line).strip(" .")
        if not text or text.isdigit() or "THE BEST PLAYS" in text:
            continue
        if leading_dot:
            if _is_person_name(text, given):
                names.append(text)
        elif not re.search(r"\.\s+[A-Z]", stripped_line):
            if len(text) <= 60 and not any(character.isdigit() for character in text):
                roles.append(text)
    if len(roles) >= 3 and len(names) >= 3 and abs(len(roles) - len(names)) <= 2:
        for role, name in zip(roles, names):
            key = (role.lower(), name.lower())
            if key not in seen:
                seen.add(key)
                found.append((role, name))
    return tuple(found)


def _is_person_name(value: str, given: set[str]) -> bool:
    words = value.split()
    if not 2 <= len(words) <= 5:
        return False
    if words[0].lower() not in given:
        return False
    if not all(word[0].isupper() for word in words[1:]):
        return False
    substantial = [
        word for word in words if word.lower() not in PARTICLES and len(word.strip(".,()")) > 1
    ]
    return len(substantial) <= 3


def _producers(header: str, given: set[str]) -> tuple[str, ...]:
    match = PRODUCED.search(header)
    if not match:
        return ()
    text = re.split(
        r"\s+(?:in association|by arrangement|for|with)\s+", match.group(1), flags=re.I
    )[0]
    found: list[str] = []
    for part in re.split(r"\s*(?:,| and | & )\s*", text):
        name = _clean_name(part, given)
        if name and name not in found:
            found.append(name)
    return tuple(found)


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
    # Some later scans lost the section heading but kept the entries. The
    # ``(N performances)`` marker is distinctive enough to find them from the
    # start of the file.
    if start is None:
        start = 0
    season_match = SEASON.search(" ".join(lines[start + 1 : start + 8]))
    season = f"{season_match.group(1)}-{season_match.group(2)[2:]}" if season_match else ""
    marks = _entry_starts(lines, start)
    entries = []
    for position, (title_at, perf_at) in enumerate(marks):
        end = marks[position + 1][0] if position + 1 < len(marks) else len(lines)
        block = lines[title_at:end]
        head = _header(block)
        entries.append(
            Entry(
                title=lines[title_at].strip().title(),
                opening=_opening(head),
                credits=_credits(block, given),
                venue=_venue(head),
                cast=_cast(block, given),
                producers=_producers(head, given),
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
    """Index entries by normalized, article-less title."""
    by_title: dict[str, list[tuple[Entry, str]]] = {}
    for volume in volumes:
        for entry in volume.entries:
            by_title.setdefault(title_key(entry.title), []).append((entry, volume.identifier))
    return by_title


def _merge(entries: list[Entry], cast_from: Entry) -> Entry:
    """Combine scans of one opening without mixing their cast lists.

    OCR damage is uneven: one scan keeps the cast column, another the director
    line. Credits and producers are unioned; the cast list is taken whole from
    one scan, because merging two noisy readings of the same column invents
    spellings, and pairing a role column with the wrong actor column (the
    1927-28 White Eagle scan lists all roles, then all actors) produces
    character names as performers.
    """
    first = entries[0]
    credits: list[tuple[str, str]] = []
    producers: list[str] = []
    for entry in entries:
        for row in entry.credits:
            if row not in credits:
                credits.append(row)
        for name in entry.producers:
            if name not in producers:
                producers.append(name)
    cast = cast_from.cast
    venue = next((entry.venue for entry in entries if entry.venue), None)
    return Entry(
        title=first.title,
        opening=first.opening,
        credits=tuple(credits),
        venue=venue,
        cast=cast,
        producers=tuple(producers),
    )


def choose(entries: list[Entry], opening: date | None, venue: str | None = None) -> Entry | None:
    """Pick the entry whose printed opening date and house match the corpus.

    A title alone is not decisive: Hamlet opened at the Broadhurst on 5 Nov
    1931 and at the Royale on the 16th, so an entry that names a different
    house is a namesake, not this production. An entry that prints no house at
    all is still usable — the line often did not survive OCR. When several
    scans describe the same opening, their surviving credits are merged.
    """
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
            if entry.venue
            and (set(norm(entry.venue).split()) - {"theatre", "theater", "playhouse"})
            & wanted
        ]
        if same:
            dated = same
        else:
            near = [entry for entry in dated if abs((entry.opening - opening).days) <= 120]
            if near and all(entry.venue for entry in near):
                return None
            unsigned = [entry for entry in dated if not entry.venue]
            if unsigned:
                dated = unsigned
    gap = min(abs((entry.opening - opening).days) for entry in dated)
    if gap > 120:
        return None
    tied = [entry for entry in dated if abs((entry.opening - opening).days) == gap]
    # The scan that would have been chosen before merging still supplies the
    # cast; the merge only recovers credits the other scans happened to keep.
    primary = min(
        tied,
        key=lambda entry: (
            0 if entry.credits or entry.cast or entry.producers else 1,
        ),
    )
    return _merge(tied, primary)


def fill(show, entry: Entry, people, by_name=None):
    """Add missing yearbook credits without overwriting stronger sources.

    Cast and producer rows are only added when the show has none in that
    department. Creative credits are only added when the show has no creative
    credit to contradict them: yearbook director names agree with the corpus
    about three times in four, and design names less often.
    """
    has_cast = any(
        (credit.role or "").lower().startswith("performer") for credit in show.credits
    )
    has_producer = any(
        "producer" in (credit.role or "").lower() or "presenter" in (credit.role or "").lower()
        for credit in show.credits
    )
    creative = ("direct", "staging", "setting", "scenic", "costume", "light",
                "choreograph", "music", "compose", "design")
    has_creative = any(
        any(key in (credit.role or "").lower() for key in creative)
        for credit in show.credits
    )
    cast_rows = []
    if not has_cast:
        cast_rows = [
            CreditLine(name=name, playbill_id="", roles=(role,) if role else ())
            for role, name in entry.cast
        ]
    production_rows = []
    if not has_producer:
        production_rows = [
            CreditLine(name=name, playbill_id="", roles=("Producer",))
            for name in entry.producers
        ]
    if not has_creative:
        seen_director = False
        for role, name in entry.credits:
            if role == "Director":
                if seen_director:
                    continue
                seen_director = True
            production_rows.append(CreditLine(name=name, playbill_id="", roles=(role,)))
    if not cast_rows and not production_rows:
        return [], []
    return fill_credits(
        show,
        Credits(cast=tuple(cast_rows), production=tuple(production_rows)),
        people,
        by_name,
    )
