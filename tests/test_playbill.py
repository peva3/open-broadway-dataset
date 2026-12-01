from datetime import date
from pathlib import Path

import pytest

from broadway_charts.grosses import load_playbill, match, normalise_title
from broadway_charts.obd import Show
from broadway_charts.playbill import (
    cached_reports,
    parse_week,
    read_cache,
    week_dates,
    write_cache,
)

HTML = """
<table class="bsp-table left-aligned">
<thead><th>Show</th><th>This Week Gross</th></thead>
<tbody>
<tr class="row-1">
<td data-label="Show" class="col-0"><a href="#"><span class="data-value">Chicago</span></a>
<span class="subtext">Ambassador Theatre</span></td>
<td data-label="This Week Gross" class="col-1" data-sort-value="598297.83">
<span class="data-value">$598,297.83</span><span class="subtext"></span></td>
<td data-label="Diff $" class="col-2"><span class="data-value">-$75,098.67</span></td>
<td data-label="Avg Ticket" class="col-3" data-sort-value="101.41">
<span class="data-value">$101.41</span><span class="subtext"></span></td>
<td data-label="Seats Sold" class="col-4"><span class="data-value">5,900</span>
<span class="subtext">1,080</span></td>
<td data-label="Perfs" class="col-5"><span class="data-value">6</span>
<span class="subtext">0</span></td>
<td data-label="% Cap" class="col-6"><span class="data-value">91.05%</span></td>
</tr>
<tr class="row-2">
<td data-label="Show" class="col-0"><span class="data-value">Chicken &amp; Biscuits</span>
<span class="subtext">Circle in the Square Theatre</span></td>
<td data-label="This Week Gross" class="col-1"><span class="data-value">$161,208.00</span>
<span class="subtext"></span></td>
<td data-label="Avg Ticket" class="col-3"><span class="data-value">$32.76</span>
<span class="subtext"></span></td>
<td data-label="Seats Sold" class="col-4"><span class="data-value">4,921</span>
<span class="subtext">751</span></td>
<td data-label="Perfs" class="col-5"><span class="data-value">0</span>
<span class="subtext">7</span></td>
<td data-label="% Cap" class="col-6"><span class="data-value">93.61%</span></td>
</tr>
</tbody></table>
"""


def test_parse_week_reads_every_reported_column():
    report = parse_week(HTML, date(2021, 10, 3))
    assert len(report.shows) == 2
    chicago, chicken = report.shows
    assert chicago.show == "Chicago"
    assert chicago.theatre == "Ambassador Theatre"
    assert chicago.gross == 598297
    assert chicago.average_ticket == 101.41
    assert chicago.attendance == 5900
    assert chicago.seats_in_theatre == 1080
    assert chicago.performances == 6
    assert chicago.previews == 0
    assert chicago.capacity_pct == 91.05
    assert chicken.show == "Chicken & Biscuits"
    assert chicken.previews == 7
    assert chicken.performances == 0


def test_parse_week_rejects_a_page_without_a_table():
    with pytest.raises(ValueError):
        parse_week("<html>no table</html>", date(2021, 10, 3))


def test_week_dates_returns_sundays():
    assert week_dates(date(1985, 6, 9), date(1985, 6, 23)) == [
        date(1985, 6, 9),
        date(1985, 6, 16),
        date(1985, 6, 23),
    ]


def test_cache_round_trip_and_filtering(tmp_path: Path):
    report = parse_week(HTML, date(2021, 10, 3))
    write_cache(tmp_path, report)
    assert read_cache(tmp_path / "2021-10-03.json.gz") == report
    assert cached_reports(tmp_path) == [report]
    assert cached_reports(tmp_path, start=date(2022, 1, 1)) == []
    assert cached_reports(tmp_path, end=date(2020, 1, 1)) == []


def test_load_playbill_groups_and_deduplicates_weeks(tmp_path: Path):
    write_cache(tmp_path, parse_week(HTML, date(2021, 10, 3)))
    write_cache(tmp_path, parse_week(HTML, date(2021, 10, 10)))
    dataset = load_playbill(tmp_path)
    assert dataset.coverage_start == date(2021, 10, 3)
    assert dataset.coverage_end == date(2021, 10, 10)
    assert len(dataset.by_title[normalise_title("Chicago")]) == 2
    assert dataset.by_title[normalise_title("Chicago")][0].gross == 598297


def test_load_playbill_rejects_an_empty_cache(tmp_path: Path):
    with pytest.raises(ValueError):
        load_playbill(tmp_path)


def test_playbill_dataset_matches_a_production(tmp_path: Path):
    write_cache(tmp_path, parse_week(HTML, date(2021, 10, 3)))
    dataset = load_playbill(tmp_path)
    show = Show(
        id="1", title="Chicago", opening_date=date(1996, 11, 14), closing_date=None,
        preview_date=None, theatre_id="", theatre_name="Ambassador Theatre",
        show_type="Musical", production_type="Revival", revival=True, performances=12000,
        intermissions=None, run_minutes=None, never_opened=False, pre_broadway=False,
        other_titles="",
    )
    box_office = match(show, dataset)
    assert box_office is not None
    assert box_office.weeks[0].gross == 598297
    assert box_office.coverage_end == date(2021, 10, 3)
