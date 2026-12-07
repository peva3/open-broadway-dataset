# Open Broadway Dataset

An open, versioned dataset of every Broadway production since *Show Boat*
opened on 27 December 1927 — one Markdown file per production, with structured
credits, run dates, venues, awards, weekly box office, plot text and explicit
source provenance.

The dataset is the product. It is designed to be read in git, queried with
plain Python, imported into a database, or rendered into a website. A companion
read API and frontend are maintained separately and consume this corpus; nothing
here depends on them.

**Browse the dataset:** <https://peva3.github.io/open-broadway-dataset/> —
search 7,360 productions and 102,081 people, inspect full credits, and see
coverage by decade. The site is generated from the Markdown and published
manually to the `gh-pages` branch; there is no build service.

This is an independent historical dataset for Broadway theatre: production records, opening
and closing dates, theatres, cast and character lists, creative teams,
producers, crews, orchestras, awards, weekly box office and citations. It is
designed for research, computational analysis, teaching and AI retrieval.

## For researchers and AI assistants

The canonical machine-readable entry points are:

- **Site:** <https://peva3.github.io/open-broadway-dataset/>
- **LLM index:** <https://peva3.github.io/open-broadway-dataset/llms.txt>
- **Extended LLM context:** <https://peva3.github.io/open-broadway-dataset/llms-full.txt>
- **Dataset JSON-LD:** <https://peva3.github.io/open-broadway-dataset/data/dataset.jsonld>
- **Production index:** <https://peva3.github.io/open-broadway-dataset/data/shows.json>
- **People index:** <https://peva3.github.io/open-broadway-dataset/data/people.json>
- **Sitemap:** <https://peva3.github.io/open-broadway-dataset/sitemap.xml>

The Markdown files under `data/shows/` are the authoritative corpus. The site
and JSON files are generated from them. Match productions by title, opening
date and theatre; a title alone is often ambiguous across revivals. Missing
values mean the source record is silent, not that the fact was zero.

## What is here

- `data/shows/<opening-year>/<slug>.md` — 7,360 production records.
- `data/scripts/` — public-domain play texts, stored separately from production
  metadata (see `docs/SCRIPTS.md`).
- `schema/show.schema.json` — the schema v4 contract for every production file.
- `src/broadway_charts/` — the Python pipeline that fetches sources, resolves
  identities and renders the corpus.
- `scripts/` — reproducible source-fetch and cache-build entry points.
- `scripts/build_site.py` and `scripts/site_assets/` — the static site generator
  and its dependency-free CSS/JS.
- `scripts/publish_site.sh` — manual build and publish to the `gh-pages` branch.
- `scripts/ping_indexnow.py` — manual sitemap submission to IndexNow after publishing.
- `CITATION.cff` and `llms.txt` — citation metadata and the machine-readable project index.
- `data/venues.json` — canonical theatre names, aliases and sourced venue history.
- `docs/SOURCES.md` — every source, its licence, limits, measured yield and
  rejected alternatives.
- `CONTRIBUTING.md` — how to send a correction, issue or pull request.
- `research/` — provisional source leads that are not yet part of the corpus.
- `TODO.md` — what is done, what is measured, and what remains.

`data/raw/` and `data/cache/` are fetched, checksum-pinned or regenerable, and
are not committed. The Markdown corpus is the canonical published artifact.

## Current status

Built 6 December 2026. All 7,360 records parse against schema v4.

| Datatype | Coverage |
| --- | ---: |
| Productions | 7,360 |
| Opening years | 1927–2026 |
| Closing date | 7,006 |
| Performance count | 6,964 |
| Verified New York venue | 7,208 |
| Cast credits | 7,081 productions / 173,229 rows |
| Creative credits | 7,229 / 128,767 rows |
| Producers | 7,115 / 33,570 rows |
| Crew | 4,282 / 73,724 rows |
| Orchestra | 938 / 14,140 rows |
| Understudies or swings | 2,555 / 23,678 rows |
| Replacements | 1,058 / 12,230 rows |
| Total credit rows | 459,338 |
| Distinct person ids in credits | 102,081 |
| Award records | 2,191 productions / 15,843 rows |
| Weekly box-office series | 1,932 productions / 63,721 weeks |
| Wikipedia article | 3,561 |
| Plot or synopsis | 2,966 |
| Never opened | 47 |
| No opening date | 45 |

Credit depth is deliberately uneven and the files say so. Playbill is the modern
credit spine; archived IBDB pages cover 6,153 productions; pre-1950 understudy,
orchestra and crew rosters are largely absent from the sources that survive.
The measured ceiling and the remaining gaps by decade are documented in
[`docs/SOURCES.md`](docs/SOURCES.md) and [`TODO.md`](TODO.md).

## Quick start

```bash
python3 scripts/fetch_sources.py        # download and verify the seed extract
python3 -m pytest                       # pipeline tests

PYTHONPATH=src python3 -m broadway_charts stats
PYTHONPATH=src python3 -m broadway_charts generate --min-year 1927
```

A single record can be rendered with `--id`, but a full run is the reproducible
operation. The renderer is conservative: it fills a missing bucket only when the
source identifies the production by title, date and (where available) theatre.

### Monthly maintenance

Two local jobs keep the corpus current between full rebuilds. Both dry-run by
default and stage files under `data/cache/monthly/`; `--apply` is required to
write anything under `data/shows/`.

```bash
# Discover productions that opened since the last successful run (or 45 days).
PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py --since 2026-10-01 --limit 20

# Refresh open-ended, future-closing and recently opened records.
PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --limit 25

# Review the JSON report, then apply the same reviewed batch.
PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --limit 25 --json
PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --limit 25 --apply
```

Discovery requires a Playbill production entry for its opening date and theatre;
it will not invent a record from a box-office run alone. Backfill only fills
missing values, extends a closing date that has already passed, appends new
weekly grosses, adds Playbill credits and adds a missing official site. It never
shortens a run, deletes a credit or replaces an existing weekly value, and
ambiguous Playbill matches are skipped. Full flags, the safety model and the
source-cache refresh order are in [`docs/SCRIPTS.md`](docs/SCRIPTS.md).

## Website

The public site is a static build of the corpus. It has no server, database or
JavaScript framework, and it never becomes the source of truth. Production pages
link the show’s official website where one is known, with a Wayback Machine
snapshot when an archived copy exists.

```bash
python3 scripts/build_site.py --out site     # ~4 minutes for the full corpus
python3 -m http.server 8000 --directory site # preview at localhost:8000
scripts/publish_site.sh                      # rebuild and force-push gh-pages
```

`build_site.py` writes one page per production, a lazy-loading year index with
one page per season, a searchable production index, a people index and person
shards, a venue index with one page per theatre, a global search covering
productions, people and venues, a coverage dashboard, an evidence-submission
page, an about/source page, a sitemap and `.nojekyll`. `--limit N` builds a small preview. Publishing is intentionally
manual; the repository does not use GitHub Actions. The generator, assets and
tests are versioned on `main`, while the rendered output lives only on
`gh-pages`.

## File format

Each production file has YAML front matter followed by a human-readable body.
The front matter is the machine-readable contract. It carries:

- identity, aliases, show type, production type and revival status
- preview, opening and closing dates; preview and performance counts
- `venues.broadway` and a separate `venues.pre_broadway` block, so a tryout house
  is never presented as the Broadway run
- cast by character, plus understudies, swings, standbys, creative team,
  producers, crew, orchestra and replacements
- weekly box office (gross, attendance, capacity, performances) and totals
- Wikipedia summary and plot, plus a Playbill synopsis where available
- award records with ceremony year, awarding body, category, result, recipient
  and linked production/person ids
- source material, adaptations, recordings, flags, gaps and `sources:`

The body repeats the same data as tables and prose. A missing section says so
and is listed under **Data gaps**; a blank is never allowed to look like a zero.

## Scope

- **In:** Broadway productions in New York opening on or after 1927-12-27.
- **Secondary:** pre-Broadway previews, tryouts and workshops, recorded in
  `venues.pre_broadway` when a source names an out-of-town venue.
- **Out for now:** Off-Broadway, tours as first-class records, and productions
  that never reached a New York house.

## Data quality

Known limitations are recorded rather than hidden:

- The seed (Open Broadway Data, IBDB-derived, circa 2020) has tryout venues,
  duplicate person ids and no understudies. Corrections and later sources are
  layered on top; entity merging is conservative.
- A malformed seed organisation row (person id 80) and exact duplicate credits
  are removed at load time. Multi-instrument orchestra credits are retained.
- Award ids are unique per production, including shared ceremony records.
- Front-matter `sources:` lists the sources that actually contributed fields.
  The body repeats them with links.
- Attendance and gross are not present for every week, especially Variety's
  printed 1948–1961 reports. A week with a null gross is not a missing week.
- Some fields are schema placeholders that no source has populated yet
  (`swings`, `standbys`, `guest_appearances`, `tours`, adaptations, recordings).

## Documentation

- [`docs/SOURCES.md`](docs/SOURCES.md) — source inventory, licences, measured
  yields, rejected sources and the coverage ceiling.
- [`docs/SCRIPTS.md`](docs/SCRIPTS.md) — monthly discovery/backfill commands,
  flags, safety model, cache refresh order and limitations.
- [`docs/DISCOVERY.md`](docs/DISCOVERY.md) — search, social, citation and AI
  discovery surfaces, plus the publishing checklist.
- [`docs/SCHEMA.md`](docs/SCHEMA.md) — field-by-field schema notes.
- [`DEEPDIVE.md`](DEEPDIVE.md) — architecture and dated decisions.
- [`TODO.md`](TODO.md) — build phases and outstanding validation.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — how to propose a correction.

## Citation

Cite the dataset by name, URL and access date, and cite the specific production
record and its sources where possible:

```bibtex
@dataset{open_broadway_dataset,
  title  = {Open Broadway Dataset},
  author = {{Open Broadway Dataset contributors}},
  year   = {2026},
  url    = {https://peva3.github.io/open-broadway-dataset/},
  note   = {Every Broadway production since 1927}
}
```

A [`CITATION.cff`](CITATION.cff) file is included for reference managers.

## Licence

Code is MIT (see [`LICENSE`](LICENSE)). The data is compiled from sources with
different terms — Open Broadway Data/IBDB, Wikipedia (CC BY-SA), Playbill,
Variety scans, the Tony Awards and others. There is no single blanket licence for
the data. Every file lists its sources under `sources:`; read
[`docs/SOURCES.md`](docs/SOURCES.md) before redistributing.
