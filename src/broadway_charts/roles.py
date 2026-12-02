"""Classify IBDB credit role names into the departments used by the data files.

The source has ~3,000 free-text role names ("violin 2/mandolin", "director
(staging)", "press representative"). Classification is ordered and keyword
based; unknown roles fall through to "other" and are counted so gaps are
visible rather than silently dropped.

House and business staff (general manager, company manager, press, casting,
advertising) classify as `crew`, not `production`: the renderer keeps only
producer rows from the production department, so filing them there made them
invisible in the data files.
"""

from __future__ import annotations

ORCHESTRA_INSTRUMENTS = (
    "violin", "viola", "cello", "double bass", "bass", "harp", "flute", "piccolo",
    "oboe", "english horn", "clarinet", "bassoon", "saxophone", "horn", "trumpet",
    "trombone", "tuba", "piano", "keyboard", "organ", "guitar", "banjo", "mandolin",
    "drums", "percussion", "timpani", "accordion", "harmonica", "concertmaster",
    "woodwind", "brass", "string", "reeds",
)

_ORDERED_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("cast", ("performer",)),
    ("understudies", ("understud", "standby", "swing", "alternate")),
    ("orchestra", ORCHESTRA_INSTRUMENTS),
    ("music", (
        "composer", "lyricist", "orchestrat", "arranger", "musical director",
        "music director", "music supervisor", "conductor", "incidental music",
        "dance music", "vocal arrangement", "choral", "musical supervisor",
        "songwriter",
    )),
    ("writing", (
        "playwright", "bookwriter", "book writer", "librettist", "libretto",
        "book adaptation", "play adaptation", "adaptation", "original story",
        "source material", "sketch writer", "sketch", "writer", "dramatist",
    )),
    ("direction", ("director", "choreograph", "staging")),
    ("design", (
        "designer", "scenic design", "costume design", "lighting design",
        "sound design", "projection", "wig", "hair", "make-up", "makeup",
    )),
    ("production", ("producer",)),
    ("crew", (
        "stage manager", "technical director", "stagehand", "carpenter", "electrician",
        "wardrobe", "dresser", "props", "properties", "flyman", "automation",
        "house manager", "production manager", "assistant stage manager",
        "superintendent", "general manager", "company manager", "press",
        "publicity", "casting", "marketing", "advertising", "managing director",
        "business",
    )),
)

DEPARTMENTS = (
    "cast", "understudies", "music", "writing", "direction", "design", "production",
    "crew", "orchestra", "other",
)


def department(role: str) -> str:
    role = role.strip().lower()
    if not role:
        return "other"
    for name, keywords in _ORDERED_RULES:
        if any(keyword in role for keyword in keywords):
            return name
    return "other"
