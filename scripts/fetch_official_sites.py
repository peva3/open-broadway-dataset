#!/usr/bin/env python3
"""Discover official production websites from Playbill and archived pages.

Stage one reads the Playbill production index cached by the generator, fetches
each 1995+ production page, and records the external links printed in its
social block.  The result is a reviewable registry; nothing is added to the
corpus by this script.

Usage:
    python3 scripts/fetch_official_sites.py discover
    python3 scripts/fetch_official_sites.py discover --limit 20 --workers 2
"""

from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SHOWS = ROOT / "data" / "shows"
CACHE = ROOT / "data" / "cache" / "official_sites"
PLAYBILL_ENTRIES = ROOT / "data" / "cache" / "playbill_shows" / "entries.json"
USER_AGENT = "OpenBroadwayDataset/1.0 (+https://github.com/peva3/open-broadway-dataset)"
PLAYBILL = "https://playbill.com/"

SOCIAL_HOSTS = {
    "twitter.com", "x.com", "facebook.com", "instagram.com", "youtube.com",
    "youtu.be", "tiktok.com", "threads.net", "linkedin.com", "pinterest.com",
    "spotify.com", "music.apple.com", "podcasts.apple.com", "snapchat.com",
}
TICKET_HOSTS = {
    "ticketmaster.com", "telecharge.com", "broadway.com", "todaytix.com",
    "stubhub.com", "seatgeek.com", "vividseats.com", "boxoffice.com",
    "broadwayworld.com", "playbill.com", "ibdb.com", "theadvertiser.com",
    "nytimes.com", "amazon.com", "barnesandnoble.com", "merch.com",
}
INSTITUTIONAL = {
    "roundabouttheatre.org", "lct.org", "mtc-nyc.org", "manhattantheatreclub.com",
    "2st.com", "atlantictheater.org", "signaturetheatre.org", "publictheater.org",
    "nytw.org", "vineyardtheatre.org", "playwrightshorizons.org", "mccarter.org",
    "paper Mill.org", "papermill.org", "geffenplayhouse.org", "centertheatregroup.org",
    "shubert.nyc", "theshubert.org", "nederlander.com", "jujamcyn.com",
}
ANCHOR = re.compile(r"<a\b[^>]*>", re.I | re.S)
ATTR = re.compile(r'([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*"([^"]*)"', re.S)


def normalize_url(value: str) -> str:
    value = html.unescape(value.strip())
    if value.startswith("//"):
        value = "https:" + value
    elif not re.match(r"https?://", value, re.I):
        value = "https://" + value
    parsed = urllib.parse.urlsplit(value)
    host = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit(("https", host, path, "", ""))


def host_of(url: str) -> str:
    return urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")


def show_date(value) -> date | None:
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def title_key(value: str) -> str:
    import unicodedata
    value = unicodedata.normalize("NFKD", html.unescape(value)).encode("ascii", "ignore").decode()
    value = re.sub(r"&", " and ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value.lower())
    return " ".join(value.split())


def strip_article(value: str) -> str:
    return re.sub(r"^(the|a|an) ", "", title_key(value))


def show_rows(min_year: int) -> list[dict]:
    rows = []
    for path in sorted(SHOWS.glob("*/*.md")):
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        try:
            meta = yaml.safe_load(re.split(r"^---\s*$", text, maxsplit=2, flags=re.M)[1])
        except yaml.YAMLError:
            continue
        if not isinstance(meta, dict):
            continue
        opening = show_date((meta.get("dates") or {}).get("opening"))
        if not opening or opening.year < min_year:
            continue
        venues = meta.get("venues") or {}
        broadway = venues.get("broadway") or []
        rows.append({
            "show_id": str(meta.get("id") or path.stem),
            "slug": path.stem,
            "title": str(meta.get("title") or ""),
            "year": opening.year,
            "opening": opening.isoformat(),
            "venue": str((broadway[0] or {}).get("name") or "") if broadway else "",
            "path": str(path.relative_to(ROOT)),
        })
    return rows


def load_playbill() -> dict[str, dict]:
    if not PLAYBILL_ENTRIES.is_file():
        return {}
    return json.loads(PLAYBILL_ENTRIES.read_text())


def match_entry(show: dict, entries: dict[str, dict], by_title: dict[str, list[dict]]) -> dict | None:
    raw_id = show["show_id"]
    candidates = [raw_id]
    if "-" in raw_id:
        candidates.append(raw_id.rsplit("-", 1)[-1])
    for key in candidates:
        if key in entries:
            return entries[key]
    key = strip_article(show["title"])
    options = by_title.get(key, [])
    if not options:
        key2 = title_key(show["title"])
        options = by_title.get(key2, [])
    year = show["year"]
    ranked = []
    for row in options:
        opened = show_date(row.get("openDate"))
        delta = abs(opened.year - year) if opened else 99
        if delta <= 1:
            ranked.append((delta, row))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0])
    return ranked[0][1]


def cache_path(show_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", show_id)
    return CACHE / "playbill" / f"{safe}.html.gz"


def fetch_playbill(show: dict, entry: dict, retries: int = 3) -> str:
    path = cache_path(show["show_id"])
    if path.is_file():
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return handle.read()
    url = urllib.parse.urljoin(PLAYBILL, entry["uri"])
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"})
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                page = response.read().decode("utf-8", "replace")
            path.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write(page)
            return page
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last = error
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Playbill fetch failed for {url}: {last}")


def social_links(page: str) -> list[dict]:
    start = page.find('class="bsp-bio-social-links"')
    if start < 0:
        return []
    block = page[start:start + 12000]
    links = []
    for tag in ANCHOR.findall(block):
        attrs = {name.lower(): value for name, value in ATTR.findall(tag)}
        classes = attrs.get("class", "").split()
        if "bsp-bio-social-link" not in classes or not attrs.get("href"):
            continue
        links.append({"url": normalize_url(attrs["href"]), "title": attrs.get("title", "")})
    return links


def classify(link: dict, show: dict) -> dict:
    host = host_of(link["url"])
    label = link.get("title") or host
    if host in SOCIAL_HOSTS or any(host.endswith("." + item) for item in SOCIAL_HOSTS):
        kind = "social"
    elif host in TICKET_HOSTS or any(host.endswith("." + item) for item in TICKET_HOSTS):
        kind = "ticketing"
    elif host in INSTITUTIONAL:
        kind = "institutional"
    else:
        kind = "production"
    return {**link, "host": host, "label": label, "kind": kind}


def archive_path(show_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", show_id)
    return CACHE / "wayback" / f"{safe}.json.gz"


def fetch_url(url: str, retries: int = 4, timeout: int = 45) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"})
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read()
            return data.decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError, OSError, urllib.error.HTTPError) as error:
            last = error
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(str(last))


def cdx_snapshots(url: str, year: int, limit: int = 40) -> list[dict]:
    query = urllib.parse.urlencode({
        "url": url,
        "output": "json",
        "filter": "statuscode:200",
        "filter": "mimetype:text/html",
        "collapse": "digest",
        "fl": "timestamp,original",
        "from": str(year - 1),
        "to": str(year + 2),
        "limit": str(limit),
    })
    raw = fetch_url("http://web.archive.org/cdx/search/cdx?" + query)
    rows = json.loads(raw)
    return [{"timestamp": row[0], "url": row[1]} for row in rows[1:]] if rows else []


def meta_content(page: str, *names: str) -> str:
    for name in names:
        pattern = rf'<meta[^>]+(?:property|name)=["\']{re.escape(name)}["\'][^>]+content=["\']([^"\']*)'
        match = re.search(pattern, page, re.I | re.S)
        if match:
            return html.unescape(match.group(1)).strip()
    return ""


def archive_record(row: dict) -> dict:
    """Find a 200 snapshot near the opening and retain its page metadata."""
    show_id = row["show_id"]
    path = archive_path(show_id)
    if path.is_file():
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    official = row.get("official") or {}
    url = official.get("url")
    year = int(row["year"])
    record = {"status": "no-official", "url": url, "timestamp": None, "snapshot": None,
              "title": "", "description": "", "fetched": date.today().isoformat()}
    if not url:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            json.dump(record, handle)
        return record
    try:
        snapshots = cdx_snapshots(url, year)
        if snapshots:
            target = date(year, 6, 1).toordinal()
            def distance(item):
                stamp = item["timestamp"]
                try:
                    return abs(date(int(stamp[:4]), int(stamp[4:6]), int(stamp[6:8])).toordinal() - target)
                except ValueError:
                    return 99999
            chosen = min(snapshots, key=distance)
            page = fetch_url(f"https://web.archive.org/web/{chosen['timestamp']}id_/{chosen['url']}")
            title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
            record.update({
                "status": "ok",
                "timestamp": chosen["timestamp"],
                "snapshot": f"https://web.archive.org/web/{chosen['timestamp']}/{chosen['url']}",
                "title": html.unescape(title.group(1)).strip()[:300] if title else "",
                "description": meta_content(page, "og:description", "description")[:600],
            })
        else:
            record["status"] = "no-snapshot"
    except Exception as error:  # registry keeps the failure rather than dropping the show
        record["status"] = "error"
        record["error"] = str(error)[:200]
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(record, handle)
    return record


def archives(workers: int, limit: int | None = None, max_year: int | None = None) -> dict:
    registry_path = CACHE / "registry.json"
    output = json.loads(registry_path.read_text())
    rows = output["shows"]
    for row in rows:
        cached = archive_path(row["show_id"])
        if cached.is_file():
            with gzip.open(cached, "rt", encoding="utf-8") as handle:
                row["archive"] = json.load(handle)
    todo = [row for row in rows if (row.get("official") or {}).get("url")]
    if max_year is not None:
        todo = [row for row in todo if int(row["year"]) <= max_year]
    todo.sort(key=lambda row: (int(row["year"]), row["title"]))
    if limit:
        todo = todo[:limit]
    def work(row):
        return row["show_id"], archive_record(row)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for index, (show_id, record) in enumerate(pool.map(work, todo), 1):
            for row in rows:
                if row["show_id"] == show_id:
                    row["archive"] = record
                    break
            if index % 25 == 0 or index == len(todo):
                ok = sum(1 for row in rows if (row.get("archive") or {}).get("status") == "ok")
                print(f"  {index:,}/{len(todo):,} archived, {ok:,} snapshots", file=sys.stderr)
    output["version"] = 2
    output["archived"] = date.today().isoformat()
    registry_path.write_text(json.dumps(output, ensure_ascii=False, indent=2))
    print(f"Updated {registry_path}", file=sys.stderr)
    return output


def discovery(limit: int | None, workers: int, min_year: int) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    entries = load_playbill()
    by_title: dict[str, list[dict]] = {}
    for row in entries.values():
        by_title.setdefault(strip_article(row.get("title", "")), []).append(row)
    shows = show_rows(min_year)
    if limit:
        shows = shows[:limit]
    print(f"{len(shows):,} productions opening {min_year}+", file=sys.stderr)

    registry = []
    todo = []
    for show in shows:
        entry = match_entry(show, entries, by_title)
        if not entry:
            registry.append({**show, "playbill": None, "links": [], "official": None, "note": "no Playbill match"})
            continue
        todo.append((show, entry))

    def work(item):
        show, entry = item
        try:
            page = fetch_playbill(show, entry)
            links = [classify(link, show) for link in social_links(page)]
            official = [link for link in links if link["kind"] in {"production", "institutional"}]
            official.sort(key=lambda link: (link["kind"] != "production", len(link["host"])))
            return {
                **show,
                "playbill": urllib.parse.urljoin(PLAYBILL, entry["uri"]),
                "playbill_open": entry.get("openDate"),
                "playbill_title": entry.get("title"),
                "links": links,
                "official": official[0] if official else None,
                "note": "",
            }
        except Exception as error:  # keep the registry complete; errors are reported
            return {**show, "playbill": urllib.parse.urljoin(PLAYBILL, entry["uri"]), "links": [],
                    "official": None, "note": str(error)[:300]}

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for index, row in enumerate(pool.map(work, todo), 1):
            registry.append(row)
            if index % 50 == 0 or index == len(todo):
                found = sum(1 for item in registry if item.get("official"))
                print(f"  {index:,}/{len(todo):,} pages, {found:,} official links", file=sys.stderr)

    registry.sort(key=lambda item: (item["year"], item["title"]), reverse=True)
    output = {
        "version": 1,
        "generated": date.today().isoformat(),
        "min_year": min_year,
        "shows": registry,
    }
    (CACHE / "registry.json").write_text(json.dumps(output, ensure_ascii=False, indent=2))
    found = sum(1 for item in registry if item.get("official"))
    print(f"Wrote {CACHE / 'registry.json'}: {found:,}/{len(registry):,} with an official link", file=sys.stderr)
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    discover = sub.add_parser("discover", help="fetch Playbill pages and record official links")
    discover.add_argument("--limit", type=int, default=None)
    discover.add_argument("--workers", type=int, default=4)
    discover.add_argument("--min-year", type=int, default=1995)
    archive = sub.add_parser("archive", help="record Wayback snapshots for discovered official sites")
    archive.add_argument("--workers", type=int, default=2)
    archive.add_argument("--limit", type=int, default=None)
    archive.add_argument("--max-year", type=int, default=None, help="archive only sites for productions opening through this year")
    args = parser.parse_args()
    if args.command == "discover":
        discovery(args.limit, args.workers, args.min_year)
    elif args.command == "archive":
        archives(args.workers, args.limit, args.max_year)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
