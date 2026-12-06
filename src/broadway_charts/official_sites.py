"""Official production websites discovered from Playbill and the Wayback Machine."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .obd import Show


def _key(value: str) -> str:
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()
    return re.sub(r"^(the|a|an) ", "", text)


@dataclass(frozen=True)
class OfficialSite:
    title: str
    url: str
    host: str
    kind: str
    archived_url: str | None = None
    retrieved: str | None = None

    @property
    def label(self) -> str:
        return self.host.removeprefix("www.")


@dataclass
class OfficialSiteIndex:
    by_slug: dict[str, OfficialSite]
    by_title_year: dict[tuple[str, int | None], list[OfficialSite]]

    def match(self, show: Show, slug: str) -> OfficialSite | None:
        found = self.by_slug.get(slug)
        if found is not None:
            return found
        rows = self.by_title_year.get((_key(show.title), show.opening_year), [])
        return rows[0] if len(rows) == 1 else None


def _site(row: dict[str, Any]) -> OfficialSite | None:
    official = row.get("official") or {}
    url = official.get("url")
    if not url:
        return None
    archive = row.get("archive") or {}
    archived = archive.get("snapshot") if archive.get("status") == "ok" else None
    retrieved = archive.get("fetched") or str(row.get("generated") or "")[:10] or None
    return OfficialSite(
        title=row.get("title") or "",
        url=url,
        host=official.get("host") or "",
        kind=official.get("kind") or "",
        archived_url=archived,
        retrieved=retrieved,
    )


def load(path: Path) -> OfficialSiteIndex:
    """Read the discovery registry. A missing cache simply disables the source."""
    if not path.is_file():
        return OfficialSiteIndex({}, {})
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = raw.get("shows", []) if isinstance(raw, dict) else raw
    generated = raw.get("generated") if isinstance(raw, dict) else None
    by_slug: dict[str, OfficialSite] = {}
    by_title_year: dict[tuple[str, int | None], list[OfficialSite]] = {}
    for row in rows:
        if generated and not row.get("generated"):
            row = {**row, "generated": generated}
        site = _site(row)
        if site is None:
            continue
        slug = Path(str(row.get("path") or "")).stem
        if slug:
            by_slug[slug] = site
        year = row.get("year")
        year = year if isinstance(year, int) else None
        by_title_year.setdefault((_key(str(row.get("title") or "")), year), []).append(site)
    return OfficialSiteIndex(by_slug, by_title_year)

