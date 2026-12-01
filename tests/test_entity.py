from broadway_charts.entity import normalize_name, plan_merges


def test_normalize_folds_accents_case_punctuation_and_suffixes():
    assert normalize_name("Florenz Ziegfeld Jr.") == "florenz ziegfeld"
    assert normalize_name("AGNÈS de Mille") == "agnes de mille"
    assert normalize_name("  Robert   Lewis ") == "robert lewis"
    assert normalize_name("Campbell Young Associates") == "campbell young associates"


def test_plan_merges_prefers_the_seed_id_and_keeps_aliases():
    people = [("1397", "Agnes de Mille"), ("1295", "Agnes de Mille"), ("94418", "Robert Lewis")]
    plan = plan_merges(people, {"1397": 38, "1295": 24, "94418": 37})
    assert plan == {"1295": "1397"}


def test_plan_merges_beats_a_prefixed_id_on_credit_count():
    people = [("pbp-12", "John Gielgud"), ("57551", "John Gielgud")]
    assert plan_merges(people, {"pbp-12": 3, "57551": 30}) == {"pbp-12": "57551"}


def test_plan_merges_is_stable_and_ignores_unique_names():
    people = [("1", "Ann Lee"), ("2", "Bob Ray"), ("3", "Ann Lee")]
    assert plan_merges(people) == {"3": "1"}
    assert plan_merges([("1", "Ann Lee"), ("2", "Bob Ray")]) == {}
