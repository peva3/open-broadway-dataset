import csv
from datetime import date
from pathlib import Path

import pytest

from broadway_charts.grosses import (
    BoxOffice,
    GrossDataset,
    Week,
    load_corgis,
    match,
    merge,
    normalise_title,
)
from broadway_charts.obd import Show

HEADERS = [
    "Date.Day",
    "Date.Full",
    "Date.Month",
    "Date.Year",
    "Show.Name",
    "Show.Theatre",
    "Show.Type",
    "Statistics.Attendance",
    "Statistics.Capacity",
    "Statistics.Gross",
    "Statistics.Gross Potential",
    "Statistics.Performances",
]


def write_csv(path: Path, rows: list[tuple[str, str, int, int, int]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADERS)
        for full_date, name, gross, attendance, performances in rows:
            writer.writerow(
                ["", full_date, "", full_date[-4:], name, "Broadway", "Musical",
                 attendance, 90, gross, 0, performances]
            )
    return path


def make_show(**overrides) -> Show:
    defaults = dict(
        id="1",
        title="Chicago",
        opening_date=date(1996, 11, 14),
        closing_date=date(1997, 2, 28),
        preview_date=None,
        theatre_id="",
        theatre_name="",
        show_type="Musical",
        production_type="Revival",
        revival=True,
        performances=100,
        intermissions=1,
        run_minutes=0,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=(),
    )
    defaults.update(overrides)
    return Show(**defaults)


def test_normalise_title_strips_leading_article_and_punctuation():
    assert normalise_title("The Phantom of the Opera") == "phantomoftheopera"
    assert normalise_title("  Mamma Mia! ") == "mammamia"
    assert normalise_title("The") == "the"


def test_load_corgis_groups_rows_and_skips_bad_dates(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("1/5/1997", "Chicago", 100_000, 2_000, 8),
            ("1/12/1997", "Chicago", 110_000, 2_100, 8),
            ("not-a-date", "Chicago", 999_999, 9_999, 8),
            ("1/5/1997", "Rent", 200_000, 3_000, 8),
        ],
    )
    dataset = load_corgis(path)
    assert len(dataset.by_title["chicago"]) == 2
    assert len(dataset.by_title["rent"]) == 1
    assert dataset.coverage_start == date(1997, 1, 5)
    assert dataset.coverage_end == date(1997, 1, 12)


def test_load_corgis_rejects_an_empty_table(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text(",".join(HEADERS) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_corgis(path)


def test_match_separates_revivals_by_run_dates(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("1/5/1997", "Chicago", 100_000, 2_000, 8),
            ("1/12/1997", "Chicago", 110_000, 2_100, 8),
            ("1/5/2003", "Chicago", 300_000, 4_000, 8),
            ("1/12/2003", "Chicago", 310_000, 4_100, 8),
        ],
    )
    dataset = load_corgis(path)

    original = match(make_show(), dataset)
    revival = match(make_show(id="2", opening_date=date(2003, 1, 1), closing_date=None), dataset)

    assert original is not None and revival is not None
    assert [week.week for week in original.weeks] == [date(1997, 1, 5), date(1997, 1, 12)]
    assert [week.week for week in revival.weeks] == [date(2003, 1, 5), date(2003, 1, 12)]


def test_match_respects_the_closing_date(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("1/5/1997", "Chicago", 100_000, 2_000, 8),
            ("1/12/1997", "Chicago", 110_000, 2_100, 8),
            ("4/1/1997", "Chicago", 120_000, 2_200, 8),
        ],
    )
    dataset = load_corgis(path)
    box_office = match(make_show(closing_date=date(1997, 1, 15)), dataset)
    assert box_office is not None
    assert [week.week for week in box_office.weeks] == [date(1997, 1, 5), date(1997, 1, 12)]


def test_discovered_window_ignores_an_earlier_run_of_the_same_title(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("6/7/1987", "Cabaret", 200_000, 5_000, 8),
            ("4/7/2024", "Cabaret", 900_000, 8_000, 8),
            ("4/14/2024", "Cabaret", 910_000, 8_100, 8),
        ],
    )
    dataset = load_corgis(path)
    box_office = match(
        make_show(
            title="Cabaret",
            opening_date=None,
            closing_date=None,
            box_start=date(2024, 4, 7),
            box_end=date(2024, 4, 14),
        ),
        dataset,
    )
    assert box_office is not None
    assert [week.week for week in box_office.weeks] == [date(2024, 4, 7), date(2024, 4, 14)]


def test_first_run_keeps_an_open_ended_show_through_a_shutdown(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("3/8/2020", "Wicked", 1_000_000, 14_000, 8),
            ("9/12/2021", "Wicked", 1_200_000, 15_000, 8),
        ],
    )
    dataset = load_corgis(path)
    box_office = match(
        make_show(title="Wicked", opening_date=date(2003, 10, 30), closing_date=None), dataset
    )
    assert box_office is not None
    assert len(box_office.weeks) == 2


def test_match_uses_aliases_for_numbered_titles(tmp_path):
    path = write_csv(tmp_path / "grosses.csv", [("1/5/1997", "Show Boat", 100_000, 2_000, 8)])
    dataset = load_corgis(path)
    show = make_show(title="Show Boat [1927]", other_titles="Show Boat", opening_date=date(1997, 1, 1),
                     closing_date=None)
    box_office = match(show, dataset)
    assert box_office is not None
    assert len(box_office.weeks) == 1


def test_match_rejects_zero_gross(tmp_path):
    path = write_csv(tmp_path / "grosses.csv", [("1/5/1997", "Chicago", 0, 0, 0)])
    dataset = load_corgis(path)
    assert match(make_show(), dataset) is None


def test_match_without_opening_date_uses_reported_weeks(tmp_path):
    path = write_csv(tmp_path / "grosses.csv", [("1/5/1997", "Chicago", 100_000, 2_000, 8)])
    dataset = load_corgis(path)
    box = match(make_show(opening_date=None, closing_date=None), dataset)
    assert box is not None
    assert box.first_week == date(1997, 1, 5)


def test_first_run_stops_at_a_long_gap(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("1/5/1997", "Chicago", 100_000, 2_000, 8),
            ("1/12/1997", "Chicago", 110_000, 2_100, 8),
            ("1/5/2003", "Chicago", 300_000, 4_000, 8),
        ],
    )
    dataset = load_corgis(path)
    box_office = match(make_show(closing_date=None), dataset)
    assert box_office is not None
    assert [week.week for week in box_office.weeks] == [date(1997, 1, 5), date(1997, 1, 12)]


def test_discovered_window_ignores_an_earlier_run_of_the_same_title(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("6/7/1987", "Cabaret", 200_000, 5_000, 8),
            ("4/7/2024", "Cabaret", 900_000, 8_000, 8),
            ("4/14/2024", "Cabaret", 910_000, 8_100, 8),
        ],
    )
    dataset = load_corgis(path)
    box_office = match(
        make_show(
            title="Cabaret",
            opening_date=None,
            closing_date=None,
            box_start=date(2024, 4, 7),
            box_end=date(2024, 4, 14),
        ),
        dataset,
    )
    assert box_office is not None
    assert [week.week for week in box_office.weeks] == [date(2024, 4, 7), date(2024, 4, 14)]


def test_first_run_keeps_an_open_ended_show_through_a_shutdown(tmp_path):
    path = write_csv(
        tmp_path / "grosses.csv",
        [
            ("3/8/2020", "Wicked", 1_000_000, 14_000, 8),
            ("9/12/2021", "Wicked", 1_200_000, 15_000, 8),
        ],
    )
    dataset = load_corgis(path)
    box_office = match(
        make_show(title="Wicked", opening_date=date(2003, 10, 30), closing_date=None), dataset
    )
    assert box_office is not None
    assert len(box_office.weeks) == 2


def test_box_office_totals_skip_missing_values():
    box_office = BoxOffice(
        source="corgis-broadway-weekly",
        weeks=(
            Week(date(2003, 10, 12), 1_000, 100, 90.0, 8),
            Week(date(2003, 10, 19), 2_000, 200, None, None),
            Week(date(2003, 10, 26), 3_000, 300, 80.0, 7),
        ),
    )
    assert box_office.total_gross == 6_000
    assert box_office.total_attendance == 600
    assert box_office.total_performances == 15
    assert box_office.average_ticket == 10.0
    assert box_office.average_capacity_pct == 85.0
    assert box_office.best_week.week == date(2003, 10, 26)


def test_merge_prefers_the_primary_source_per_week():
    early = Week(date(1997, 1, 5), 100, 1000, 80.0, 8)
    shared_fallback = Week(date(1997, 1, 12), 200, 2000, 80.0, 8)
    shared_primary = Week(date(1997, 1, 12), 999, 9999, 90.0, 8)
    late = Week(date(2026, 1, 4), 300, 3000, 95.0, 8)
    fallback = GrossDataset({"chicago": [early, shared_fallback]}, date(1997, 1, 5), date(1997, 1, 12))
    primary = GrossDataset(
        {"chicago": [shared_primary, late]}, date(1997, 1, 12), date(2026, 1, 4), "playbill-weekly"
    )
    merged = merge(primary, fallback)
    weeks = merged.by_title["chicago"]
    assert [week.week for week in weeks] == [date(1997, 1, 5), date(1997, 1, 12), date(2026, 1, 4)]
    assert weeks[1].gross == 999
    assert merged.source == "playbill-weekly+corgis-broadway-weekly"
    assert merged.coverage_start == date(1997, 1, 5)
    assert merged.coverage_end == date(2026, 1, 4)
