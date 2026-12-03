# Broadway Charts

An open, visual timeline of every Broadway production since *Show Boat* (1927):
a Wikipedia/IMDb-style database of shows, built as a flat-file dataset first and
a highly visual infographic site second. The reference point for the visual
language is [usefulcharts.com](https://usefulcharts.com/) — dense, legible,
chart-first, not a generic web app.

**Status:** data build. 7,360 productions are indexed: 7,178 from the seed
(including undated never-opened projects), 182 runs discovered in weekly
box-office reports since 2021, and 25 later runs folded back into seed records
that the 2020 cut-off had marked never-opened. 3,561 have a matched Wikipedia
article (2,314 with a plot section), a further 652 carry a Playbill
synopsis, 1,932 have a weekly box-office series (1948–1961 supplied by
Variety's printed reports), 2,191 have structured award records (Tony and other
New York award bodies), and 7,081 carry cast credits (2,554 with understudies or
swings).
The front end comes after the dataset is populated.

## Quick start

```bash
python3 scripts/fetch_sources.py        # download + verify the seed extract and grosses
python3 -m pytest                       # pipeline tests
PYTHONPATH=src python3 -m broadway_charts stats
PYTHONPATH=src python3 -m broadway_charts enrich     # resolve Wikipedia articles (cached)
PYTHONPATH=src python3 -m broadway_charts boxoffice  # Playbill weekly grosses, 1985→present
PYTHONPATH=src python3 -m broadway_charts awards     # Tony nominations and wins, 1947→present
PYTHONPATH=src python3 -m broadway_charts vault      # Playbill cast, understudies and production credits
PYTHONPATH=src python3 -m broadway_charts generate --min-year 1927
PYTHONPATH=src python3 -m broadway_charts export-web  # static JSON export of the read store
```

The generated data lives in `data/shows/<year>/<slug>.md`, one file per
production.
Public-domain scripts are kept separately in
`data/scripts/<year>/<slug>.md` (see `docs/SCRIPTS.md`), so a full play never
inflates the production record. `data/raw/` is fetched, checksum-pinned and never committed.
Enrichment caches live in `data/cache/` and are also gitignored, so a rerun is
cheap.

## Web application

The read API and frontend are a separate layer; Markdown remains the seed and
export format.

```bash
# everything (PostgreSQL, API, web)
docker compose up --build

# or locally
python3 -m pip install -e ".[web]"
PYTHONPATH=src python3 -m broadway_charts.web.importer --database sqlite:///data/broadway.db
PYTHONPATH=src uvicorn broadway_charts.web.app:create_app --factory --port 8000
cd web && npm install && npm run dev
```

The API is at `http://localhost:8000` (OpenAPI at `/docs`); the app is at
`http://localhost:3000`. Visual direction and page rules live in
[`DESIGN.md`](DESIGN.md).

## What a data file contains

YAML front matter (`schema_version: 4`) is the machine-readable contract. Every
field is present even when no source has supplied a value, so later passes can
fill gaps without changing the schema:

- identity, dates, counts, runtime, revival status
- `venues.broadway` and a separate `venues.pre_broadway` block — a non-New-York
  tryout house is never presented as the Broadway run
- cast by character, plus understudies, swings, standbys, creative team,
  producers, crew, orchestra and replacements
- `box_office` totals plus the full weekly series (gross, attendance, capacity,
  performances)
- Wikipedia summary, plot and awards text with article attribution
- Award records: ceremony year, award body, category, result, recipient, linked
  production and person ids
- source material, adaptations, recordings, flags, gaps and sources

The body repeats the same data as human-readable tables: run dates, cast by
character, understudies/swings, music, direction, design, producing, crew,
orchestra, box office, Tony Awards, adaptations, plot, data gaps and sources. A
missing section always says so and is listed under **Data gaps** — a blank is
never allowed to look like a zero.

## Documentation

- [DEEPDIVE.md](DEEPDIVE.md) — architecture, data flow, decisions
- [TODO.md](TODO.md) — chunked build plan and progress
- [docs/SOURCES.md](docs/SOURCES.md) — every data source, its licence and limits
- [CONTRIBUTING.md](CONTRIBUTING.md) — how changes are made here

## Scope

- **In:** Broadway productions in New York, opening on or after 1927-12-27.
- **Secondary:** pre-Broadway previews, tryouts and workshops, recorded in
  `venues.pre_broadway` when a source names a venue outside New York.
- **Out for now:** Off-Broadway (a separate corpus later), tours as first-class
  records, and non-English-language productions on Broadway.

## Licence

Code: MIT (see [LICENSE](LICENSE)). Data: compiled from several sources whose
terms differ (Open Broadway Data/IBDB, Wikipedia, CORGIS); there is no single
blanket licence. Every generated file lists its sources under `sources:`. See
[docs/SOURCES.md](docs/SOURCES.md) before redistributing the data files.
