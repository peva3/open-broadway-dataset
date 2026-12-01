---
schema_version: 2
id: "pb-isthisaroom-2021-09-26"
title: "Is This A Room"
slug: "is-this-a-room"
aliases: []
show_type: null
production_type: "original"
is_revival: false
status: "closed"
dates:
  preview_start: null
  opening: null
  closing: "2021-11-28"
counts:
  previews: null
  performances: 26
  intermissions: null
runtime_minutes: null
venues:
  broadway: []
  pre_broadway:
    flagged: true
    engagements:
      - name: "Lyceum Theatre"
        city: "London"
        start: null
        end: "2021-11-28"
        note: "Recorded as the production's venue in the seed source; treated as a pre-Broadway engagement because it is outside New York."
  tours: []
people:
  cast: []
  understudies: []
  swings: []
  standbys: []
  creative: []
  producers: []
  crew: []
  orchestra: []
  replacements: []
box_office:
  source: "playbill-weekly+corgis-broadway-weekly"
  first_week: "2021-09-26"
  last_week: "2021-11-28"
  weeks: 10
  total_gross: 1016190
  total_attendance: 18840
  total_performances: 26
  average_ticket: 53.94
  average_capacity_pct: 56.4
  best_week: "2021-11-14"
  best_week_gross: 199076
  coverage_end: "2026-11-22"
  weekly:
    - week: "2021-09-26"
      gross: 25970
      attendance: 919
      capacity_pct: 49.84
      performances: 0
    - week: "2021-10-03"
      gross: 47152
      attendance: 1704
      capacity_pct: 36.96
      performances: 0
    - week: "2021-10-10"
      gross: 43683
      attendance: 1475
      capacity_pct: 39.99
      performances: 0
    - week: "2021-10-17"
      gross: 35592
      attendance: 1388
      capacity_pct: 75.27
      performances: 2
    - week: "2021-10-24"
      gross: 97137
      attendance: 1721
      capacity_pct: 46.66
      performances: 4
    - week: "2021-10-31"
      gross: 176188
      attendance: 2879
      capacity_pct: 78.06
      performances: 4
    - week: "2021-11-07"
      gross: 163482
      attendance: 2484
      capacity_pct: 67.35
      performances: 4
    - week: "2021-11-14"
      gross: 199076
      attendance: 2841
      capacity_pct: 77.03
      performances: 4
    - week: "2021-11-21"
      gross: 112396
      attendance: 1645
      capacity_pct: 44.6
      performances: 4
    - week: "2021-11-28"
      gross: 115514
      attendance: 1784
      capacity_pct: 48.37
      performances: 4
wikipedia:
  title: null
  url: null
  pageid: null
  match_score: null
  summary: null
  plot: null
  awards_text: null
awards: []
source_material:
  work: null
  author: null
adaptations: []
recordings: []
flags:
  - "missing-opening-date"
  - "non-new-york-venue"
  - "no-cast"
  - "no-credits"
  - "no-understudies"
  - "no-wikipedia-match"
  - "discovered-from-box-office"
gaps:
  - "No opening date in the seed source."
  - "No preview start recorded; the preview count is also unknown."
  - "No verified New York theatre recorded."
  - "No cast credits recorded."
  - "No understudies, standbys or swings recorded."
  - "No orchestra players or instruments recorded."
  - "No stage crew recorded."
  - "No Wikipedia article matched, so no summary or plot is recorded."
  - "Casting-change dates and replacement timelines are not recorded."
  - "Source material, adaptations and recordings are not imported yet."
  - "No Tony Award nominations or wins recorded for this production."
  - "The only recorded venue is outside New York; the Broadway house and opening date need verification."
  - "This run was discovered from weekly box-office reports, not the seed dataset; credits, awards and opening-night details still need verification."
  - "The closing date is the last week with a box-office report, not a verified closing date."
sources:
  - id: "playbill-weekly"
    fields:
      - "discovery"
      - "venues"
      - "performances"
  - id: "playbill-weekly+corgis-broadway-weekly"
    fields:
      - "box_office"
---

# Is This A Room

*Original production · opened date unknown at the Lyceum Theatre, London*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | 2021-11-28 |
| Performances | 26 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | pre-Broadway venue only |
| Status | closed |

The seed source lists only a non-New York venue; the Broadway house and opening date still need verification.

## Pre-Broadway

| Venue | City | Start | End | Note |
| --- | --- | --- | --- | --- |
| Lyceum Theatre | London | — | 2021-11-28 | Recorded as the production's venue in the seed source; treated as a pre-Broadway engagement because it is outside New York. |

## Cast

No cast credits recorded.

## Understudies, Standbys and Swings

No understudies, standbys or swings recorded.

## Music

No music credits recorded.

## Direction and Choreography

No direction and choreography credits recorded.

## Design

No design credits recorded.

## Producing and Management

No producing and management credits recorded.

## Stage Crew

No stage crew credits recorded.

## Orchestra

No orchestra credits recorded.

## Other Credits

No other credits credits recorded.

## Box Office

| Field | Value |
| --- | --- |
| Reported weeks | 10 |
| First report | 2021-09-26 |
| Last report | 2021-11-28 |
| Total gross | $1,016,190 |
| Paid attendance | 18,840 |
| Reported performances | 26 |
| Average ticket | $53.94 |
| Average capacity | 56.4% |
| Best week | 2021-11-14 · $199,076 |

The full weekly series is embedded in `box_office.weekly` in the front matter.
The weekly source ends on 2026-11-22; later weeks are not recorded.

## Awards

No Tony Award nominations or wins recorded for this production.

## Adaptations and Recordings

No cast recordings, film or television adaptations recorded yet.

## Plot

No plot summary recorded.

## Data Gaps

- No opening date in the seed source.
- No preview start recorded; the preview count is also unknown.
- No verified New York theatre recorded.
- No cast credits recorded.
- No understudies, standbys or swings recorded.
- No orchestra players or instruments recorded.
- No stage crew recorded.
- No Wikipedia article matched, so no summary or plot is recorded.
- Casting-change dates and replacement timelines are not recorded.
- Source material, adaptations and recordings are not imported yet.
- No Tony Award nominations or wins recorded for this production.
- The only recorded venue is outside New York; the Broadway house and opening date need verification.
- This run was discovered from weekly box-office reports, not the seed dataset; credits, awards and opening-night details still need verification.
- The closing date is the last week with a box-office report, not a verified closing date.

Flags: `missing-opening-date`, `non-new-york-venue`, `no-cast`, `no-credits`, `no-understudies`, `no-wikipedia-match`, `discovered-from-box-office`

## Sources

- `playbill-weekly` — weekly Broadway box-office reports; the run was discovered from these reports because it is missing from the seed dataset.
- `playbill-weekly+corgis-broadway-weekly` — weekly Broadway box-office reports.
