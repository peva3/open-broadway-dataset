---
schema_version: 2
id: "pb-yellowface-2024-09-15"
title: "Yellow Face"
slug: "yellow-face"
aliases: []
show_type: "play"
production_type: "original"
is_revival: false
status: "closed"
dates:
  preview_start: null
  opening: null
  closing: "2024-11-24"
counts:
  previews: null
  performances: 64
  intermissions: null
runtime_minutes: null
venues:
  broadway:
    - name: "Todd Haimes Theatre"
      city: "New York"
      start: null
      end: "2024-11-24"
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
  first_week: "2024-09-15"
  last_week: "2024-11-24"
  weeks: 11
  total_gross: 3585476
  total_attendance: 52331
  total_performances: 64
  average_ticket: 68.52
  average_capacity_pct: 88.4
  best_week: "2024-11-24"
  best_week_gross: 507360
  coverage_end: "2026-11-22"
  weekly:
    - week: "2024-09-15"
      gross: 148415
      attendance: 2092
      capacity_pct: 97.39
      performances: 0
    - week: "2024-09-22"
      gross: 256530
      attendance: 4567
      capacity_pct: 91.12
      performances: 0
    - week: "2024-09-29"
      gross: 313112
      attendance: 5177
      capacity_pct: 88.89
      performances: 0
    - week: "2024-10-06"
      gross: 298725
      attendance: 5133
      capacity_pct: 88.14
      performances: 8
    - week: "2024-10-13"
      gross: 338895
      attendance: 5145
      capacity_pct: 88.34
      performances: 8
    - week: "2024-10-20"
      gross: 338265
      attendance: 4644
      capacity_pct: 79.74
      performances: 8
    - week: "2024-10-27"
      gross: 302725
      attendance: 4884
      capacity_pct: 83.86
      performances: 8
    - week: "2024-11-03"
      gross: 308713
      attendance: 4448
      capacity_pct: 76.37
      performances: 8
    - week: "2024-11-10"
      gross: 358573
      attendance: 4960
      capacity_pct: 85.16
      performances: 8
    - week: "2024-11-17"
      gross: 414163
      attendance: 5353
      capacity_pct: 91.91
      performances: 8
    - week: "2024-11-24"
      gross: 507360
      attendance: 5928
      capacity_pct: 101.79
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

# Yellow Face

*Original play · opened date unknown at the Todd Haimes Theatre, New York*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | 2024-11-24 |
| Performances | 64 |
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
| Reported weeks | 11 |
| First report | 2024-09-15 |
| Last report | 2024-11-24 |
| Total gross | $3,585,476 |
| Paid attendance | 52,331 |
| Reported performances | 64 |
| Average ticket | $68.52 |
| Average capacity | 88.4% |
| Best week | 2024-11-24 · $507,360 |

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
