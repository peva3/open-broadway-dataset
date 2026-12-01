import csv
import json
from pathlib import Path

from broadway_charts.cli import main

SHOW_HEADERS = [
    "id", "title", "opening_date", "closing_date", "previews_date", "theatre_id",
    "theatre_name", "show_type_simple", "show_type", "production_type_simple", "revival",
    "n_performances", "intermissions", "run_time", "show_never_opened", "pre_broadway",
    "other_titles",
]


def write_rows(path: Path, headers: list[str], rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(headers)
        writer.writerows(rows)


def make_dataset(directory: Path, extra_shows: list[list[str]] | None = None) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    write_rows(
        directory / "shows.csv",
        SHOW_HEADERS,
        [[
            "7129", "Show Boat", "1927-12-27 00:00:00", "1929-05-04 00:00:00", "",
            "1225", "Ziegfeld Theatre", "Musical", "Musical", "Original", "0", "572", "1",
            "0", "0", "0", "",
        ]]
        + (extra_shows or []),
    )
    write_rows(
        directory / "person.csv",
        ["id", "f_name", "m_name", "l_name", "url", "name_nickname", "name_suffix"],
        [["7", "charles", "", "winninger", "/people/Charles-Winninger/", "", ""]],
    )
    write_rows(
        directory / "theatres.csv",
        ["id", "name", "address_locality", "street_address", "capacity"],
        [["1225", "Ziegfeld Theatre", "New York", "141 W 54th St", "1600"]],
    )
    write_rows(directory / "role.csv", ["id", "name"], [["1", "Performer"]])
    write_rows(
        directory / "shows_roles_link.csv",
        ["person_id", "show_id", "role_id", "extra_data", "url"],
        [["7", "7129", "1", "Cap'n Andy", ""]],
    )
    return directory


def test_generate_writes_one_file_and_tolerates_missing_enrichment(tmp_path):
    data = make_dataset(tmp_path / "raw")
    out = tmp_path / "shows"
    code = main(
        [
            "generate", "--data", str(data), "--out", str(out),
            "--wiki", str(tmp_path / "absent-index.json"),
            "--grosses", str(tmp_path / "absent-grosses.csv"),
            "--playbill", str(tmp_path / "absent-playbill"),
            "--vault", str(tmp_path / "absent-entries.json"),
            "--credits", str(tmp_path / "absent-credits"),
            "--dramanerds", str(tmp_path / "absent-dramanerds"),
        ]
    )
    assert code == 0
    files = list(out.rglob("*.md"))
    assert [path.name for path in files] == ["show-boat-1927.md"]
    text = files[0].read_text(encoding="utf-8")
    assert 'id: "bway-7129"' in text
    assert "Cap'n Andy" in text
    assert "No weekly grosses recorded." in text


def test_generate_merges_wikipedia_and_box_office(tmp_path):
    data = make_dataset(tmp_path / "raw")
    out = tmp_path / "shows"
    index = tmp_path / "index.json"
    index.write_text(
        json.dumps(
            {
                "7129": {
                    "pageid": 429885,
                    "title": "Show Boat",
                    "url": "https://en.wikipedia.org/wiki/Show_Boat",
                    "score": 9,
                    "summary": "Show Boat is a musical.",
                    "plot": "The Cotton Blossom arrives.",
                    "awards": None,
                }
            }
        ),
        encoding="utf-8",
    )
    grosses = tmp_path / "grosses.csv"
    with grosses.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "Date.Day", "Date.Full", "Date.Month", "Date.Year", "Show.Name", "Show.Theatre",
            "Show.Type", "Statistics.Attendance", "Statistics.Capacity", "Statistics.Gross",
            "Statistics.Gross Potential", "Statistics.Performances",
        ])
        writer.writerow(["", "12/28/1927", "", "1927", "Show Boat", "Broadway", "Musical",
                         2000, 90, 100000, 0, 8])
    code = main(
        ["generate", "--data", str(data), "--out", str(out),
         "--wiki", str(index), "--grosses", str(grosses), "--id", "7129",
         "--playbill", str(tmp_path / "absent-playbill"),
         "--vault", str(tmp_path / "absent-entries.json"),
         "--credits", str(tmp_path / "absent-credits"),
         "--dramanerds", str(tmp_path / "absent-dramanerds")]
    )
    assert code == 0
    text = next(out.rglob("*.md")).read_text(encoding="utf-8")
    assert "Show Boat is a musical." in text
    assert "| Reported weeks | 1 |" in text
    assert "wikipedia" in text


def test_stats_reports_coverage(tmp_path, capsys):
    data = make_dataset(tmp_path / "raw")
    assert main(["stats", "--data", str(data)]) == 0
    output = capsys.readouterr().out
    assert "productions selected since 1927: 1" in output
    assert "with cast" in output


def test_never_opened_production_is_undated_and_has_no_box_office(tmp_path):
    data = make_dataset(
        tmp_path / "raw",
        extra_shows=[[
            "900", "Company", "", "", "2020-03-02 00:00:00", "1225",
            "Ziegfeld Theatre", "Musical", "Musical", "Revival", "1", "0", "0",
            "0", "1", "0", "",
        ]],
    )
    out = tmp_path / "shows"
    grosses = tmp_path / "grosses.csv"
    grosses.write_text(
        "Date.Full,Show.Name,Show.Theatre,Statistics.Attendance,"
        "Statistics.Capacity,Statistics.Gross,Statistics.Performances\n"
        "12/31/1995,Company,Broadway,8000,90,500000,8\n",
        encoding="utf-8",
    )
    code = main(
        [
            "generate", "--data", str(data), "--out", str(out),
            "--wiki", str(tmp_path / "absent-index.json"),
            "--grosses", str(grosses),
            "--playbill", str(tmp_path / "absent-playbill"),
            "--vault", str(tmp_path / "absent-entries.json"),
            "--credits", str(tmp_path / "absent-credits"),
            "--dramanerds", str(tmp_path / "absent-dramanerds"),
        ]
    )
    assert code == 0
    path = out / "undated" / "company.md"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "No weekly grosses recorded." in text
    assert "weeks: 0" in text
