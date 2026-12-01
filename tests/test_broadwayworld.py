from datetime import date

from broadway_charts.broadwayworld import CastCard, Credits, StaffLine, apply, parse_cast_page
from broadway_charts.obd import Credit, Person, Show


PAGE = """
<div class=" col-6 col-sm-4 person cast-b">
  <div class="inside">
    <div class="info">
      <div class="name"><a href="/people/Ethel-Allen/">Ethel Allen</a></div>
      <div class="character"><div class="role"><a href="/people/character/Lady-7129/">Lady of the Ensemble</a></div></div>
    </div>
  </div>
</div>
<div class=" col-6 col-sm-4 person cast-b">
  <div class="inside">
    <div class="info">
      <div class="name"><a href="/people/Betty-Allison/">Betty Allison</a></div>
      <div class="character"><div class="role"><a href="/people/character/Kim-7129/">Kim</a></div></div>
    </div>
  </div>
</div>
<h2>Production Team</h2>
<div class="staff">
  <div><span class="left"><a href="/people/Zeke-Colvan/"><strong>Zeke Colvan</strong></a>
  </span><span class="right"><strong>Director</strong>
  <br><i>(Staging)</i>
  </span></div>
  <div><span class="left"><a href="/people/Florenz-Ziegfeld-Jr/"><strong>Florenz Ziegfeld Jr.</strong></a>
  </span><span class="right"><strong>Producer</strong>
  </span></div>
</div>
"""


def show(**overrides):
    values = dict(
        id="1",
        title="Show Boat",
        opening_date=date(1927, 12, 27),
        closing_date=None,
        preview_date=None,
        theatre_id="1",
        theatre_name="Ziegfeld Theatre",
        show_type="musical",
        production_type="original",
        revival=False,
        performances=572,
        intermissions=None,
        run_minutes=None,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
    )
    values.update(overrides)
    return Show(**values)


def test_parse_cast_and_production_team():
    credits = parse_cast_page(PAGE)
    assert credits is not None
    assert [card.character for card in credits.cast] == ["Lady of the Ensemble", "Kim"]
    assert credits.staff[0].role == "Director"
    assert credits.staff[0].note == "Staging"
    assert credits.staff[1].name == "Florenz Ziegfeld Jr."


def test_parse_page_without_credits_returns_none():
    assert parse_cast_page("<html><body>history</body></html>") is None


def test_apply_adds_cast_and_staff_with_person_ids():
    people: dict[str, Person] = {}
    credits = parse_cast_page(PAGE)
    assert credits is not None

    added, new_people = apply(show(), credits, people, {})

    roles = {credit.role for credit in added}
    assert "Performer" in roles
    assert "Director" in roles
    assert "Producer" in roles
    assert len(added) == 4
    assert any(person.id == "bww-ethelallen" for person in new_people)


def test_apply_skips_cast_when_a_cast_already_exists():
    existing = Credit(person_id="7", role="performer", character="Magnolia")
    people = {"7": Person(id="7", name="Irene Dunne", url="")}
    credits = Credits(
        cast=(CastCard("Ethel Allen", "Lady", "/people/Ethel-Allen/"),),
        staff=(StaffLine("Zeke Colvan", "Director", "Staging", "/people/Zeke-Colvan/"),),
    )

    added, _ = apply(show(credits=(existing,)), credits, people, {"irene dunne": "7"})

    assert [credit.role for credit in added] == ["Director"]
    assert all(credit.role != "Performer" for credit in added)
