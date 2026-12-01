from datetime import date
from pathlib import Path

from broadway_charts.obd import Show
from broadway_charts.wikipedia import (
    UNMATCHED,
    WikiMatch,
    _lead,
    _pick_section,
    _score,
    _sections,
    candidate_titles,
    load_index,
    save_index,
)


def make_show(**overrides) -> Show:
    defaults = dict(
        id="1",
        title="The Music Man",
        opening_date=date(1957, 12, 19),
        closing_date=date(1961, 4, 15),
        preview_date=None,
        theatre_id="",
        theatre_name="",
        show_type="Musical",
        production_type="Original",
        revival=False,
        performances=1375,
        intermissions=1,
        run_minutes=0,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=(),
    )
    defaults.update(overrides)
    return Show(**defaults)


def page(title: str, extract: str, pageid: int = 1) -> dict:
    return {"pageid": pageid, "title": title, "extract": extract}


LONG = " " + "This article describes the production and its history in detail. " * 3


def test_candidate_titles_put_qualified_titles_first():
    assert candidate_titles(make_show()) == [
        "The Music Man (musical)",
        "The Music Man (1957 musical)",
        "The Music Man",
        "The Music Man (1957)",
    ]


def test_candidate_titles_handle_plays_and_missing_years():
    assert candidate_titles(make_show(title="The Crucible", show_type="Play", opening_date=None)) == [
        "The Crucible (play)",
        "The Crucible",
    ]


def test_candidate_titles_strip_seed_year_suffixes_and_add_aliases():
    show = make_show(title="Show Boat [1927]", other_titles="Show Boat; Show Boat!")
    candidates = candidate_titles(show)
    assert candidates[0] == "Show Boat (musical)"
    assert "Show Boat" in candidates
    assert "Show Boat!" in candidates
    assert len(candidates) == len(set(candidates))


def test_score_accepts_a_matching_musical_article():
    match = _score(
        make_show(title="Wicked", opening_date=date(2003, 10, 30)),
        page("Wicked (musical)", "Wicked is a musical with music and lyrics by Stephen Schwartz. "
             "It premiered on Broadway in 2003." + LONG),
    )
    assert match is not None
    assert match.pageid == 1
    assert match.score >= 10
    assert match.url == "https://en.wikipedia.org/wiki/Wicked_%28musical%29"


def test_score_rejects_a_person_article():
    match = _score(
        make_show(title="Wicked", opening_date=date(2003, 10, 30)),
        page("Idina Menzel", "Idina Menzel is an American actress and singer. She originated "
             "the role of Elphaba on Broadway in 2003." + LONG),
    )
    assert match is None


def test_score_rejects_list_pages_and_short_extracts():
    show = make_show(title="Wicked", opening_date=date(2003, 10, 30))
    assert _score(show, page("List of Broadway musicals", "Broadway musicals from 2003." + LONG)) is None
    assert _score(show, page("Wicked (musical)", "Too short.")) is None


def test_score_rejects_an_unrelated_article():
    show = make_show(title="Wicked", opening_date=date(2003, 10, 30), show_type="Special")
    assert _score(show, page("Wicked problem", "A wicked problem is a problem that is difficult "
                             "or impossible to solve." + LONG)) is None


def test_sections_and_nested_plot_extraction():
    text = """Lead paragraph about the show.

== Plot ==
=== Act One ===
Act one body.
=== Act Two ===
Act two body.
== Awards ==
Won seven Tony Awards.
"""
    sections = _sections(text)
    assert [heading for _level, heading, _body in sections] == ["Plot", "Act One", "Act Two", "Awards"]
    assert _pick_section(sections, ("plot",)) == "Act one body.\n\nAct two body."
    assert _pick_section(sections, ("awards",)) == "Won seven Tony Awards."
    assert _lead(text, sections).startswith("Lead paragraph about the show.")
    assert _pick_section(sections, ("missing",)) is None


def test_index_round_trip(tmp_path: Path):
    path = tmp_path / "index.json"
    match = WikiMatch(pageid=429885, title="Show Boat", url="https://example/Show_Boat", score=9,
                      summary="Summary", plot="Plot", awards=None)
    save_index(path, {"1": match, "2": UNMATCHED})
    loaded = load_index(path)
    assert loaded["1"] == match
    assert loaded["2"] == UNMATCHED
    assert load_index(tmp_path / "absent.json") == {}
