"""Tests for the static website generator."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "build_site",
    Path(__file__).resolve().parents[1] / "scripts" / "build_site.py",
)
assert SPEC and SPEC.loader
build_site = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_site)


def test_fold_is_accent_and_punctuation_insensitive() -> None:
    assert build_site.fold("Café  Society!") == "cafe society"
    assert build_site.fold("The Pajama Game") == "the pajama game"


def test_limited_build_writes_pages_and_indexes(tmp_path: Path) -> None:
    out = tmp_path / "site"
    stats = build_site.build_site(out, limit=12, shards=4)

    assert stats["shows"] == 12
    assert stats["people"] > 0
    assert stats["credits"] > 0
    assert stats["buckets"]["cast"]["total"] == 12
    assert (out / "index.html").exists()
    assert (out / "people.html").exists()
    assert (out / "coverage.html").exists()
    assert (out / "venues.html").exists()
    assert (out / "submit.html").exists()
    assert (out / ".nojekyll").exists()
    assert (out / "sitemap.xml").exists()
    search = json.loads((out / "data" / "search.json").read_text())
    assert set(search) == {"shows", "people", "venues"}
    assert len(search["shows"]) == 12
    assert len(search["people"]) == stats["people"]
    assert len(search["venues"]) == stats["venues"]
    index_html = (out / "index.html").read_text()
    assert 'id="global-search"' in index_html
    assert "data-search-open" in index_html
    assert (out / "data" / "years.json").exists()
    years = json.loads((out / "data" / "years.json").read_text())
    assert years
    assert years[0]["slug"] == "1927"
    year_html = (out / "years" / "1927.html").read_text()
    assert 'class="stats-strip year-stats"' in year_html
    assert "year-show-row" in year_html
    index_html = (out / "index.html").read_text()
    assert 'id="year-grid"' in index_html
    assert 'class="year-tile"' in index_html
    assert "years/1927.html" in (out / "sitemap.xml").read_text()
    assert "submit.html" in (out / "sitemap.xml").read_text()
    assert "id=\"evidence-form\"" in (out / "submit.html").read_text()
    assert (out / "assets" / "submit.js").exists()
    people_html = (out / "people.html").read_text()
    assert f"site.css?v={build_site.ASSET_VERSION}" in people_html
    assert f"site.js?v={build_site.ASSET_VERSION}" in people_html
    assert f'data-version="{build_site.ASSET_VERSION}"' in people_html

    summaries = json.loads((out / "data" / "shows.json").read_text())
    people = json.loads((out / "data" / "people.json").read_text())
    assert len(summaries) == 12
    assert len({summary["slug"] for summary in summaries}) == 12
    assert len(people) == stats["people"]
    assert all(summary["slug"] for summary in summaries)
    assert all((out / "shows" / f"{summary['slug']}.html").exists() for summary in summaries)
    assert all(summary["venue_names"] for summary in summaries if summary["venue"])
    for venue in {name for summary in summaries for name in summary["venue_names"]}:
        assert (out / "venues" / f"{build_site.slugify(venue)}.html").exists()

    for person in people[:5]:
        shard = json.loads((out / "data" / "people" / f"{person['shard']}.json").read_text())
        assert person["id"] in shard
        credit = shard[person["id"]]["credits"][0]
        assert credit["s"] and credit["t"] and credit["b"] and credit["r"] is not None


def test_undated_year_tile_uses_compact_label_class() -> None:
    html = build_site.year_tile_html(
        {
            "year": None,
            "label": "Undated",
            "slug": "undated",
            "productions": 45,
            "cast_people": 0,
            "award_wins": 0,
        }
    )
    assert "year-number year-number-wide" in html


def test_official_site_metadata_is_summarized_and_linked() -> None:
    show = {
        "id": "313896",
        "title": "Show Boat",
        "_path": Path("data/shows/1927/show-boat-1927.md"),
        "sources": [
            {
                "id": "official-site",
                "fields": ["website"],
                "title": "showboat1927.com",
                "url": "https://showboat1927.com/",
                "archived_url": "https://web.archive.org/web/20200101000000/https://showboat1927.com/",
            }
        ],
    }
    summary = build_site.summarize_show(show)
    assert summary["official"] == {
        "url": "https://showboat1927.com/",
        "label": "showboat1927.com",
        "archived": "https://web.archive.org/web/20200101000000/https://showboat1927.com/",
    }
    link = build_site.official_link_html(summary["official"])
    assert 'href="https://showboat1927.com/"' in link
    assert "archived" in link


def test_venue_aliases_and_run_based_gaps() -> None:
    assert build_site.canonical_venue("Vivian Beaumont Theatre") == "Vivian Beaumont Theater"
    assert build_site.canonical_venue("Majestic Theatre (Broadway)") == "Majestic Theatre"
    assert build_site.canonical_venue("Booth Theatre (Broadway)") == "Booth Theatre"
    shows = [
        {
            "title": "First",
            "status": "closed",
            "venue_runs": [{"name": "Test Theatre", "start": "2000-01-01", "end": "2005-01-01"}],
        },
        {
            "title": "Second",
            "status": "closed",
            "venue_runs": [{"name": "Test Theatre", "start": "2008-01-01", "end": "2010-01-01"}],
        },
    ]
    gaps = build_site.venue_gaps(shows, "Test Theatre")
    assert len(gaps) == 1
    assert gaps[0]["start"] == "2005-01-01"
    assert gaps[0]["end"] == "2008-01-01"


def test_award_body_reads_dataset_field() -> None:
    assert build_site.award_body_key({"award": "tony"}) == "tony"
    assert build_site.award_body_key({"award": "Tony Awards"}) == "tony awards"
    assert build_site.award_body_key({"body": "tony-awards"}) == "tony-awards"
    assert build_site.award_body_key({}) == ""
