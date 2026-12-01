---
schema_version: 2
id: "pb-downstate-2026-10-25"
title: "Downstate"
slug: "downstate"
aliases: []
show_type: "play"
production_type: "original"
is_revival: false
status: "open-ended"
dates:
  preview_start: null
  opening: null
  closing: null
counts:
  previews: null
  performances: 9
  intermissions: null
runtime_minutes: null
venues:
  broadway:
    - name: "Booth Theatre"
      city: "New York"
      start: null
      end: null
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
  first_week: "2026-10-25"
  last_week: "2026-11-22"
  weeks: 5
  total_gross: 1502115
  total_attendance: 27000
  total_performances: 9
  average_ticket: 55.63
  average_capacity_pct: 94.3
  best_week: "2026-11-22"
  best_week_gross: 377378
  coverage_end: "2026-11-22"
  weekly:
    - week: "2026-10-25"
      gross: 264437
      attendance: 4290
      capacity_pct: 94.83
      performances: 0
    - week: "2026-11-01"
      gross: 275084
      attendance: 5260
      capacity_pct: 87.2
      performances: 0
    - week: "2026-11-08"
      gross: 348712
      attendance: 5891
      capacity_pct: 97.66
      performances: 0
    - week: "2026-11-15"
      gross: 236504
      attendance: 5901
      capacity_pct: 97.83
      performances: 1
    - week: "2026-11-22"
      gross: 377378
      attendance: 5658
      capacity_pct: 93.8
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
  - "No closing date recorded."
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

# Downstate

*Original play · opened date unknown at the Booth Theatre, New York*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | open-ended |
| Performances | 9 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | Booth Theatre, New York |
| Status | open-ended |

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
| Reported weeks | 5 |
| First report | 2026-10-25 |
| Last report | 2026-11-22 |
| Total gross | $1,502,115 |
| Paid attendance | 27,000 |
| Reported performances | 9 |
| Average ticket | $55.63 |
| Average capacity | 94.3% |
| Best week | 2026-11-22 · $377,378 |

The full weekly series is embedded in `box_office.weekly` in the front matter.

## Awards

No Tony Award nominations or wins recorded for this production.

## Adaptations and Recordings

No cast recordings, film or television adaptations recorded yet.

## Plot

No plot summary recorded.

## Data Gaps

- No opening date in the seed source.
- No closing date recorded.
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

Flags: `missing-opening-date`, `no-cast`, `no-credits`, `no-understudies`, `no-wikipedia-match`, `discovered-from-box-office`

## Sources

- `playbill-weekly` — weekly Broadway box-office reports; the run was discovered from these reports because it is missing from the seed dataset.
- `playbill-weekly+corgis-broadway-weekly` — weekly Broadway box-office reports.
