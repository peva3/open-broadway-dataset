---
schema_version: 2
id: "pb-muchadoaboutnothing-2026-11-01"
title: "Much Ado About Nothing"
slug: "much-ado-about-nothing"
aliases: []
show_type: "play"
production_type: "revival"
is_revival: true
status: "open-ended"
dates:
  preview_start: null
  opening: null
  closing: null
counts:
  previews: null
  performances: 5
  intermissions: null
runtime_minutes: null
venues:
  broadway: []
  pre_broadway:
    flagged: true
    engagements:
      - name: "Winter Garden Theatre"
        city: "London"
        start: null
        end: null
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
  first_week: "2026-11-01"
  last_week: "2026-11-22"
  weeks: 4
  total_gross: 7124656
  total_attendance: 37652
  total_performances: 5
  average_ticket: 189.22
  average_capacity_pct: 100.2
  best_week: "2026-11-15"
  best_week_gross: 2352287
  coverage_end: "2026-11-22"
  weekly:
    - week: "2026-11-01"
      gross: 358262
      attendance: 1503
      capacity_pct: 100.0
      performances: 0
    - week: "2026-11-08"
      gross: 2340819
      attendance: 12050
      capacity_pct: 100.22
      performances: 0
    - week: "2026-11-15"
      gross: 2352287
      attendance: 12040
      capacity_pct: 100.13
      performances: 0
    - week: "2026-11-22"
      gross: 2073288
      attendance: 12059
      capacity_pct: 100.29
      performances: 5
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
  - "No closing date recorded."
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

# Much Ado About Nothing

*Revival play · opened date unknown at the Winter Garden Theatre, London*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | open-ended |
| Performances | 5 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | pre-Broadway venue only |
| Status | open-ended |

The seed source lists only a non-New York venue; the Broadway house and opening date still need verification.

## Pre-Broadway

| Venue | City | Start | End | Note |
| --- | --- | --- | --- | --- |
| Winter Garden Theatre | London | — | — | Recorded as the production's venue in the seed source; treated as a pre-Broadway engagement because it is outside New York. |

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
| Reported weeks | 4 |
| First report | 2026-11-01 |
| Last report | 2026-11-22 |
| Total gross | $7,124,656 |
| Paid attendance | 37,652 |
| Reported performances | 5 |
| Average ticket | $189.22 |
| Average capacity | 100.2% |
| Best week | 2026-11-15 · $2,352,287 |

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

Flags: `missing-opening-date`, `non-new-york-venue`, `no-cast`, `no-credits`, `no-understudies`, `no-wikipedia-match`, `discovered-from-box-office`

## Sources

- `playbill-weekly` — weekly Broadway box-office reports; the run was discovered from these reports because it is missing from the seed dataset.
- `playbill-weekly+corgis-broadway-weekly` — weekly Broadway box-office reports.
