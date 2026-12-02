from datetime import date

from broadway_charts import playbill_scan
from broadway_charts.obd import Credit, Person, Show

BILL = """\
STAGE STAFF
Rube Bernstein ............ Company Manager
Philip Mathias ........ Stage Manager
John Fearnley ............... Casting Director
Noel Hill .................. Master Carpenter
Phoebe Lee ............... Wardrobe Mistress
Directed by Joshua Logan
"""


def show(crew=()):
    return Show(
        id="bway-310000",
        title="South Pacific",
        opening_date=date(1949, 4, 7),
        closing_date=None,
        preview_date=None,
        theatre_id=None,
        theatre_name="Majestic Theatre",
        show_type="musical",
        production_type="original",
        revival=False,
        performances=1925,
        intermissions=1,
        run_minutes=160,
        never_opened=False,
        pre_broadway=False,
        other_titles=(),
        credits=crew,
    )


def test_parse_keeps_role_name_pairs_from_dot_leaders():
    page = playbill_scan.parse(BILL, "south-pacific-playbill-19540111")
    pairs = {(row.role, row.name) for row in page.rows}
    assert ("Stage Manager", "Philip Mathias") in pairs
    assert ("Company Manager", "Rube Bernstein") in pairs
    assert ("Master Carpenter", "Noel Hill") in pairs
    assert ("Wardrobe Mistress", "Phoebe Lee") in pairs
    assert page.identifier == "south-pacific-playbill-19540111"


def test_parse_rejects_rows_without_a_staff_role():
    page = playbill_scan.parse("Directed by Joshua Logan\nMusic by Richard Rodgers\n")
    assert page.rows == ()


def test_parse_skips_rows_that_fuse_two_credits_into_one_cell():
    text = "Company Manager Philip Mathias ........ Stage Manager\n"
    assert playbill_scan.parse(text).rows == ()


def test_parse_ignores_dot_leaders_between_song_titles():
    text = "ACT I\nDites-Moi ....... Some Enchanted Evening\n"
    assert playbill_scan.parse(text).rows == ()


def test_fill_adds_staff_when_the_production_has_no_crew():
    page = playbill_scan.parse(BILL)
    people = {"7": Person(id="7", name="Philip Mathias", url="")}
    credits, new_people = playbill_scan.fill(show(), page, people)
    roles = {(credit.role, credit.character) for credit in credits}
    assert ("Stage Manager", None) in roles
    assert any(credit.person_id == "7" for credit in credits)
    assert any(person.id.startswith("pbp-") for person in new_people)


def test_fill_leaves_a_production_that_already_credits_crew():
    existing = (Credit(person_id="7", role="Stage Manager", character=None),)
    credits, new_people = playbill_scan.fill(show(existing), playbill_scan.parse(BILL), {})
    assert credits == [] and new_people == []
