# Broadway Charts

An open, visual timeline of every Broadway production since *Show Boat* (1927):
a Wikipedia/IMDb-style database of shows, built as a flat-file dataset first and
a highly visual infographic site second. The reference point for the visual
language is [usefulcharts.com](https://usefulcharts.com/) — dense, legible,
chart-first, not a generic web app.

**Status:** data build. The front end comes after the dataset is populated.

## Quick start

```bash
python3 scripts/fetch_sources.py        # download + verify the seed extract
python3 -m pytest                       # pipeline tests
PYTHONPATH=src python3 -m broadway_charts stats
PYTHONPATH=src python3 -m broadway_charts generate --min-year 1927
```

The generated data lives in `data/shows/<year>/<slug>.md`, one file per
production. `data/raw/` is fetched, checksum-pinned and never committed.

## What a data file contains

YAML front matter with machine-readable fields (dates, theatre, performances,
flags, sources), then human-readable sections: run dates, cast by character,
understudies/swings, music, direction, design, producing, crew, orchestra, and
a **Data gaps** list. A missing section is always explained in Data gaps — a
blank is never allowed to look like a zero.

## Documentation

- [DEEPDIVE.md](DEEPDIVE.md) — architecture, data flow, decisions
- [TODO.md](TODO.md) — chunked build plan and progress
- [docs/SOURCES.md](docs/SOURCES.md) — every data source, its licence and limits
- [CONTRIBUTING.md](CONTRIBUTING.md) — how changes are made here

## Scope

- **In:** Broadway productions in New York, opening on or after 1927-12-27.
- **Out for now:** Off-Broadway (a separate corpus later), tours as first-class
  records, and non-English-language productions on Broadway.

## Licence

Code: MIT (see [LICENSE](LICENSE)). Data: **not yet settled** — the seed extract
is IBDB-derived and carries no licence. See [docs/SOURCES.md](docs/SOURCES.md)
before redistributing the data files.
