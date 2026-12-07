from __future__ import annotations

import copy
import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

from broadway_charts.grosses import BoxOffice, Week
from broadway_charts.monthly import (
    Candidate,
    RecordRef,
    find_existing_production,
    merge_candidates,
    scan_records,
    select_backfill_targets,
    validate_front_matter,
)
from broadway_charts.obd import Credit, Person, Show, Theatre
from broadway_charts.official_sites import OfficialSite
from broadway_charts.playbill import WeekReport, WeeklyShow, write_cache
from broadway_charts.playbill_shows import (
    CreditLine,
    Credits,
    ShowEntry,
    load_entries,
    save_entries,
)
from broadway_charts.render import file_slug, render_show
from broadway_charts.wikipedia import WikiMatch

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schema" / "show.schema.json").read_text())

PEOPLE = {
    "1001": Person("1001", "Existing Person", ""),
    "1002": Person("1002", "Old Revival Star", ""),
}
THEATRES = {
    "1": Theatre("1", "Booth Theatre", "New York", "", 800),
    "2": Theatre("2", "Longacre Theatre", "New York", "", 1100),
}


def make_show(**overrides) -> Show:
    defaults = dict(
        id="1",
        title="Known Show",
        opening_date=date(2026, 1, 10),
        closing_date=None,
        preview_date=date(2026, 1, 2),
        theatre_id="1",
        theatre_name="Booth Theatre",
        show_type="play",
        production_type="original",
        revival=False,
        performances=None,
        intermissions=None,
        run_minutes=None,
        never_opened=False,
        pre_broadway=False,
        other_titles="",
        credits=(),
    )
    defaults.update(overrides)
    return Show(**defaults)


def write_record(
    shows_dir: Path,
    show: Show | None = None,
    *,
    people: dict[str, Person] | None = None,
    theatres: dict[str, Theatre] | None = None,
    wiki: WikiMatch | None = None,
    box_office: BoxOffice | None = None,
    official: OfficialSite | None = None,
) -> Path:
    show = show or make_show()
    people = people or PEOPLE
    theatres = theatres or THEATRES
    text = render_show(
        show, people, theatres, wiki=wiki, box_office=box_office, official=official
    )
    year = show.opening_date.year if show.opening_date else "undated"
    path = shows_dir / str(year) / f"{file_slug(show)}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def add_entry(
    cache: Path,
    key: str,
    title: str,
    opening: date,
    theatre: str = "Booth Theatre",
    *,
    closing: date | None = None,
    preview: date | None = None,
    categories: tuple[str, ...] = ("Play",),
    notes: str = "",
) -> ShowEntry:
    entry = ShowEntry(
        title=title,
        uri=f"production/{key}",
        open_date=opening,
        close_date=closing,
        preview_date=preview,
        venue=theatre,
        categories=categories,
        notes=notes,
    )
    path = cache / "playbill_shows" / "entries.json"
    existing = load_entries(path)
    save_entries({**existing, key: entry}, path)
    return entry


def write_credits(
    cache: Path,
    key: str,
    *,
    cast: tuple[CreditLine, ...] = (),
    replacements: tuple[CreditLine, ...] = (),
    understudies: tuple[CreditLine, ...] = (),
    production: tuple[CreditLine, ...] = (),
) -> None:
    credits = Credits(
        cast=cast,
        replacements=replacements,
        understudies=understudies,
        production=production,
    )
    payload = {
        group: [line.__dict__ for line in getattr(credits, group)]
        for group in ("cast", "replacements", "understudies", "music", "production")
    }
    path = cache / "playbill_credits" / f"{key}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(payload).encode()))


def add_week(
    cache: Path,
    week: date,
    title: str,
    theatre: str = "Booth Theatre",
    *,
    gross: int = 500_000,
    performances: int = 8,
) -> None:
    row = WeeklyShow(
        show=title,
        theatre=theatre,
        gross=gross,
        potential_gross=900_000,
        average_ticket=80.0,
        top_ticket=150.0,
        attendance=6000,
        seats_in_theatre=800,
        performances=performances,
        previews=0,
        capacity_pct=92.0,
    )
    (cache / "playbill").mkdir(parents=True, exist_ok=True)
    write_cache(cache / "playbill", WeekReport(week=week, shows=(row,)))


def add_official(cache: Path, title: str, year: int, slug: str, url: str, retrieved: str) -> None:
    path = cache / "official_sites" / "registry.json"
    row = {
        "path": f"data/shows/{year}/{slug}.md",
        "title": title,
        "year": year,
        "official": {"url": url, "host": "example.com", "kind": "production"},
        "archive": {
            "status": "ok",
            "snapshot": f"https://web.archive.org/web/1/{url}",
            "fetched": retrieved,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "shows": [row]}), encoding="utf-8")


def front(text: str) -> dict:
    assert text.startswith("---\n")
    return yaml.safe_load(text.split("---\n")[1])


def run_discover(tmp_path: Path, **overrides):
    from broadway_charts.monthly import run_discover as run

    values = dict(
        shows_dir=tmp_path / "shows",
        cache=tmp_path / "cache",
        data_dir=tmp_path / "no-seed",
        schema_path=ROOT / "schema" / "show.schema.json",
        stage_dir=tmp_path / "stage-discover",
        backup_dir=tmp_path / "backup",
        use_state=False,
        json_output=False,
    )
    values.update(overrides)
    return run(**values)


def run_backfill(tmp_path: Path, **overrides):
    from broadway_charts.monthly import run_backfill as run

    values = dict(
        shows_dir=tmp_path / "shows",
        cache=tmp_path / "cache",
        data_dir=tmp_path / "no-seed",
        schema_path=ROOT / "schema" / "show.schema.json",
        stage_dir=tmp_path / "stage-backfill",
        backup_dir=tmp_path / "backup",
        use_state=False,
        today=date(2026, 12, 7),
        json_output=False,
    )
    values.update(overrides)
    return run(**values)


def test_scan_records_reads_identity_fields_without_yaml_round_trip(tmp_path):
    shows = tmp_path / "shows"
    write_record(shows)
    records = scan_records(shows)
    assert len(records) == 1
    record = records[0]
    assert record.title == "Known Show"
    assert record.opening == date(2026, 1, 10)
    assert record.theatre == "Booth Theatre"
    assert record.year == 2026


def test_find_existing_requires_title_date_or_theatre_agreement(tmp_path):
    shows = tmp_path / "shows"
    write_record(shows, make_show(title="Hamlet", theatre_name="Booth Theatre"))
    records = scan_records(shows)

    same, ambiguous = find_existing_production(
        records, "Hamlet", date(2026, 1, 10), "Booth Theatre"
    )
    assert same is not None and not ambiguous

    # Same title and year, different house and far date: not decisive.
    other, ambiguous = find_existing_production(
        records, "Hamlet", date(2026, 9, 1), "Longacre Theatre"
    )
    assert other is None
    assert ambiguous

    # A different year is a new production (revival), not the 2026 one.
    revival, ambiguous = find_existing_production(
        records, "Hamlet", date(2030, 1, 1), "Booth Theatre"
    )
    assert revival is None and not ambiguous


def test_discovery_stages_schema_valid_record_and_does_not_touch_corpus(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    write_record(shows, make_show())
    add_entry(
        cache,
        "pb-brandnew-2026-11-20",
        "Brand New",
        date(2026, 11, 20),
        closing=date(2027, 1, 15),
        preview=date(2026, 11, 1),
        categories=("Musical",),
        notes="<p>32 performances</p>",
    )
    write_credits(
        cache,
        "pb-brandnew-2026-11-20",
        cast=(CreditLine("Alice Example", "alice", ("Lead",)),),
        production=(CreditLine("Book Person", "book", ("Book",)),),
    )
    add_week(cache, date(2026, 11, 22), "Brand New", gross=410_000)
    add_week(cache, date(2026, 11, 29), "Brand New", gross=420_000)
    add_official(
        cache,
        "Brand New",
        2026,
        "brand-new-2026",
        "https://brandnew.example/",
        "2026-12-01",
    )

    report = run_discover(tmp_path, since=date(2026, 10, 1))

    assert report["summary"]["candidates"] == 1
    assert report["summary"]["staged"] == 1
    row = report["candidates"][0]
    assert row["status"] == "planned"
    assert not (shows / "2026" / "brand-new-2026.md").exists()

    staged = Path(row["staged_path"]).read_text(encoding="utf-8")
    data = front(staged)
    assert validate_front_matter(data, SCHEMA) == []
    assert data["id"] == "pb-brandnew-2026-11-20"
    assert data["title"] == "Brand New"
    assert data["dates"]["opening"] == "2026-11-20"
    assert data["dates"]["closing"] == "2027-01-15"
    assert data["status"] == "closed"
    assert data["venues"]["broadway"][0]["name"] == "Booth Theatre"
    assert data["people"]["cast"][0]["performer"] == "Alice Example"
    assert data["people"]["creative"][0]["department"] == "writing"
    assert len(data["box_office"]["weekly"]) == 2
    assert any(source["id"] == "official-site" for source in data["sources"])
    assert data["counts"]["performances"] == 32

    # Same dry-run twice: the report is deterministic.
    second = run_discover(tmp_path, since=date(2026, 10, 1))
    assert second == report

    applied = run_discover(tmp_path, since=date(2026, 10, 1), apply=True)
    assert applied["summary"]["applied"] == 1
    record_path = shows / "2026" / "brand-new-2026.md"
    assert record_path.exists()
    assert validate_front_matter(front(record_path.read_text()), SCHEMA) == []

    # Once present, the production is known and a second apply is a no-op.
    again = run_discover(tmp_path, since=date(2026, 10, 1), apply=True)
    assert again["summary"]["candidates"] == 0


def test_discovery_dedupes_playbill_and_box_office_evidence(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    shows.mkdir(parents=True)
    add_entry(
        cache,
        "pb-overlap-2026-10-20",
        "Overlap Show",
        date(2026, 10, 20),
        categories=("Play",),
    )
    add_week(cache, date(2026, 10, 18), "Overlap Show")
    add_week(cache, date(2026, 10, 25), "Overlap Show")

    report = run_discover(tmp_path, since=date(2026, 9, 1))
    assert report["summary"]["candidates"] == 1
    sources = report["candidates"][0]["sources"]
    assert "playbill-index" in sources
    assert "playbill-weekly" in sources


def test_revival_uses_its_own_credits_not_the_old_production(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    old = make_show(
        id="old",
        title="Hair",
        opening_date=date(1990, 1, 1),
        closing_date=date(1991, 1, 1),
        theatre_id="2",
        theatre_name="Longacre Theatre",
    )
    write_record(
        shows,
        old,
        people={**PEOPLE, "200": Person("200", "Old Revival Star", "")},
        theatres=THEATRES,
    )
    add_entry(
        cache,
        "pb-hair-2026-10-10",
        "Hair",
        date(2026, 10, 10),
        categories=("Musical",),
    )
    write_credits(
        cache,
        "pb-hair-2026-10-10",
        cast=(CreditLine("New Revival Star", "new", ("Claude",)),),
    )

    report = run_discover(tmp_path, since=date(2026, 9, 1))
    assert report["summary"]["candidates"] == 1
    data = front(Path(report["candidates"][0]["staged_path"]).read_text())
    performers = [row["performer"] for row in data["people"]["cast"]]
    assert performers == ["New Revival Star"]
    assert data["is_revival"] is True
    assert data["production_type"] == "revival"


def test_discovery_skips_ambiguous_same_year_production(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    write_record(
        shows,
        make_show(title="Hamlet", opening_date=date(2026, 1, 10), theatre_name="Booth Theatre"),
    )
    add_entry(
        cache,
        "pb-hamlet-2026-09-01",
        "Hamlet",
        date(2026, 9, 1),
        theatre="Longacre Theatre",
        categories=("Play",),
    )

    report = run_discover(tmp_path, since=date(2026, 8, 1))
    assert report["summary"]["candidates"] == 0
    reasons = {row["reason"] for row in report["skipped"]}
    assert any(reason.startswith("ambiguous-existing-record") for reason in reasons)


def test_backfill_fills_defensible_fields_and_is_idempotent(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    record_path = write_record(shows, make_show(title="Fresh Show"))
    before = record_path.read_text(encoding="utf-8")

    add_entry(
        cache,
        "pb-freshshow-2026-01-10",
        "Fresh Show",
        date(2026, 1, 10),
        closing=date(2026, 12, 31),
        notes="<p>48 performances</p>",
    )
    write_credits(
        cache,
        "pb-freshshow-2026-01-10",
        cast=(CreditLine("Alice Example", "alice", ("Lead",)),),
        understudies=(CreditLine("Under Study", "under", ("Lead",)),),
        production=(
            CreditLine("Book Writer", "book", ("Book Writer",)),
            CreditLine("Director Person", "director", ("Director",)),
        ),
    )
    add_week(cache, date(2026, 11, 29), "Fresh Show", gross=333_000)
    add_official(
        cache,
        "Fresh Show",
        2026,
        "fresh-show-2026",
        "https://fresh.example/",
        "2026-12-01",
    )

    report = run_backfill(tmp_path, show_filter="fresh")
    assert report["summary"]["targets"] == 1
    assert report["summary"]["changed"] == 1
    assert record_path.read_text(encoding="utf-8") == before  # dry-run
    fields = {change["field"] for change in report["targets"][0]["changes"]}
    assert {"dates.closing", "status", "box_office.weeks", "people.cast"} <= fields

    staged = front(Path(report["targets"][0]["staged_path"]).read_text())
    assert validate_front_matter(staged, SCHEMA) == []
    assert staged["dates"]["closing"] == "2026-12-31"
    assert staged["status"] == "closed"
    assert staged["venues"]["broadway"][0]["end"] == "2026-12-31"
    assert staged["people"]["cast"][0]["performer"] == "Alice Example"
    assert staged["people"]["understudies"][0]["performer"] == "Under Study"
    assert staged["people"]["creative"][0]["department"] == "writing"
    assert staged["box_office"]["weekly"][0]["gross"] == 333_000
    assert any(source["id"] == "official-site" for source in staged["sources"])

    applied = run_backfill(tmp_path, show_filter="fresh", apply=True)
    assert applied["summary"]["applied"] == 1
    assert record_path.read_text(encoding="utf-8") != before
    assert (tmp_path / "backup" / "2026-12-07" / "2026" / "fresh-show-2026.md").exists()

    second = run_backfill(tmp_path, show_filter="fresh", apply=True)
    assert second["summary"]["changed"] == 0
    assert second["summary"]["applied"] == 0


def test_backfill_preserves_manual_edits_and_never_shortens_a_run(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    wiki = WikiMatch(
        pageid=1,
        title="Manual Show",
        url="https://en.wikipedia.org/wiki/Manual_Show",
        score=9,
        summary="This hand-written summary must survive.",
    )
    manual_box = BoxOffice(
        source="manual-source",
        weeks=(Week(date(2026, 1, 4), 111_000, 1000, 80.0, 8),),
        coverage_end=date(2026, 1, 4),
    )
    show = make_show(
        title="Manual Show",
        opening_date=date(2026, 1, 10),
        closing_date=date(2027, 6, 1),
        credits=(Credit(person_id="1001", role="Performer", character="Lead"),),
    )
    official = OfficialSite(
        title="Manual Show",
        url="https://manual.example/show",
        host="manual.example",
        kind="production",
        retrieved="2026-12-06",
    )
    path = write_record(
        shows,
        show,
        people=PEOPLE,
        wiki=wiki,
        box_office=manual_box,
        official=official,
    )
    text = path.read_text(encoding="utf-8")
    # Keep a hand-written gap so the test also covers preservation of a
    # schema-valid manual note outside the fields backfill knows about.
    text = text.replace(
        'gaps:\n',
        'gaps:\n  - "Manual note: do not remove this line."\n',
        1,
    )
    path.write_text(text, encoding="utf-8")

    add_entry(
        cache,
        "pb-manualshow-2026-01-10",
        "Manual Show",
        date(2026, 1, 10),
        closing=date(2026, 12, 31),
        categories=("Play",),
    )
    add_week(cache, date(2026, 1, 4), "Manual Show", gross=999_000)
    add_week(cache, date(2026, 1, 11), "Manual Show", gross=222_000)
    add_weekly_credits = CreditLine("Manual Addition", "manualadd", ("Swing",))
    write_credits(cache, "pb-manualshow-2026-01-10", understudies=(add_weekly_credits,))
    add_official(
        cache,
        "Manual Show",
        2026,
        "manual-show-2026",
        "https://new.example/",
        "2026-01-01",
    )

    report = run_backfill(tmp_path, show_filter="manual")
    changes = {change["field"]: change for change in report["targets"][0]["changes"]}
    assert "dates.closing" not in changes  # future manual closing is not shortened
    staged_text = Path(report["targets"][0]["staged_path"]).read_text(encoding="utf-8")
    staged = front(staged_text)
    assert staged["dates"]["closing"] == "2027-06-01"
    assert "This hand-written summary must survive." in staged_text
    # Existing week value is retained; only the genuinely new week is appended.
    assert staged["box_office"]["weekly"][0]["gross"] == 111_000
    assert len(staged["box_office"]["weekly"]) == 2
    assert staged["people"]["understudies"][0]["performer"] == "Manual Addition"
    # Manual official-site URL is preserved because the registry is older.
    official_row = next(source for source in staged["sources"] if source["id"] == "official-site")
    assert official_row["url"] == "https://manual.example/show"
    # A manual gap note is preserved by the round-trip serializer.
    assert "Manual note: do not remove this line." in staged["gaps"]


def test_backfill_updates_official_site_only_when_registry_is_newer(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    old_site = OfficialSite(
        title="Site Show",
        url="https://old.example/",
        host="old.example",
        kind="production",
        retrieved="2026-01-01",
    )
    path = write_record(shows, make_show(title="Site Show"), official=old_site)
    add_official(cache, "Site Show", 2026, "site-show-2026", "https://new.example/", "2026-12-01")

    report = run_backfill(tmp_path, show_filter="site-show")
    assert report["summary"]["changed"] == 1
    fields = {change["field"] for change in report["targets"][0]["changes"]}
    assert "sources.official-site.url" in fields
    staged_text = Path(report["targets"][0]["staged_path"]).read_text(encoding="utf-8")
    staged = front(staged_text)
    official = next(source for source in staged["sources"] if source["id"] == "official-site")
    assert official["url"] == "https://new.example/"
    assert official["retrieved"] == "2026-12-01"
    assert "**Official website:** [example.com](https://new.example/)" in staged_text

    applied = run_backfill(tmp_path, show_filter="site-show", apply=True)
    assert applied["summary"]["applied"] == 1
    second = run_backfill(tmp_path, show_filter="site-show")
    assert second["summary"]["changed"] == 0
    assert path.exists()


def test_state_file_advances_discovery_cutoff(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    write_record(shows, make_show())
    add_entry(cache, "pb-state-2026-11-01", "State Show", date(2026, 11, 1))
    state = tmp_path / "state.json"

    first = run_discover(
        tmp_path,
        since=date(2026, 9, 1),
        today=date(2026, 12, 7),
        apply=True,
        use_state=True,
        state_path=state,
    )
    assert first["summary"]["applied"] == 1
    assert json.loads(state.read_text())["last_success"] == "2026-12-07"

    second = run_discover(tmp_path, today=date(2026, 12, 7), use_state=True, state_path=state)
    assert second["since"] == "2026-12-07"


def test_backfill_skips_ambiguous_playbill_match(tmp_path):
    shows = tmp_path / "shows"
    cache = tmp_path / "cache"
    path = write_record(shows, make_show(title="Ambiguous Show"))
    before = path.read_text(encoding="utf-8")

    # Two entries with the same title/year and no decisive theatre/date tie.
    add_entry(cache, "pb-a", "Ambiguous Show", date(2026, 1, 10), theatre="", categories=("Play",))
    add_entry(cache, "pb-b", "Ambiguous Show", date(2026, 1, 10), theatre="", categories=("Play",))

    report = run_backfill(tmp_path, show_filter="ambiguous")
    assert report["summary"]["changed"] == 0
    assert any(
        row["reason"].startswith("ambiguous-playbill-match") for row in report["skipped"]
    )
    assert path.read_text(encoding="utf-8") == before


def test_schema_rejects_unknown_creative_department():
    data = front(render_show(make_show(), PEOPLE, THEATRES))
    data["people"]["creative"] = [
        {"department": "writing", "role": "Book Writer", "name": "A", "person_id": "1"}
    ]
    assert validate_front_matter(data, SCHEMA) == []

    data["people"]["creative"][0]["department"] = "marketing"
    assert validate_front_matter(data, SCHEMA)


def test_backfill_target_selection_covers_open_future_and_recent():
    today = date(2026, 12, 7)
    def ref(name: str, opening: date | None, closing: date | None, status: str) -> RecordRef:
        return RecordRef(
            Path(f"{name}.md"),
            name,
            name,
            name.lower(),
            opening,
            closing,
            None,
            status,
            "Booth",
            opening.year if opening else None,
        )

    records = [
        ref("a", date(2024, 1, 1), None, "open-ended"),
        ref("b", date(2025, 1, 1), date(2027, 1, 1), "closed"),
        ref("c", date(2026, 11, 1), date(2026, 11, 20), "closed"),
        ref("d", date(2000, 1, 1), date(2001, 1, 1), "closed"),
        ref("e", None, None, "never-opened"),
    ]
    selected = {record.id for record in select_backfill_targets(records, today)}
    assert selected == {"a", "b", "c"}


def test_merge_candidates_folds_matching_evidence():
    entries = {
        "pb-new-2026-01-01": ShowEntry(
            title="New Show",
            uri="production/new",
            open_date=date(2026, 1, 1),
            close_date=None,
            preview_date=None,
            venue="Booth Theatre",
            categories=("Play",),
        )
    }
    candidates = [
        Candidate(
            title="New Show",
            opening=date(2026, 1, 1),
            theatre="Booth Theatre",
            playbill_key="pb-new-2026-01-01",
            sources=("playbill-index",),
        ),
        Candidate(
            title="New Show",
            opening=None,
            theatre="Booth Theatre",
            first_week=date(2026, 1, 4),
            last_week=date(2026, 1, 11),
            sources=("playbill-weekly",),
        ),
    ]
    merged = merge_candidates(entries, candidates)
    assert len(merged) == 1
    assert merged[0].opening == date(2026, 1, 1)
    assert set(merged[0].sources) == {"playbill-index", "playbill-weekly"}
