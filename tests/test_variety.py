from datetime import date

from broadway_charts import variety

REVIEW = """\
THE FLOWERING PEACH
Drama in two acts by Clifford Odets. Presented by the Theatre Guild at the
Playhouse, Nov. 17.
Noah ................ Menasha Skulnik
Esther .............. Berta Gersten
Japheth ............. William Smithers
Rachel .............. Berta Gersten
"""

GARBLED = """\
THE FLOWERING PEACH
Drama in two acts by Clifford Odets, opened at the Playhouse Nov. 17.
ee "DN. visucsesocaves Menasha Skulnik
Wes WRENS. 6c ccccesceeds's Berta Gersten
"""


def test_title_match_accepts_ocr_and_rejects_other_titles():
    assert variety.title_match("THE FLOWERING PEACH", "The Flowering Peach") == 1.0
    assert variety.title_match("THE FLOWERING PEACB", "The Flowering Peach") >= 0.7
    assert variety.title_match("A Long Day's Journey", "The Flowering Peach") == 0.0


def test_parse_review_keeps_roles_from_dot_leaders():
    rows = variety.parse_review(REVIEW, "The Flowering Peach", "Playhouse", date(1954, 11, 17))
    assert rows[0] == ("Noah", "Menasha Skulnik")
    assert ("Esther", "Berta Gersten") in rows
    assert ("Japheth", "William Smithers") in rows


def test_parse_review_adds_name_only_rows_only_with_known_first_names():
    without = variety.parse_review(GARBLED, "The Flowering Peach", "Playhouse", date(1954, 11, 17))
    assert all(role is None for role, _ in without)
    assert {name for _, name in without} == {"Menasha Skulnik", "Berta Gersten"}
    known = {"menasha"}
    rows = variety.parse_review(
        GARBLED, "The Flowering Peach", "Playhouse", date(1954, 11, 17), known_first_names=known
    )
    assert [name for _, name in rows] == ["Menasha Skulnik"]
    # A name whose given name is not in the corpus list is dropped.
    assert all(name.split()[0].lower() in known for _, name in rows)


def test_parse_review_ignores_an_unconfirmed_block():
    assert variety.parse_review(REVIEW, "The Flowering Peach", "Belasco", date(1960, 1, 1)) == ()


def test_cache_round_trip(tmp_path):
    review = variety.Review(
        show_id="bway-1",
        issue="sim_variety_1954-11-17_196_11",
        url="https://archive.org/download/sim_variety_1954-11-17_196_11",
        cast=(("Noah", "Menasha Skulnik"), (None, "Berta Gersten")),
    )
    path = variety.cache_path(tmp_path, "bway-1")
    variety.save(path, review)
    loaded = variety.cached(tmp_path, "bway-1")
    assert loaded == review
    assert variety.cached(tmp_path, "bway-2") is None


def test_fill_adds_cast_credits_and_people():
    from broadway_charts import obd

    show = obd.Show(
        id="bway-310000",
        title="The Flowering Peach",
        opening_date=date(1954, 12, 28),
        closing_date=None,
        preview_date=None,
        theatre_id="th-1",
        theatre_name="Playhouse Theatre",
        show_type="play",
        production_type="original",
        revival=False,
        performances=None,
        intermissions=None,
        run_minutes=None,
        never_opened=False,
        pre_broadway=False,
        other_titles=(),
    )
    people = {
        "7": obd.Person(id="7", name="Menasha Skulnik", url=""),
    }
    review = variety.Review(
        show_id=show.id,
        issue="sim_variety_1954-11-17_196_11",
        url="https://archive.org/download/sim_variety_1954-11-17_196_11",
        cast=(("Noah", "Menasha Skulnik"), ("Esther", "Berta Gersten")),
    )
    credits, new_people = variety.fill(show, review, people)
    assert [(c.person_id, c.role, c.character) for c in credits] == [
        ("7", "Performer", "Noah"),
        ("pbp-bertagersten", "Performer", "Esther"),
    ]
    assert [person.id for person in new_people] == ["pbp-bertagersten"]
