"""Entity resolution for person identities.

The corpus carries ids from several sources: numeric ids from the OBD seed,
Playbill-derived ``pbp-`` ids for people the seed does not know, and a handful
of ``pbd-``/``bww-`` ids. The same human can appear under two ids, so the
importer merges them by exact normalized name and keeps an alias row so the old
URL still resolves.

Merging is deliberately conservative: identical normalized names only. Two
different people who share a name would be merged too, which is why the alias
row records the original name and id — nothing is destroyed.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping

# Suffixes that appear in some sources but not others, e.g. "John Smith Jr.".
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def normalize_name(name: str) -> str:
    """Return a comparison key: accents, case, punctuation and suffixes folded."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"\([^)]*\)", " ", text.casefold())
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    words = [word for word in text.split() if word not in _SUFFIXES]
    return " ".join(words)


def _rank(person_id: str, count: int) -> tuple[int, int, str]:
    """Order candidates so the most established record wins.

    Seed ids win over source-prefixed ids, then the id with more credits, then
    the lower id so the choice is stable across runs.
    """
    prefixed = 1 if re.match(r"^[a-z]+-", person_id) else 0
    return (prefixed, -count, person_id)


def plan_merges(
    people: Iterable[tuple[str, str]],
    counts: Mapping[str, int] | None = None,
) -> dict[str, str]:
    """Map duplicate person ids to the canonical id for their normalized name."""
    counts = counts or {}
    groups: dict[str, list[str]] = {}
    for person_id, name in people:
        key = normalize_name(name)
        if not key:
            continue
        groups.setdefault(key, []).append(person_id)
    plan: dict[str, str] = {}
    for ids in groups.values():
        if len(ids) < 2:
            continue
        canonical = min(ids, key=lambda pid: _rank(pid, counts.get(pid, 0)))
        for person_id in ids:
            if person_id != canonical:
                plan[person_id] = canonical
    return plan


def merge_counts(*sources: Iterable[str]) -> Counter:
    """Count credits per person id so the richest record can be chosen."""
    total: Counter = Counter()
    for ids in sources:
        total.update(ids)
    return total
