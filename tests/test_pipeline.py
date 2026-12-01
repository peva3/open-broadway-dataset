from datetime import date

from broadway_charts.obd import Credit, Person, Show, Theatre, display_name
from broadway_charts.render import file_slug, render_show, slugify
from broadway_charts.roles import department


def make_show(**overrides) -> Show:
    defaults = dict(
        id="1",
        title="Show Boat",
        opening_date=date(1927, 12, 27),
        closing_date=date(1929, 5, 4),
        preview_date=None,
        theatre_id="5259",
        theatre_name="National Theatre",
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


PEOPLE = {"7": Person(id="7", name="Charles Winninger", url="/people/Charles-Winninger/")}
THEATRES = {
    "5259": Theatre(id="5259", name="National Theatre", city="Washington", address="", capacity=0),
    "1225": Theatre(id="1225", name="Ziegfeld Theatre", city="New York", address="", capacity=0),
}


def test_slugify_strips_punctuation_and_case():
    assert slugify("Kiss Me, Kate!") == "kiss-me-kate"
    assert slugify("  ") == "untitled"


def test_file_slug_adds_opening_year():
    assert file_slug(make_show()) == "show-boat-1927"


def test_department_classification():
    assert department("performer") == "cast"
    assert department("orchestrator") == "music"
    assert department("violin i") == "orchestra"
    assert department("director (staging)") == "direction"
    assert department("press representative") == "production"
    assert department("production stage manager") in {"crew", "production"}
    assert department("swing keyboards") == "understudies"
    assert department("something nobody has seen") == "other"


def test_display_name_prefers_source_capitalisation():
    row = {
        "f_name": "charles",
        "m_name": "",
        "l_name": "winninger",
        "url": "/people/Charles-Winninger/",
        "name_nickname": "",
        "name_suffix": "",
    }
    assert display_name(row) == "Charles Winninger"


def test_render_flags_non_new_york_theatre_and_lists_gaps():
    show = make_show(credits=(Credit(person_id="7", role="performer", character="Cap'n Andy"),))
    text = render_show(show, PEOPLE, THEATRES)
    assert 'id: "bway-1"' in text
    assert "theatre-outside-new-york" in text
    assert "## Cast" in text
    assert "| Cap'n Andy | Charles Winninger |" in text
    assert "Weekly grosses" in text


def test_render_omits_empty_sections():
    show = make_show(credits=(), theatre_id="1225", theatre_name="Ziegfeld Theatre")
    text = render_show(show, PEOPLE, THEATRES)
    assert "## Cast" not in text
    assert "## Orchestra" not in text
    assert "No cast credits recorded." in text
    assert "theatre-outside-new-york" not in text
