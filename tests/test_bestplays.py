from datetime import date

from broadway_charts import bestplays
from broadway_charts.obd import Credit, Person, Show

VOLUME = """PLAYS PRODUCED IN NEW YORK


June 15, 1928—June 15, 1929
(Plays marked with asterisk were still playing June 15, 1929)


THE DEEP ROAD


(12 performances)
A play in three acts by J. B. Priestley. Produced by Gilbert Miller
at the Lyceum Theatre, New York, September 27, 1928.


Cast of characters—


John ........... John Cross
Staged by Sam Forrest.


A NIGHT IN PARIS


(9 performances)
A revue. Produced at the Booth Theatre, New York, February 1, 1929.


Cast of characters—


Ensemble ........... Various
"""


def make_show(**overrides) -> Show:
    defaults = dict(
        id="bway-400000",
        title="The Deep Road",
        opening_date=date(1928, 9, 27),
        closing_date=None,
        preview_date=None,
        theatre_id="1",
        theatre_name="Lyceum Theatre",
        show_type="play",
        production_type="original",
        revival=False,
        performances=12,
        intermissions=0,
        run_minutes=0,
        never_opened=False,
        pre_broadway=False,
        other_titles=(),
    )
    defaults.update(overrides)
    return Show(**defaults)


def test_parse_volume_reads_title_date_and_director():
    volume = bestplays.parse_volume(VOLUME, "scan", {"sam"})

    assert volume.season == "1928-29"
    assert [entry.title for entry in volume.entries] == ["The Deep Road", "A Night In Paris"]
    first = volume.entries[0]
    assert first.opening == date(1928, 9, 27)
    assert first.director == "Sam Forrest"
    assert volume.entries[1].director is None


def test_director_needs_a_known_given_name():
    volume = bestplays.parse_volume(VOLUME, "scan", set())

    assert volume.entries[0].director is None


def test_choose_rejects_a_title_match_outside_the_window():
    volume = bestplays.parse_volume(VOLUME, "scan", {"sam"})

    assert bestplays.choose(volume.entries[:1], date(1928, 9, 27)) is not None
    assert bestplays.choose(volume.entries[:1], date(1930, 9, 27)) is None
    assert bestplays.choose(volume.entries[:1], None) is None


def test_fill_adds_a_director_only_when_none_is_credited():
    volume = bestplays.parse_volume(VOLUME, "scan", {"sam"})
    entry = volume.entries[0]
    people = {"7": Person(id="7", name="Sam Forrest", url="")}

    credits, new_people = bestplays.fill(make_show(), entry, people)

    assert [(credit.role, credit.person_id) for credit in credits] == [("Director", "7")]
    assert new_people == []

    directed = make_show(credits=(Credit(person_id="9", role="Staging", character=None),))
    assert bestplays.fill(directed, entry, people) == ([], [])

def test_clean_name_rejects_two_credits_welded_together():
    assert bestplays._clean_name("Lew Fields Seymour Felix", {"lew", "sam"}) is None
    assert bestplays._clean_name("George C. Tyler", {"george", "sam"}) == "George C Tyler"


CAST_VOLUME = """PLAYS PRODUCED IN NEW YORK


June 15, 1941—June 15, 1942


CAFE CROWN


(141 performances)
A comedy in three acts by H. S. Kraft. Produced by Carly Wharton and
Martin Gabel at the Cort Theatre, New York, January 23, 1942.


Cast of characters—

Customer . Mervin Williams
Rubin . Jed Cogut

Staged by Elia Kazan; setting by Boris Aronson.
"""


def test_parse_volume_reads_cast_and_producers():
    volume = bestplays.parse_volume(
        CAST_VOLUME, "scan", {"mervin", "jed", "carly", "martin", "elia"}
    )
    entry = volume.entries[0]

    assert entry.cast == (("Customer", "Mervin Williams"), ("Rubin", "Jed Cogut"))
    assert entry.producers == ("Carly Wharton", "Martin Gabel")
    assert entry.venue == "Cort Theatre"


def test_fill_adds_missing_cast_and_producers():
    volume = bestplays.parse_volume(
        CAST_VOLUME, "scan", {"mervin", "jed", "carly", "martin", "elia"}
    )
    entry = volume.entries[0]
    people = {
        "1": Person(id="1", name="Mervin Williams", url=""),
        "2": Person(id="2", name="Jed Cogut", url=""),
        "3": Person(id="3", name="Carly Wharton", url=""),
        "4": Person(id="4", name="Martin Gabel", url=""),
        "5": Person(id="5", name="Elia Kazan", url=""),
    }

    credits, new_people = bestplays.fill(make_show(), entry, people)
    rows = {(credit.person_id, credit.role) for credit in credits}

    assert ("1", "Performer") in rows
    assert ("2", "Performer") in rows
    assert ("3", "Producer") in rows
    assert ("4", "Producer") in rows
    assert new_people == []


def test_fill_does_not_replace_existing_cast_or_producer():
    volume = bestplays.parse_volume(
        CAST_VOLUME, "scan", {"mervin", "jed", "carly", "martin", "elia"}
    )
    entry = volume.entries[0]
    people = {
        "1": Person(id="1", name="Mervin Williams", url=""),
        "5": Person(id="5", name="Elia Kazan", url=""),
    }
    show = make_show(
        credits=(
            Credit(person_id="9", role="Performer", character="Old role"),
            Credit(person_id="9", role="Producer", character=None),
        )
    )

    credits, new_people = bestplays.fill(show, entry, people)

    assert [(credit.role, credit.person_id) for credit in credits] == [
        ("Director", "5")
    ]
    assert new_people == []


def test_title_key_ignores_a_leading_article():
    assert bestplays.title_key("The Streets of Paris") == bestplays.title_key(
        "Streets of Paris"
    )


def test_choose_prefers_the_same_house_when_two_productions_share_a_title():
    # Hamlet opened at the Broadhurst on 5 Nov 1931 and at the Royale on the
    # 16th. The yearbook entry names the Broadhurst; date proximity alone let
    # the Royale production claim it, which then suppressed its Variety cast.
    entry = bestplays.Entry(
        title="Hamlet",
        opening=date(1931, 11, 5),
        venue="Broadhurst Theatre",
    )
    entries = [entry]

    assert bestplays.choose(entries, date(1931, 11, 16), "Royale Theatre") is None

    picked = bestplays.choose(entries, date(1931, 11, 5), "Broadhurst Theatre")
    assert (picked.opening, picked.venue) == (date(1931, 11, 5), "Broadhurst Theatre")
    # Without a house to compare against, the printed date still decides.
    assert bestplays.choose(entries, date(1931, 11, 16)).opening == date(1931, 11, 5)


def test_choose_accepts_an_entry_whose_venue_line_did_not_survive_ocr():
    # The 1931 Topaze entry prints the right opening date but no house; the
    # only entry naming a house is the 1930 Barrymore production, a namesake.
    entry = bestplays.Entry(title="Topaze", opening=date(1931, 2, 16), venue=None)
    namesake = bestplays.Entry(
        title="Topaze", opening=date(1930, 8, 18), venue="Barrymore Theatre"
    )

    picked = bestplays.choose([namesake, entry], date(1931, 2, 16), "49th Street Theatre")

    assert picked.opening == date(1931, 2, 16)


def test_choose_merges_credits_from_scans_of_the_same_opening():
    # One scan kept the cast column, another the director line; both are the
    # same opening, so the director must not be lost to scan order.
    cast_scan = bestplays.Entry(
        title="Sam Abramovitch",
        opening=date(1927, 1, 18),
        venue="National Theatre",
        cast=(("Ruth", "Adele Ronson"),),
    )
    credit_scan = bestplays.Entry(
        title="Sam Abramovitch",
        opening=date(1927, 1, 18),
        venue="National Theatre",
        credits=(("Director", "Clifford Brooke"),),
    )

    picked = bestplays.choose(
        [cast_scan, credit_scan], date(1927, 1, 18), "National Theatre"
    )

    assert picked.director == "Clifford Brooke"
    assert picked.cast == (("Ruth", "Adele Ronson"),)
