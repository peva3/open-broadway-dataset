from __future__ import annotations

from datetime import date
from pathlib import Path

from broadway_charts.grosses import BoxOffice, Week
from broadway_charts.ibdb_grosses import (
    SOURCE,
    load_cache,
    merge,
    parse,
    save_cache,
)

PAGE = """<html><body><select id="season">
<option value="0">1981-82</option><option value="1">1980-81</option>
</select><script>
var grossdata = {0:[['Jun 6, 1982','$200,000','40%','5,000','50%', 'Jun 6', 200000.00, 500000.00, 5000.00, 10000.00, '0','8'],
['May 30, 1982','$150,000','30%','4,000','40%', 'May 30', 150000.00, 500000.00, 4000.00, 10000.00, '0','8']],
1:[['Jun 7, 1981','$100,000','20%','3,000','30%', 'Jun 7', 100000.00, 500000.00, 3000.00, 10000.00, '7','8']]};
</script></body></html>"""


def test_parse_reads_every_season_oldest_first():
    weeks = parse(PAGE)
    assert [w.week for w in weeks] == [
        date(1981, 6, 7),
        date(1982, 5, 30),
        date(1982, 6, 6),
    ]
    first = weeks[0]
    assert first.gross == 100000
    assert first.attendance == 3000
    assert first.capacity_pct == 30.0
    assert first.performances == 8


def test_parse_ignores_a_page_without_grossdata():
    assert parse("<html>no table here</html>") == ()


def test_parse_dedupes_a_week_printed_in_two_seasons():
    twice = PAGE.replace(
        "1:[['Jun 7, 1981'", "1:[['Jun 6, 1982','$1','1%','1','1%','Jun 6',1,1,1,1,'0','1'],['Jun 7, 1981'"
    )
    weeks = parse(twice)
    assert sum(1 for w in weeks if w.week == date(1982, 6, 6)) == 1


def test_merge_keeps_existing_weeks_and_appends_new_ones():
    existing = BoxOffice(
        source="playbill",
        weeks=(Week(date(1982, 6, 6), 999, 5000, 50.0, 8),),
    )
    merged = merge(existing, parse(PAGE))
    assert merged is not None
    assert merged.source == "playbill+ibdb-grosses"
    assert [w.week for w in merged.weeks] == [
        date(1981, 6, 7),
        date(1982, 5, 30),
        date(1982, 6, 6),
    ]
    # Existing values win where both sources cover the week.
    assert merged.weeks[-1].gross == 999


def test_merge_returns_the_same_object_when_nothing_is_new():
    existing = BoxOffice(
        source="playbill",
        weeks=tuple(parse(PAGE)),
    )
    assert merge(existing, parse(PAGE)) is existing


def test_merge_builds_a_box_office_when_there_was_none():
    merged = merge(None, parse(PAGE))
    assert merged is not None
    assert merged.source == SOURCE
    assert len(merged.weeks) == 3


def test_cache_round_trip(tmp_path: Path):
    weeks = parse(PAGE)
    save_cache(tmp_path, "bway-1", weeks)
    loaded = load_cache(tmp_path)
    assert set(loaded) == {"bway-1"}
    assert loaded["bway-1"] == weeks
