from datetime import date, timedelta
from pathlib import Path

from broadway_charts.discover import (
    _kind_from_match,
    _runs,
    build,
    candidates,
    merge_cancelled,
    normalise,
    opening_from_text,
)
from broadway_charts.obd import Dataset, Show, Theatre
from broadway_charts.playbill import WeekReport, WeeklyShow, write_cache
from broadway_charts.wikipedia import WikiMatch


def entry(
    show: str,
    theatre: str = "Booth Theatre",
    gross: int = 500_000,
    performances: int = 8,
) -> WeeklyShow:
    return WeeklyShow(
        show=show,
        theatre=theatre,
        gross=gross,
        potential_gross=None,
        average_ticket=90.0,
        top_ticket=None,
        attendance=5_000,
        seats_in_theatre=800,
        performances=performances,
        previews=0,
        capacity_pct=90.0,
    )


def make_show(**overrides) -> Show:
    defaults = dict(
        id="1",
        title="Show Boat",
        opening_date=date(1927, 12, 27),
        closing_date=date(1929, 5, 4),
        preview_date=None,
        theatre_id="1225",
        theatre_name="Ziegfeld Theatre",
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


def dataset(*shows: Show, theatres: dict[str, Theatre] | None = None) -> Dataset:
    return Dataset(
        shows={show.id: show for show in shows},
        people={},
        theatres=theatres or {},
    )


def write_weeks(cache: Path, rows: list[tuple[date, list[WeeklyShow]]]) -> Path:
    cache.mkdir(parents=True, exist_ok=True)
    for week, shows in rows:
        write_cache(cache, WeekReport(week=week, shows=shows))
    return cache


def test_normalise_strips_punctuation():
    assert normalise("Moulin Rouge! The Musical") == "moulinrougethemusical"


def test_candidates_finds_new_runs_and_revivals(tmp_path):
    cache = write_weeks(
        tmp_path / "cache",
        [
            (date(2022, 11, 13), [entry("Kimberly Akimbo"), entry("Show Boat")]),
            (date(2022, 11, 20), [entry("Kimberly Akimbo"), entry("Show Boat")]),
        ],
    )
    found = candidates(dataset(make_show()), cache)
    by_title = {candidate.title: candidate for candidate in found}
    assert set(by_title) == {"Kimberly Akimbo", "Show Boat"}
    assert by_title["Kimberly Akimbo"].revival is False
    assert by_title["Show Boat"].revival is True
    assert by_title["Kimberly Akimbo"].theatre == "Booth Theatre"
    assert by_title["Kimberly Akimbo"].weeks == 2
    assert by_title["Kimberly Akimbo"].performances == 16
    assert by_title["Kimberly Akimbo"].first_week == date(2022, 11, 13)


def test_candidates_skips_a_run_that_overlaps_a_known_production(tmp_path):
    running = make_show(
        id="2",
        title="Chicago",
        opening_date=date(1996, 11, 14),
        closing_date=None,
    )
    cache = write_weeks(tmp_path / "cache", [(date(2022, 11, 13), [entry("Chicago")])])
    assert candidates(dataset(running), cache) == []


def test_candidates_skips_variants_of_running_titles(tmp_path):
    known = make_show(
        title="Moulin Rouge!",
        opening_date=date(2019, 7, 25),
        closing_date=None,
    )
    cache = write_weeks(
        tmp_path / "cache",
        [(date(2022, 11, 13), [entry("Moulin Rouge! The Musical")])],
    )
    assert candidates(dataset(known), cache) == []


def test_candidates_keeps_a_new_show_whose_title_contains_an_old_one(tmp_path):
    old = make_show(
        title="The Outsider",
        opening_date=date(1928, 10, 1),
        closing_date=date(1928, 12, 1),
    )
    cache = write_weeks(tmp_path / "cache", [(date(2024, 3, 17), [entry("The Outsiders")])])

    found = candidates(dataset(old), cache)

    assert [candidate.title for candidate in found] == ["The Outsiders"]


def test_candidates_keeps_a_new_show_when_the_old_one_has_no_closing_date(tmp_path):
    old = make_show(
        title="The Outsider",
        opening_date=date(1928, 10, 1),
        closing_date=None,
    )
    cache = write_weeks(tmp_path / "cache", [(date(2024, 3, 17), [entry("The Outsiders")])])

    found = candidates(dataset(old), cache)

    assert [candidate.title for candidate in found] == ["The Outsiders"]


def test_candidates_ignores_a_never_opened_seed_record(tmp_path):
    cancelled = make_show(
        title="Six",
        opening_date=None,
        closing_date=None,
        never_opened=True,
    )
    cache = write_weeks(tmp_path / "cache", [(date(2021, 10, 3), [entry("SIX")])])

    found = candidates(dataset(cancelled), cache)

    assert [candidate.title for candidate in found] == ["SIX"]


def test_merge_cancelled_folds_the_later_run_into_the_seed_record():
    seed = make_show(
        id="333248",
        title="SIX",
        opening_date=None,
        closing_date=None,
        never_opened=True,
    )
    later = make_show(
        id="pb-six-2021-10-03",
        title="SIX",
        opening_date=date(2021, 10, 3),
        closing_date=None,
        never_opened=False,
        theatre_name="Brooks Atkinson Theatre",
    )
    data = dataset(seed)
    discovered = {later.id: later}

    assert merge_cancelled(data, discovered) == 1
    assert discovered == {}
    assert data.shows["333248"].never_opened is False
    assert data.shows["333248"].opening_date == date(2021, 10, 3)
    assert data.shows["333248"].theatre_name == "Brooks Atkinson Theatre"


def test_merge_cancelled_folds_a_returning_run_into_the_closed_seed_record():
    seed = make_show(
        id="332123",
        title="Beetlejuice",
        opening_date=date(2019, 4, 25),
        closing_date=date(2020, 3, 11),
        never_opened=False,
    )
    returning = make_show(
        id="pb-beetlejuice-2022-04-10",
        title="Beetlejuice",
        opening_date=date(2019, 4, 25),
        closing_date=date(2023, 1, 8),
        never_opened=False,
        box_start=date(2022, 4, 10),
    )
    returning.returning = True
    data = dataset(seed)
    discovered = {returning.id: returning}

    assert merge_cancelled(data, discovered) == 1
    assert discovered == {}
    assert data.shows["332123"].opening_date == date(2019, 4, 25)
    assert data.shows["332123"].closing_date == date(2023, 1, 8)


def test_merge_cancelled_accepts_an_expanded_title():
    seed = make_show(
        id="333248", title="SIX", opening_date=None, closing_date=None, never_opened=True
    )
    later = make_show(
        id="pb-six-2021-09-19",
        title="SIX: The Musical",
        opening_date=date(2021, 10, 3),
        closing_date=None,
        never_opened=False,
    )
    discovered = {later.id: later}

    assert merge_cancelled(dataset(seed), discovered) == 1
    assert discovered == {}


def test_candidates_separates_runs_of_the_same_title(tmp_path):
    cache = write_weeks(
        tmp_path / "cache",
        [
            (date(2019, 3, 3), [entry("Ain't Too Proud")]),
            (date(2023, 3, 5), [entry("Ain't Too Proud")]),
        ],
    )
    found = candidates(dataset(), cache, since=date(2019, 1, 1))
    assert [candidate.first_week for candidate in found] == [
        date(2019, 3, 3),
        date(2023, 3, 5),
    ]


def test_a_recently_closed_title_is_a_return_engagement(tmp_path):
    recent = make_show(
        id="3", title="Waitress", opening_date=date(2016, 4, 24), closing_date=date(2020, 3, 11)
    )
    cache = write_weeks(tmp_path / "cache", [(date(2021, 9, 5), [entry("Waitress")])])
    found = candidates(dataset(recent), cache)
    assert len(found) == 1
    assert found[0].returning is True
    assert found[0].revival is False
    shows, _ = build(dataset(recent), cache, resolve_wikipedia=False)
    assert next(iter(shows.values())).production_type == "return engagement"


def test_runs_split_after_a_long_gap():
    first = entry("Company")
    second = entry("Company")
    runs = _runs([(date(2020, 1, 5), first), (date(2022, 1, 9), second)])
    assert len(runs) == 2


def test_opening_from_text_accepts_a_date_near_the_first_week():
    text = (
        "Kimberly Akimbo is a musical with music by Jeanine Tesori. "
        "It premiered on Broadway at the Booth Theatre on November 10, 2022."
    )
    assert opening_from_text(text, date(2022, 11, 13)) == date(2022, 11, 10)


def test_opening_from_text_rejects_distant_dates_and_missing_context():
    distant = "It premiered on Broadway on November 10, 2002. The show is a musical."
    assert opening_from_text(distant, date(2022, 11, 13)) is None
    unrelated = "The theatre opened on November 10, 2022."
    assert opening_from_text(unrelated, date(2022, 11, 13)) is None


def test_build_marks_closed_and_open_runs(tmp_path):
    cache = write_weeks(
        tmp_path / "cache",
        [
            (date(2022, 11, 13), [entry("Kimberly Akimbo"), entry("POTUS")]),
            (date.today() - timedelta(days=7), [entry("Recent Show")]),
        ],
    )
    theatre = Theatre(id="9", name="Booth Theatre", city="New York", address="", capacity=800)
    shows, added = build(
        dataset(theatres={"9": theatre}), cache, resolve_wikipedia=False
    )
    closed = next(show for show in shows.values() if show.title == "Kimberly Akimbo")
    running = next(show for show in shows.values() if show.title == "Recent Show")
    assert closed.closing_date == date(2022, 11, 13)
    assert running.closing_date is None
    assert closed.discovered is True
    assert closed.theatre_id == "9"
    assert closed.box_start == date(2022, 11, 13)
    assert closed.box_end == date(2022, 11, 13)
    assert added == {}


def test_build_adds_a_theatre_for_an_unknown_house(tmp_path):
    cache = write_weeks(tmp_path / "cache", [(date(2022, 11, 13), [entry("Kimberly Akimbo", "New Amsterdam Theatre")])])
    shows, added = build(dataset(), cache, resolve_wikipedia=False)
    show = next(iter(shows.values()))
    assert show.theatre_name == "New Amsterdam Theatre"
    assert show.theatre_id.startswith("pb-theatre-")
    assert added[show.theatre_id].city == "New York"


def test_kind_from_match_uses_title_and_summary():
    musical = WikiMatch(1, "Company (musical)", "u", 10, "A musical.")
    play = WikiMatch(2, "Doubt", "u", 10, "A play by John Patrick Shanley.")
    assert _kind_from_match(musical) == "musical"
    assert _kind_from_match(play) == "play"
    assert _kind_from_match(WikiMatch(3, "Something", "u", 10, "A stage work.")) == ""
