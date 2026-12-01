from __future__ import annotations

from datetime import date
from pathlib import Path

from broadway_charts.obd import Credit, Person, Show, Theatre
from broadway_charts.playbill_shows import (
    CreditLine,
    Credits,
    ShowEntry,
    apply,
    choose,
    fill,
    parse_person_list,
)


def entry(title="Wicked", year=2003, venue="Gershwin Theatre", close=None):
    return ShowEntry(
        title=title,
        uri="production/wicked",
        open_date=date(year, 10, 30),
        close_date=close,
        preview_date=date(year, 10, 8),
        venue=venue,
        categories=("Musical",),
    )


def show(**overrides):
    values = dict(
        id="7848",
        title="Wicked",
        opening_date=date(2003, 10, 30),
        closing_date=None,
        preview_date=date(2003, 10, 8),
        theatre_id="5035",
        theatre_name="Gershwin Theatre",
        show_type="musical",
        production_type="original",
        revival=False,
        performances=5000,
        intermissions=1,
        run_minutes=165,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
    )
    values.update(overrides)
    return Show(**values)


def test_choose_matches_title_year_and_theatre():
    entries = [entry(year=2003), entry(year=2010, venue="Other")]
    assert choose(show(), entries) is entries[0]
    assert choose(show(opening_date=date(2010, 1, 1)), entries) is entries[1]


def test_choose_accepts_a_single_undated_production():
    local = show(opening_date=None, theatre_name="")
    only = entry(year=2003)
    assert choose(local, [only]) is only


def test_choose_rejects_an_old_revival_that_shares_the_theatre():
    local = show(opening_date=None, theatre_name="Eugene O'Neill Theatre")
    local.box_start = date(2022, 9, 18)
    local.box_end = date(2023, 1, 15)
    old = entry(year=1999, venue="Eugene O'Neill Theatre")
    current = entry(year=2022, venue="Eugene O'Neill Theatre")

    assert choose(local, [old, current]) is current


def test_choose_rejects_a_different_year():
    assert choose(show(), [entry(year=1999, venue="Other")]) is None


def person_list(body: str) -> str:
    return f'<html>{body}</html>'


def cast_block(name: str, roles: str) -> str:
    return f"""
    <ul class="bsp-unstyled-list cast-list">
      <li><a href="https://playbill.com/person/{name.lower().replace(' ', '-')}" title="{name} (Performer)"><img/></a></li>
      <li><a href="https://playbill.com/person/{name.lower().replace(' ', '-')}" title="{name} (Performer)">{name}</a></li>
      <li>{roles}<br></li>
      <li></li>
    </ul>"""


def section(title: str, *blocks: str) -> str:
    return f'<h3 class="bsp-component-title"><a href="#">{title}</a></h3>' + "".join(blocks)


def test_parse_person_list_reads_every_group():
    page = person_list(
        section("Wicked - Cast", cast_block("Idina Menzel", "Elphaba"))
        + section("Wicked - Other Cast Replacements", cast_block("Shoshana Bean", "Elphaba"))
        + section(
            "Wicked - Standbys, Understudies, and Swings",
            cast_block("Eden Espinosa", "Elphaba<br>Nessarose"),
        )
        + section("Wicked - Current Music Credits", cast_block("Stephen Oremus", "Music Director"))
        + section("Wicked - Current Production Credits", cast_block("Winnie Holzman", "Book"))
    )
    credits = parse_person_list(page)
    assert [line.name for line in credits.cast] == ["Idina Menzel"]
    assert credits.cast[0].roles == ("Elphaba",)
    assert [line.name for line in credits.replacements] == ["Shoshana Bean"]
    assert [line.name for line in credits.understudies] == ["Eden Espinosa"]
    assert credits.understudies[0].roles == ("Elphaba", "Nessarose")
    assert credits.music[0].roles == ("Music Director",)
    assert credits.production[0].roles == ("Book",)


def test_fill_adds_cast_understudies_and_new_people():
    local = show(credits=())
    people = {"1": Person(id="1", name="Idina Menzel", url="")}
    credits = Credits(
        cast=(CreditLine("Idina Menzel", "idina", ("Elphaba",)),),
        understudies=(CreditLine("Eden Espinosa", "eden", ("Elphaba",)),),
        production=(CreditLine("Winnie Holzman", "winnie", ("Book",)),),
    )
    new_credits, new_people = fill(local, credits, people)
    assert Credit("1", "Performer", "Elphaba") in new_credits
    understudy = next(c for c in new_credits if c.role == "Understudy/Swing")
    assert understudy.character == "Elphaba"
    ids = {person.id: person.name for person in new_people}
    assert ids["pbp-edenespinosa"] == "Eden Espinosa"
    assert ids["pbp-winnieholzman"] == "Winnie Holzman"


def test_fill_marks_cast_replacements_separately():
    local = show(credits=())
    people = {"1": Person(id="1", name="Idina Menzel", url="")}
    credits = Credits(
        cast=(CreditLine("Idina Menzel", "idina", ("Elphaba",)),),
        replacements=(CreditLine("Shoshana Bean", "shoshana", ("Elphaba",)),),
    )
    new_credits, _ = fill(local, credits, people)
    assert Credit("1", "Performer", "Elphaba") in new_credits
    replacement = next(c for c in new_credits if c.role == "Replacement Performer")
    assert replacement.character == "Elphaba"


def test_fill_does_not_duplicate_an_existing_credit():
    local = show(credits=(Credit("1", "performer", "Elphaba"),))
    people = {"1": Person(id="1", name="Idina Menzel", url="")}
    credits = Credits(cast=(CreditLine("Idina Menzel", "idina", ("Elphaba",)),))
    new_credits, new_people = fill(local, credits, people)
    assert new_credits == []
    assert new_people == []


def test_apply_fills_dates_venue_and_counts():
    local = show(
        opening_date=None,
        preview_date=None,
        theatre_id="",
        theatre_name="",
        performances=None,
    )
    theatres: dict[str, Theatre] = {}
    playbill = entry(close=date(2005, 3, 1))
    playbill.notes = "23 previews and 476 performances"
    assert apply(local, playbill, theatres) is True
    assert local.opening_date == date(2003, 10, 30)
    assert local.closing_date == date(2005, 3, 1)
    assert local.previews == 23
    assert local.performances == 476
    assert local.theatre_name == "Gershwin Theatre"
    assert theatres[local.theatre_id].city == "New York"


def test_apply_ignores_placeholder_or_impossible_closing_dates():
    local = show(opening_date=date(1927, 11, 7))
    playbill = entry(close=date(1928, 1, 1))
    apply(local, playbill, {})
    assert local.closing_date is None

    local = show(opening_date=date(1966, 11, 21))
    playbill = entry(close=date(1966, 11, 1))
    apply(local, playbill, {})
    assert local.closing_date is None


def test_apply_replaces_a_seed_theatre_that_names_a_london_house():
    local = show(theatre_id="9", theatre_name="Winter Garden Theatre")
    theatres = {"9": Theatre(id="9", name="Winter Garden Theatre", city="London", address="", capacity=None)}
    assert apply(local, entry(venue="Winter Garden Theatre"), theatres) is True
    assert local.theatre_id != "9"
    assert theatres[local.theatre_id].city == "New York"


def test_apply_does_not_open_a_never_opened_production():
    local = show(never_opened=True, opening_date=None)
    assert apply(local, entry(), {}) is True
    assert local.opening_date is None
