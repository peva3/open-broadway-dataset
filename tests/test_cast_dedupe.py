from __future__ import annotations

import gzip
import json
from pathlib import Path

import yaml

from broadway_charts.cast_dedupe import (
    CastRow,
    apply_audit,
    apply_drops_to_text,
    audit_shows,
    duplicate_groups,
    group_categories,
    is_generic_role,
    name_key,
    read_show,
    resolve_group,
    role_parts,
)


def row(character: str, performer: str = "Bernadette Peters", person_id: str = "9560", index: int = 0):
    return CastRow(
        index=index,
        character=character,
        performer=performer,
        person_id=person_id,
    )


def rows(*characters: str, performer: str = "Bernadette Peters") -> list[CastRow]:
    return [row(character, performer=performer, index=index) for index, character in enumerate(characters)]


def write_show(tmp_path: Path, cast: list[dict[str, str]], show_id: str = "bway-1") -> Path:
    directory = tmp_path / "shows" / "2020"
    directory.mkdir(parents=True)
    path = directory / "test-show-2020.md"
    lines = [
        "---",
        f'id: "{show_id}"',
        'title: "Test Show"',
        'slug: "test-show-2020"',
        "sources:",
        '  - id: "playbill"',
        "    fields:",
        '      - "credits"',
        "people:",
        "  cast:",
    ]
    for item in cast:
        lines.extend(
            [
                f'    - character: "{item["character"]}"',
                f'      performer: "{item["performer"]}"',
                f'      person_id: "{item["person_id"]}"',
                "      billing: null",
                "      start: null",
                "      end: null",
                "      note: null",
            ]
        )
    lines.extend(
        [
            "  understudies: []",
            "  creative: []",
            "  producers: []",
            "  crew: []",
            "  orchestra: []",
            "  replacements: []",
            "box_office:",
            '  source: "test"',
            "  weekly: []",
            "---",
            "",
            "# Test Show",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_cache(tmp_path: Path, cast: list[dict[str, object]], show_id: str = "1") -> Path:
    directory = tmp_path / "cache"
    directory.mkdir()
    path = directory / f"{show_id}.json.gz"
    payload = {
        "cast": cast,
        "replacements": [],
        "understudies": [],
        "music": [],
        "production": [],
    }
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)
    return path


def test_exact_normalised_duplicates_are_one_group():
    group = rows("Dot", "dot", "DOT")
    assert group_categories(group) == ("exact",)
    assert len(duplicate_groups(group)) == 1


def test_exact_duplicates_keep_one_row():
    resolution = resolve_group(rows("Dot", "Dot"), ["Dot"])
    assert resolution.status == "resolved"
    assert resolution.drop_indices == (1,)
    assert resolution.keep_indices == (0,)


def test_generic_plus_specific_drops_only_the_generic_row():
    resolution = resolve_group(rows("Unnamed role", "Dot"), ["Dot"])
    assert resolution.status == "resolved"
    assert resolution.keep_indices == (1,)
    assert resolution.drop_indices == (0,)


def test_containment_prefers_the_source_backed_full_label():
    resolution = resolve_group(
        rows("Dot", "Dot, his mistress (Act I)"),
        ["Dot, his mistress (Act I)"],
    )
    assert resolution.status == "resolved"
    assert resolution.keep_indices == (1,)
    assert resolution.drop_indices == (0,)


def test_combined_source_row_replaces_fragments_and_generic_rows():
    resolution = resolve_group(
        rows(
            "Dot",
            "Dot, his mistress (Act I); Marie, his grandmother (Act II)",
            "Unnamed role",
        ),
        ["Dot, his mistress (Act I)", "Marie, his grandmother (Act II)"],
    )
    assert resolution.status == "resolved"
    assert resolution.keep_indices == (1,)
    assert resolution.drop_indices == (0, 2)


def test_legitimate_multi_role_billing_is_preserved():
    resolution = resolve_group(rows("Unemployed", "Male Chorus"), ["Unemployed", "Male Chorus"])
    assert resolution.status == "noop"
    assert resolution.drop_indices == ()
    assert resolution.keep_indices == (0, 1)


def test_missing_source_evidence_is_unresolved_and_untouched():
    resolution = resolve_group(rows("Dot", "Unnamed role"), [])
    assert resolution.status == "unresolved"
    assert resolution.drop_indices == ()


def test_generic_source_label_does_not_delete_a_specific_row():
    resolution = resolve_group(rows("Unnamed role", "Dot"), ["Unnamed role"])
    assert resolution.status == "unresolved"
    assert resolution.drop_indices == ()


def test_unsupported_specific_row_is_not_deleted():
    resolution = resolve_group(rows("Dot", "Marie"), ["Dot"])
    assert resolution.status == "unresolved"
    assert resolution.drop_indices == ()


def test_role_parts_and_generic_classification():
    parts = role_parts("Dot, his mistress (Act I); Marie, his grandmother (Act II)")
    assert "dot" in parts
    assert "marie" in parts
    assert is_generic_role("Unnamed role")
    assert is_generic_role("Singer and Dancer")
    assert not is_generic_role("Dot")


def test_name_key_matches_initials_accents_and_punctuation():
    assert name_key("J.D. Goldblatt") == name_key("JD Goldblatt") == name_key("J D Goldblatt")
    assert name_key("Marlène Danielle") == name_key("Marlene Danielle")
    assert name_key("O'Connell") == name_key("O Connell")


def test_apply_is_idempotent_on_a_synthetic_production(tmp_path: Path):
    path = write_show(
        tmp_path,
        [
            {"character": "Dot", "performer": "Bernadette Peters", "person_id": "9560"},
            {
                "character": "Dot, his mistress (Act I); Marie, his grandmother (Act II)",
                "performer": "Bernadette Peters",
                "person_id": "9560",
            },
            {"character": "Unnamed role", "performer": "Bernadette Peters", "person_id": "9560"},
        ],
    )
    write_cache(
        tmp_path,
        [
            {
                "name": "Bernadette Peters",
                "playbill_id": "bernadette-peters",
                "roles": [
                    "Dot, his mistress (Act I)",
                    "Marie, his grandmother (Act II)",
                ],
                "note": None,
            }
        ],
    )

    first = audit_shows(tmp_path / "shows", tmp_path / "cache")
    assert first.dropped_rows == 2
    changed = apply_audit(first, dry_run=False, validate=False)
    assert len(changed) == 1
    assert changed[0][1:] == (3, 1)

    text = path.read_text(encoding="utf-8")
    front = text[4 : text.find("\n---\n", 4)]
    data = yaml.safe_load(front)
    assert [item["character"] for item in data["people"]["cast"]] == [
        "Dot, his mistress (Act I); Marie, his grandmother (Act II)"
    ]

    second = audit_shows(tmp_path / "shows", tmp_path / "cache")
    assert second.dropped_rows == 0
    assert second.changed_shows == 0
    assert apply_audit(second, dry_run=False, validate=False) == []


def test_apply_removes_only_cast_lines_and_keeps_yaml_valid(tmp_path: Path):
    path = write_show(
        tmp_path,
        [
            {"character": "Dot", "performer": "Bernadette Peters", "person_id": "9560"},
            {"character": "Dot", "performer": "Bernadette Peters", "person_id": "9560"},
            {"character": "Marie", "performer": "Bernadette Peters", "person_id": "9560"},
        ],
    )
    write_cache(
        tmp_path,
        [
            {
                "name": "Bernadette Peters",
                "playbill_id": "bernadette-peters",
                "roles": ["Dot", "Marie"],
                "note": None,
            }
        ],
    )
    document = read_show(path)
    assert document is not None
    before_lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    text = apply_drops_to_text(document.text, [0], document)
    after_lines = text.splitlines(keepends=True)
    assert len(before_lines) - len(after_lines) == 7
    front = text[4 : text.find("\n---\n", 4)]
    data = yaml.safe_load(front)
    assert [item["character"] for item in data["people"]["cast"]] == ["Dot", "Marie"]


def test_source_name_can_be_present_without_roles(tmp_path: Path):
    path = write_show(
        tmp_path,
        [
            {"character": "Roxie Hart", "performer": "Ann Teeman", "person_id": "1"},
            {"character": "Unnamed role", "performer": "Ann Teeman", "person_id": "1"},
        ],
    )
    write_cache(
        tmp_path,
        [
            {
                "name": "Ann Teeman",
                "playbill_id": "ann-teeman",
                "roles": [],
                "note": None,
            }
        ],
    )
    result = audit_shows(tmp_path / "shows", tmp_path / "cache")
    assert result.unresolved_groups == 1
    assert result.dropped_rows == 0
    group = result.shows[0].groups[0]
    assert "records the performer but not their role" in group.resolution.reason
    assert path.exists()

def test_apply_syncs_only_the_body_cast_table(tmp_path: Path):
    path = write_show(
        tmp_path,
        [
            {"character": "Dot", "performer": "Bernadette Peters", "person_id": "9560"},
            {"character": "Dot", "performer": "Bernadette Peters", "person_id": "9560"},
            {"character": "Marie", "performer": "Bernadette Peters", "person_id": "9560"},
        ],
    )
    path.write_text(
        path.read_text(encoding="utf-8")
        + "## Cast\n\n| Character | Performer |\n| --- | --- |\n"
        + "| Dot | Bernadette Peters |\n| Marie | Bernadette Peters |\n\n"
        + "## Notes\n\nKeep this section untouched.\n",
        encoding="utf-8",
    )
    write_cache(
        tmp_path,
        [
            {
                "name": "Bernadette Peters",
                "playbill_id": "bernadette-peters",
                "roles": ["Dot", "Marie"],
                "note": None,
            }
        ],
    )
    result = audit_shows(tmp_path / "shows", tmp_path / "cache")
    apply_audit(result, dry_run=False, validate=False)
    text = path.read_text(encoding="utf-8")
    body = text[text.find("\n---\n", 4) + 5 :]
    assert body.count("| Dot | Bernadette Peters |") == 1
    assert "| Marie | Bernadette Peters |" in body
    assert "## Notes\n\nKeep this section untouched." in body
