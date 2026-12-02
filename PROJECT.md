# PROJECT.md — Broadway Charts

Project-specific facts. The rules live in `AGENTS.md`; this file says what this
project is, so agents do not have to infer it.

## What this is

A flat-file, open dataset of every Broadway production since *Show Boat*
(1927-12-27), designed to power a visually dense, infographic-style website
(inspired by usefulcharts.com). Wikipedia/IMDb usefulness, but visual first.

## Non-goals (for now)

- Off-Broadway and tours as first-class records (later, separate corpus).
- A relational database before the flat files are populated (they are the
  canonical source; the database is an export).
- Front-end work before the dataset has coverage.

## Canonical record

One markdown file per production: `data/shows/<opening-year>/<slug>.md`.
Front matter is the machine-readable contract (`schema_version: 2`), the body
is for humans. `data/raw/` holds checksum-pinned third-party extracts and is
gitignored; `data/cache/` holds enrichment caches and is also gitignored.

## Current coverage (2026-12-01 build)

7,360 generated files: 7,178 seed productions, 182 runs discovered from weekly
box office since 2021, and 25 later runs merged back into their seed
records. 3,561 have a matched Wikipedia article, 2,314 of those a plot section plus 652 Playbill synopses (2,966 with plot text),
1,425 have a weekly box-office series, 2,191 have structured award records,
and 7,068 carry cast credits (2,421 with understudies or swings). 7,208 have a
verified New York house; the rest are held in `venues.pre_broadway` or still lack
a venue. 45 have no opening date (never-opened projects and one discovered run).

## Data principles

1. **Schema completeness.** Every field the site may need exists in every file,
   even when null, so trade-paper and newspaper sourcing can fill it later
   without a migration.
2. **Provenance per record.** Every file lists its sources in `sources:`; every
   source is documented in `docs/SOURCES.md` with its licence and limits.
3. **Broadway is the core.** A production's New York run is the primary record.
   Pre-Broadway previews, tryouts and workshops are secondary: they live in
   `venues.pre_broadway` and never replace the Broadway house.
4. **Gaps are explicit.** Missing data is listed under `## Data gaps`, never
   inferred or smoothed over.
5. **Measured vs judged.** Dates, counts and credits are measured; "theatre is
   probably a tryout venue" is flagged as low confidence, not stated as fact.
6. **No silent corrections.** A known-bad seed value stays visible with a flag
   until a better source replaces it.
7. **People are entities, not strings.** Credit rows carry `person_id` today and
   will be resolved to canonical person files next.

## Known seed-data problems

- The seed (Open Broadway Data, IBDB-derived) assigns tryout theatres to some
  openings. *Show Boat* 1927 is filed at the National Theatre, Washington DC;
  it opened at the Ziegfeld Theatre, New York. The renderer moves non-New-York
  venues into `venues.pre_broadway` and flags `non-new-york-venue`.
- Understudies/swings are effectively absent from the seed (0% of productions).
- Orchestra credits exist for only ~6% of productions.
- Duplicate person records exist for the same actor (e.g. "Robert Faricy" and
  "Robert Farley" in *Show Boat*). Entity resolution is a later phase.
- Weekly box office is compiled from Playbill's weekly tables (cached from
  1985-06-09 through the present week) with the pinned CORGIS extract
  (1990–2016) as a fallback. Sources are merged per week, Playbill first.
- Tony Awards records come from the official American Theatre Wing site for
  every ceremony 1947–2026. Linking is title plus ceremony window; a record
  whose production or person cannot be resolved keeps its printed text and no
  id, so the gap stays visible instead of attaching to the wrong show.
- Person ids in Tony records only resolve for productions with cast credits in
  the seed (mostly pre-2021). Discovered runs have no credits yet, so their
  person-level awards stay unlinked even when the show links.
