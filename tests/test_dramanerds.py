from __future__ import annotations

import gzip
import json
from datetime import date
from pathlib import Path

from broadway_charts.dramanerds import apply, bucket, choose, load
from broadway_charts.obd import Person, Show, Theatre


def write(cache: Path, works: list[dict], productions: list[dict]) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    with gzip.open(cache / "works-1-of-1.ndjson.gz", "wt") as handle:
        for row in works:
            handle.write(json.dumps(row) + "\n")
    with gzip.open(cache / "productions-1-of-1.ndjson.gz", "wt") as handle:
        for row in productions:
            handle.write(json.dumps(row) + "\n")


def theatre() -> dict[str, Theatre]:
    return {
        "1225": Theatre("1225", "Ziegfeld Theatre", "New York", "", 1600),
        "5259": Theatre("5259", "National Theatre", "Washington", "", None),
    }


def show(**overrides) -> Show:
    values = dict(
        id="7129",
        title="Show Boat",
        opening_date=None,
        closing_date=None,
        preview_date=None,
        theatre_id="5259",
        theatre_name="National Theatre",
        show_type="musical",
        production_type="original",
        revival=False,
        performances=None,
        intermissions=None,
        run_minutes=None,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
    )
    values.update(overrides)
    return Show(**values)


def test_load_reads_broadway_productions_only(tmp_path):
    write(
        tmp_path,
        [{"id": "show-boat", "title": "Show Boat"}],
        [
            {
                "market": "broadway",
                "workRef": "show-boat",
                "openingDate": "1927-12-27",
                "closingDate": "1929-05-04",
                "performances": 572,
                "venueName": "Ziegfeld Theatre",
                "cast": [{"name": "Norma Terris"}],
            },
            {"market": "west-end", "workRef": "show-boat", "openingDate": "1928-01-01"},
        ],
    )
    productions = load(tmp_path)
    assert len(productions) == 1
    assert productions[0].performances == 572
    assert productions[0].cast == ("Norma Terris",)


def test_choose_matches_title_and_year(tmp_path):
    productions = [
        type("P", (), {"title": "Show Boat", "opening": date(1927, 12, 27), "venue": "Ziegfeld Theatre"}),
        type("P", (), {"title": "Show Boat", "opening": date(1994, 10, 2), "venue": "Gershwin Theatre"}),
    ]
    local = show(opening_date=date(1927, 12, 27))
    assert choose(local, bucket(productions)["showboat"]).opening == date(1927, 12, 27)


def test_apply_fills_facts_and_corrects_a_non_new_york_venue(tmp_path):
    write(
        tmp_path,
        [{"id": "show-boat", "title": "Show Boat"}],
        [
            {
                "market": "broadway",
                "workRef": "show-boat",
                "openingDate": "1927-12-27",
                "closingDate": "1929-05-04",
                "performances": 572,
                "previews": 3,
                "venueName": "Ziegfeld Theatre",
                "cast": [{"name": "Norma Terris"}, {"name": "Charles Winninger"}],
            }
        ],
    )
    local = show()
    people = {"7": Person("7", "Charles Winninger", "")}
    theatres = theatre()
    changed, new_people, new_theatres = apply(local, load(tmp_path)[0], people, theatres)
    assert changed is True
    assert local.opening_date == date(1927, 12, 27)
    assert local.closing_date == date(1929, 5, 4)
    assert local.performances == 572
    assert local.previews == 3
    assert local.theatre_id == "1225"
    assert local.theatre_name == "Ziegfeld Theatre"
    assert new_theatres == []
    assert [person.name for person in new_people] == ["Norma Terris"]
    cast = [credit for credit in local.credits if credit.role == "Performer"]
    assert {credit.person_id for credit in cast} == {"7", "pbd-normaterris"}


def test_apply_does_not_add_cast_when_the_show_already_has_one():
    from broadway_charts.obd import Credit

    local = show(credits=(Credit("7", "Performer", "Cap'n Andy"),))
    production = type(
        "P",
        (),
        {
            "title": "Show Boat",
            "opening": date(1927, 12, 27),
            "closing": None,
            "previews": None,
            "performances": None,
            "venue": "Ziegfeld Theatre",
            "cast": ("Norma Terris",),
        },
    )()
    changed, new_people, _ = apply(local, production, {}, theatre())
    assert changed is True  # the theatre was corrected
    assert new_people == []
    assert len(local.credits) == 1
