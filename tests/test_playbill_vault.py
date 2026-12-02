from datetime import date

from broadway_charts import playbill_vault as pv
from broadway_charts.obd import Credit, Person, Show

PAGE = """
<h2>Dracula: Opening Night Cast</h2>
<ul>
<li class="person">
  <div class="row">
    <div class="name"><a href="/Person/Detail/18740/Frank-Langella">Frank Langella</a></div>
    <div class="role">Count Dracula</div>
  </div>
</li>
<li class="person">
  <div class="row">
    <div class="name"><a href="/Person/Detail/33025/Alan-Coates">Alan Coates</a></div>
    <div class="role">Jonathan Harker</div>
  </div>
</li>
<li class="person">
  <div class="row">
    <div class="name">Louis Beachner</div>
    <div class="role">Butterworth (Understudy)</div>
  </div>
</li>
</ul>
<h2>Dracula: Opening Night Production Credits</h2>
<ul>
<li class="person">
  <div class="row">
    <div class="name">Dennis Rosa</div>
    <div class="role">Director</div>
  </div>
</li>
<li class="person">
  <div class="row">
    <div class="name">Charles Kindl</div>
    <div class="role">Production Stage Manager</div>
  </div>
</li>
</ul>
"""


def make_show(**overrides) -> Show:
    defaults = dict(
        id="bway-323592",
        title="Dracula",
        opening_date=date(1977, 10, 20),
        closing_date=None,
        preview_date=None,
        theatre_id="1",
        theatre_name="Martin Beck Theatre",
        show_type="Play",
        production_type="Revival",
        revival=True,
        performances=0,
        intermissions=0,
        run_minutes=0,
        never_opened=False,
        pre_broadway=False,
        other_titles=(),
    )
    defaults.update(overrides)
    return Show(**defaults)


def test_parse_keeps_sections_and_person_links():
    page = pv.parse(PAGE, "Dracula-at-Martin-Beck-Theatre")

    assert page.title == "Dracula"
    assert page.theatre == "Martin Beck Theatre"
    assert [r.name for r in page.cast] == ["Frank Langella", "Alan Coates", "Louis Beachner"]
    assert page.cast[0].person_id == "18740"
    assert [r.role for r in page.understudies] == ["Butterworth (Understudy)"]
    assert [r.role for r in page.production] == ["Director", "Production Stage Manager"]


def test_matching_requires_title_and_theatre():
    page = pv.parse(PAGE, "Dracula-at-Martin-Beck-Theatre")

    assert pv.matches(make_show(), page)
    assert not pv.matches(make_show(theatre_name="Belasco Theatre"), page)
    assert not pv.matches(make_show(title="Dracula the Musical"), page)


def test_fill_adds_only_missing_buckets():
    page = pv.parse(PAGE, "Dracula-at-Martin-Beck-Theatre")
    people = {"7": Person(id="7", name="Frank Langella", url="")}

    credits, new_people = pv.fill(make_show(), page, people)

    roles = [c.role for c in credits]
    assert roles.count("Performer") == 2
    assert "Understudy/Swing" in roles
    assert "Production Stage Manager" in roles
    # Direction and design belong to Playbill's live pages; the Vault is only
    # trusted for the crew block it alone preserves.
    assert "Director" not in roles
    assert [p.id for p in new_people] == [
        "pbp-alancoates",
        "pbp-louisbeachner",
        "pbp-charleskindl",
    ]


def test_overlap_scores_agreeing_cast():
    page = pv.parse(PAGE, "Dracula-at-Martin-Beck-Theatre")
    people = {
        "7": Person(id="7", name="Frank Langella", url=""),
        "8": Person(id="8", name="Someone Else", url=""),
    }
    show = make_show(credits=(Credit(person_id="7", role="Performer", character="Dracula"),))
    other = make_show(credits=(Credit(person_id="8", role="Performer", character="Van Helsing"),))

    assert pv.overlap(show, page, people) == 0.5
    assert pv.overlap(other, page, people) == 0.0


def test_fill_skips_a_populated_category():
    page = pv.parse(PAGE, "Dracula-at-Martin-Beck-Theatre")
    show = make_show(credits=(Credit(person_id="7", role="Performer", character="Count Dracula"),))
    people = {"7": Person(id="7", name="Frank Langella", url="")}

    credits, _ = pv.fill(show, page, people)

    assert all(c.role != "Performer" for c in credits)
    assert "Production Stage Manager" in [c.role for c in credits]
