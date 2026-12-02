from datetime import date

from broadway_charts import variety_grosses


class Show:
    def __init__(self, id, title, opening, theatre):
        self.id = id
        self.title = title
        self.opening_date = opening
        self.theatre_name = theatre


REPORT = """
Estimates for Last Week
"South Pacific," Majestic (56th wk) (M-$6; 1,659; $50,186). Every week the
same, over $50,600.
"Peter Pan," Imperial (2d wk) (D-$4.80; 1,400; $35,600). Initial week was
$31,900; last week $33,- 300.
"Detective Story," Hudson (59ih wk) (D-$4.80; 1,360; $34,276). Same.
"""


def test_week_ending_is_the_previous_saturday():
    assert variety_grosses.week_ending(date(1950, 5, 10)) == date(1950, 5, 6)
    assert variety_grosses.week_ending(date(1950, 5, 6)) == date(1950, 4, 29)


def test_parse_reads_a_prose_gross_row():
    rows = variety_grosses.parse(REPORT)
    assert [row.title for row in rows] == ["South Pacific", "Peter Pan", "Detective Story"]
    assert rows[0].venue == "Majestic"
    assert rows[0].week_number == 56
    assert rows[0].gross == 50600
    assert rows[0].seats == 1659
    # OCR split the figure at the margin: "$33,- 300".
    assert rows[1].gross == 33300
    assert rows[2].week_number == 59


def test_parse_skips_rows_without_a_dollar_figure():
    text = '"Nothing Here," Empty (3d wk) (D-$4.80; 900). No takings printed.'
    assert variety_grosses.parse(text) == ()


def test_associate_requires_the_printed_house_and_opening():
    shows = {
        "southpacific": [
            Show("bway-7271", "South Pacific", date(1949, 4, 7), "Majestic Theatre")
        ],
        "detectivestory": [
            Show("bway-322758", "Detective Story", date(1949, 3, 23), "Hudson Theatre")
        ],
    }
    report = variety_grosses.Report(
        issue="sim_variety_1950-05-10_178_9",
        week=variety_grosses.week_ending(date(1950, 5, 10)),
        rows=variety_grosses.parse(REPORT),
    )
    matched = variety_grosses.associate(report, shows)
    assert set(matched) == {"bway-7271", "bway-322758"}
    assert matched["bway-7271"].gross == 50600
    assert matched["bway-7271"].week == date(1950, 5, 6)

    road = variety_grosses.Report(
        issue="x",
        week=report.week,
        rows=(variety_grosses.Row("South Pacific", "Shubert", 56, 40000),),
    )
    assert variety_grosses.associate(road, shows) == {}


def test_venue_key_matches_abbreviated_houses():
    assert variety_grosses.venue_key("46th St.") == variety_grosses.venue_key(
        "46th Street Theatre"
    )
    assert variety_grosses.venue_key("Playhouse") == variety_grosses.venue_key(
        "Playhouse Theatre"
    )
    assert variety_grosses.venue_key("Miller") == "miller"


def test_dataset_from_cache_round_trips(tmp_path):
    show = Show("bway-7271", "South Pacific", date(1949, 4, 7), "Majestic Theatre")
    report = variety_grosses.Report(
        issue="sim_variety_1950-05-10_178_9",
        week=date(1950, 5, 6),
        rows=variety_grosses.parse(REPORT),
    )
    variety_grosses.save(report, tmp_path)
    loaded = variety_grosses.cached(tmp_path, report.issue)
    assert loaded is not None and loaded.week == date(1950, 5, 6)

    dataset = variety_grosses.dataset_from_cache(tmp_path, [show])
    assert dataset is not None
    assert dataset.source == variety_grosses.SOURCE
    weeks = dataset.by_title["southpacific"]
    assert weeks[0].gross == 50600
