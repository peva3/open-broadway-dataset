---
schema_version: 2
id: "pb-english-2025-01-05"
title: "English"
slug: "english"
aliases: []
show_type: "play"
production_type: "original"
is_revival: false
status: "closed"
dates:
  preview_start: null
  opening: null
  closing: "2025-03-02"
counts:
  previews: null
  performances: 45
  intermissions: null
runtime_minutes: null
venues:
  broadway:
    - name: "Todd Haimes Theatre"
      city: "New York"
      start: null
      end: "2025-03-02"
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
  first_week: "2025-01-05"
  last_week: "2025-03-02"
  weeks: 9
  total_gross: 3268781
  total_attendance: 44594
  total_performances: 45
  average_ticket: 73.3
  average_capacity_pct: 91.7
  best_week: "2025-03-02"
  best_week_gross: 556895
  coverage_end: "2026-11-22"
  weekly:
    - week: "2025-01-05"
      gross: 131427
      attendance: 2014
      capacity_pct: 91.21
      performances: 0
    - week: "2025-01-12"
      gross: 238617
      attendance: 4366
      capacity_pct: 84.74
      performances: 0
    - week: "2025-01-19"
      gross: 251032
      attendance: 5169
      capacity_pct: 87.79
      performances: 0
    - week: "2025-01-26"
      gross: 264479
      attendance: 4753
      capacity_pct: 80.72
      performances: 5
    - week: "2025-02-02"
      gross: 400651
      attendance: 5517
      capacity_pct: 93.7
      performances: 8
    - week: "2025-02-09"
      gross: 380766
      attendance: 5590
      capacity_pct: 94.94
      performances: 8
    - week: "2025-02-16"
      gross: 507940
      attendance: 5513
      capacity_pct: 93.63
      performances: 8
    - week: "2025-02-23"
      gross: 536974
      attendance: 5821
      capacity_pct: 98.86
      performances: 8
    - week: "2025-03-02"
      gross: 556895
      attendance: 5851
      capacity_pct: 99.37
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
  - "Awards, source material, adaptations and recordings are not imported yet."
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

# English

*Original play · opened date unknown at the Todd Haimes Theatre, New York*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | 2025-03-02 |
| Performances | 45 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | Todd Haimes Theatre, New York |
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
| Reported weeks | 9 |
| First report | 2025-01-05 |
| Last report | 2025-03-02 |
| Total gross | $3,268,781 |
| Paid attendance | 44,594 |
| Reported performances | 45 |
| Average ticket | $73.30 |
| Average capacity | 91.7% |
| Best week | 2025-03-02 · $556,895 |

The full weekly series is embedded in `box_office.weekly` in the front matter.
The weekly source ends on 2026-11-22; later weeks are not recorded.

## Awards

No structured award records imported yet; the article's awards text, when available, is stored under `wikipedia.awards_text`.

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
- Awards, source material, adaptations and recordings are not imported yet.
- This run was discovered from weekly box-office reports, not the seed dataset; credits, awards and opening-night details still need verification.
- The closing date is the last week with a box-office report, not a verified closing date.

Flags: `missing-opening-date`, `no-cast`, `no-credits`, `no-understudies`, `no-wikipedia-match`, `discovered-from-box-office`

## Sources

- `playbill-weekly` — weekly Broadway box-office reports; the run was discovered from these reports because it is missing from the seed dataset.
- `playbill-weekly+corgis-broadway-weekly` — weekly Broadway box-office reports.
