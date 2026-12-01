import gzip
from datetime import date
from pathlib import Path

import yaml

from broadway_charts.obd import Credit, Dataset, Person, Show, Theatre
from broadway_charts.render import render_show
from broadway_charts.tony import (
    Award,
    load,
    parse_year,
    sort_awards,
    summary,
    link,
)

PAGE = """
<div class="category" data-length="2">
  <h2 class="category_title">2004 / Actress (Musical)</h2>
  <div class="item award-item award-artist-item show">
    <img src="/img/winner-globe.png" alt="Winner Globe">
    <h3>Idina Menzel</h3>
    <div class="attribute-label">For</div><div class="attribute-name">Wicked</div>
  </div>
  <div class="item award-item award-artist-item show">
    <img src="/img/nominated-globe.png" alt="Nominated Globe">
    <h3>Kristin Chenoweth</h3>
    <div class="attribute-label">For</div><div class="attribute-name">Wicked</div>
  </div>
</div>
<div class="category" data-length="1">
  <h2 class="category_title">2004 / Best Play</h2>
  <div class="item award-item show">
    <img src="/img/winner-globe.png" alt="Winner Globe">
    <h3>Take Me Out</h3>
    <div class="attribute-label">Author</div><div class="attribute-name">Richard Greenberg</div>
  </div>
</div>
<div class="category" data-length="1">
  <h2 class="category_title">2004 / Actor (Play)</h2>
  <div class="item award-item">
    <img src="/img/nominated-globe.png" alt="Nominated Globe">
    <h3>Brian Dennehy, <i>Long Day's Journey into Night</i></h3>
  </div>
</div>
<div class="category" data-length="1">
  <h2 class="category_title">2004 / Best Revival of a Play</h2>
  <div class="item award-item show">
    <img src="/img/winner-globe.png" alt="Winner Globe">
    <h3><i>Take Me Out</i>. Produced by Carole Shorenstein Hays</h3>
  </div>
</div>
<div class="category" data-length="1">
  <h2 class="category_title">2004 / Special Tony Award</h2>
  <div class="item award-item">
    <img src="/img/recipient-globe.png" alt="Recipient Globe">
    <h3>Circle in the Square Theatre</h3>
  </div>
</div>
"""


def make_show(show_id: str, title: str, year: int, credits=()) -> Show:
    return Show(
        id=show_id,
        title=title,
        opening_date=date(year, 10, 30),
        closing_date=date(year + 1, 3, 1),
        preview_date=None,
        theatre_id="1",
        theatre_name="Gershwin Theatre",
        show_type="Musical",
        production_type="Original",
        revival=False,
        performances=500,
        intermissions=1,
        run_minutes=0,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=credits,
    )


def dataset(shows: list[Show], people: dict[str, Person] | None = None) -> Dataset:
    return Dataset(
        shows={show.id: show for show in shows},
        people=people or {},
        theatres={"1": Theatre("1", "Gershwin Theatre", "New York", "", 1933)},
    )


def test_parse_year_reads_every_category_style():
    awards = parse_year(PAGE, 2004)
    assert len(awards) == 6
    assert summary(awards)["wins"] == 3
    assert summary(awards)["honored"] == 1


def test_modern_person_award_keeps_printed_production():
    awards = parse_year(PAGE, 2004)
    menzel = next(award for award in awards if award.recipient == "Idina Menzel")
    assert menzel.category == "Actress (Musical)"
    assert menzel.result == "won"
    assert menzel.recipient_type == "person"
    assert menzel.productions == ("Wicked",)
    assert menzel.url.endswith("/nominees/year/2004/category/any/show/any/")


def test_modern_show_award_carries_author_as_note():
    awards = parse_year(PAGE, 2004)
    play = next(award for award in awards if award.category == "Best Play")
    assert play.result == "won"
    assert play.recipient_type == "show"
    assert play.productions == ("Take Me Out",)
    assert play.note == "Author: Richard Greenberg"


def test_old_person_first_and_show_first_lines():
    awards = parse_year(PAGE, 2004)
    actor = next(award for award in awards if award.recipient == "Brian Dennehy")
    assert actor.recipient_type == "person"
    assert actor.productions == ("Long Day's Journey into Night",)
    revival = next(award for award in awards if award.category == "Best Revival of a Play")
    assert revival.recipient_type == "show"
    assert revival.productions == ("Take Me Out",)
    assert revival.note == "Produced by Carole Shorenstein Hays"


def test_special_award_is_honorary_not_a_show_win():
    awards = parse_year(PAGE, 2004)
    special = next(award for award in awards if award.category == "Special Tony Award")
    assert special.result == "honored"
    assert special.recipient_type == "other"
    assert special.productions == ()


def test_link_attaches_show_and_cast_member():
    menzel = Person(id="48089", name="Idina Menzel", url="/people/Idina-Menzel/")
    show = make_show("7848", "Wicked", 2003, (Credit("48089", "Performer", "Elphaba"),))
    data = dataset([show], {"48089": menzel})
    awards = parse_year(PAGE, 2004)

    by_show = link(awards, data)

    menzel_award = next(award for award in awards if award.recipient == "Idina Menzel")
    assert menzel_award.production_ids == ("7848",)
    assert menzel_award.person_id == "48089"
    assert menzel_award in by_show["7848"]


def test_link_chooses_the_run_inside_the_ceremony_window():
    old = make_show("1", "Wicked", 1997)
    new = make_show("2", "Wicked", 2024)
    data = dataset([old, new])
    award = Award("tony-2025-actress-musical-00", 2025, "Actress (Musical)", "won", "X", "person", ("Wicked",))

    link([award], data)

    assert award.production_ids == ("2",)


def test_link_leaves_unmatched_award_visible_but_unlinked():
    award = Award("tony-2004-best-play-00", 2004, "Best Play", "won", "Unknown Show", "show", ("Unknown Show",))

    by_show = link([award], dataset([make_show("1", "Wicked", 2003)]))

    assert award.production_ids == ()
    assert by_show == {}


def test_load_reports_missing_years(tmp_path: Path):
    with gzip.open(tmp_path / "2004.html.gz", "wt", encoding="utf-8") as handle:
        handle.write(PAGE)

    awards, missing = load(tmp_path, start=2004)

    assert len(awards) == 6
    assert missing == []


def test_load_infers_the_last_cached_year(tmp_path: Path):
    for year in (2003, 2004):
        with gzip.open(tmp_path / f"{year}.html.gz", "wt", encoding="utf-8") as handle:
            handle.write(PAGE)

    awards, missing = load(tmp_path, start=2003)

    assert len(awards) == 12
    assert missing == []


def test_sort_awards_newest_first():
    old = Award("a", 2004, "Z", "won", "A", "person", ("Wicked",))
    new = Award("b", 2024, "A", "won", "B", "person", ("Wicked",))

    assert [award.id for award in sort_awards([old, new])] == ["b", "a"]


def test_awards_reach_the_rendered_file():
    menzel = Person(id="48089", name="Idina Menzel", url="/people/Idina-Menzel/")
    show = make_show("7848", "Wicked", 2003, (Credit("48089", "Performer", "Elphaba"),))
    data = dataset([show], {"48089": menzel})
    awards = parse_year(PAGE, 2004)
    by_show = link(awards, data)

    text = render_show(show, data.people, data.theatres, awards=by_show["7848"])
    front = yaml.safe_load(text.split("---\n")[1])

    assert len(front["awards"]) == 2
    menzel_entry = next(entry for entry in front["awards"] if entry["recipient"] == "Idina Menzel")
    assert menzel_entry["production_ids"] == ["bway-7848"]
    assert menzel_entry["person_id"] == "48089"
    assert "tonyawards" in {source["id"] for source in front["sources"]}
    assert "## Awards" in text
    assert "| 2004 | Actress (Musical) | Idina Menzel | won |" in text
