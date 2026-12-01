---
schema_version: 2
id: "pb-ineedthat-2023-10-15"
title: "I Need That"
slug: "i-need-that"
aliases: []
show_type: "play"
production_type: "original"
is_revival: false
status: "closed"
dates:
  preview_start: null
  opening: null
  closing: "2023-12-31"
counts:
  previews: null
  performances: 68
  intermissions: null
runtime_minutes: null
venues:
  broadway:
    - name: "American Airlines Theatre"
      city: "New York"
      start: null
      end: "2023-12-31"
      note: null
  pre_broadway:
    flagged: false
    engagements: []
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
  first_week: "2023-10-15"
  last_week: "2023-12-31"
  weeks: 12
  total_gross: 8097823
  total_attendance: 63873
  total_performances: 68
  average_ticket: 126.78
  average_capacity_pct: 96.9
  best_week: "2023-12-31"
  best_week_gross: 905467
  coverage_end: "2026-11-22"
  weekly:
    - week: "2023-10-15"
      gross: 295640
      attendance: 2107
      capacity_pct: 94.91
      performances: 0
    - week: "2023-10-22"
      gross: 572840
      attendance: 4826
      capacity_pct: 93.17
      performances: 0
    - week: "2023-10-29"
      gross: 608910
      attendance: 5561
      capacity_pct: 93.94
      performances: 0
    - week: "2023-11-05"
      gross: 590398
      attendance: 5793
      capacity_pct: 97.85
      performances: 5
    - week: "2023-11-12"
      gross: 674122
      attendance: 5755
      capacity_pct: 97.21
      performances: 8
    - week: "2023-11-19"
      gross: 667205
      attendance: 5599
      capacity_pct: 94.58
      performances: 8
    - week: "2023-11-26"
      gross: 712942
      attendance: 5115
      capacity_pct: 98.75
      performances: 7
    - week: "2023-12-03"
      gross: 725732
      attendance: 5745
      capacity_pct: 97.04
      performances: 8
    - week: "2023-12-10"
      gross: 687917
      attendance: 5754
      capacity_pct: 97.2
      performances: 8
    - week: "2023-12-17"
      gross: 821587
      attendance: 5861
      capacity_pct: 99.0
      performances: 8
    - week: "2023-12-24"
      gross: 835063
      attendance: 5863
      capacity_pct: 99.04
      performances: 8
    - week: "2023-12-31"
      gross: 905467
      attendance: 5894
      capacity_pct: 99.56
      performances: 8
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
  - "no-cast"
  - "no-credits"
  - "no-understudies"
  - "no-wikipedia-match"
  - "discovered-from-box-office"
gaps:
  - "No opening date in the seed source."
  - "No preview start recorded; the preview count is also unknown."
  - "No cast credits recorded."
  - "No understudies, standbys or swings recorded."
  - "No orchestra players or instruments recorded."
  - "No stage crew recorded."
  - "No Wikipedia article matched, so no summary or plot is recorded."
  - "Casting-change dates and replacement timelines are not recorded."
  - "Source material, adaptations and recordings are not imported yet."
  - "No Tony Award nominations or wins recorded for this production."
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

# I Need That

*Original play · opened date unknown at the American Airlines Theatre, New York*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | 2023-12-31 |
| Performances | 68 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | American Airlines Theatre, New York |
| Status | closed |

## Pre-Broadway

No pre-Broadway engagement recorded.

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
| Reported weeks | 12 |
| First report | 2023-10-15 |
| Last report | 2023-12-31 |
| Total gross | $8,097,823 |
| Paid attendance | 63,873 |
| Reported performances | 68 |
| Average ticket | $126.78 |
| Average capacity | 96.9% |
| Best week | 2023-12-31 · $905,467 |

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
- No cast credits recorded.
- No understudies, standbys or swings recorded.
- No orchestra players or instruments recorded.
- No stage crew recorded.
- No Wikipedia article matched, so no summary or plot is recorded.
- Casting-change dates and replacement timelines are not recorded.
- Source material, adaptations and recordings are not imported yet.
- No Tony Award nominations or wins recorded for this production.
- This run was discovered from weekly box-office reports, not the seed dataset; credits, awards and opening-night details still need verification.
- The closing date is the last week with a box-office report, not a verified closing date.

Flags: `missing-opening-date`, `no-cast`, `no-credits`, `no-understudies`, `no-wikipedia-match`, `discovered-from-box-office`

## Sources

- `playbill-weekly` — weekly Broadway box-office reports; the run was discovered from these reports because it is missing from the seed dataset.
- `playbill-weekly+corgis-broadway-weekly` — weekly Broadway box-office reports.
