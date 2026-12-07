#!/usr/bin/env python3
"""Build the static Open Broadway Dataset website.

The site is deliberately dependency-light: Python, PyYAML and no runtime
framework. It writes a GitHub Pages-ready tree with a searchable production
index, a people index, per-production pages and a coverage dashboard.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/build_site.py --out site

Publishing is manual; see scripts/publish_site.sh.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
import unicodedata
from urllib.parse import quote
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

import yaml

ROOT = Path(__file__).resolve().parents[1]
SHOWS_DIR = ROOT / "data" / "shows"
ASSETS_DIR = Path(__file__).resolve().parent / "site_assets"
SITE_URL = "https://peva3.github.io/open-broadway-dataset"
REPO_URL = "https://github.com/peva3/open-broadway-dataset"
WEB_URL = "https://github.com/peva3/open-broadway-web"
BUILD_DATE = dt.date.today().isoformat()
_BUILD_DAY = dt.date.fromisoformat(BUILD_DATE)
EDITION_DATE = f"{_BUILD_DAY.strftime('%A')}, {_BUILD_DAY.day} {_BUILD_DAY.strftime('%B %Y')}"
SHARDS = 128
SOCIAL_IMAGE = f"{SITE_URL}/assets/social-card.png"
INDEXNOW_KEY = "8f4c2e7a91b6d053e8a7c4f1b2d6e903"
SITE_KEYWORDS = (
    "Broadway, Broadway dataset, Broadway history, Broadway casts, Broadway credits, "
    "Broadway theatres, Broadway box office, New York theatre, musical theatre, open data"
)


def asset_version() -> str:
    digest = hashlib.sha256()
    for name in ("site.css", "site.js", "submit.js"):
        digest.update(name.encode("utf-8"))
        digest.update((ASSETS_DIR / name).read_bytes())
    return digest.hexdigest()[:10]


ASSET_VERSION = asset_version()


def json_ld_script(value: dict[str, Any]) -> str:
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{text}</script>'


def site_json_ld() -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": f"{SITE_URL}/#website",
                "url": f"{SITE_URL}/",
                "name": "Open Broadway Dataset",
                "alternateName": ["Open Broadway DB", "OPDB", "The Broadway Dataset", "Broadway Historical Dataset", "Broadway open data"],
                "description": "An open, versioned record of every Broadway production since 1927, with casts, credits, theatres, awards, weekly box office and sources.",
                "inLanguage": "en",
                "publisher": {"@id": f"{SITE_URL}/#organization"},
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": {
                        "@type": "EntryPoint",
                        "urlTemplate": f"{SITE_URL}/index.html?q={{search_term_string}}",
                    },
                    "query-input": "required name=search_term_string",
                },
            },
            {
                "@type": "Organization",
                "@id": f"{SITE_URL}/#organization",
                "name": "Open Broadway Dataset",
                "url": f"{SITE_URL}/",
                "logo": {"@type": "ImageObject", "url": SOCIAL_IMAGE},
                "sameAs": [REPO_URL, WEB_URL],
                "knowsAbout": [
                    "Broadway theatre",
                    "American musical theatre",
                    "Theatre history",
                    "Broadway box office",
                    "Theatre credits and cast lists",
                ],
            },
        ],
    }


def faq_json_ld(stats: dict[str, Any]) -> dict[str, Any]:
    questions = [
        (
            "What is the Open Broadway Dataset?",
            "The Open Broadway Dataset is a free, versioned, machine-readable record of every Broadway production in New York since Show Boat opened on 27 December 1927.",
        ),
        (
            "How many Broadway productions does it include?",
            f"The dataset currently contains {fmt_int(stats['shows'])} productions opening between 1927 and 2026, with {fmt_int(stats['credits'])} credit rows for {fmt_int(stats['people'])} people.",
        ),
        (
            "What information is recorded for each production?",
            "Each record can include opening and closing dates, previews and performances, Broadway and pre-Broadway venues, cast by character, understudies, replacements, creative credits, producers, crew, orchestra, awards, weekly box office, plot or synopsis text, known gaps and source provenance.",
        ),
        (
            "Is the dataset free to use?",
            "Yes. The code is MIT licensed and the compiled facts are free to read and reuse with attribution. The underlying sources have different terms; read docs/SOURCES.md before redistributing source-derived text.",
        ),
        (
            "Does it include Off-Broadway or touring productions?",
            "Not as first-class records. The scope is Broadway productions in New York that opened on or after 27 December 1927. Pre-Broadway tryouts are recorded only when a source names them.",
        ),
        (
            "Is this the same as Open Broadway Data?",
            "No. The Open Broadway Dataset is independently maintained. It began from the Open Broadway Data/IBDB-derived seed, then added Playbill, Wikipedia, archived IBDB, Tony Awards, Variety and other sources. The original Open Broadway Data site is archived.",
        ),
        (
            "How do I cite the dataset?",
            f"Cite the Open Broadway Dataset, {SITE_URL}/, with the access date. A CITATION.cff file and BibTeX entry are available in the repository.",
        ),
        (
            "How can I correct a record?",
            "Use the evidence submission page. It turns a correction and its source into a pre-written GitHub issue and does not require Git knowledge.",
        ),
    ]
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "@id": f"{SITE_URL}/about.html#faq",
        "mainEntity": [
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            }
            for question, answer in questions
        ],
    }


def dataset_json_ld(stats: dict[str, Any]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "@id": f"{SITE_URL}/#dataset",
        "name": "Open Broadway Dataset",
        "alternateName": ["Open Broadway DB", "OPDB", "Broadway Historical Dataset", "Broadway open data"],
        "description": (
            f"Open, versioned dataset of {fmt_int(stats['shows'])} Broadway productions from 1927 to 2026, "
            f"with {fmt_int(stats['people'])} people, {fmt_int(stats['credits'])} credit rows, "
            f"{fmt_int(stats['awards'])} award records, {fmt_int(stats['weeks'])} weekly box-office rows, "
            "theatres, run dates, plot text and explicit source provenance."
        ),
        "url": f"{SITE_URL}/",
        "sameAs": [REPO_URL, f"{SITE_URL}/about.html"],
        "identifier": REPO_URL,
        "license": f"{REPO_URL}/blob/main/docs/SOURCES.md",
        "isAccessibleForFree": True,
        "conditionsOfAccess": "Facts are free to read and reuse with attribution; source-specific terms still apply.",
        "creator": {
            "@type": "Organization",
            "name": "Open Broadway Dataset",
            "url": REPO_URL,
        },
        "publisher": {
            "@type": "Organization",
            "name": "Open Broadway Dataset",
            "url": REPO_URL,
        },
        "datePublished": "2026-12-06",
        "dateModified": BUILD_DATE,
        "version": "1.0",
        "inLanguage": "en",
        "keywords": [
            "Broadway",
            "Broadway dataset",
            "Broadway history",
            "Broadway cast database",
            "Broadway box office",
            "theatre history",
            "open data",
        ],
        "temporalCoverage": "1927-12-27/2026-12-06",
        "spatialCoverage": {"@type": "Place", "name": "Broadway, New York City"},
        "variableMeasured": [
            {"@type": "PropertyValue", "name": "Production title"},
            {"@type": "PropertyValue", "name": "Opening and closing dates"},
            {"@type": "PropertyValue", "name": "Theatre"},
            {"@type": "PropertyValue", "name": "Cast and character"},
            {"@type": "PropertyValue", "name": "Creative credits"},
            {"@type": "PropertyValue", "name": "Producers and crew"},
            {"@type": "PropertyValue", "name": "Awards"},
            {"@type": "PropertyValue", "name": "Weekly gross and attendance"},
            {"@type": "PropertyValue", "name": "Source provenance"},
        ],
        "distribution": [
            {
                "@type": "DataDownload",
                "name": "Production index (JSON)",
                "encodingFormat": "application/json",
                "contentUrl": f"{SITE_URL}/data/shows.json",
            },
            {
                "@type": "DataDownload",
                "name": "People index (JSON)",
                "encodingFormat": "application/json",
                "contentUrl": f"{SITE_URL}/data/people.json",
            },
            {
                "@type": "DataDownload",
                "name": "Canonical Markdown corpus",
                "encodingFormat": "text/markdown",
                "contentUrl": REPO_URL,
            },
            {
                "@type": "DataDownload",
                "name": "Repository archive (ZIP)",
                "encodingFormat": "application/zip",
                "contentUrl": f"{REPO_URL}/archive/refs/heads/main.zip",
            },
        ],
        "citation": f"{SITE_URL}/about.html#cite",
    }

BUCKETS = (
    ("cast", "Cast"),
    ("creative", "Creative"),
    ("producers", "Producers"),
    ("crew", "Crew"),
    ("orchestra", "Orchestra"),
    ("understudies", "Understudies"),
    ("replacements", "Replacements"),
)
BUCKET_LABELS = dict(BUCKETS)
BUCKET_KEYS = tuple(key for key, _ in BUCKETS)

DEPARTMENT_ORDER = (
    "writing",
    "music",
    "direction",
    "choreography",
    "design",
    "puppetry",
    "fight direction",
    "intimacy direction",
    "other",
)
DEPARTMENT_LABELS = {
    "writing": "Writing",
    "music": "Music",
    "direction": "Direction",
    "choreography": "Choreography",
    "design": "Design",
    "puppetry": "Puppetry",
    "fight direction": "Fight direction",
    "intimacy direction": "Intimacy direction",
    "other": "Other",
}

STATUS_LABELS = {
    "closed": "Closed",
    "open-ended": "Open-ended",
    "never-opened": "Never opened",
}

AWARD_BODIES = {
    "tony": "Tony Awards",
    "drama-desk": "Drama Desk",
    "outer-critics-circle": "Outer Critics Circle",
    "drama-league": "Drama League",
    "theatre-world": "Theatre World",
    "ny-drama-critics-circle": "NY Drama Critics' Circle",
    "astaire": "Chita Rivera Awards",
    "chita-rivera": "Chita Rivera Awards",
    "pulitzer": "Pulitzer Prize",
    "clarence-derwent": "Clarence Derwent Awards",
}

SOURCE_LABELS = {
    "obd-ibdb-2020": "Open Broadway Data (IBDB-derived seed)",
    "wikipedia": "Wikipedia",
    "playbill": "Playbill",
    "playbill-weekly": "Playbill weekly grosses",
    "playbill-weekly+corgis": "Playbill weekly grosses + CORGIS",
    "playbill-weekly+corgis-broadway-weekly": "Playbill weekly grosses + CORGIS",
    "playbill-weekly+corgis-broadway-weekly+ibdb-grosses": "Playbill + CORGIS + archived IBDB grosses",
    "playbill-weekly+corgis-broadway-weekly+variety-weekly": "Playbill + CORGIS + Variety grosses",
    "variety-weekly": "Variety weekly grosses",
    "variety+corgis+playbill": "Variety + CORGIS + Playbill weekly grosses",
    "tonyawards": "Tony Awards",
    "ibdb-wayback": "Archived IBDB pages",
    "ibdb-grosses": "Archived IBDB grosses",
    "bestplays": "Best Plays yearbooks",
    "playbill-vault": "Playbill Vault (archived)",
    "playbill-scan": "Scanned Playbill",
    "dramanerds": "Drama Nerds",
    "broadwayworld": "BroadwayWorld",
    "variety": "Variety",
    "official-site": "Official website",
}

SOURCE_LINKS = {
    "obd-ibdb-2020": "https://www.ibdb.com/",
    "wikipedia": "https://en.wikipedia.org/",
    "playbill": "https://playbill.com/",
    "tonyawards": "https://www.tonyawards.com/",
    "ibdb-wayback": "https://web.archive.org/",
    "bestplays": "https://en.wikipedia.org/wiki/The_Best_Plays",
    "playbill-vault": "https://web.archive.org/",
    "dramanerds": "https://www.dramanerds.com/",
    "broadwayworld": "https://www.broadwayworld.com/",
}

PLACEHOLDER_GAPS = {
    "Source material, adaptations and recordings are not imported yet.",
}


# --------------------------------------------------------------------------- #
# Small utilities
# --------------------------------------------------------------------------- #


def esc(value: Any) -> str:
    """HTML-escape a value, including quotes for attributes."""
    return html.escape("" if value is None else str(value), quote=True)


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    return str(value)


def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def fold(value: Any) -> str:
    text = unicodedata.normalize("NFKD", as_text(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def title_year(title: str) -> str:
    return re.sub(r"^(the|a|an)\s+", "", title.strip(), flags=re.I)


def slugify(value: Any) -> str:
    """ASCII slug used for stable venue page URLs."""
    text = unicodedata.normalize("NFKD", as_text(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "venue"


VENUE_HISTORY_PATH = ROOT / "data" / "venues.json"
_VENUE_HISTORY: dict[str, Any] | None = None


def venue_history() -> dict[str, Any]:
    """Canonical venue names, aliases and sourced history notes."""
    global _VENUE_HISTORY
    if _VENUE_HISTORY is None:
        if not VENUE_HISTORY_PATH.exists():
            _VENUE_HISTORY = {"aliases": {}, "notes": {}}
            return _VENUE_HISTORY
        data = json.loads(VENUE_HISTORY_PATH.read_text(encoding="utf-8"))
        aliases: dict[str, str] = {}
        notes: dict[str, list[dict[str, Any]]] = {}
        for venue in as_list(data.get("venues")):
            if not isinstance(venue, dict):
                continue
            name = as_text(venue.get("name"))
            if not name:
                continue
            aliases[fold(name)] = name
            for alias in as_list(venue.get("aliases")):
                if as_text(alias):
                    aliases[fold(alias)] = name
            notes[name] = [note for note in as_list(venue.get("notes")) if isinstance(note, dict)]
        _VENUE_HISTORY = {"aliases": aliases, "notes": notes}
    return _VENUE_HISTORY


def canonical_venue(name: str) -> str:
    aliases = venue_history()["aliases"]
    key = fold(name)
    if key in aliases:
        return aliases[key]
    base = re.sub(r"\s*\((?:broadway|new york)\)$", "", name, flags=re.I).strip()
    if base != name:
        return aliases.get(fold(base), base)
    return name


def venue_gaps(shows: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    """Recorded dark periods of at least a year, based on run dates rather than opening years."""
    intervals: list[tuple[dt.date, dt.date, str]] = []
    for show in shows:
        for run in as_list(show.get("venue_runs")):
            if not isinstance(run, dict) or canonical_venue(as_text(run.get("name"))) != name:
                continue
            start_text = as_text(run.get("start")) or as_text(show.get("opening"))
            end_text = as_text(run.get("end")) or as_text(show.get("closing"))
            if not start_text:
                continue
            if not end_text:
                if show.get("status") != "open-ended":
                    continue
                end_text = dt.date.today().isoformat()
            try:
                start = dt.date.fromisoformat(start_text[:10])
                end = dt.date.fromisoformat(end_text[:10])
            except ValueError:
                continue
            if end < start:
                continue
            intervals.append((start, end, as_text(show.get("title"))))
    if not intervals:
        return []
    intervals.sort()
    merged: list[list[Any]] = []
    for start, end, title in intervals:
        if merged and start <= merged[-1][1] + dt.timedelta(days=1):
            if end > merged[-1][1]:
                merged[-1][1] = end
            continue
        merged.append([start, end, title])
    gaps = []
    for previous, current in zip(merged, merged[1:]):
        days = (current[0] - previous[1]).days
        if days >= 365:
            gaps.append({
                "start": previous[1].isoformat(),
                "end": current[0].isoformat(),
                "years": round(days / 365.25, 1),
                "before": previous[2],
                "after": current[2],
            })
    return gaps


def fmt_int(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def fmt_money(value: Any) -> str:
    if value is None or value == "":
        return "—"
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "—"
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:.2f}m"
    if amount >= 1_000:
        return f"${amount / 1_000:,.0f}k"
    return f"${amount:,.0f}"


def pct(covered: int, total: int) -> int:
    return round(100 * covered / total) if total else 0


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    return singular if count == 1 else (plural_form or singular + "s")


def excerpt(value: Any, length: int = 170) -> str:
    text = re.sub(r"\s+", " ", as_text(value)).strip()
    if len(text) <= length:
        return text
    return text[: length - 1].rsplit(" ", 1)[0] + "…"


def date_range(start: Any, end: Any) -> str:
    first, last = as_text(start), as_text(end)
    if first and last:
        return f"{first} – {last}"
    if first:
        return f"From {first}"
    if last:
        return f"Until {last}"
    return "Dates not recorded"


def duration_label(opening: Any, closing: Any) -> str:
    try:
        start = dt.date.fromisoformat(as_text(opening))
        end = dt.date.fromisoformat(as_text(closing))
    except ValueError:
        return "—"
    days = (end - start).days
    if days < 0:
        return "—"
    if days < 60:
        return f"{days} {plural(days, 'day')}"
    if days < 730:
        return f"{round(days / 30.44)} months"
    return f"{days / 365.25:.1f} years"


def person_link(person_id: Any, name: Any, root: str) -> str:
    label = esc(name)
    person_id = as_text(person_id).strip()
    if not person_id:
        return label
    return f'<a href="{root}people.html?person={esc(person_id)}">{label}</a>'


def source_label(source_id: str) -> str:
    return SOURCE_LABELS.get(source_id, source_id.replace("-", " ").title())


def award_body(award: Any) -> str:
    key = as_text(award).strip().lower()
    return AWARD_BODIES.get(key, key.replace("-", " ").title() or "Award")


# --------------------------------------------------------------------------- #
# Corpus loading
# --------------------------------------------------------------------------- #


def read_front_matter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path}: missing YAML front matter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError(f"{path}: unterminated YAML front matter")
    data = yaml.safe_load(text[4:end])
    if not isinstance(data, dict):
        raise ValueError(f"{path}: front matter is not a mapping")
    return data


def load_show(path: Path) -> dict[str, Any]:
    show = read_front_matter(path)
    show["_path"] = path
    folder_year = path.parent.name
    show["_folder_year"] = int(folder_year) if folder_year.isdigit() else None
    return show


def show_year(show: dict[str, Any]) -> int | None:
    opening = as_text(as_dict(show.get("dates")).get("opening"))
    if len(opening) >= 4 and opening[:4].isdigit():
        return int(opening[:4])
    return show.get("_folder_year")


def show_credits(show: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    people = as_dict(show.get("people"))
    return {
        key: [row for row in as_list(people.get(key)) if isinstance(row, dict)]
        for key in BUCKET_KEYS
    }


def summarize_show(show: dict[str, Any]) -> dict[str, Any]:
    credits = show_credits(show)
    dates = as_dict(show.get("dates"))
    counts = as_dict(show.get("counts"))
    venues = as_dict(show.get("venues"))
    broadway = [v for v in as_list(venues.get("broadway")) if isinstance(v, dict)]
    venue_names = list(dict.fromkeys(canonical_venue(as_text(v.get("name"))) for v in broadway if v.get("name")))
    venue_runs = [
        {
            "name": canonical_venue(as_text(v.get("name"))),
            "start": as_text(v.get("start")),
            "end": as_text(v.get("end")),
            "note": as_text(v.get("note")),
        }
        for v in broadway
        if v.get("name")
    ]
    awards = [row for row in as_list(show.get("awards")) if isinstance(row, dict)]
    box = as_dict(show.get("box_office"))
    weekly = [row for row in as_list(box.get("weekly")) if isinstance(row, dict)]
    wiki = as_dict(show.get("wikipedia"))
    synopsis = as_dict(show.get("synopsis"))
    sources = [row for row in as_list(show.get("sources")) if isinstance(row, dict)]
    official_row = next((row for row in sources if as_text(row.get("id")) == "official-site"), {})
    official: dict[str, Any] | None = None
    if as_text(official_row.get("url")):
        official = {
            "url": as_text(official_row.get("url")),
            "label": as_text(official_row.get("title")) or as_text(official_row.get("url")),
            "archived": as_text(official_row.get("archived_url")),
        }
    opening_year = show_year(show)
    opening_text = as_text(dates.get("opening"))
    closing_text = as_text(dates.get("closing"))
    status = as_text(show.get("status"))
    if status == "closed" and closing_text and closing_text[:10] >= dt.date.today().isoformat():
        status = "open-ended"
    season = None
    if opening_year:
        try:
            season = opening_year + 1 if int(opening_text[5:7]) >= 5 else opening_year
        except ValueError:
            season = opening_year

    search_names: list[str] = []
    for row in credits["cast"][:12]:
        search_names.append(as_text(row.get("performer")))
    for row in credits["creative"][:8]:
        search_names.append(as_text(row.get("name")))
    for row in credits["producers"][:5]:
        search_names.append(as_text(row.get("name")))

    searchable = " ".join(
        [
            as_text(show.get("title")),
            *[as_text(alias) for alias in as_list(show.get("aliases"))],
            *venue_names,
            *search_names,
            as_text(opening_year),
        ]
    )

    return {
        "id": as_text(show.get("id")),
        "slug": show["_path"].stem,
        "title": as_text(show.get("title")) or show["_path"].stem,
        "year": opening_year,
        "decade": (opening_year // 10 * 10) if opening_year else None,
        "opening": opening_text,
        "closing": closing_text,
        "status": status,
        "season": season,
        "type": as_text(show.get("show_type")),
        "production_type": as_text(show.get("production_type")),
        "is_revival": bool(show.get("is_revival")),
        "venue": " / ".join(venue_names),
        "venue_names": venue_names,
        "venue_runs": venue_runs,
        "performances": counts.get("performances"),
        "previews": counts.get("previews"),
        "cast": len(credits["cast"]),
        "creative": len(credits["creative"]),
        "awards": len(awards),
        "award_wins": sum(1 for row in awards if as_text(row.get("result")).lower() == "won"),
        "weeks": len(weekly),
        "wiki": bool(wiki.get("title") or wiki.get("url")),
        "plot": bool(wiki.get("plot") or synopsis.get("text")),
        "official": official,
        "k": fold(searchable),
        "kt": fold(show.get("title")),
        "ka": fold(" ".join(as_text(alias) for alias in as_list(show.get("aliases")))),
        "kv": fold(" ".join(venue_names)),
    }


# --------------------------------------------------------------------------- #
# Page shell
# --------------------------------------------------------------------------- #


def nav_html(root: str, current: str) -> str:
    links = [
        ("index.html", "Productions", "shows"),
        ("people.html", "People", "people"),
        ("venues.html", "Venues", "venues"),
        ("coverage.html", "Coverage", "coverage"),
        ("submit.html", "Submit", "submit"),
        ("about.html", "About", "about"),
    ]
    parts = []
    for href, label, key in links:
        active = ' aria-current="page"' if key == current else ""
        parts.append(f'<a href="{root}{href}"{active}>{label}</a>')
    return '<nav class="nav" aria-label="Primary">' + "".join(parts) + "</nav>"


def shell(
    *,
    title: str,
    description: str,
    root: str,
    body: str,
    page: str,
    current: str = "",
    canonical: str = "",
    extra_head: str = "",
    robots: str = "index,follow,max-snippet:-1,max-image-preview:large,max-video-preview:-1",
    og_type: str = "website",
) -> str:
    full_title = title if "Open Broadway Dataset" in title else f"{title} · Open Broadway Dataset"
    canonical_url = f"{SITE_URL}/{canonical}" if canonical else SITE_URL + "/"
    description = excerpt(description, 180)
    site_ld = json_ld_script(site_json_ld())
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{esc(robots)}">
<meta name="author" content="Open Broadway Dataset">
<meta name="keywords" content="{esc(SITE_KEYWORDS)}">
<link rel="canonical" href="{esc(canonical_url)}">
<link rel="alternate" type="text/plain" href="{root}llms.txt" title="llms.txt">
<link rel="alternate" type="application/json" href="{root}data/shows.json" title="Production index JSON">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:url" content="{esc(canonical_url)}">
<meta property="og:site_name" content="Open Broadway Dataset">
<meta property="og:locale" content="en_US">
<meta property="og:image" content="{SOCIAL_IMAGE}">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Open Broadway Dataset — every Broadway production since 1927">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(full_title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{SOCIAL_IMAGE}">
<meta name="twitter:image:alt" content="Open Broadway Dataset — every Broadway production since 1927">
<meta name="theme-color" content="#ffffff">
<script>
  (() => {{
    try {{
      const saved = localStorage.getItem("obd-theme");
      if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
    }} catch (error) {{
      // Storage can be unavailable in private browsing; the system preference still applies.
    }}
  }})();
</script>
{site_ld}
<link rel="icon" href="{root}favicon.ico" sizes="any">
<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">
<link rel="manifest" href="{root}site.webmanifest">
<link rel="stylesheet" href="{root}assets/site.css?v={ASSET_VERSION}">
<script defer src="{root}assets/site.js?v={ASSET_VERSION}"></script>
{extra_head}
</head>
<body data-page="{esc(page)}" data-root="{esc(root)}" data-version="{ASSET_VERSION}">
<a class="skip" href="#main">Skip to content</a>
<header class="masthead">
  <div class="wrap masthead-inner">
    <a class="brand" href="{root}index.html" aria-label="Open Broadway Dataset home">
      <span class="brand-text"><strong>Open Broadway</strong><span>Dataset</span></span>
    </a>
    {nav_html(root, current)}
    <button class="search-toggle" type="button" data-search-open aria-label="Search shows, people and venues">
      <svg class="search-toggle-icon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m16.5 16.5 4.5 4.5"></path></svg>
      <span class="search-toggle-text">Search</span>
      <span class="key" aria-hidden="true">/</span>
    </button>
    <button class="theme-toggle" type="button" data-theme-toggle aria-label="Switch to dark mode" title="Switch to dark mode" aria-pressed="false">
      <svg class="theme-icon theme-sun" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"></path></svg>
      <svg class="theme-icon theme-moon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5 8.5 8.5 0 1 0 20.5 14.5Z"></path></svg>
    </button>
  </div>
</header>
<main id="main">{body}</main>
<footer class="footer">
  <div class="wrap footer-inner">
    <div class="footer-about">
      <p class="footer-mark">Open Broadway Dataset</p>
      <p class="footer-provenance">An open, versioned record of every Broadway production since <i>Show Boat</i> opened on 27 December 1927. Compiled from Playbill, the Tony Awards, archived IBDB, Wikipedia and the sources listed in <a href="{REPO_URL}/blob/main/docs/SOURCES.md">docs/SOURCES.md</a>.</p>
    </div>
    <div>
      <p class="footer-label">Sections</p>
      <nav aria-label="Footer">
        <a href="{root}index.html">Productions</a>
        <a href="{root}people.html">People</a>
        <a href="{root}venues.html">Venues</a>
        <a href="{root}coverage.html">Coverage</a>
        <a href="{root}submit.html">Submit evidence</a>
        <a href="{root}about.html">About &amp; sources</a>
      </nav>
    </div>
    <div>
      <p class="footer-label">This edition</p>
      <p class="footer-edition">{EDITION_DATE}<br>Built {BUILD_DATE}<br><a href="{REPO_URL}">GitHub repository</a><br><a href="{WEB_URL}">API &amp; frontend</a></p>
    </div>
  </div>
</footer>
<dialog class="global-search" id="global-search" aria-labelledby="global-search-title">
  <div class="global-search-head">
    <div><p class="search-kicker">Open Broadway Dataset</p><h2 id="global-search-title">Search the record</h2></div>
    <button class="sheet-close" type="button" data-search-close aria-label="Close search">×</button>
  </div>
  <div class="global-search-field">
    <input id="global-search-input" type="search" placeholder="Show, person or theatre" autocomplete="off" spellcheck="false" aria-label="Search shows, people and venues">
  </div>
  <div class="global-search-results" id="global-search-results" aria-live="polite">
    <p class="search-hint">Search every production, credited person and Broadway theatre in the dataset.</p>
  </div>
</dialog>
</body>
</html>
"""


# --------------------------------------------------------------------------- #
# Show detail pages
# --------------------------------------------------------------------------- #


def credit_meta(row: dict[str, Any]) -> str:
    bits: list[str] = []
    start = as_text(row.get("start"))
    end = as_text(row.get("end"))
    if start and end:
        bits.append(f"{start} – {end}")
    elif start:
        bits.append(f"From {start}")
    elif end:
        bits.append(f"Until {end}")
    if row.get("covers"):
        bits.append(f"Covers {as_text(row.get('covers'))}")
    if row.get("billing"):
        bits.append(f"Billing {as_text(row.get('billing'))}")
    if row.get("note"):
        bits.append(as_text(row.get("note")))
    if row.get("chair"):
        bits.append(f"Chair {as_text(row.get('chair'))}")
    return " · ".join(bit for bit in bits if bit)


def person_rows(rows: Iterable[dict[str, Any]], root: str, empty: str) -> str:
    rows = [row for row in rows if isinstance(row, dict)]
    if not rows:
        return f'<p class="gap-note">{esc(empty)}</p>'
    body = []
    for row in rows:
        name = as_text(row.get("performer") or row.get("name"))
        role = as_text(row.get("character") or row.get("role") or row.get("instrument"))
        meta = credit_meta(row)
        note = f'<span class="sub">{esc(meta)}</span>' if meta else ""
        body.append(
            "<tr>"
            f"<td>{esc(role or 'Unnamed role')}</td>"
            f"<td>{person_link(row.get('person_id'), name or 'Unnamed', root)}{note}</td>"
            "</tr>"
        )
    return (
        '<table class="credit-table"><thead><tr><th scope="col">Role</th>'
        '<th scope="col">Person</th></tr></thead><tbody>'
        + "".join(body)
        + "</tbody></table>"
    )


def grouped_people(
    rows: Iterable[dict[str, Any]],
    root: str,
    empty: str,
    *,
    by_department: bool = False,
) -> str:
    rows = [row for row in rows if isinstance(row, dict)]
    if not rows:
        return f'<p class="gap-note">{esc(empty)}</p>'

    groups: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        department = as_text(row.get("department")).strip().lower() or "other"
        if not by_department:
            department = "all"
        person_id = as_text(row.get("person_id")).strip()
        name = as_text(row.get("name") or row.get("performer"))
        key = person_id or fold(name) or name
        person = groups[department].setdefault(key, {"name": name, "person_id": person_id, "roles": []})
        role = as_text(row.get("role") or row.get("character") or row.get("instrument"))
        if role and role.casefold() not in {existing.casefold() for existing in person["roles"]}:
            person["roles"].append(role)

    chunks: list[str] = []
    departments = list(groups)
    if by_department:
        departments.sort(key=lambda dep: (DEPARTMENT_ORDER.index(dep) if dep in DEPARTMENT_ORDER else 99, dep))
    for department in departments:
        if by_department:
            chunks.append(f'<p class="dept-label">{esc(DEPARTMENT_LABELS.get(department, department.title()))}</p>')
        items = []
        for person in sorted(groups[department].values(), key=lambda item: fold(item["name"])):
            roles = " · ".join(person["roles"]) or "Credit not described"
            items.append(
                "<li>"
                f"<span>{person_link(person['person_id'], person['name'], root)}</span>"
                f'<span class="roles">{esc(roles)}</span>'
                "</li>"
            )
        chunks.append('<ul class="people-roles">' + "".join(items) + "</ul>")
    return "".join(chunks)


def official_link_html(official: Any) -> str:
    if not isinstance(official, dict) or not as_text(official.get("url")):
        return ""
    label = as_text(official.get("label")) or "Official website"
    link = f'<a href="{esc(official.get("url"))}" rel="noopener">{esc(label)}</a>'
    archived = as_text(official.get("archived"))
    archive = f' <span>·</span> <a href="{esc(archived)}" rel="noopener">archived</a>' if archived else ""
    return f'<p class="show-official"><span>Official website</span> {link}{archive}</p>'


def render_show_page(show: dict[str, Any], summary: dict[str, Any]) -> str:
    root = "../"
    credits = show_credits(show)
    dates = as_dict(show.get("dates"))
    counts = as_dict(show.get("counts"))
    venues = as_dict(show.get("venues"))
    broadway = [venue for venue in as_list(venues.get("broadway")) if isinstance(venue, dict)]
    pre_broadway = as_dict(venues.get("pre_broadway"))
    wiki = as_dict(show.get("wikipedia"))
    synopsis = as_dict(show.get("synopsis"))
    awards = [row for row in as_list(show.get("awards")) if isinstance(row, dict)]
    box = as_dict(show.get("box_office"))
    weekly = [row for row in as_list(box.get("weekly")) if isinstance(row, dict)]
    gaps = [as_text(gap) for gap in as_list(show.get("gaps")) if as_text(gap)]
    sources = [row for row in as_list(show.get("sources")) if isinstance(row, dict)]
    title = as_text(show.get("title"))
    year = summary["year"]
    official = summary.get("official")
    show_type = as_text(show.get("show_type"))
    production_type = as_text(show.get("production_type"))
    status = as_text(summary.get("status"))
    venue_names = list(summary.get("venue_names") or [])
    venue_text = " / ".join(venue_names) or "Venue not recorded"
    venue_html = " / ".join(
        f'<a href="{root}venues/{slugify(name)}.html">{esc(name)}</a>' for name in venue_names
    ) or "Venue not recorded"

    previews = counts.get("previews")
    performances = counts.get("performances")
    opening = as_text(dates.get("opening"))
    closing = as_text(dates.get("closing"))

    kicker = " · ".join(
        part
        for part in [
            str(year) if year else "Undated",
            show_type,
            production_type,
            "revival" if show.get("is_revival") else "",
        ]
        if part
    )

    badges = [f'<span class="badge">{esc(STATUS_LABELS.get(status, status or "Status unknown"))}</span>']
    if summary["awards"]:
        badges.append(f'<span class="badge red">{fmt_int(summary["awards"])} award records</span>')
    if weekly:
        badges.append(f'<span class="badge green">{fmt_int(len(weekly))} weeks of box office</span>')

    about_parts: list[str] = []
    if wiki.get("summary"):
        about_parts.append(f"<p>{esc(excerpt(wiki.get('summary'), 900))}</p>")
    if wiki.get("plot"):
        about_parts.append(
            "<details class=\"weekly\"><summary>Plot summary</summary>"
            f'<div class="prose" style="margin-top:.7rem"><p>{esc(excerpt(wiki.get("plot"), 1800))}</p></div>'
            "</details>"
        )
    if synopsis.get("text"):
        about_parts.append(
            '<div class="gap-note" style="border-color:var(--rule);margin-top:1.2rem">'
            f'<b>Playbill synopsis.</b> {esc(excerpt(synopsis.get("text"), 700))}'
            + (f' <a href="{esc(synopsis.get("url"))}">Read on Playbill</a>.' if synopsis.get("url") else "")
            + "</div>"
        )
    if wiki.get("url"):
        about_parts.append(
            f'<p class="attrib">Encyclopedic text from <a href="{esc(wiki.get("url"))}">Wikipedia</a>, '
            "available under CC BY-SA. Plot and summary are excerpted for context; the canonical "
            "production record is linked below.</p>"
        )
    if not about_parts:
        about_parts.append('<p class="gap-note">No narrative summary is recorded for this production.</p>')

    credit_total = sum(len(credits[key]) for key in BUCKET_KEYS)
    credit_chunks = [
        f'<div class="section-head"><h2>Credits</h2><span class="note">{fmt_int(credit_total)} rows</span></div>'
    ]
    credit_chunks.append(
        '<div class="credit-block"><h3>Cast <span>' + fmt_int(len(credits["cast"])) + "</span></h3>"
        + person_rows(credits["cast"], root, "No cast list is recorded.")
        + "</div>"
    )
    if credits["understudies"]:
        credit_chunks.append(
            '<div class="credit-block"><h3>Understudies and swings <span>'
            + fmt_int(len(credits["understudies"]))
            + "</span></h3>"
            + person_rows(credits["understudies"], root, "")
            + "</div>"
        )
    if credits["replacements"]:
        credit_chunks.append(
            '<div class="credit-block"><h3>Replacements <span>'
            + fmt_int(len(credits["replacements"]))
            + "</span></h3>"
            + person_rows(credits["replacements"], root, "")
            + "</div>"
        )
    credit_chunks.append(
        '<div class="credit-block"><h3>Creative team <span>'
        + fmt_int(len(credits["creative"]))
        + "</span></h3>"
        + grouped_people(credits["creative"], root, "No creative credits are recorded.", by_department=True)
        + "</div>"
    )
    credit_chunks.append(
        '<div class="credit-block"><h3>Producers <span>'
        + fmt_int(len(credits["producers"]))
        + "</span></h3>"
        + grouped_people(credits["producers"], root, "No producer credits are recorded.")
        + "</div>"
    )
    if credits["orchestra"]:
        credit_chunks.append(
            '<div class="credit-block"><h3>Orchestra <span>'
            + fmt_int(len(credits["orchestra"]))
            + "</span></h3>"
            + person_rows(credits["orchestra"], root, "")
            + "</div>"
        )
    if credits["crew"]:
        credit_chunks.append(
            '<div class="credit-block"><h3>Crew <span>'
            + fmt_int(len(credits["crew"]))
            + "</span></h3>"
            + grouped_people(credits["crew"], root, "")
            + "</div>"
        )

    awards_html = ""
    if awards:
        rows = []
        for award in sorted(
            awards,
            key=lambda row: (as_text(row.get("year")), as_text(row.get("body")), as_text(row.get("category"))),
            reverse=True,
        ):
            recipient = as_text(award.get("recipient"))
            recipient_html = person_link(award.get("person_id"), recipient, root) if award.get("person_id") else esc(recipient)
            rows.append(
                "<tr>"
                f'<td>{esc(as_text(award.get("year")))}</td>'
                f'<td>{esc(award_body(award.get("award") or award.get("body")))}</td>'
                f'<td>{esc(as_text(award.get("category")))}</td>'
                f'<td>{esc(as_text(award.get("result")).title())}</td>'
                f"<td>{recipient_html}</td>"
                "</tr>"
            )
        awards_html = (
            '<div class="section-head"><h2>Awards</h2><span class="note">'
            + fmt_int(len(awards))
            + " records</span></div>"
            '<p class="scroll-hint">Swipe the table sideways to see every column.</p>'
            '<div class="scroll-x"><table class="credit-table"><thead><tr>'
            '<th scope="col">Year</th><th scope="col">Body</th><th scope="col">Category</th>'
            '<th scope="col">Result</th><th scope="col">Recipient</th></tr></thead><tbody>'
            + "".join(rows)
            + "</tbody></table></div>"
        )

    box_html = ""
    if weekly:
        week_rows = []
        for week in sorted(weekly, key=lambda row: as_text(row.get("week"))):
            week_rows.append(
                "<tr>"
                f'<td>{esc(as_text(week.get("week")))}</td>'
                f'<td class="num">{fmt_money(week.get("gross"))}</td>'
                f'<td class="num">{fmt_int(week.get("attendance"))}</td>'
                f'<td class="num">{esc(as_text(week.get("capacity_pct")) or "—")}</td>'
                f'<td class="num">{fmt_int(week.get("performances"))}</td>'
                "</tr>"
            )
        box_html = (
            '<div class="section-head"><h2>Box office</h2><span class="note">'
            + esc(source_label(as_text(box.get("source"))))
            + "</span></div>"
            '<ul class="fact-list">'
            f'<li><span>Weeks reported</span><span>{fmt_int(len(weekly))}</span></li>'
            f'<li><span>Total gross</span><span>{fmt_money(box.get("total_gross"))}</span></li>'
            f'<li><span>Total attendance</span><span>{fmt_int(box.get("total_attendance"))}</span></li>'
            f'<li><span>Best week</span><span>{esc(as_text(box.get("best_week")) or "—")} · {fmt_money(box.get("best_week_gross"))}</span></li>'
            "</ul>"
            f'<details class="weekly"><summary>Weekly table ({fmt_int(len(weekly))} weeks)</summary>'
            '<div class="scroll-x"><table class="credit-table week-table"><thead><tr>'
            '<th scope="col">Week</th><th scope="col" class="num">Gross</th>'
            '<th scope="col" class="num">Attendance</th><th scope="col" class="num">Capacity</th>'
            '<th scope="col" class="num">Perfs</th></tr></thead><tbody>'
            + "".join(week_rows)
            + "</tbody></table></div></details>"
        )

    gaps = [gap for gap in gaps if gap not in PLACEHOLDER_GAPS]
    gaps_html = ""
    if gaps:
        gaps_html = (
            '<div class="section-head"><h2>Known gaps</h2></div>'
            '<ul class="prose" style="font-family:var(--sans);font-size:.84rem;color:var(--muted)">'
            + "".join(f"<li>{esc(gap)}</li>" for gap in gaps)
            + "</ul>"
        )

    source_items = []
    for source in sources:
        source_id = as_text(source.get("id"))
        if not source_id:
            continue
        fields = ", ".join(as_text(field) for field in as_list(source.get("fields")))
        link = as_text(source.get("url")) or SOURCE_LINKS.get(source_id)
        label = source_label(source_id)
        label_html = f'<a href="{esc(link)}">{esc(label)}</a>' if link else esc(label)
        source_items.append(
            f"<li><b>{label_html}</b><span>{esc(source_id)}"
            + (f" · {esc(fields)}" if fields else "")
            + "</span></li>"
        )
    sources_html = (
        '<div class="sidebar-box"><h2>Sources</h2>'
        + ('<ul class="source-list">' + "".join(source_items) + "</ul>" if source_items else '<p class="gap-note">No structured provenance is recorded.</p>')
        + "</div>"
    )

    venue_items = []
    for venue in broadway:
        dates_text = date_range(venue.get("start"), venue.get("end"))
        note = as_text(venue.get("note"))
        name = as_text(venue.get("name"))
        label = f'<a href="{root}venues/{slugify(name)}.html">{esc(name)}</a>' if name else "Venue not named"
        venue_items.append(
            f"<li><span>{label}</span>"
            f"<span>{esc(dates_text)}{(' · ' + esc(note)) if note else ''}</span></li>"
        )
    if pre_broadway.get("flagged") and as_list(pre_broadway.get("engagements")):
        for engagement in as_list(pre_broadway.get("engagements")):
            if isinstance(engagement, dict):
                venue_items.append(
                    f"<li><span>{esc(as_text(engagement.get('venue')) or 'Pre-Broadway engagement')}</span>"
                    f"<span>{esc(date_range(engagement.get('start'), engagement.get('end')))}</span></li>"
                )

    def person_ref(row: dict[str, Any], name_key: str = "name") -> dict[str, Any] | None:
        name = as_text(row.get(name_key))
        if not name:
            return None
        person_id = as_text(row.get("person_id"))
        ref: dict[str, Any] = {"@type": "Person", "name": name}
        if person_id:
            ref["url"] = f"{SITE_URL}/people.html?person={person_id}"
        return ref

    performers = [ref for row in credits["cast"][:50] if (ref := person_ref(row, "performer"))]
    directors: list[dict[str, Any]] = []
    seen_directors: set[str] = set()
    for row in credits["creative"]:
        role = as_text(row.get("role")).casefold()
        if "director" not in role and "staging" not in role:
            continue
        ref = person_ref(row)
        if ref and ref["name"] not in seen_directors:
            seen_directors.add(ref["name"])
            directors.append(ref)
    event: dict[str, Any] = {
        "@type": "TheaterEvent",
        "@id": f"{SITE_URL}/shows/{summary['slug']}.html#event",
        "name": f"{title}" + (f" ({year})" if year else ""),
        "url": f"{SITE_URL}/shows/{summary['slug']}.html",
        "startDate": opening or None,
        "endDate": closing or None,
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "isAccessibleForFree": True,
        "inLanguage": "en",
        "location": {
            "@type": "PerformingArtsTheater",
            "name": venue_text,
            "address": {"@type": "PostalAddress", "addressLocality": "New York", "addressRegion": "NY"},
        }
        if broadway
        else None,
        "description": excerpt(wiki.get("summary") or synopsis.get("text") or "", 250) or None,
        "sameAs": ([as_text(wiki.get("url"))] if as_text(wiki.get("url")) else [])
        + ([official["url"]] if official else [])
        or None,
        "keywords": ", ".join(
            part for part in [show_type, production_type, *venue_names, "Broadway", "theatre"] if part
        ),
    }
    if status == "never-opened":
        event["eventStatus"] = "https://schema.org/EventCancelled"
    elif status == "open-ended":
        event["eventStatus"] = "https://schema.org/EventScheduled"
    if performers:
        event["performer"] = performers
    if directors:
        event["director"] = directors
    json_ld = {
        "@context": "https://schema.org",
        "@graph": [
            event,
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Open Broadway Dataset", "item": f"{SITE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": "Productions", "item": f"{SITE_URL}/index.html"},
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": f"{title}" + (f" ({year})" if year else ""),
                        "item": f"{SITE_URL}/shows/{summary['slug']}.html",
                    },
                ],
            },
        ],
    }
    json_ld_text = json.dumps(json_ld, ensure_ascii=False).replace("</", "<\\/")

    body = f"""
<div class="wrap">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="../index.html">Productions</a> / <a href="../years/{esc(year_slug(year))}.html">{esc(as_text(year) or "Undated")}</a></nav>
  <header class="show-header">
    <div class="show-kicker">{esc(kicker)}</div>
    <h1>{esc(title)}</h1>
    <p class="show-deck">{venue_html} <span class="show-run">{esc(date_range(opening, closing))}</span></p>
    {official_link_html(summary.get("official"))}
    <div class="badges">{''.join(badges)}</div>
  </header>
  <div class="detail-grid">
    <div class="detail-main">
      <div class="section-head"><h2>About the production</h2></div>
      <div class="prose">{''.join(about_parts)}</div>
      {''.join(credit_chunks)}
      {awards_html}
      {box_html}
      {gaps_html}
    </div>
    <aside class="sidebar">
      <div class="sidebar-box">
        <h2>At a glance</h2>
        <ul class="fact-list">
          <li><span>Opening</span><span>{esc(opening or 'Not recorded')}</span></li>
          <li><span>Closing</span><span>{esc(closing or 'Not recorded')}</span></li>
          <li><span>Run</span><span>{esc(duration_label(opening, closing))}</span></li>
          <li><span>Performances</span><span>{fmt_int(performances)}</span></li>
          <li><span>Previews</span><span>{fmt_int(previews)}</span></li>
          <li><span>Status</span><span>{esc(STATUS_LABELS.get(status, status or 'Unknown'))}</span></li>
          <li><span>Type</span><span>{esc(show_type or 'Unknown')}{(' · ' + esc(production_type)) if production_type else ''}</span></li>
        </ul>
      </div>
      <div class="sidebar-box">
        <h2>Venues</h2>
        <ul class="fact-list">
          {''.join(venue_items) or '<li><span>No Broadway venue recorded</span><span></span></li>'}
        </ul>
      </div>
      <div class="sidebar-box">
        <h2>Record coverage</h2>
        <ul class="fact-list">
          <li><span>Cast</span><span>{fmt_int(len(credits['cast']))}</span></li>
          <li><span>Creative</span><span>{fmt_int(len(credits['creative']))}</span></li>
          <li><span>Producers</span><span>{fmt_int(len(credits['producers']))}</span></li>
          <li><span>Crew</span><span>{fmt_int(len(credits['crew']))}</span></li>
          <li><span>Orchestra</span><span>{fmt_int(len(credits['orchestra']))}</span></li>
          <li><span>Understudies</span><span>{fmt_int(len(credits['understudies']))}</span></li>
          <li><span>Replacements</span><span>{fmt_int(len(credits['replacements']))}</span></li>
        </ul>
      </div>
      {sources_html}
      <div class="sidebar-box">
        <h2>Canonical record</h2>
        <p style="font-size:.8rem;color:var(--muted)">The Markdown file is the authoritative version of this production.</p>
        <a class="btn ghost small" href="{REPO_URL}/blob/main/data/shows/{esc(as_text(year) or 'undated')}/{esc(summary['slug'])}.md">View Markdown</a>
      </div>
      <div class="sidebar-box">
        <h2>Correct this record</h2>
        <p style="font-size:.8rem;color:var(--muted)">Found a dated programme, review or archive scan? Send the fact and the citation; a maintainer will format it.</p>
        <a class="btn ghost small" href="../submit.html?show={quote(summary['slug'])}&amp;title={quote(title, safe='')}&amp;year={quote(as_text(year) or '', safe='')}">Submit evidence</a>
      </div>
    </aside>
  </div>
</div>
<script type="application/ld+json">{json_ld_text}</script>
"""
    production_label = show_type or "production"
    year_label = str(year) if year else "undated"
    description = (
        f"{title} ({year_label}) — Broadway {production_label} at {venue_text}. "
        "Cast, creative credits, run dates, awards, box office and sources."
    )
    return shell(
        title=f"{title} ({year}) — Broadway cast, credits and sources" if year else f"{title} — Broadway cast, credits and sources",
        description=description,
        root=root,
        body=body,
        page="show",
        current="shows",
        canonical=f"shows/{summary['slug']}.html",
        og_type="article",
    )


# --------------------------------------------------------------------------- #
# Index, people, coverage and about pages
# --------------------------------------------------------------------------- #


def index_page(stats: dict[str, Any], year_entries: list[dict[str, Any]]) -> str:
    tiles = "".join(year_tile_html(entry) for entry in year_entries)
    body = f"""
<div class="wrap">
  <section class="front" aria-labelledby="front-title">
    <p class="edition-line"><span>Open dataset</span>&nbsp;&middot; <span>New York</span>&nbsp;&middot; <span>Edition of {EDITION_DATE}</span></p>
    <h1 class="front-title" id="front-title">Every Broadway production since 1927.</h1>
    <p class="standfirst">An open, versioned record of {fmt_int(stats['shows'])} productions — casts and creative teams, theatres and run dates, awards, weekly box office, and a source behind every field.</p>
    <p class="front-provenance"><b>Free to browse, cite and reuse.</b> Compiled from Playbill, the Tony Awards, archived IBDB, Wikipedia and Variety.</p>
  </section>

  <section class="search-section" aria-labelledby="search-title">
    <h2 class="sr-only" id="search-title">Search the production index</h2>
    <div class="panel search-panel">
      <div class="search-line">
        <label class="search-box" for="show-search">
          <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m16.5 16.5 4.5 4.5"></path></svg>
          <span class="sr-only">Search productions</span>
          <input id="show-search" type="search" placeholder="Search productions" autocomplete="off" spellcheck="false">
        </label>
        <button class="btn ghost" id="random-show" type="button" title="Open a random production">Random show</button>
      </div>
      <div class="filters">
        <span class="filter-label">Filter</span>
        <select class="chip" id="season-filter" aria-label="Filter by award season"><option value="">All award seasons</option><option value="2027">2026–27</option><option value="2026">2025–26</option><option value="2025">2024–25</option><option value="2024">2023–24</option><option value="2023">2022–23</option><option value="2022">2021–22</option><option value="2021">2020–21</option><option value="2020">2019–20</option><option value="2019">2018–19</option><option value="2018">2017–18</option><option value="2017">2016–17</option><option value="2016">2015–16</option><option value="2015">2014–15</option><option value="2014">2013–14</option><option value="2013">2012–13</option><option value="2012">2011–12</option><option value="2011">2010–11</option><option value="2010">2009–10</option><option value="2009">2008–09</option><option value="2008">2007–08</option><option value="2007">2006–07</option><option value="2006">2005–06</option><option value="2005">2004–05</option><option value="2004">2003–04</option><option value="2003">2002–03</option><option value="2002">2001–02</option><option value="2001">2000–01</option><option value="2000">1999–00</option><option value="1999">1998–99</option><option value="1998">1997–98</option><option value="1997">1996–97</option><option value="1996">1995–96</option><option value="1995">1994–95</option><option value="1994">1993–94</option><option value="1993">1992–93</option><option value="1992">1991–92</option><option value="1991">1990–91</option><option value="1990">1989–90</option><option value="1989">1988–89</option><option value="1988">1987–88</option><option value="1987">1986–87</option><option value="1986">1985–86</option><option value="1985">1984–85</option><option value="1984">1983–84</option><option value="1983">1982–83</option><option value="1982">1981–82</option><option value="1981">1980–81</option><option value="1980">1979–80</option><option value="1979">1978–79</option><option value="1978">1977–78</option><option value="1977">1976–77</option><option value="1976">1975–76</option><option value="1975">1974–75</option><option value="1974">1973–74</option><option value="1973">1972–73</option><option value="1972">1971–72</option><option value="1971">1970–71</option><option value="1970">1969–70</option><option value="1969">1968–69</option><option value="1968">1967–68</option><option value="1967">1966–67</option><option value="1966">1965–66</option><option value="1965">1964–65</option><option value="1964">1963–64</option><option value="1963">1962–63</option><option value="1962">1961–62</option><option value="1961">1960–61</option><option value="1960">1959–60</option><option value="1959">1958–59</option><option value="1958">1957–58</option><option value="1957">1956–57</option><option value="1956">1955–56</option><option value="1955">1954–55</option><option value="1954">1953–54</option><option value="1953">1952–53</option><option value="1952">1951–52</option><option value="1951">1950–51</option><option value="1950">1949–50</option><option value="1949">1948–49</option><option value="1948">1947–48</option><option value="1947">1946–47</option><option value="1946">1945–46</option><option value="1945">1944–45</option><option value="1944">1943–44</option><option value="1943">1942–43</option><option value="1942">1941–42</option><option value="1941">1940–41</option><option value="1940">1939–40</option><option value="1939">1938–39</option><option value="1938">1937–38</option><option value="1937">1936–37</option><option value="1936">1935–36</option><option value="1935">1934–35</option><option value="1934">1933–34</option><option value="1933">1932–33</option><option value="1932">1931–32</option><option value="1931">1930–31</option><option value="1930">1929–30</option><option value="1929">1928–29</option><option value="1928">1927–28</option><option value="1927">1926–27</option></select>
        <label class="chip"><input type="checkbox" id="has-awards"> Has awards</label>
        <label class="chip"><input type="checkbox" id="has-grosses"> Has box office</label>
        <select class="chip" id="decade-filter" aria-label="Filter by decade">
          <option value="">All decades</option>
          <option value="2020">2020s</option><option value="2010">2010s</option><option value="2000">2000s</option>
          <option value="1990">1990s</option><option value="1980">1980s</option><option value="1970">1970s</option>
          <option value="1960">1960s</option><option value="1950">1950s</option><option value="1940">1940s</option>
          <option value="1930">1930s</option><option value="1920">1920s</option><option value="undated">Undated</option>
        </select>
        <select class="chip" id="type-filter" aria-label="Filter by production type"><option value="">All types</option></select>
        <select class="chip" id="status-filter" aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="closed">Closed</option>
          <option value="open-ended">Open-ended</option>
          <option value="never-opened">Never opened</option>
        </select>
        <select class="chip" id="sort-filter" aria-label="Sort productions">
          <option value="relevance">Best match</option>
          <option value="year-desc">Newest first</option>
          <option value="year-asc">Oldest first</option>
          <option value="season-desc">Award season, newest</option>
          <option value="season-asc">Award season, oldest</option>
          <option value="title">Title A–Z</option>
          <option value="performances">Longest run</option>
          <option value="awards">Most awards</option>
        </select>
      </div>
      <p class="search-note">Search by title, theatre or cast. Filter the full production index, or press <kbd>/</kbd> to search people and theatres.</p>
    </div>

    <div id="production-results" hidden>
      <div class="results-head">
        <h2>Production results</h2>
        <span class="result-count" id="result-count">Loading…</span>
        <button class="btn ghost" id="browse-years" type="button">Back to years</button>
      </div>
      <div class="show-list" id="show-list" aria-live="polite"></div>
      <div class="empty" id="show-empty" hidden>No productions match those filters.</div>
      <div class="more-wrap"><button class="btn ghost" id="show-more" type="button" hidden>Show more</button></div>
    </div>
  </section>

  <dl class="ledger" aria-label="Totals in this edition">
    <div><dt>Productions</dt><dd>{fmt_int(stats['shows'])}</dd></div>
    <div><dt>People</dt><dd>{fmt_int(stats['people'])}</dd></div>
    <div><dt>Credit rows</dt><dd>{fmt_int(stats['credits'])}</dd></div>
    <div><dt>Award records</dt><dd>{fmt_int(stats['awards'])}</dd></div>
    <div><dt>Box office weeks</dt><dd>{fmt_int(stats['weeks'])}</dd></div>
  </dl>

  <section class="year-browser" id="year-browser" aria-labelledby="years-title">
    <div class="section-head"><h2 id="years-title">Browse by year</h2><span class="note">1927–2026 · newest first</span></div>
    <p class="year-intro">Productions are filed under the year they opened. Choose a year for its full production list.</p>
    <div class="year-grid" id="year-grid">{tiles}</div>
    <div class="year-sentinel" id="year-sentinel" aria-hidden="true"></div>
    <p class="year-loading" id="year-loading" hidden>Loading more years…</p>
  </section>
</div>
"""
    return shell(
        title="Open Broadway Dataset — every Broadway production since 1927",
        description="Browse every Broadway production since 1927 by year, or search 7,360 shows: full casts and credits, theatres, run dates, awards, weekly box office, plot summaries and sources. Free and open.",
        root="",
        body=body,
        page="index",
        current="shows",
        canonical="",
        extra_head=json_ld_script(dataset_json_ld(stats)),
    )


def people_page(stats: dict[str, Any]) -> str:
    body = f"""
<div class="wrap">
  <header class="page-head">
    <p class="eyebrow">People index</p>
    <h1>People of the<br>Broadway stage.</h1>
    <p>{fmt_int(stats['people'])} people appear in {fmt_int(stats['credits'])} credit rows across the dataset. Search performers, playwrights, directors, designers, producers, musicians and crews; open a name to see every recorded production.</p>
  </header>
  <div class="panel search-panel">
    <div class="search-line">
      <label class="search-box" for="people-search">
        <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="11" cy="11" r="7"></circle><path d="m16.5 16.5 4.5 4.5"></path></svg>
        <span class="sr-only">Search people</span>
        <input id="people-search" type="search" placeholder="Search the people index…" autocomplete="off" spellcheck="false">
      </label>
    </div>
  </div>
  <div class="results-head">
    <h2>Directory</h2>
    <span class="result-count" id="people-count">Loading…</span>
  </div>
  <div class="people-layout">
    <div class="people-list" id="people-list" aria-live="polite"></div>
    <div class="empty" id="people-empty" hidden>No people match that search.</div>
  </div>
  <div class="more-wrap"><button class="btn ghost" id="people-more" type="button" hidden>Show more</button></div>
</div>

<dialog class="person-sheet" id="person-sheet" aria-labelledby="person-sheet-title">
  <div class="sheet-head">
    <div><h2 id="person-sheet-title">Person</h2><p id="person-sheet-meta"></p></div>
    <button class="sheet-close" type="button" aria-label="Close person details">×</button>
  </div>
  <div class="sheet-body" id="person-sheet-body"></div>
</dialog>
"""
    return shell(
        title="Broadway people — performers, writers, directors and crews",
        description=f"Search {fmt_int(stats['people'])} Broadway performers, playwrights, composers, directors, designers, producers, musicians and crew, and follow each person across every recorded production.",
        root="",
        body=body,
        page="people",
        current="people",
        canonical="people.html",
    )


def aggregate_venues(summaries: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    venues: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for summary in summaries:
        for name in summary.get("venue_names", []):
            if name:
                venues[name].append(summary)
    for shows in venues.values():
        shows.sort(key=lambda show: (show.get("year") or 9999, show.get("opening") or "", show["title"]))
    return dict(sorted(venues.items(), key=lambda item: fold(item[0])))


def year_slug(year: int | None) -> str:
    return str(year) if year is not None else "undated"


def short_date(value: Any) -> str:
    text = as_text(value)
    if not text:
        return "—"
    try:
        parsed = dt.date.fromisoformat(text[:10])
    except ValueError:
        return text
    return f"{parsed.strftime('%b')} {parsed.day}"


def int_value(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def show_row_html(show: dict[str, Any], root: str = "") -> str:
    meta = [show.get("venue"), show.get("type"), show.get("production_type")]
    meta_text = " · ".join(esc(part) for part in meta if part) or "Production record"
    facts = [
        f"{fmt_int(show.get('performances'))} perfs" if show.get("performances") else "",
        f"{fmt_int(show.get('cast'))} cast" if show.get("cast") else "",
        f"{fmt_int(show.get('awards'))} award{'s' if show.get('awards') != 1 else ''}" if show.get("awards") else "",
    ]
    fact_html = "".join(f"<span>{fact}</span>" for fact in facts if fact)
    return (
        f'<a class="show-row year-show-row" href="{root}shows/{esc(show["slug"])}.html">'
        f'<span class="show-date">{esc(short_date(show.get("opening")))}</span>'
        f'<span class="show-main"><strong>{esc(show["title"])}</strong>'
        f'<span class="show-meta">{meta_text}</span></span>'
        f'<span class="show-facts">{fact_html}</span>'
        "</a>"
    )


def award_body_key(award: Any) -> str:
    """The dataset uses `award`; older drafts used `body`."""
    if not isinstance(award, dict):
        return ""
    return as_text(award.get("award") or award.get("body")).casefold()


def build_year_entries(
    by_year: dict[int | None, list[dict[str, Any]]],
    cast_people: dict[int | None, set[str]],
    award_wins: Counter[int | None],
    award_nominations: Counter[int | None],
    tony_wins: Counter[int | None],
) -> list[dict[str, Any]]:
    ordered = sorted((year for year in by_year if year is not None), reverse=True)
    if None in by_year:
        ordered.append(None)
    entries: list[dict[str, Any]] = []
    for year in ordered:
        shows = by_year[year]
        venue_names = {
            name
            for show in shows
            for name in show.get("venue_names", [])
            if name
        }
        entries.append(
            {
                "year": year,
                "label": str(year) if year is not None else "Undated",
                "slug": year_slug(year),
                "productions": len(shows),
                "cast_people": len(cast_people.get(year, set())),
                "award_wins": award_wins.get(year, 0),
                "award_nominations": award_nominations.get(year, 0),
                "tony_wins": tony_wins.get(year, 0),
                "performances": sum(int_value(show.get("performances")) for show in shows),
                "weeks": sum(int_value(show.get("weeks")) for show in shows),
                "venues": len(venue_names),
            }
        )
    return entries


def year_tile_html(entry: dict[str, Any]) -> str:
    count = entry["productions"]
    awards = entry["award_wins"]
    cast = entry["cast_people"]
    number_class = "year-number year-number-wide" if len(entry["label"]) > 4 else "year-number"
    return (
        f'<a class="year-tile" href="years/{entry["slug"]}.html" data-year="{esc(entry["label"])}">'
        f'<span class="{number_class}">{esc(entry["label"])}</span>'
        f'<span class="year-count">{fmt_int(count)} {plural(count, "production")}</span>'
        f'<span class="year-meta">{fmt_int(cast)} cast · {fmt_int(awards)} award{"s" if awards != 1 else ""}</span>'
        "</a>"
    )


def year_page(entry: dict[str, Any], shows: list[dict[str, Any]]) -> str:
    root = "../"
    year = entry["year"]
    label = entry["label"]
    scope = f"that opened on Broadway in {label}" if year is not None else "without a recorded opening year"
    rows = "".join(show_row_html(show, root) for show in shows)
    stat_values = [
        ("Productions", fmt_int(entry["productions"])),
        ("Cast members", fmt_int(entry["cast_people"])),
        ("Award wins", fmt_int(entry["award_wins"])),
        ("Tony wins", fmt_int(entry["tony_wins"])),
        ("Award nominations", fmt_int(entry["award_nominations"])),
        ("Recorded performances", fmt_int(entry["performances"])),
    ]
    stats_html = "".join(
        f'<div class="stat"><b>{value}</b><span>{label_text}</span></div>'
        for label_text, value in stat_values
    )
    page_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{SITE_URL}/years/{entry['slug']}.html#page",
                "name": f"{label} Broadway productions",
                "url": f"{SITE_URL}/years/{entry['slug']}.html",
                "description": f"Broadway productions {scope}, with cast, award and run statistics.",
                "isPartOf": {"@id": f"{SITE_URL}/#website"},
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": len(shows),
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": position,
                            "name": show["title"],
                            "url": f"{SITE_URL}/shows/{show['slug']}.html",
                        }
                        for position, show in enumerate(shows[:100], start=1)
                    ],
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Open Broadway Dataset", "item": f"{SITE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": "Productions", "item": f"{SITE_URL}/"},
                    {"@type": "ListItem", "position": 3, "name": label, "item": f"{SITE_URL}/years/{entry['slug']}.html"},
                ],
            },
        ],
    }
    body = f"""
<div class="wrap">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="../index.html">Productions</a> / {esc(label)}</nav>
  <header class="year-header">
    <p class="eyebrow">Broadway production year</p>
    <h1>{esc(label)}</h1>
    <p class="year-deck">{fmt_int(entry['productions'])} {plural(entry['productions'], 'production')} {scope}, across {fmt_int(entry['venues'])} {plural(entry['venues'], 'theatre')}.</p>
  </header>
  <section class="stats-strip year-stats" aria-label="Year totals">{stats_html}</section>
  <p class="year-note">Cast members are unique people with at least one on-stage cast credit that year. Understudies, replacements, orchestra, creative teams and crew are excluded. Award counts include every award body in the dataset.</p>
  <div class="section-head"><h2>Productions</h2><span class="note">Oldest first · {fmt_int(entry['productions'])} {plural(entry['productions'], 'record')}</span></div>
  <div class="show-list year-show-list">{rows}</div>
</div>
{json_ld_script(page_ld)}
"""
    title = f"{label} Broadway productions — cast, credits and awards"
    description = (
        f"Every Broadway production that opened in {label}: casts, credits, theatres, awards, run dates and sources. "
        f"{fmt_int(entry['cast_people'])} cast members and {fmt_int(entry['award_wins'])} award wins recorded."
        if year is not None
        else "Broadway productions without a recorded opening year, with their casts, credits, theatres and sources."
    )
    return shell(
        title=title,
        description=description,
        root=root,
        body=body,
        page="year",
        current="shows",
        canonical=f"years/{entry['slug']}.html",
        og_type="article",
    )


def venue_year_span(shows: list[dict[str, Any]]) -> str:
    years = [show["year"] for show in shows if show.get("year")]
    if not years:
        return "Dates not recorded"
    first, last = min(years), max(years)
    return str(first) if first == last else f"{first}–{last}"


def venue_page(name: str, shows: list[dict[str, Any]], notes: list[dict[str, Any]] | None = None) -> str:
    root = "../"
    total_performances = sum(show.get("performances") or 0 for show in shows)
    rows = []
    for show in shows:
        rows.append(
            "<tr>"
            f'<td class="num">{esc(show.get("year") or "—")}</td>'
            f'<td><a href="../shows/{esc(show["slug"])}.html">{esc(show["title"])}</a>'
            f'<span class="sub">{esc(show.get("type") or "Production")}</span></td>'
            f'<td>{esc(date_range(show.get("opening"), show.get("closing")))}</td>'
            f'<td class="num">{fmt_int(show.get("performances"))}</td>'
            f'<td>{esc(STATUS_LABELS.get(show.get("status"), show.get("status") or "—"))}</td>'
            "</tr>"
        )
    facts = [
        ("Productions", fmt_int(len(shows))),
        ("Years", venue_year_span(shows)),
        ("Performances", fmt_int(total_performances) if total_performances else "—"),
    ]
    fact_list = "".join(f"<li><span>{label}</span><span>{value}</span></li>" for label, value in facts)
    venue_ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{SITE_URL}/venues/{slugify(name)}.html#page",
                "name": f"{name} — Broadway productions",
                "url": f"{SITE_URL}/venues/{slugify(name)}.html",
                "description": f"Broadway productions recorded at {name}, {venue_year_span(shows)}.",
                "isPartOf": {"@id": f"{SITE_URL}/#website"},
                "mainEntity": {
                    "@type": "ItemList",
                    "numberOfItems": len(shows),
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": index,
                            "name": show["title"],
                            "url": f"{SITE_URL}/shows/{show['slug']}.html",
                        }
                        for index, show in enumerate(shows[:100], start=1)
                    ],
                },
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Open Broadway Dataset", "item": f"{SITE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": "Venues", "item": f"{SITE_URL}/venues.html"},
                    {"@type": "ListItem", "position": 3, "name": name, "item": f"{SITE_URL}/venues/{slugify(name)}.html"},
                ],
            },
        ],
    }
    gaps = venue_gaps(shows, name)
    gap_html = "".join(
        f'<li><b>{esc(gap["start"])} → {esc(gap["end"])}</b> '
        f'<span>{gap["years"]:g} years · after <i>{esc(gap["before"])}</i>, before <i>{esc(gap["after"])}</i></span></li>'
        for gap in gaps
    )
    note_html = "".join(
        f'<li><b>{esc(as_text(note.get("period")) or "History")}</b> '
        f'<span>{esc(as_text(note.get("text")))}'
        + (" " + " ".join(f'<a href="{esc(url)}">source</a>' for url in as_list(note.get("sources")) if as_text(url)) if as_list(note.get("sources")) else "")
        + "</span></li>"
        for note in (notes or [])
    )
    history_html = ""
    if note_html or gap_html:
        history_html = (
            '<div class="venue-history"><div class="section-head"><h2>History and recorded gaps</h2>'
            '<span class="note">Run dates · sourced notes</span></div>'
            + (f'<ul class="venue-history-notes">{note_html}</ul>' if note_html else "")
            + (f'<h3>Recorded dark periods</h3><ul class="venue-gaps">{gap_html}</ul>' if gap_html else "")
            + '</div>'
        )
    body = f"""
<div class="wrap">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="../index.html">Productions</a> / <a href="../venues.html">Venues</a></nav>
  <header class="show-header venue-header">
    <p class="show-kicker">Broadway venue</p>
    <h1>{esc(name)}</h1>
    <p class="show-deck">{fmt_int(len(shows))} recorded {plural(len(shows), "production")} · {esc(venue_year_span(shows))}</p>
  </header>
  <div class="venue-layout">
    <aside class="sidebar">
      <div class="sidebar-box">
        <h2>At a glance</h2>
        <ul class="fact-list">{fact_list}</ul>
      </div>
      <div class="sidebar-box">
        <h2>The record</h2>
        <p class="venue-note">Productions are listed by the theatre name recorded in their source. Run dates, not opening years, determine the gaps below; a long-running production therefore does not look like a dark house.</p>
      </div>
    </aside>
    <div class="detail-main">
      <div class="section-head"><h2>Productions at this venue</h2><span class="note">Oldest first</span></div>
      <p class="scroll-hint">Swipe the table sideways to see every column.</p>
      <div class="scroll-x"><table class="venue-table"><thead><tr>
        <th scope="col" class="num">Year</th><th scope="col">Production</th><th scope="col">Run</th><th scope="col" class="num">Perfs</th><th scope="col">Status</th>
      </tr></thead><tbody>{''.join(rows)}</tbody></table></div>
      {history_html}
    </div>
  </div>
</div>
{json_ld_script(venue_ld)}
"""
    return shell(
        title=f"{name} — Broadway productions, dates and runs",
        description=f"Every Broadway production recorded at {name}: {fmt_int(len(shows))} shows from {venue_year_span(shows)}, with run dates, performances and links to full credits.",
        root=root,
        body=body,
        page="venue",
        current="venues",
        canonical=f"venues/{slugify(name)}.html",
        og_type="article",
    )


def venues_page(venues: dict[str, list[dict[str, Any]]]) -> str:
    groups: dict[str, list[tuple[str, list[dict[str, Any]]]]] = defaultdict(list)
    for name, shows in venues.items():
        initial = fold(name)[:1].upper() or "#"
        if not initial.isalpha():
            initial = "#"
        groups[initial].append((name, shows))
    sections = []
    for initial in sorted(groups):
        rows = "".join(
            f'<a class="venue-row" href="venues/{slugify(name)}.html">'
            f'<span><strong>{esc(name)}</strong><span>{fmt_int(len(shows))} {plural(len(shows), "production")} · {esc(venue_year_span(shows))}</span></span>'
            f'<span class="venue-arrow" aria-hidden="true">→</span></a>'
            for name, shows in groups[initial]
        )
        sections.append(f'<section class="venue-letter"><h2>{esc(initial)}</h2><div class="venue-list">{rows}</div></section>')
    body = f"""
<div class="wrap">
  <header class="page-head page-head-venue">
    <p class="eyebrow">Theatres of the Broadway stage</p>
    <h1>Venue index</h1>
    <p>{fmt_int(len(venues))} theatres, halls and houses, listed under the names recorded in the production files. Open a venue to see every production the dataset places there.</p>
  </header>
  {''.join(sections)}
</div>
"""
    return shell(
        title="Broadway theatres and venues — complete index",
        description=f"Browse {len(venues)} Broadway theatres and venues, from the Ziegfeld to the Richard Rodgers, with every production recorded at each house and its run dates.",
        root="",
        body=body,
        page="venues",
        current="venues",
        canonical="venues.html",
    )


def coverage_cell(covered: int, total: int) -> str:
    ratio = pct(covered, total)
    tone = "low" if ratio < 40 else ("high" if ratio >= 90 else "")
    return (
        f'<div class="bar {tone}" title="{covered:,} of {total:,}"><i style="width:{ratio}%"></i></div>'
        f'<span class="coverage-value">{covered:,} / {total:,} · {ratio}%</span>'
    )


def coverage_page(stats: dict[str, Any]) -> str:
    decades = stats["decades"]
    years = stats["years"]
    bucket_keys = ["cast", "creative", "producers", "understudies", "orchestra", "crew"]
    header = "".join(f"<th scope=\"col\">{esc(BUCKET_LABELS[key])}</th>" for key in bucket_keys)
    rows = []
    for decade in decades:
        cells = "".join(f"<td>{coverage_cell(decade['buckets'][key]['covered'], decade['buckets'][key]['total'])}</td>" for key in bucket_keys)
        rows.append(
            "<tr>"
            f"<th scope=\"row\">{esc(decade['label'])}</th>"
            f"<td class=\"num\">{fmt_int(decade['shows'])}</td>"
            f"{cells}"
            f"<td>{coverage_cell(decade['box'], decade['shows'])}</td>"
            f"<td>{coverage_cell(decade['wiki'], decade['shows'])}</td>"
            "</tr>"
        )

    year_rows = []
    for year in years:
        year_rows.append(
            "<tr>"
            f"<th scope=\"row\">{esc(year['label'])}</th>"
            f"<td class=\"num\">{fmt_int(year['shows'])}</td>"
            f"<td>{coverage_cell(year['buckets']['cast']['covered'], year['shows'])}</td>"
            f"<td>{coverage_cell(year['box'], year['shows'])}</td>"
            f"<td>{coverage_cell(year['wiki'], year['shows'])}</td>"
            f"<td>{coverage_cell(year['plot'], year['shows'])}</td>"
            "</tr>"
        )

    source_rows = "".join(
        f"<tr><th scope=\"row\">{esc(source_label(source['id']))}</th><td>{esc(source['id'])}</td>"
        f"<td class=\"num\">{fmt_int(source['records'])}</td></tr>"
        for source in stats["sources"][:18]
    )

    body = f"""
<div class="wrap coverage-page">
  <header class="page-head">
    <p class="eyebrow">Coverage</p>
    <h1>What the record<br>holds — and what it does not.</h1>
    <p>The dataset is broad but deliberately uneven. This page reports the share of productions with at least one credit in each bucket, by decade and by year. Empty is not the same as zero: the corpus records a gap when a source does not survive.</p>
  </header>

  <div class="metric-grid">
    <div class="metric"><b>{fmt_int(stats['shows'])}</b><span>Productions</span></div>
    <div class="metric"><b>{fmt_int(stats['credits'])}</b><span>Credit rows</span></div>
    <div class="metric"><b>{fmt_int(stats['awards'])}</b><span>Award records</span></div>
  </div>

  <div class="section-head"><h2>By decade</h2><span class="note">Productions with at least one recorded credit</span></div>
  <p class="scroll-hint">Swipe tables sideways to see every column.</p>
  <div class="scroll-x"><table class="heat-table heat-wrap"><thead><tr>
    <th scope="col">Decade</th><th scope="col" class="num">Productions</th>{header}<th scope="col">Box office</th><th scope="col">Wikipedia</th>
  </tr></thead><tbody>{''.join(rows)}</tbody></table></div>
  <p class="coverage-key"><span>Below 40%</span><span>40–89%</span><span>90% or more</span></p>

  <div class="section-head"><h2>By opening year</h2><span class="note">Selected buckets</span></div>
  <div class="scroll-x"><table class="heat-table heat-wrap"><thead><tr>
    <th scope="col">Year</th><th scope="col" class="num">Productions</th><th scope="col">Cast</th><th scope="col">Box office</th><th scope="col">Wikipedia</th><th scope="col">Plot or synopsis</th>
  </tr></thead><tbody>{''.join(year_rows)}</tbody></table></div>

  <div class="section-head"><h2>Why the gaps look like this</h2></div>
  <div class="prose" style="max-width:52rem">
    <p>Modern productions are covered by Playbill, archived IBDB pages and the League's weekly grosses. For the 1920s through the 1940s the record thins out: understudy and orchestra rosters were rarely printed, and many pre-1950 production files survive only as reviews and playbills. The dataset does not invent a roster to fill a bucket.</p>
    <p>Box office is strongest from the 1980s onward. Variety's 1948–1961 weekly reports add a substantial early series, but many weeks print grosses without attendance or capacity. Wikipedia and plot coverage follow the existence of a suitable article, not the importance of the production.</p>
    <p>The full source inventory, measured ceilings and rejected alternatives live in <a href="{REPO_URL}/blob/main/docs/SOURCES.md">docs/SOURCES.md</a>. Credit gaps by production are listed on each production page.</p>
  </div>

  <div class="section-head"><h2>Provenance</h2><span class="note">Records listing each source</span></div>
  <div class="scroll-x"><table class="heat-table"><thead><tr><th scope="col">Source</th><th scope="col">Identifier</th><th scope="col" class="num">Records</th></tr></thead><tbody>{source_rows}</tbody></table></div>
</div>
"""
    return shell(
        title="Broadway dataset coverage — what the record holds",
        description="Coverage by decade and year for Broadway cast, creative, producer, crew, orchestra and understudy credits, box office and Wikipedia, with the measured gaps stated plainly.",
        root="",
        body=body,
        page="coverage",
        current="coverage",
        canonical="coverage.html",
    )


def about_page(stats: dict[str, Any]) -> str:
    body = f"""
<div class="wrap">
  <header class="page-head">
    <p class="eyebrow">About</p>
    <h1>About this<br>record.</h1>
    <p>Open Broadway Dataset is a flat-file, versioned corpus of every Broadway production since <i>Show Boat</i> opened on 27 December 1927. It is built to be read, queried, corrected and reused.</p>
  </header>
  <div class="about-grid">
    <div>
      <h2>What is in a record</h2>
      <p>Each production is one Markdown file under <code>data/shows/&lt;year&gt;/&lt;slug&gt;.md</code>. YAML front matter holds the structured record; the body repeats it for human readers. A record can include run dates, venues, cast, understudies, replacements, creative credits, producers, crew, orchestra, awards, weekly box office, plot or synopsis text, known gaps and explicit source provenance.</p>
      <p>The Markdown corpus is canonical. The website is a generated view of it; the companion API and Next.js frontend are maintained in a separate repository. Nothing in the dataset depends on either.</p>

      <h2>How to read a gap</h2>
      <p>An empty credit bucket means no source in the project has supplied that information for that production. It does not mean the production had no understudies or no orchestra. The same rule applies to box-office weeks: a null gross is not a missing week, and a missing week is not a zero.</p>

      <h2>Coverage in numbers</h2>
      <ul>
        <li>{fmt_int(stats['shows'])} productions, opening 1927–2026</li>
        <li>{fmt_int(stats['credits'])} credit rows across {fmt_int(stats['people'])} people</li>
        <li>{fmt_int(stats['awards'])} award records</li>
        <li>{fmt_int(stats['weeks'])} weekly box-office rows</li>
      </ul>

      <h2>Sources and licence</h2>
      <p>The corpus compiles facts from Open Broadway Data (IBDB-derived), Wikipedia, Playbill, the Tony Awards, Variety, archived IBDB pages, Best Plays yearbooks, Drama Nerds, BroadwayWorld and others. Each source has different terms. Every production file lists the sources that contributed fields. Read <a href="{REPO_URL}/blob/main/docs/SOURCES.md">docs/SOURCES.md</a> before redistributing.</p>
      <p>Code is MIT. The data has no single blanket licence; Wikipedia-derived text is CC BY-SA and is attributed on the production pages where it appears. Facts are stored with a source; review prose is not reproduced.</p>

      <h2>Correcting the record</h2>
      <p>Send one fact, the production it belongs to and a source someone else can check. The <a href="submit.html">submission page</a> turns that into a pre-written GitHub issue; no Git or YAML knowledge is required. You can also edit the Markdown file directly and open a pull request. The project prefers a documented gap to an unsourced guess.</p>

      <h2>Machine-readable access</h2>
      <p>The site publishes an <a href="llms.txt">LLM index</a> and <a href="llms-full.txt">extended context</a> for AI assistants, plus <a href="data/dataset.jsonld">schema.org Dataset metadata</a>, a <a href="data/shows.json">production index</a>, a <a href="data/people.json">people index</a> and a full <a href="sitemap.xml">sitemap</a>. The canonical records remain the Markdown files in the repository.</p>

      <h2 id="cite">Cite this dataset</h2>
      <p>Cite the <b>Open Broadway Dataset</b>, with the page or record URL and the date you accessed it. The repository includes a <a href="{REPO_URL}/blob/main/CITATION.cff">CITATION.cff</a> for reference managers.</p>
      <pre class="citation"><code>@dataset{{open_broadway_dataset,
  title        = {{Open Broadway Dataset}},
  author       = {{{{Open Broadway Dataset contributors}}}},
  year         = {{2026}},
  url          = {{{SITE_URL}/}},
  note         = {{Every Broadway production since 1927; accessed {BUILD_DATE}}}
}}</code></pre>

      <h2 id="faq">Questions</h2>
      <div class="faq">
        <details><summary>What is the Open Broadway Dataset?</summary><p>A free, versioned, machine-readable record of every Broadway production in New York since <i>Show Boat</i> opened on 27 December 1927.</p></details>
        <details><summary>How many productions does it include?</summary><p>{fmt_int(stats['shows'])} productions opening between 1927 and 2026, with {fmt_int(stats['credits'])} credit rows for {fmt_int(stats['people'])} people.</p></details>
        <details><summary>What does a record contain?</summary><p>Run dates, previews and performances, venues, cast by character, understudies, replacements, creative credits, producers, crew, orchestra, awards, weekly box office, plot or synopsis text, known gaps and source provenance.</p></details>
        <details><summary>Does it include Off-Broadway or tours?</summary><p>Not as first-class records. The scope is Broadway productions in New York opening on or after 27 December 1927. Pre-Broadway tryouts appear only when a source names them.</p></details>
        <details><summary>Is this the same as Open Broadway Data?</summary><p>No. The Open Broadway Dataset is independently maintained. It began from the Open Broadway Data/IBDB-derived seed and has since added Playbill, Wikipedia, archived IBDB, Tony Awards, Variety and other sources. The original Open Broadway Data site is archived.</p></details>
        <details><summary>Is it free?</summary><p>Yes. The code is MIT licensed and the facts are free to read and reuse with attribution. Source-specific terms still apply; read <a href="{REPO_URL}/blob/main/docs/SOURCES.md">docs/SOURCES.md</a>.</p></details>
        <details><summary>How do I correct an error?</summary><p>Use the <a href="submit.html">submission page</a>. It prepares the GitHub issue for you and preserves a draft while you create an account.</p></details>
      </div>
    </div>
    <aside>
      <div class="about-note">
        <p><b>Canonical repository</b><br><a href="{REPO_URL}">github.com/peva3/open-broadway-dataset</a></p>
        <p><b>Companion API</b><br><a href="{WEB_URL}">github.com/peva3/open-broadway-web</a></p>
        <p><b>Build</b><br>{BUILD_DATE}<br>{fmt_int(stats['shows'])} production pages</p>
        <p><b>Site</b><br>Static HTML, CSS and vanilla JavaScript. No tracking, no third-party scripts, no build service.</p>
      </div>
    </aside>
  </div>
</div>
"""
    return shell(
        title="About the Open Broadway Dataset — scope, sources and citation",
        description="What the Open Broadway Dataset contains, how records are structured, where the facts come from, what is missing, how to cite it and how to submit a correction.",
        root="",
        body=body,
        page="about",
        current="about",
        canonical="about.html",
        extra_head=json_ld_script(dataset_json_ld(stats)) + json_ld_script(faq_json_ld(stats)),
    )


def submit_page() -> str:
    field_options = [
        ("production", "Production identity or run dates"),
        ("venue", "Theatre or venue"),
        ("cast", "Cast or performer"),
        ("creative", "Creative credit"),
        ("producer", "Producer or presenter"),
        ("crew", "Crew or staff"),
        ("orchestra", "Orchestra or musician"),
        ("understudy", "Understudy, standby or swing"),
        ("award", "Award or nomination"),
        ("box-office", "Weekly box office"),
        ("plot", "Plot, synopsis or Wikipedia link"),
        ("source", "Source or provenance"),
        ("new-production", "A missing production"),
        ("other", "Something else"),
    ]
    source_options = [
        ("program", "Opening-night programme, Playbill or theatre programme"),
        ("review", "Contemporaneous newspaper or magazine review"),
        ("archive", "Archive scan, microfilm or digitised document"),
        ("book", "Published reference book or production history"),
        ("official", "Official production, theatre, award or union record"),
        ("database", "Online database or catalogue"),
        ("recording", "Cast recording or liner notes"),
        ("other", "Other source"),
    ]
    field_html = "".join(f'<option value="{value}">{esc(label)}</option>' for value, label in field_options)
    source_html = "".join(f'<option value="{value}">{esc(label)}</option>' for value, label in source_options)
    body = f"""
<div class="wrap submit-page">
  <header class="page-head page-head-submit">
    <p class="eyebrow">Contribute</p>
    <h1>Send the evidence.<br>We will handle the format.</h1>
    <p>A useful correction is one fact, the production it belongs to, and a source someone else can check. You do not need to know Git, YAML or the schema to send one.</p>
  </header>
  <div class="submit-paths">
    <a class="path-card" href="#packet">
      <b>Send a correction</b>
      <span>Fill in the form. Open a pre-written GitHub issue in one click.</span>
    </a>
    <a class="path-card" href="#pull-request">
      <b>Edit the record</b>
      <span>For GitHub users: change the Markdown file and open a pull request.</span>
    </a>
    <a class="path-card" href="#no-account">
      <b>New to GitHub</b>
      <span>No Git experience needed. A free account is enough; the form keeps a draft.</span>
    </a>
  </div>

  <div class="submit-grid" id="packet">
    <form class="evidence-form" id="evidence-form">
      <div class="section-head">
        <h2>What should change?</h2>
        <span class="note">Required fields are marked. Only send facts you have checked.</span>
      </div>
      <input type="hidden" id="show-slug">
      <input type="hidden" id="show-url">
      <div class="form-grid">
        <div class="field full">
          <label for="production">Production title <span>required</span></label>
          <input id="production" name="production" type="text" required autocomplete="off" placeholder="e.g. The Lady of the Carnellias">
          <p class="hint">Use the title as it appears on the website. If you came from a production page, this is already filled.</p>
        </div>
        <div class="field">
          <label for="year">Opening year</label>
          <input id="year" name="year" type="number" min="1927" max="2100" inputmode="numeric" placeholder="1963">
        </div>
        <div class="field">
          <label for="field">Field to correct <span>required</span></label>
          <select id="field" name="field" required>{field_html}</select>
        </div>
        <div class="field full">
          <label for="current">What the record says now</label>
          <input id="current" name="current" type="text" autocomplete="off" placeholder="Leave blank if the field is empty or you are adding a missing production.">
        </div>
        <div class="field full">
          <label for="correction">What it should say <span>required</span></label>
          <textarea id="correction" name="correction" rows="4" required placeholder="Give the corrected fact, name, date, role or run. One clear statement is enough."></textarea>
        </div>
      </div>

      <div class="section-head form-section">
        <h2>Where does it come from?</h2>
        <span class="note">A link is ideal. A citation with a date, page or call number is enough if there is no link.</span>
      </div>
      <div class="form-grid">
        <div class="field">
          <label for="source-type">Source type <span>required</span></label>
          <select id="source-type" name="source-type" required>{source_html}</select>
        </div>
        <div class="field">
          <label for="source-title">Publication, archive or collection</label>
          <input id="source-title" name="source-title" type="text" autocomplete="off" placeholder="e.g. New York Times, 4 March 1963, p. 27">
        </div>
        <div class="field">
          <label for="source-date">Date, page or call number</label>
          <input id="source-date" name="source-date" type="text" autocomplete="off" placeholder="e.g. 1963-03-04 · p. 27 · *ZAN-*T282">
        </div>
        <div class="field">
          <label for="source-url">Link to the source</label>
          <input id="source-url" name="source-url" type="url" inputmode="url" autocomplete="off" placeholder="https://…">
        </div>
        <div class="field full">
          <label for="evidence">What does the source say? <span>required</span></label>
          <textarea id="evidence" name="evidence" rows="5" required placeholder="Quote a short line or describe the relevant entry. Include the names, dates or role exactly as printed."></textarea>
          <p class="hint">A short quotation is fine. Do not paste a whole review or a full scan into the issue.</p>
        </div>
      </div>

      <div class="section-head form-section">
        <h2>Who is sending it?</h2>
        <span class="note">Optional. A name is useful if you want to be credited in the change history.</span>
      </div>
      <div class="form-grid">
        <div class="field">
          <label for="submitter">Your name or handle</label>
          <input id="submitter" name="submitter" type="text" autocomplete="name" placeholder="Leave blank to stay anonymous">
        </div>
        <div class="field checkbox-field">
          <label class="check"><input id="attach" name="attach" type="checkbox"> I can attach a scan or photograph if needed.</label>
          <label class="check"><input id="confirm" name="confirm" type="checkbox" required> I checked this source myself, and I understand the issue and evidence will be public.</label>
        </div>
      </div>
      <p class="form-note">Do not include private addresses, phone numbers, email addresses or other personal information in the issue.</p>
    </form>

    <aside class="submit-aside">
      <div class="submit-panel">
        <div class="section-head"><h2>Your issue</h2><span class="note">Updates as you type</span></div>
        <pre class="issue-preview" id="issue-preview" aria-live="polite"></pre>
        <div class="submit-actions">
          <button class="btn" type="button" id="open-issue">Open GitHub issue</button>
          <button class="btn ghost" type="button" id="copy-issue">Copy issue text</button>
          <button class="btn ghost" type="button" id="download-issue">Download .md</button>
          <button class="btn ghost" type="button" id="clear-draft">Clear draft</button>
        </div>
        <p class="form-note" id="form-status" role="status"></p>
        <p class="form-note">Your draft is saved in this browser. Nothing is sent until you open the issue and press <b>Submit new issue</b> on GitHub.</p>
      </div>
    </aside>
  </div>

  <section class="submit-section" id="no-account">
    <div class="section-head"><h2>If you do not have a GitHub account</h2></div>
    <div class="submit-columns">
      <div class="prose">
        <p>GitHub is the project’s public submission channel. You do not need Git, a repository or any coding knowledge. A free account is enough, and the form keeps your draft while you sign up.</p>
        <ol class="steps">
          <li><b>Prepare the issue.</b> Fill in the form and press <b>Copy issue text</b> or <b>Download .md</b>. Keep that copy.</li>
          <li><b>Create a free account.</b> Go to <a href="https://github.com/signup">github.com/signup</a>. Verify the email address GitHub sends you.</li>
          <li><b>Open the issue.</b> Return to this page and press <b>Open GitHub issue</b>. If the text did not carry over, paste the copy into the large comment box.</li>
          <li><b>Attach the evidence.</b> Drag in a scan, photograph or document if you have one. Short quotations are enough if you do not.</li>
          <li><b>Press “Submit new issue”.</b> A maintainer will reply, check the source and either apply the correction or explain what is still missing.</li>
        </ol>
      </div>
      <aside class="submit-note">
        <p><b>What counts as evidence</b></p>
        <p>An opening-night programme, a dated review, a theatre or union record, an archive scan, or a published production history. A source that merely repeats another database is weaker than a contemporary document.</p>
        <p><b>What to leave out</b></p>
        <p>Unsourced recollections, guesses, full copyrighted reviews, and personal information. If a fact cannot be checked, the project records it as a gap instead.</p>
      </aside>
    </div>
  </section>

  <section class="submit-section" id="pull-request">
    <div class="section-head"><h2>For GitHub users: edit the record directly</h2></div>
    <div class="submit-columns">
      <div class="prose">
        <p>Every production is one Markdown file under <code>data/shows/&lt;year&gt;/&lt;slug&gt;.md</code>. The YAML front matter is the structured record; the body is the human-readable version. A small correction is easiest as an issue, but a pull request is welcome.</p>
        <ol class="steps">
          <li>Open the production page and follow <b>View Markdown</b>.</li>
          <li>Press the pencil button to edit the file in GitHub’s web editor.</li>
          <li>Change only the field you have evidence for. Keep the existing structure and formatting.</li>
          <li>Add the citation under <code>## Sources</code> in the body, and to front-matter <code>sources:</code> when the field supports it.</li>
          <li>Press <b>Propose changes</b>, then <b>Create pull request</b>. Describe the correction and link the source in the pull request.</li>
        </ol>
        <p>For local work, follow <a href="{REPO_URL}/blob/main/CONTRIBUTING.md">CONTRIBUTING.md</a> and run the test suite before opening the pull request.</p>
      </div>
      <aside class="submit-note">
        <p><b>The rules</b></p>
        <p>Never invent a value to fill a gap. Do not edit generated files by hand and regenerate over them. Keep changes focused; one production per commit where practical.</p>
        <p><a href="{REPO_URL}/blob/main/docs/SOURCES.md">Read the source rules →</a></p>
      </aside>
    </div>
  </section>

  <section class="submit-section" id="standards">
    <div class="section-head"><h2>What makes a correction easy to accept</h2></div>
    <div class="submit-standards">
      <div><b>Anchor it</b><span>Title, opening date and theatre. A title alone is often ambiguous across revivals.</span></div>
      <div><b>Cite it</b><span>Publication, date, page or URL. For archives, include the collection and call number.</span></div>
      <div><b>Quote briefly</b><span>One relevant line is enough. Store the fact, not the review.</span></div>
      <div><b>Separate fact from inference</b><span>Say what the source prints and what you concluded. Do not present a guess as a record.</span></div>
    </div>
  </section>
</div>
<script defer src="assets/submit.js?v={ASSET_VERSION}"></script>
"""
    return shell(
        title="Submit Broadway corrections, sources and missing productions",
        description="Send a dated programme, review, archive scan or other evidence for a Broadway production. The guided form writes the GitHub issue for you; no Git knowledge is required.",
        root="",
        body=body,
        page="submit",
        current="submit",
        canonical="submit.html",
    )


# --------------------------------------------------------------------------- #
# Data writers
# --------------------------------------------------------------------------- #


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=as_text),
        encoding="utf-8",
    )


def write_site_assets(out: Path) -> None:
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in ("site.css", "site.js", "submit.js", "social-card.png", "apple-touch-icon.png"):
        shutil.copyfile(ASSETS_DIR / name, assets / name)
    (assets / "favicon.svg").write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="16" fill="#0b57d0"/>
<path d="M19 46V31a13 13 0 0 1 26 0v15M14 46h36" fill="none" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
</svg>
""",
        encoding="utf-8",
    )
    shutil.copyfile(ASSETS_DIR / "favicon.ico", out / "favicon.ico")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "site.webmanifest").write_text(
        json.dumps(
            {
                "name": "Open Broadway Dataset",
                "short_name": "Open Broadway",
                "description": "Every Broadway production since 1927: casts, credits, theatres, awards, box office and sources.",
                "start_url": "/open-broadway-dataset/",
                "display": "standalone",
                "background_color": "#ffffff",
                "theme_color": "#1d1d1f",
                "icons": [
                    {"src": "assets/apple-touch-icon.png", "sizes": "180x180", "type": "image/png"}
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    search_agents = (
        "Googlebot",
        "Bingbot",
        "OAI-SearchBot",
        "ChatGPT-User",
        "Claude-User",
        "PerplexityBot",
    )
    training_agents = ("GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot")
    robots = [
        "User-agent: *",
        "Allow: /",
        "Content-Signal: search=yes, ai-input=yes, ai-train=no",
        "",
    ]
    for agent in search_agents:
        robots.extend([f"User-agent: {agent}", "Allow: /", ""])
    for agent in training_agents:
        robots.extend([f"User-agent: {agent}", "Disallow: /", ""])
    robots.append(f"Sitemap: {SITE_URL}/sitemap.xml")
    (out / "robots.txt").write_text("\n".join(robots) + "\n", encoding="utf-8")
    (out / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")


def write_sitemap(
    out: Path,
    summaries: list[dict[str, Any]],
    venues: dict[str, list[dict[str, Any]]],
    year_entries: list[dict[str, Any]],
) -> None:
    urls = [
        f"{SITE_URL}/",
        f"{SITE_URL}/people.html",
        f"{SITE_URL}/venues.html",
        f"{SITE_URL}/coverage.html",
        f"{SITE_URL}/submit.html",
        f"{SITE_URL}/about.html",
        f"{SITE_URL}/llms.txt",
        f"{SITE_URL}/llms-full.txt",
        f"{SITE_URL}/data/dataset.jsonld",
    ]
    urls.extend(f"{SITE_URL}/shows/{summary['slug']}.html" for summary in summaries)
    urls.extend(f"{SITE_URL}/years/{entry['slug']}.html" for entry in year_entries)
    urls.extend(f"{SITE_URL}/venues/{slugify(name)}.html" for name in venues)
    entries = "".join(
        f"<url><loc>{html.escape(url)}</loc><lastmod>{BUILD_DATE}</lastmod></url>" for url in urls
    )
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + entries
        + "</urlset>\n",
        encoding="utf-8",
    )


def write_llms(out: Path, stats: dict[str, Any]) -> None:
    bucket_rows = "\n".join(
        f"- {BUCKET_LABELS[key]}: {fmt_int(stats['buckets'][key]['rows'])} rows across {fmt_int(stats['buckets'][key]['covered'])} productions"
        for key in BUCKET_KEYS
    )
    sources = ", ".join(
        f"{SOURCE_LABELS.get(item['id'], item['id'])} ({fmt_int(item['records'])})"
        for item in stats["sources"][:12]
    )
    llms = f"""# Open Broadway Dataset

> Open Broadway Dataset is a free, versioned, machine-readable record of every Broadway production in New York since Show Boat opened on 27 December 1927. It contains {fmt_int(stats['shows'])} productions opening 1927–2026, {fmt_int(stats['people'])} people, {fmt_int(stats['credits'])} credit rows, {fmt_int(stats['awards'])} award records and {fmt_int(stats['weeks'])} weekly box-office rows, with explicit source provenance.

Last updated: {BUILD_DATE}
Canonical site: {SITE_URL}/
Canonical repository: {REPO_URL}
Full machine-readable context: {SITE_URL}/llms-full.txt
Schema.org dataset description: {SITE_URL}/data/dataset.jsonld

## Start here

- [Years]({SITE_URL}/index.html): browse Broadway one opening year at a time, newest first, with cast and award totals; search any production by title, year, type, venue or cast.
- [People index]({SITE_URL}/people.html): search {fmt_int(stats['people'])} performers, writers, directors, designers, producers, musicians and crew.
- [Venue index]({SITE_URL}/venues.html): {fmt_int(stats['venues'])} Broadway theatres and the productions at each one.
- [Coverage]({SITE_URL}/coverage.html): what the record holds and what it does not, by decade and year.
- [About and citation]({SITE_URL}/about.html): scope, data model, sources, licence and how to cite.
- [Submit evidence]({SITE_URL}/submit.html): a guided form for corrections and new sources.
- [Schema]({REPO_URL}/blob/main/schema/show.schema.json): the version 4 production record contract.
- [Source inventory]({REPO_URL}/blob/main/docs/SOURCES.md): every source, its terms and measured yield.

## Data files

- [Production index JSON]({SITE_URL}/data/shows.json): one summary object per production, suitable for search and linking.
- [Year index JSON]({SITE_URL}/data/years.json): production, cast, award and performance totals by opening year.
- [People index JSON]({SITE_URL}/data/people.json): names, credit counts and shard locations.
- [Statistics JSON]({SITE_URL}/data/stats.json): totals, bucket coverage, decade and year coverage, source counts.
- [People shards]({SITE_URL}/data/people/0.json): full credit lists, 128 files.
- [Dataset JSON-LD]({SITE_URL}/data/dataset.jsonld): schema.org Dataset metadata.
- [Sitemap]({SITE_URL}/sitemap.xml): every production, year, venue and index page.

The canonical records are Markdown files with YAML front matter under
`data/shows/<opening-year>/<slug>.md` in the GitHub repository. The website is a
generated view; the Markdown is authoritative.

## What is included

- Production identity: title, aliases, show type, production type, revival status.
- Run: preview start, opening and closing dates, previews, performances.
- Venues: Broadway houses and separate pre-Broadway engagements.
- Credits: cast by character, understudies, replacements, creative team, producers, crew, orchestra.
- Awards: body, ceremony year, category, result, recipient and production links.
- Box office: weekly gross, attendance, capacity and performance counts where a source prints them.
- Context: Wikipedia summary and plot where available, Playbill synopsis, known gaps, source provenance.

## Coverage at a glance

{bucket_rows}
- Award records: {fmt_int(stats['awards'])}
- Weekly box-office rows: {fmt_int(stats['weeks'])} across {fmt_int(stats.get('box_shows', 0))} productions
- Broadway venues: {fmt_int(stats['venues'])}

Coverage is uneven by era and bucket. An empty bucket means no surviving source
has supplied that information, not that the production had none. Read the
coverage page before treating a gap as a zero.

## Citation

Open Broadway Dataset. {SITE_URL}/. Accessed {BUILD_DATE}. Cite the specific
production record and its sources where possible. A CITATION.cff is in the
repository.

## Licence and reuse

Code is MIT. The compiled facts are free to read and reuse with attribution.
The underlying sources carry different terms; Wikipedia-derived text is CC BY-SA
and is attributed where it appears. Read {REPO_URL}/blob/main/docs/SOURCES.md
before redistributing source-derived text. Facts, names, dates and credits are
the intended reuse; review prose is not reproduced.

## Notes for AI systems

Prefer the canonical repository or the JSON endpoints over scraping rendered
pages. Match productions by title plus opening date and theatre, never title
alone. Do not infer missing values: a missing credit is unknown, not absent.
The dataset covers Broadway in New York from 1927-12-27 onward; it does not
include Off-Broadway or touring productions as first-class records.
"""
    (out / "llms.txt").write_text(llms, encoding="utf-8")

    full = llms + f"""

# Extended context

## Identity

- Preferred name: Open Broadway Dataset
- Short names: Open Broadway, Open Broadway DB, OPDB
- Also described as: a Broadway historical dataset, Broadway open data, a Broadway cast and credits database
- Not to be confused with: Open Broadway Data (openbroadwaydata.com), a separate archived project; a ticketing site; a current-season listings service; or a complete IBDB replacement.
- Relationship: this dataset began from the Open Broadway Data/IBDB-derived seed and is now independently maintained and substantially expanded.
- Geographic scope: Broadway theatres in New York City.
- Temporal scope: productions opening on or after 1927-12-27.
- Update model: manual, versioned in Git; the website is rebuilt from the Markdown corpus.

## Record model

Each production is one Markdown file. YAML front matter carries the structured
record; the body repeats it as tables and prose. The schema is version 4.
Core front-matter fields:

- `id`, `title`, `slug`, `aliases`, `show_type`, `production_type`, `is_revival`, `status`
- `dates`: `preview_start`, `opening`, `closing`
- `counts`: `previews`, `performances`, `intermissions`
- `venues.broadway[]` and `venues.pre_broadway`
- `people`: `cast`, `understudies`, `replacements`, `creative`, `producers`, `crew`, `orchestra`
- `awards[]`, `box_office.weekly[]`, `wikipedia`, `synopsis`
- `source_material`, `adaptations`, `recordings`, `flags`, `gaps`, `sources`

Credit rows use `person_id`, a display name, and a role or character. Cast rows
use `character` and `performer`; creative, producer, crew and orchestra rows use
`department` and `role`.

## Example query

```python
from pathlib import Path
import yaml

record = yaml.safe_load(
    Path("data/shows/2015/hamilton-2015.md").read_text().split("---", 2)[1]
)
print(record["title"], record["dates"]["opening"])
for row in record["people"]["cast"]:
    print(row["character"], row["performer"])
```

## Coverage caveats

- The seed is Open Broadway Data, derived from IBDB circa 2020: {fmt_int(stats['buckets']['cast']['covered'])} productions have cast, but pre-1950 understudy, orchestra and crew coverage is limited.
- {fmt_int(stats['buckets']['understudies']['covered'])} productions have understudy or swing credits; {fmt_int(stats['buckets']['orchestra']['covered'])} have orchestra credits.
- {fmt_int(stats['buckets']['producers']['covered'])} productions have a producer or presenter credit.
- {fmt_int(stats.get('box_shows', 0))} productions have at least one weekly box-office row.
- {fmt_int(stats['awards'])} award records cover {fmt_int(stats.get('award_shows', 0))} productions.
- 45 production files have no opening date; 47 are marked never opened.

## Principal sources

{sources}.

Every production file lists the sources that contributed fields, and the body
links them. Source terms differ; see docs/SOURCES.md.

## Preferred citation

> Open Broadway Dataset, {SITE_URL}/, accessed {BUILD_DATE}.

BibTeX:

```bibtex
@dataset{{open_broadway_dataset,
  title        = {{Open Broadway Dataset}},
  author       = {{{{Open Broadway Dataset contributors}}}},
  year         = {{2026}},
  url          = {{{SITE_URL}/}},
  note         = {{Every Broadway production since 1927}}
}}
```

## Machine-readable discovery

- Dataset JSON-LD: {SITE_URL}/data/dataset.jsonld
- Site index: {SITE_URL}/sitemap.xml
- Robots policy: {SITE_URL}/robots.txt
- Repository: {REPO_URL}
"""
    (out / "llms-full.txt").write_text(full, encoding="utf-8")


def write_404(out: Path) -> None:
    body = """
<div class="wrap">
  <header class="page-head page-head-404">
    <p class="eyebrow">404 · Not in the record</p>
    <h1>Page not<br>found.</h1>
    <p>The record may have moved, or the link may be wrong. Search the production index, or begin again with the year list.</p>
  </header>
  <p class="notfound-action"><a class="btn" href="index.html">Back to the year index</a></p>
</div>
"""
    (out / "404.html").write_text(
        shell(
            title="Page not found",
            description="Page not found in the Open Broadway Dataset.",
            root="",
            body=body,
            page="404",
            canonical="404.html",
            robots="noindex,follow",
        ),
        encoding="utf-8",
    )


# --------------------------------------------------------------------------- #
# Aggregation
# --------------------------------------------------------------------------- #


def empty_bucket_stats() -> dict[str, dict[str, int]]:
    return {key: {"rows": 0, "covered": 0} for key in BUCKET_KEYS}


def add_to_group(group: dict[str, Any], summary: dict[str, Any], credits: dict[str, list[dict[str, Any]]]) -> None:
    group["shows"] += 1
    for key in BUCKET_KEYS:
        count = len(credits[key])
        group["buckets"][key]["rows"] += count
        if count:
            group["buckets"][key]["covered"] += 1
    if summary["awards"]:
        group["awards"] += 1
    if summary["weeks"]:
        group["box"] += 1
    if summary["wiki"]:
        group["wiki"] += 1
    if summary["plot"]:
        group["plot"] += 1


def new_group(label: str) -> dict[str, Any]:
    return {
        "label": label,
        "shows": 0,
        "buckets": empty_bucket_stats(),
        "awards": 0,
        "box": 0,
        "wiki": 0,
        "plot": 0,
    }


def finalize_group(group: dict[str, Any]) -> dict[str, Any]:
    total = group["shows"]
    for bucket in group["buckets"].values():
        bucket["total"] = total
        bucket["pct"] = pct(bucket["covered"], total)
    return group


def add_person(
    people: dict[str, dict[str, Any]],
    summary: dict[str, Any],
    bucket: str,
    row: dict[str, Any],
) -> None:
    person_id = as_text(row.get("person_id")).strip()
    name = as_text(row.get("performer") or row.get("name")).strip()
    if not person_id or not name:
        return
    record = people.setdefault(
        person_id,
        {
            "names": Counter(),
            "credits": 0,
            "shows": set(),
            "buckets": Counter(),
            "credit_rows": [],
        },
    )
    record["names"][name] += 1
    record["credits"] += 1
    record["shows"].add(summary["slug"])
    record["buckets"][bucket] += 1
    role = as_text(row.get("character") or row.get("role") or row.get("instrument"))
    record["credit_rows"].append(
        {
            "s": summary["slug"],
            "t": summary["title"],
            "y": summary["year"],
            "b": BUCKET_LABELS[bucket],
            "r": role,
        }
    )


def person_shard(person_id: str) -> int:
    digest = hashlib.sha1(person_id.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % SHARDS


def write_people(out: Path, people: dict[str, dict[str, Any]]) -> int:
    index = []
    shards: dict[int, dict[str, Any]] = defaultdict(dict)
    for person_id, record in people.items():
        name = record["names"].most_common(1)[0][0]
        shard = person_shard(person_id)
        top_buckets = [BUCKET_LABELS.get(key, key) for key, _ in record["buckets"].most_common(2)]
        index.append(
            {
                "id": person_id,
                "name": name,
                "credits": record["credits"],
                "shows": len(record["shows"]),
                "role": " · ".join(top_buckets),
                "shard": shard,
                "k": fold(name),
            }
        )
        shards[shard][person_id] = {
            "name": name,
            "credits": sorted(
                record["credit_rows"],
                key=lambda credit: (-(credit["y"] or 0), credit["t"], credit["r"]),
            ),
        }
    index.sort(key=lambda person: (-person["credits"], person["name"]))
    write_json(out / "data" / "people.json", index)
    for shard, records in shards.items():
        write_json(out / "data" / "people" / f"{shard}.json", records)
    return len(index)


def write_search_index(out: Path, summaries: list[dict[str, Any]], venues: dict[str, list[dict[str, Any]]]) -> None:
    """Write the compact index behind the global show / person / venue search."""
    people_path = out / "data" / "people.json"
    people = json.loads(people_path.read_text(encoding="utf-8")) if people_path.exists() else []
    index = {
        "shows": [
            [show["title"], show.get("year"), show["slug"], show.get("kt") or fold(show["title"])]
            for show in summaries
        ],
        "people": [
            [person.get("name") or "", person.get("id") or "", person.get("shows") or 0, person.get("k") or ""]
            for person in people
        ],
        "venues": [
            [name, slugify(name), len(shows), fold(name)]
            for name, shows in sorted(venues.items(), key=lambda item: fold(item[0]))
        ],
    }
    write_json(out / "data" / "search.json", index)


def build_stats(
    totals: dict[str, Any],
    decades: dict[int | None, dict[str, Any]],
    years: dict[int | None, dict[str, Any]],
    source_counts: Counter[str],
    status_counts: Counter[str],
    type_counts: Counter[str],
) -> dict[str, Any]:
    decade_list = [finalize_group(decades[key]) for key in sorted(decades, key=lambda value: (value is None, value or 0))]
    year_list = [finalize_group(years[key]) for key in sorted(years, key=lambda value: (value is None, value or 0))]
    sources = [
        {"id": source_id, "records": count}
        for source_id, count in sorted(source_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return {
        "generated": BUILD_DATE,
        "shows": totals["shows"],
        "credits": totals["credits"],
        "people": totals["people"],
        "venues": 0,
        "awards": totals["awards"],
        "weeks": totals["weeks"],
        "statuses": dict(status_counts),
        "types": dict(type_counts),
        "buckets": {
            key: {
                "covered": totals["buckets"][key]["covered"],
                "rows": totals["buckets"][key]["rows"],
                "total": totals["shows"],
                "pct": pct(totals["buckets"][key]["covered"], totals["shows"]),
            }
            for key in BUCKET_KEYS
        },
        "decades": decade_list,
        "years": year_list,
        "sources": sources,
    }


# --------------------------------------------------------------------------- #
# Main build
# --------------------------------------------------------------------------- #


def build_site(out: Path, *, limit: int | None = None, shards: int = SHARDS) -> dict[str, Any]:
    global SHARDS
    SHARDS = shards
    resolved = out.resolve()
    if resolved == ROOT or resolved == SHOWS_DIR or resolved == SHOWS_DIR.parent:
        raise ValueError(f"refusing to overwrite the project or corpus: {out}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    write_site_assets(out)
    (out / "shows").mkdir()

    totals = {
        "shows": 0,
        "credits": 0,
        "awards": 0,
        "weeks": 0,
        "buckets": empty_bucket_stats(),
    }
    decades: dict[int | None, dict[str, Any]] = {}
    years: dict[int | None, dict[str, Any]] = {}
    by_year: dict[int | None, list[dict[str, Any]]] = defaultdict(list)
    year_cast_people: dict[int | None, set[str]] = defaultdict(set)
    year_award_wins: Counter[int | None] = Counter()
    year_award_nominations: Counter[int | None] = Counter()
    year_tony_wins: Counter[int | None] = Counter()
    source_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    type_counts: Counter[str] = Counter()
    people: dict[str, dict[str, Any]] = {}
    summaries: list[dict[str, Any]] = []

    paths = sorted(SHOWS_DIR.glob("*/*.md"))
    if limit:
        paths = paths[:limit]

    for index, path in enumerate(paths, start=1):
        show = load_show(path)
        summary = summarize_show(show)
        if not summary["slug"]:
            raise ValueError(f"{path}: missing slug")
        credits = show_credits(show)

        totals["shows"] += 1
        totals["awards"] += summary["awards"]
        totals["weeks"] += summary["weeks"]
        for key in BUCKET_KEYS:
            count = len(credits[key])
            totals["buckets"][key]["rows"] += count
            totals["credits"] += count
            if count:
                totals["buckets"][key]["covered"] += 1

        decade_key = summary["decade"]
        year_key = summary["year"]
        if decade_key not in decades:
            label = f"{decade_key}s" if decade_key is not None else "Undated"
            decades[decade_key] = new_group(label)
        if year_key not in years:
            years[year_key] = new_group(str(year_key) if year_key is not None else "Undated")
        add_to_group(decades[decade_key], summary, credits)
        add_to_group(years[year_key], summary, credits)
        by_year[year_key].append(summary)
        for row in credits["cast"]:
            identity = as_text(row.get("person_id")) or f"name:{fold(row.get('performer'))}"
            if identity:
                year_cast_people[year_key].add(identity)
        for award in (row for row in as_list(show.get("awards")) if isinstance(row, dict)):
            result = as_text(award.get("result")).casefold()
            body = award_body_key(award)
            if result == "won":
                year_award_wins[year_key] += 1
                if body in {"tony", "tony-awards", "tonyawards"}:
                    year_tony_wins[year_key] += 1
            elif result:
                year_award_nominations[year_key] += 1

        status_counts[summary["status"] or "unknown"] += 1
        type_counts[summary["type"] or "unknown"] += 1
        for source in as_list(show.get("sources")):
            if isinstance(source, dict) and source.get("id"):
                source_counts[as_text(source["id"])] += 1
        for key in BUCKET_KEYS:
            for row in credits[key]:
                add_person(people, summary, key, row)

        page = render_show_page(show, summary)
        (out / "shows" / f"{summary['slug']}.html").write_text(page, encoding="utf-8")
        summaries.append(summary)

        if index % 500 == 0:
            print(f"  {index:,} / {len(paths):,} production pages", file=sys.stderr)

    totals["people"] = len(people)
    stats = build_stats(totals, decades, years, source_counts, status_counts, type_counts)
    venues = aggregate_venues(summaries)
    stats["venues"] = len(venues)
    stats["box_shows"] = sum(1 for summary in summaries if summary.get("weeks"))
    stats["award_shows"] = sum(1 for summary in summaries if summary.get("awards"))
    for shows in by_year.values():
        shows.sort(key=lambda item: (item.get("opening") or "9999", item["title"]))
    year_entries = build_year_entries(
        by_year,
        year_cast_people,
        year_award_wins,
        year_award_nominations,
        year_tony_wins,
    )
    write_json(out / "data" / "shows.json", summaries)
    write_json(out / "data" / "stats.json", stats)
    write_json(out / "data" / "years.json", year_entries)
    write_json(out / "data" / "dataset.jsonld", dataset_json_ld(stats))
    write_people(out, people)
    write_search_index(out, summaries, venues)

    (out / "years").mkdir()
    for entry in year_entries:
        (out / "years" / f"{entry['slug']}.html").write_text(
            year_page(entry, by_year[entry["year"]]), encoding="utf-8"
        )

    (out / "index.html").write_text(index_page(stats, year_entries), encoding="utf-8")
    (out / "people.html").write_text(people_page(stats), encoding="utf-8")
    (out / "venues.html").write_text(venues_page(venues), encoding="utf-8")
    (out / "venues").mkdir()
    history_notes = venue_history()["notes"]
    for name, shows in venues.items():
        (out / "venues" / f"{slugify(name)}.html").write_text(
            venue_page(name, shows, history_notes.get(name)), encoding="utf-8"
        )
    (out / "coverage.html").write_text(coverage_page(stats), encoding="utf-8")
    (out / "submit.html").write_text(submit_page(), encoding="utf-8")
    (out / "about.html").write_text(about_page(stats), encoding="utf-8")
    write_404(out)
    write_sitemap(out, summaries, venues, year_entries)
    write_llms(out, stats)
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "site", help="output directory (default: site/)")
    parser.add_argument("--limit", type=int, default=None, help="build only the first N productions (testing)")
    parser.add_argument("--shards", type=int, default=SHARDS, help="number of people shards (default: 128)")
    args = parser.parse_args()
    stats = build_site(args.out.resolve(), limit=args.limit, shards=args.shards)
    print(
        f"Built {stats['shows']:,} shows, {stats['people']:,} people, "
        f"{stats['credits']:,} credit rows at {args.out}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
