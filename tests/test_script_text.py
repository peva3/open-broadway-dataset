from pathlib import Path

import pytest

from broadway_charts.script_text import (
    Script,
    check_public_domain,
    destination,
    looks_like_script,
    render_markdown,
)


def script(**overrides) -> Script:
    data = {
        "show_id": "bway-1",
        "title": "The Front Page",
        "slug": "the-front-page-1928",
        "year": 1928,
        "identifier": "frontpage0000char",
        "edition_year": 1928,
        "url": "https://archive.org/details/frontpage0000char",
        "kind": "markdown",
        "text": "ACT I\n\nA newsroom.\n\nACT II\n\nACT III\n",
    }
    data.update(overrides)
    return Script(**data)


def test_scripts_are_stored_per_year_outside_the_show_file():
    path = destination(Path("data/scripts"), script())
    assert path == Path("data/scripts/1928/the-front-page-1928.md")
    pdf = destination(Path("data/scripts"), script(kind="pdf"))
    assert pdf.suffix == ".pdf"


def test_copyrighted_editions_are_refused():
    with pytest.raises(ValueError, match="not public domain"):
        check_public_domain(1931)


def test_script_front_matter_names_show_and_edition():
    text = render_markdown(script())
    head = text.split("---")[1]
    assert 'show_id: "bway-1"' in head
    assert "edition_year: 1928" in head
    assert "public_domain: true" in head
    assert "source_identifier: \"frontpage0000char\"" in head
    assert "ACT I" in text


def test_script_detection_needs_repeated_act_or_scene_headings():
    assert looks_like_script("ACT I\nACT II\nACT III\n")
    assert looks_like_script("CHARACTERS\nACT I\nSCENE: 2\n")
    assert not looks_like_script("A novel about the theatre.\n\nChapter one.")
