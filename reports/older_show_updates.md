# Older-show update watch

This report tracks maintenance changes to productions that opened before 2000. The weekly automation appends a dated section after each run, naming the changed fields and the source IDs recorded in the production's front matter. Source IDs identify the evidence layer in the record; they do not imply row-level provenance for every credit.

## 2026-12-26

The December 26 refresh matched 7,088 Playbill Vault productions and populated credit caches. Backfill then applied cached Playbill credits to historical records that were missing cast or creative information. No new archive scrape was introduced for these records. Existing Variety, Best Plays and Wikipedia fields remain part of their source trail.

| Production | Opened | Changed fields | Source IDs in updated record |
|---|---:|---|---|
| The White Eagle | 1927 | cast 1 → 118; creative 2 → 13; closing 1928-02-04 | `obd-ibdb-2020`, `playbill`, `variety`, `bestplays` |
| The Second Little Show | 1930 | cast 0 → 16; creative 2 → 5; producers 1 → 3; closing 1930-10-25; added Playbill source | `obd-ibdb-2020`, `wikipedia`, `bestplays`, `playbill` |
| The Vanderbilt Revue | 1930 | added Book Writer credit (S M Herzig) | `obd-ibdb-2020`, `playbill`, `ibdb-wayback` |
| Who's Who | 1938 | added Lyricist credit (June Carroll) | `obd-ibdb-2020`, `playbill`, `ibdb-wayback` |
| Chicago | 1996 | crew 132 → 148; box-office weeks 1,492 → 1,495 | `obd-ibdb-2020`, `wikipedia`, `playbill`, `ibdb-wayback`, `official-site`, weekly box-office sources, `tonyawards` |
| The Lion King | 1997 | crew 137 → 170; box-office weeks 1,439 → 1,442 | `obd-ibdb-2020`, `wikipedia`, `playbill`, `ibdb-wayback`, `official-site`, weekly box-office sources, `tonyawards` |

The two 1930s revues and the two current long-runners were refreshed in the same run. *Chicago* and *The Lion King* were not historical gaps; they were open productions receiving current crew and weekly gross updates.

## 2026-12-28

The December 28 backfill reviewed 336 targets. One production changed (Dolly: A True Original Musical, opened 2027), and **0 changed productions opened before 2000**. No historical record required source attribution this run.

One pre-2000 target was skipped rather than changed: *The Pirates of Penzance* (1936, Majestic Theatre) had an ambiguous Playbill match (6667, 6668), so no historical fields were updated.

| Production | Opened | Changed fields | Source IDs in updated record |
|---|---:|---|---|
| None | — | — | — |

## Watch protocol

Each weekly run should:

- list every changed production opening before 2000
- record the changed fields
- record the source IDs present in the updated front matter
- note any ambiguity that prevented clean source attribution
- append the section here before the maintenance commit is pushed
