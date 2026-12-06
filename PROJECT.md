# PROJECT.md — Open Broadway Dataset

## What this is

A flat-file, open dataset of every Broadway production since *Show Boat*
(1927-12-27): one Markdown file per production, with a structured front matter
contract and a human-readable body. The corpus is the canonical artifact; any
database, API or website is a derived consumer.

## Non-goals

- Off-Broadway and tours as first-class records (future, separate corpus).
- A relational database as the seed. Databases are exports of the Markdown.
- Frontend or API code in this repository. Those live in
  `open-broadway-web`.

## Canonical record

`data/shows/<opening-year>/<slug>.md`. Front matter is schema v4; the body is for
humans. `data/raw/` holds checksum-pinned third-party extracts and is gitignored;
`data/cache/` holds enrichment caches and is also gitignored.

## Current coverage (2026-12-06 build)

7,360 generated files: 7,178 seed productions, 182 runs discovered from weekly
box office since 2021, and 25 later runs merged back into their seed records.
3,561 have a matched Wikipedia article (2,314 with a plot); 2,966 have plot text
or a Playbill synopsis. 1,932 have a weekly box-office series (63,721 weeks);
2,191 have structured award records (15,843 rows); 7,081 carry cast credits
(2,555 with understudies or swings). 7,208 have a verified New York house; 45 have
no opening date and 47 never opened.

The corpus contains 459,338 credit rows across 102,081 distinct person ids. The
largest remaining gaps are orchestra (6,422 productions), crew (3,078),
understudies (4,805), replacements (6,302) and pre-1950 depth. These gaps are
source-limited, not parser-limited; the measured ceiling is in
`docs/SOURCES.md`.

## Data principles

1. **Schema completeness.** Every field the dataset may need exists in every
   file, even when null, so new sources can fill it without a migration.
2. **Provenance per record.** Every file lists its contributing sources in
   `sources:`; every source is documented in `docs/SOURCES.md`.
3. **Broadway is the core.** The New York run is primary. Pre-Broadway previews
   and tryouts live in `venues.pre_broadway` and never replace the Broadway house.
4. **Gaps are explicit.** Missing data is listed under `## Data gaps`, never
   inferred or smoothed over.
5. **Measured vs judged.** Dates, counts and credits are measured; a probable
   tryout venue is flagged as low confidence, not stated as fact.
6. **No silent corrections.** A known-bad seed value stays visible with a flag
   until a better source replaces it.
7. **People are entities.** Credit rows carry stable `person_id` values; derived
   consumers merge exact normalized-name duplicates and keep aliases.

## Known seed-data problems

- The seed assigns tryout theatres to some openings. The renderer moves
  non-New-York venues into `venues.pre_broadway` and flags the record.
- Understudies/swings are effectively absent from the seed; Playbill and
  archived IBDB supply them for the modern era.
- Orchestra credits are sparse before the modern era.
- Duplicate person records exist for the same actor. Merging is conservative:
  exact normalized names only, with aliases preserved.
- The seed ends in 2020. `discover.py` adds runs found in weekly grosses, but a
  short run with no reported week can still be missing.
- Weekly box office merges Playbill (1985→present), CORGIS (1990–2016) and
  Variety (1948–1961). A series may stop early without implying the run ended.
- Tony Awards come from the official site, 1947–2026. Linking is title plus
  ceremony window; unresolved records keep printed text and no id.
