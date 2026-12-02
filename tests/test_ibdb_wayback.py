"""Tests for the archived IBDB production-page reader."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from broadway_charts.ibdb_wayback import (
    Page,
    Row,
    canon,
    cast_rows,
    fill,
    load_pages,
    matches,
    parse,
    save_page,
    slug,
    staff_rows,
    understudy_rows,
)
from broadway_charts.obd import Credit, Person, Show

CLASSIC = """
<div class="row active" id="ProductionStuff_1009">
  <div class="col s12"> Theatre Owned / Operated by
    <a href="/broadway-cast-staff/the-shubert-organization-72125">The Shubert Organization</a>
  </div>
  <div class="col s12"> Produced by
    <a href="/broadway-cast-staff/david-merrick-21600">David Merrick</a>
  </div>
  <div class="col s12"> Book by
    <a href="/broadway-cast-staff/n-richard-nash-1">N. Richard Nash</a>; Music by
    <a href="/broadway-cast-staff/harvey-schmidt-2">Harvey Schmidt</a>; Lyrics by
    <a href="/broadway-cast-staff/tom-jones-3">Tom Jones</a>
  </div>
  <div class="col s12"> Directed by
    <a href="/broadway-cast-staff/joseph-anthony-4">Joseph Anthony</a>
  </div>
  <div class="col s12"> Scenic Design by
    <a href="/broadway-cast-staff/oliver-smith-5">Oliver Smith</a>; Costume Design by
    <a href="/broadway-cast-staff/motley-6">Motley</a>
  </div>
  <div class="col s12"> General Manager
    <a href="/broadway-cast-staff/jack-schlissel-7">Jack Schlissel</a>
  </div>
  <div class="col s12"> Assistant Stage Mgr.
    <a href="/broadway-cast-staff/may-muth-8">May Muth</a>
  </div>
  <div class="col s12"> Press Representative
    <a href="/broadway-cast-staff/david-powers-9">David Powers</a>
  </div>
  <div class="col s12"> Assistant to Mr. Merrick
    <a href="/broadway-cast-staff/helen-nickerson-10">Helen Nickerson</a>
  </div>
</div>
<div class="row" id="OpeningNightCast_1009">
  <div class="row mobile-a-align ">
    <div class="col m4 s12">
      <a href="/broadway-cast-staff/stephen-douglass-67366">Stephen Douglass</a>
    </div>
    <div class="col m4 s12"> File <div class="role_status"></div> </div>
    <div class="col m4 s12"> <span class="role_dates"></span> </div>
  </div>
  <div class="row mobile-a-align ">
    <div class="col m4 s12">
      <a href="/broadway-cast-staff/inga-swenson-11">Inga Swenson</a>
    </div>
    <div class="col m4 s12"> Lizzie Curry / Lizzy
      <span class="role_dates">Oct 24, 1963 - Jan 04, 1964</span>
    </div>
    <div class="col m4 s12"> <span class="role_dates"></span> </div>
  </div>
  <div class="row">
    <div class="col s12"> Standby:
      <a href="/broadway-cast-staff/joan-fagan-12">Joan Fagan</a> (Lizzie Curry) and
      <a href="/broadway-cast-staff/seth-riggs-13">Seth Riggs</a> (Bill Starbuck)
    </div>
  </div>
  <div class="row">
    <div class="col s12"> Understudies:
      <a href="/broadway-cast-staff/don-crabtree-14">Don Crabtree</a> (Noah Curry),
      <a href="/broadway-cast-staff/joan-fagan-12">Joan Fagan</a> (Lizzie Curry)
    </div>
  </div>
</div>
<div class="row" id="Replacements_1009"></div>
<div class="row" id="ProductionStuff_1009">
  <div class="col s12"> Produced by
    <a href="/broadway-cast-staff/david-merrick-21600">David Merrick</a>
  </div>
</div>
"""


def show(**overrides) -> Show:
    values = dict(
        id="6412",
        title="110 in the Shade",
        opening_date=date(1963, 10, 24),
        closing_date=None,
        preview_date=None,
        theatre_id="1",
        theatre_name="Broadhurst Theatre",
        show_type="Musical",
        production_type="Original",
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


def test_slug_and_canon():
    assert slug("110 in the Shade") == "110-in-the-shade"
    assert slug("André Charlot's Revue") == "andre-charlots-revue"
    assert canon("Directed by") == "Director"
    assert canon("Produced by") == "Producer"
    assert canon("Book by") == "Book Writer"
    assert canon("Scenic Design by") == "Scenic Designer"
    assert canon("Assistant Stage Mgr.") == "Assistant Stage Manager"
    assert canon("General Manager") == "General Manager"


def test_staff_rows_classify_and_skip_venue_rows():
    rows = staff_rows(CLASSIC)
    roles = {row.role for row in rows}
    assert "Producer" in roles
    assert "Director" in roles
    assert "Book Writer" in roles
    assert "Composer" in roles
    assert "Lyricist" in roles
    assert "Scenic Designer" in roles
    assert "General Manager" in roles
    assert "Assistant Stage Manager" in roles
    assert "Press Representative" in roles
    assert "Theatre Owned / Operated" not in roles
    # Assistants are real staff credits, so they survive as crew.
    assert "Assistant to Mr. Merrick" in roles
    # The block repeats at the bottom of the page; de-duplication keeps one.
    assert [row.name for row in rows if row.role == "Producer"] == ["David Merrick"]


def test_cast_rows_strip_dates_and_understudies_hold_covers():
    cast = cast_rows(CLASSIC)
    assert (("Stephen Douglass", "File")) in {(row.name, row.character) for row in cast}
    inga = next(row for row in cast if row.name == "Inga Swenson")
    assert "1963" not in (inga.character or "")
    assert inga.character == "Lizzie Curry / Lizzy"

    understudies = understudy_rows(CLASSIC)
    names = [row.name for row in understudies]
    assert names == ["Joan Fagan", "Seth Riggs", "Don Crabtree"]
    assert understudies[0].character == "Lizzie Curry"


def test_parse_reads_date_theatre_and_sections():
    body = (
        "<h3>110 in the Shade</h3>"
        '<div id="venues"><div class="row">'
        '<a href="/theatre/broadhurst-theatre-1076">Broadhurst Theatre</a></div></div>'
        "<p>Opening Date: Oct 24, 1963</p>" + CLASSIC
    )
    page = parse(body, "3037", "https://www.ibdb.com/broadway-production/110-in-the-shade-3037")
    assert page.opening == date(1963, 10, 24)
    assert page.theatre == "Broadhurst Theatre"
    assert page.staff and page.cast and page.understudies


def test_matches_rejects_namesake_revival():
    page = Page(
        ibdb_id="1",
        url="",
        opening=date(1927, 9, 17),
        theatre="Royale Theatre",
        staff=(),
        cast=(),
        understudies=(),
    )
    assert not matches(show(opening_date=date(1927, 2, 1), theatre_name="American Theatre"), page)
    assert not matches(show(opening_date=date(1963, 10, 24), theatre_name="Broadhurst Theatre"), page)
    same = Page(
        ibdb_id="2",
        url="",
        opening=date(1963, 10, 24),
        theatre="Broadhurst Theatre",
        staff=(),
        cast=(),
        understudies=(),
    )
    assert matches(show(), same)


def test_matches_accepts_renamed_and_abbreviated_theatres():
    """The seed and IBDB disagree on names for one run, so date decides."""
    page = Page(
        ibdb_id="1",
        url="",
        opening=date(2006, 4, 30),
        theatre="Hilton Theatre",
        staff=(),
        cast=(),
        understudies=(),
    )
    assert matches(
        show(opening_date=date(2006, 4, 30), theatre_name="National Theatre"), page
    )
    abbreviated = Page(
        ibdb_id="2",
        url="",
        opening=date(2013, 8, 15),
        theatre="Circle in the Square Theatre",
        staff=(),
        cast=(),
        understudies=(),
    )
    assert matches(
        show(opening_date=date(2013, 8, 15), theatre_name="Circle in the Square"),
        abbreviated,
    )
    # A namesake that opens a season apart at a renamed venue is still refused.
    assert not matches(
        show(opening_date=date(2010, 10, 7), theatre_name="Cort Theatre"), page
    )


def test_fill_adds_rows_and_creates_people():
    page = Page(
        ibdb_id="3037",
        url="https://example.invalid/page",
        opening=date(1963, 10, 24),
        theatre="Broadhurst Theatre",
        staff=(Row("David Merrick", "Producer"), Row("Jack Schlissel", "General Manager")),
        cast=(Row("Stephen Douglass", "Performer", "File"),),
        understudies=(Row("Joan Fagan", "Understudy/Swing", "Lizzie Curry"),),
    )
    people = {"21600": Person(id="21600", name="David Merrick", url="")}
    credits, new_people = fill(show(), page, people)

    pairs = {(credit.person_id, credit.role) for credit in credits}
    assert ("21600", "Producer") in pairs
    assert ("ibdbp-stephendouglass", "Performer") in pairs
    assert ("ibdbp-joanfagan", "Understudy/Swing") in pairs
    assert {person.name for person in new_people} == {"Stephen Douglass", "Joan Fagan", "Jack Schlissel"}

    applied = {**people, **{person.id: person for person in new_people}}
    again, more_people = fill(
        show(credits=tuple(credits)), page, applied
    )
    assert again == [] and more_people == []


def test_save_and_load_pages_round_trip(tmp_path: Path):
    page = Page(
        ibdb_id="3037",
        url="https://example.invalid/page",
        opening=date(1963, 10, 24),
        theatre="Broadhurst Theatre",
        staff=(Row("David Merrick", "Producer"),),
        cast=(Row("Stephen Douglass", "Performer", "File"),),
        understudies=(),
    )
    save_page(tmp_path, "6412", page)
    save_page(tmp_path, "6413", None)
    loaded = load_pages(tmp_path)
    assert set(loaded) == {"6412"}
    assert loaded["6412"].staff == page.staff and loaded["6412"].cast == page.cast

def test_fill_skips_duplicate_buckets_and_org_staff_lists():
    page = Page(
        ibdb_id="398535",
        url="https://example.invalid/page",
        opening=date(2005, 12, 1),
        theatre="Broadway Theatre",
        staff=(
            Row(
                "The Shubert Organization (Philip J. Smith: Chairman; Robert E. Wankel: President)",
                "Producer",
            ),
        ),
        cast=(Row("Stephen Douglass", "Performer", "Lizzie"),),
        understudies=(Row("Joan Fagan", "Understudy/Swing", None),),
    )
    existing = Show(
        id="3029",
        title="The Color Purple",
        opening_date=date(2005, 12, 1),
        closing_date=None,
        preview_date=None,
        theatre_id="1",
        theatre_name="Broadway Theatre",
        show_type="Musical",
        production_type="Original",
        revival=False,
        performances=None,
        intermissions=None,
        run_minutes=None,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=(
            Credit("stephen", "performer", "Lizzie Curry"),
            Credit("joan", "understudy/swing", "Lizzie Curry"),
        ),
    )
    people = {
        "stephen": Person(id="stephen", name="Stephen Douglass", url=""),
        "joan": Person(id="joan", name="Joan Fagan", url=""),
    }
    credits, new_people = fill(existing, page, people)

    assert [(c.person_id, c.role) for c in credits] == [("ibdbp-theshubertorganization", "Producer")]
    assert [person.name for person in new_people] == ["The Shubert Organization"]
