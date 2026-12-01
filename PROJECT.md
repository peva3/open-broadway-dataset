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
Front matter is the machine-readable contract (`schema_version: 1`), the body
is for humans. `data/raw/` holds checksum-pinned third-party extracts and is
gitignored.

## Data principles

1. **Provenance per record.** Every file lists its sources; every source is
   documented in `docs/SOURCES.md` with its licence and limits.
2. **Gaps are explicit.** Missing data is listed under `## Data gaps`, never
   inferred or smoothed over.
3. **Measured vs judged.** Dates, counts and credits are measured; "theatre is
   probably a tryout venue" is flagged as low confidence, not stated as fact.
4. **No silent corrections.** A known-bad seed value stays visible with a flag
   until a better source replaces it.
5. **People are entities, not strings.** Credit rows carry `person_id` today and
   will be resolved to canonical person files next.

## Known seed-data problems

- The seed (Open Broadway Data, IBDB-derived) assigns tryout theatres to some
  openings. *Show Boat* 1927 is filed at the National Theatre, Washington DC;
  it opened at the Ziegfeld Theatre, New York. Flagged `theatre-outside-new-york`.
- Understudies/swings are effectively absent from the seed (0% of productions).
- Orchestra credits exist for only ~6% of productions.
- Duplicate person records exist for the same actor (e.g. "Robert Faricy" and
  "Robert Farley" in *Show Boat*). Entity resolution is a later phase.
