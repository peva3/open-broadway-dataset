import gzip
import json
from pathlib import Path

from broadway_charts.playbill_synopsis import (
    Synopsis,
    cache_path,
    cached,
    load,
    parse_synopsis,
    save,
)

PAGE = """
<div class="bsp-bio-text"><b>SYNOPSIS:</b> Two families in 1870s Russia &mdash;
argue about the future while the present slips away .</div>
<div class="bsp-bio-text"><b>OTHER:</b> not a synopsis</div>
"""


def test_parse_strips_markup_and_repairs_spacing():
    text = parse_synopsis(PAGE)

    assert text.startswith("Two families in 1870s Russia")
    assert "—" in text
    assert "away." in text
    assert "&mdash;" not in text


def test_parse_returns_none_without_synopsis():
    assert parse_synopsis('<div class="bsp-bio-text">Cast list only</div>') is None


def test_parse_ignores_empty_synopsis():
    assert parse_synopsis('<div class="bsp-bio-text"><b>SYNOPSIS:</b>  </div>') is None


def test_cache_round_trip(tmp_path: Path):
    path = cache_path(tmp_path, "bway-1")
    save(path, Synopsis(text="A plot.", source="playbill", url="https://playbill.com/x"))

    loaded = cached(tmp_path, "bway-1")

    assert loaded == Synopsis(text="A plot.", source="playbill", url="https://playbill.com/x")


def test_cache_stores_misses(tmp_path: Path):
    path = cache_path(tmp_path, "bway-2")
    save(path, None)

    assert path.is_file()
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        assert json.load(handle) == {"text": None}
    assert load(path) is None
    assert cached(tmp_path, "bway-2") is None
