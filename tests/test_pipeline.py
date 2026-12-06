from datetime import date

import pytest
import yaml

from broadway_charts import playbill_scan
from broadway_charts.grosses import BoxOffice, Week
from broadway_charts.playbill_synopsis import Synopsis
from broadway_charts.official_sites import OfficialSite, load as load_official_sites
from broadway_charts.obd import (
    Credit,
    GuestAppearance,
    Person,
    Show,
    Theatre,
    dedupe_credits,
    display_name,
)
from broadway_charts.render import file_slug, render_show, slugify
from broadway_charts.roles import department
from broadway_charts.wikipedia import WikiMatch

SCHEMA_KEYS = {
    "schema_version",
    "id",
    "title",
    "slug",
    "aliases",
    "show_type",
    "production_type",
    "is_revival",
    "status",
    "dates",
    "counts",
    "runtime_minutes",
    "venues",
    "people",
    "box_office",
    "wikipedia",
    "synopsis",
    "awards",
    "source_material",
    "adaptations",
    "recordings",
    "flags",
    "gaps",
    "sources",
}


def make_show(**overrides) -> Show:
    defaults = dict(
        id="1",
        title="Show Boat",
        opening_date=date(1927, 12, 27),
        closing_date=date(1929, 5, 4),
        preview_date=None,
        theatre_id="5259",
        theatre_name="National Theatre",
        show_type="Musical",
        production_type="Original",
        revival=False,
        performances=572,
        intermissions=1,
        run_minutes=0,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=(),
    )
    defaults.update(overrides)
    return Show(**defaults)


PEOPLE = {"7": Person(id="7", name="Charles Winninger", url="/people/Charles-Winninger/")}
THEATRES = {
    "5259": Theatre(id="5259", name="National Theatre", city="Washington", address="", capacity=0),
    "1225": Theatre(id="1225", name="Ziegfeld Theatre", city="New York", address="", capacity=0),
}


def front_matter(text: str) -> dict:
    assert text.startswith("---\n")
    _, raw, _body = text.split("---\n", 2)
    return yaml.safe_load(raw)


def test_slugify_strips_punctuation_and_case():
    assert slugify("Kiss Me, Kate!") == "kiss-me-kate"
    assert slugify("  ") == "untitled"


def test_file_slug_adds_opening_year():
    assert file_slug(make_show()) == "show-boat-1927"
    assert file_slug(make_show(opening_date=None)) == "show-boat"


def test_department_classification():
    assert department("performer") == "cast"
    assert department("orchestrator") == "music"
    assert department("violin i") == "orchestra"
    assert department("director (staging)") == "direction"
    assert department("press representative") == "crew"
    assert department("producer") == "production"
    assert department("production stage manager") in {"crew", "production"}
    assert department("swing keyboards") == "understudies"
    assert department("something nobody has seen") == "other"


def test_display_name_prefers_source_capitalisation():
    row = {
        "f_name": "charles",
        "m_name": "",
        "l_name": "winninger",
        "url": "/people/Charles-Winninger/",
        "name_nickname": "",
        "name_suffix": "",
    }
    assert display_name(row) == "Charles Winninger"


def test_front_matter_always_has_the_full_schema():
    data = front_matter(render_show(make_show(), PEOPLE, THEATRES))
    assert set(data) == SCHEMA_KEYS
    assert data["schema_version"] == 4
    assert data["id"] == "bway-1"
    assert data["dates"] == {
        "preview_start": None,
        "opening": "1927-12-27",
        "closing": "1929-05-04",
    }
    assert data["counts"]["performances"] == 572
    assert data["people"]["cast"] == []
    assert data["box_office"]["weekly"] == []
    assert data["wikipedia"]["pageid"] is None
    assert data["synopsis"] == {"text": None, "source": None, "url": None}
    assert data["awards"] == []
    assert data["source_material"] == {"work": None, "author": None}
    assert data["adaptations"] == []
    assert data["recordings"] == []


def test_cast_rows_dedupe_same_person_and_character_across_role_labels():
    show = make_show(credits=(
        Credit(person_id="7", role="Performer", character="Ralph"),
        Credit(person_id="7", role="performer", character="Ralph"),
    ))
    data = front_matter(render_show(show, PEOPLE, THEATRES))
    assert len(data["people"]["cast"]) == 1


def test_dedupe_credits_drops_corrupt_person_and_exact_rows():
    rows = (
        Credit("80", "Performer", "Ralph"),
        Credit("7", "Performer", "Ralph"),
        Credit("7", "Performer", "Ralph"),
    )
    assert dedupe_credits(rows) == (Credit("7", "Performer", "Ralph"),)


def test_guest_appearances_are_a_separate_limited_bucket():
    show = make_show(
        guests=(
            GuestAppearance(
                name="Nathan Lane",
                role="Guest Performer",
                character="Max Bialystock",
                start=date(2024, 6, 12),
                note="One-night-only return to the role",
                source="https://example.com/announcement",
            ),
        )
    )
    text = render_show(show, PEOPLE, THEATRES)
    data = front_matter(text)

    guests = data["people"]["guest_appearances"]
    assert guests == [
        {
            "name": "Nathan Lane",
            "person_id": None,
            "role": "Guest Performer",
            "character": "Max Bialystock",
            "start": "2024-06-12",
            "end": None,
            "note": "One-night-only return to the role",
            "source": "https://example.com/announcement",
        }
    ]
    assert data["people"]["cast"] == []
    assert "## Guest Appearances" in text
    assert "not part of the principal company" in text


def test_guest_appearances_are_explicitly_empty_when_none_are_recorded():
    text = render_show(make_show(), PEOPLE, THEATRES)
    assert "No guest appearances recorded." in text
    assert front_matter(text)["people"]["guest_appearances"] == []


def test_empty_lists_are_unquoted_yaml():
    text = render_show(make_show(), PEOPLE, THEATRES)
    assert "\naliases: []\n" in text
    assert "\nadaptations: []\n" in text
    assert 'aliases: "[]"' not in text


def test_non_new_york_venue_becomes_pre_broadway():
    show = make_show(credits=(Credit(person_id="7", role="performer", character="Cap'n Andy"),))
    text = render_show(show, PEOPLE, THEATRES)
    data = front_matter(text)
    assert data["venues"]["broadway"] == []
    assert data["venues"]["pre_broadway"]["flagged"] is True
    engagement = data["venues"]["pre_broadway"]["engagements"][0]
    assert engagement["name"] == "National Theatre"
    assert engagement["city"] == "Washington"
    assert "non-new-york-venue" in data["flags"]
    assert "theatre-outside-new-york" not in data["flags"]
    assert "| Cap'n Andy | Charles Winninger |" in text
    assert "only a non-New York venue" in text


def test_new_york_venue_is_the_broadway_run():
    show = make_show(theatre_id="1225", theatre_name="Ziegfeld Theatre")
    data = front_matter(render_show(show, PEOPLE, THEATRES))
    assert data["venues"]["broadway"] == [
        {
            "name": "Ziegfeld Theatre",
            "city": "New York",
            "start": "1927-12-27",
            "end": "1929-05-04",
            "note": None,
        }
    ]
    assert data["venues"]["pre_broadway"]["engagements"] == []
    assert "non-new-york-venue" not in data["flags"]


def test_empty_sections_still_render_with_placeholders():
    text = render_show(make_show(theatre_id="1225", theatre_name="Ziegfeld Theatre"), PEOPLE, THEATRES)
    assert "## Cast" in text
    assert "No cast credits recorded." in text
    assert "## Orchestra" in text
    assert "No orchestra credits recorded." in text
    assert "## Box Office" in text
    assert "No weekly grosses recorded." in text
    assert "## Plot" in text
    assert "No plot summary recorded." in text


def test_understudy_credit_clears_the_no_understudies_flag():
    show = make_show(
        theatre_id="1225",
        theatre_name="Ziegfeld Theatre",
        credits=(
            Credit("7", "Performer", "Cap'n Andy"),
            Credit("7", "Understudy", "Cap'n Andy"),
        ),
    )
    data = front_matter(render_show(show, PEOPLE, THEATRES))
    assert len(data["people"]["understudies"]) == 1
    assert "no-understudies" not in data["flags"]
    assert "No understudies, standbys or swings recorded." not in render_show(
        show, PEOPLE, THEATRES
    )


def test_cast_replacements_are_kept_out_of_the_original_cast():
    show = make_show(
        theatre_id="1225",
        theatre_name="Ziegfeld Theatre",
        credits=(
            Credit("7", "Performer", "Cap'n Andy"),
            Credit("7", "Replacement Performer", "Cap'n Andy"),
        ),
    )
    text = render_show(show, PEOPLE, THEATRES)
    data = front_matter(text)
    assert [row["character"] for row in data["people"]["cast"]] == ["Cap'n Andy"]
    assert data["people"]["replacements"][0]["role"] == "Replacement Performer"
    assert "## Cast Replacements" in text


def test_wikipedia_match_is_merged_into_front_matter_and_body():
    wiki = WikiMatch(
        pageid=429885,
        title="Show Boat",
        url="https://en.wikipedia.org/wiki/Show_Boat",
        score=9,
        summary="Show Boat is a musical in two acts.",
        plot="The Cotton Blossom arrives in Natchez.",
        awards="Won several Tony Awards.",
    )
    text = render_show(make_show(theatre_id="1225", theatre_name="Ziegfeld Theatre"), PEOPLE, THEATRES, wiki=wiki)
    data = front_matter(text)
    assert data["wikipedia"]["pageid"] == 429885
    assert data["wikipedia"]["awards_text"] == "Won several Tony Awards."
    assert data["sources"][-1]["id"] == "wikipedia"
    assert "## Summary" in text
    assert "Show Boat is a musical in two acts." in text
    assert "The Cotton Blossom arrives in Natchez." in text
    assert "no-wikipedia-match" not in data["flags"]


def test_box_office_is_merged_into_front_matter_and_body():
    box_office = BoxOffice(
        source="corgis-broadway-weekly",
        weeks=(
            Week(date(2003, 10, 12), 1_200_000, 14_000, 98.0, 8),
            Week(date(2003, 10, 19), 1_100_000, 13_500, 97.0, 8),
        ),
        coverage_end=date(2016, 8, 14),
    )
    text = render_show(make_show(theatre_id="1225", theatre_name="Ziegfeld Theatre"), PEOPLE, THEATRES, box_office=box_office)
    data = front_matter(text)
    assert data["box_office"]["weeks"] == 2
    assert data["box_office"]["total_gross"] == 2_300_000
    assert data["box_office"]["average_ticket"] == 83.64
    assert len(data["box_office"]["weekly"]) == 2
    assert data["box_office"]["weekly"][0]["week"] == "2003-10-12"
    assert "| Reported weeks | 2 |" in text
    assert "box_office.weekly" in text
    assert data["sources"][-1]["id"] == "corgis-broadway-weekly"
    assert "no-box-office" not in data["flags"]


def test_unknown_person_is_marked_not_invented():
    show = make_show(credits=(Credit(person_id="404", role="performer", character="Lead"),))
    text = render_show(show, PEOPLE, THEATRES)
    assert "Unknown (404)" in text


def test_never_opened_status():
    data = front_matter(render_show(make_show(never_opened=True), PEOPLE, THEATRES))
    assert data["status"] == "never-opened"
    assert "never-opened" in data["flags"]


def test_json_schema_matches_the_rendered_front_matter():
    import json
    from pathlib import Path

    schema = json.loads(
        (Path(__file__).resolve().parents[1] / "schema" / "show.schema.json").read_text()
    )
    assert set(schema["properties"]) == SCHEMA_KEYS
    assert set(schema["required"]) == SCHEMA_KEYS


def test_playbill_synopsis_fills_the_plot_when_wikipedia_has_none():
    synopsis = Synopsis(
        text="Two families argue about the future.",
        source="playbill",
        url="https://playbill.com/production/x",
    )
    text = render_show(make_show(), PEOPLE, THEATRES, synopsis=synopsis)
    data = front_matter(text)

    assert data["synopsis"]["text"] == "Two families argue about the future."
    assert data["synopsis"]["url"] == "https://playbill.com/production/x"
    assert "## Plot\n\nTwo families argue" in text
    assert "*Synopsis from [Playbill]" in text
    assert "No Wikipedia article matched, so no summary or plot is recorded." not in text
    assert "- `playbill` — [Playbill production page](https://playbill.com/production/x)" in text

def test_playbill_scan_staff_is_attributed_to_the_archive_item():
    text = render_show(make_show(), PEOPLE, THEATRES, scan="Playbill194300000")
    assert (
        "- `playbill-scan` — [Playbill programme scan](https://archive.org/details/Playbill194300000)"
        in text
    )


def test_playbill_scan_row_from_the_printed_programme_reaches_the_page():
    page = playbill_scan.parse(
        "General Manager ............. Louis A Lotito\n"
        "Master Carpenter .............. Connie Evans\n",
        "Playbill194300000",
    )
    show = make_show()
    credits, new_people = playbill_scan.fill(show, page, dict(PEOPLE))
    show.credits = tuple(credits)
    data = dict(PEOPLE)
    data.update({person.id: person for person in new_people})

    rendered = render_show(show, data, THEATRES, scan="Playbill194300000")
    assert "Connie Evans" in rendered
    assert "Master Carpenter" in rendered


def test_variety_fill_is_attributed_to_the_scanned_issue():
    show = make_show(credits=(Credit(person_id="7", role="Performer", character="Noah"),))
    text = render_show(
        show,
        PEOPLE,
        THEATRES,
        variety=("sim_variety_1954-11-17_196_11", "https://archive.org/details/sim_variety_1954-11-17_196_11"),
    )
    assert (
        "- `variety` — [Variety, 1954-11-17]"
        "(https://archive.org/details/sim_variety_1954-11-17_196_11): "
        "cast from the opening review (Internet Archive scan)." in text
    )


def test_official_site_matches_registry_and_renders_source(tmp_path):
    registry = tmp_path / "registry.json"
    registry.write_text(
        '{"shows": [{"path": "data/shows/1927/show-boat-1927.md",'
        ' "title": "Show Boat", "year": 1927, "official": {'
        ' "url": "https://example.com/showboat", "host": "www.example.com",'
        ' "kind": "production"}, "archive": {"status": "ok",'
        ' "snapshot": "https://web.archive.org/web/20200101000000id_/https://example.com/showboat",'
        ' "fetched": "2026-12-06"}}]}',
        encoding="utf-8",
    )
    index = load_official_sites(registry)
    show = make_show()
    site = index.match(show, "show-boat-1927")

    assert site is not None
    assert site.label == "example.com"
    text = render_show(show, PEOPLE, THEATRES, official=site)
    data = front_matter(text)

    source = next(row for row in data["sources"] if row["id"] == "official-site")
    assert source["fields"] == ["website"]
    assert source["url"] == "https://example.com/showboat"
    assert source["archived_url"].startswith("https://web.archive.org/")
    assert "**Official website:** [example.com](https://example.com/showboat)" in text
    assert "`official-site` — [Official website](https://example.com/showboat)" in text
