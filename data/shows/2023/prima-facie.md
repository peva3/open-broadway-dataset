---
schema_version: 2
id: "pb-primafacie-2023-04-16"
title: "Prima Facie"
slug: "prima-facie"
aliases: []
show_type: "play"
production_type: "original"
is_revival: false
status: "closed"
dates:
  preview_start: null
  opening: null
  closing: "2023-07-02"
counts:
  previews: null
  performances: 82
  intermissions: null
runtime_minutes: null
venues:
  broadway:
    - name: "John Golden Theatre"
      city: "New York"
      start: null
      end: "2023-07-02"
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
  first_week: "2023-04-16"
  last_week: "2023-07-02"
  weeks: 12
  total_gross: 11946462
  total_attendance: 75032
  total_performances: 82
  average_ticket: 159.22
  average_capacity_pct: 97.5
  best_week: "2023-07-02"
  best_week_gross: 1249649
  coverage_end: "2026-11-22"
  weekly:
    - week: "2023-04-16"
      gross: 889665
      attendance: 5522
      capacity_pct: 98.36
      performances: 0
    - week: "2023-04-23"
      gross: 807415
      attendance: 6216
      capacity_pct: 96.88
      performances: 1
    - week: "2023-04-30"
      gross: 986850
      attendance: 6315
      capacity_pct: 98.43
      performances: 8
    - week: "2023-05-07"
      gross: 973326
      attendance: 6160
      capacity_pct: 96.01
      performances: 8
    - week: "2023-05-14"
      gross: 970121
      attendance: 6240
      capacity_pct: 97.26
      performances: 8
    - week: "2023-05-21"
      gross: 972825
      attendance: 6342
      capacity_pct: 98.85
      performances: 8
    - week: "2023-05-28"
      gross: 949793
      attendance: 7047
      capacity_pct: 97.63
      performances: 9
    - week: "2023-06-04"
      gross: 914769
      attendance: 6054
      capacity_pct: 94.36
      performances: 8
    - week: "2023-06-11"
      gross: 946253
      attendance: 5928
      capacity_pct: 92.39
      performances: 8
    - week: "2023-06-18"
      gross: 1107829
      attendance: 6400
      capacity_pct: 99.75
      performances: 8
    - week: "2023-06-25"
      gross: 1177967
      attendance: 6403
      capacity_pct: 99.8
      performances: 8
    - week: "2023-07-02"
      gross: 1249649
      attendance: 6405
      capacity_pct: 99.83
      performances: 8
wikipedia:
  title: null
  url: null
  pageid: null
  match_score: null
  summary: null
  plot: null
  awards_text: null
awards:
  - id: "tony-2023-best-performance-by-an-actress-in-a-leading-role-in-a-play-00"
    award: "tony"
    year: 2023
    category: "Best Performance by an Actress in a Leading Role in a Play"
    result: "won"
    recipient: "Jodie Comer"
    recipient_type: "person"
    person_id: null
    productions:
      - "Prima Facie"
    production_ids:
      - "pb-primafacie-2023-04-16"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-scenic-design-of-a-play-01"
    award: "tony"
    year: 2023
    category: "Best Scenic Design of a Play"
    result: "nominated"
    recipient: "Miriam Buether"
    recipient_type: "person"
    person_id: null
    productions:
      - "Prima Facie"
    production_ids:
      - "pb-primafacie-2023-04-16"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-lighting-design-of-a-play-02"
    award: "tony"
    year: 2023
    category: "Best Lighting Design of a Play"
    result: "nominated"
    recipient: "Natasha Chivers"
    recipient_type: "person"
    person_id: null
    productions:
      - "Prima Facie"
    production_ids:
      - "pb-primafacie-2023-04-16"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-sound-design-of-a-play-03"
    award: "tony"
    year: 2023
    category: "Best Sound Design of a Play"
    result: "nominated"
    recipient: "Ben & Max Ringham"
    recipient_type: "person"
    person_id: null
    productions:
      - "Prima Facie"
    production_ids:
      - "pb-primafacie-2023-04-16"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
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
  - id: "tonyawards"
    fields:
      - "awards"
---

# Prima Facie

*Original play · opened date unknown at the John Golden Theatre, New York*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | 2023-07-02 |
| Performances | 82 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | John Golden Theatre, New York |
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
| First report | 2023-04-16 |
| Last report | 2023-07-02 |
| Total gross | $11,946,462 |
| Paid attendance | 75,032 |
| Reported performances | 82 |
| Average ticket | $159.22 |
| Average capacity | 97.5% |
| Best week | 2023-07-02 · $1,249,649 |

The full weekly series is embedded in `box_office.weekly` in the front matter.
The weekly source ends on 2026-11-22; later weeks are not recorded.

## Awards

Tony Awards: 1 win, 3 nominations.

| Year | Category | Recipient | Result |
| --- | --- | --- | --- |
| 2023 | Best Performance by an Actress in a Leading Role in a Play | Jodie Comer | won |
| 2023 | Best Scenic Design of a Play | Miriam Buether | nominated |
| 2023 | Best Lighting Design of a Play | Natasha Chivers | nominated |
| 2023 | Best Sound Design of a Play | Ben & Max Ringham | nominated |

Only Tony Awards are imported so far; other awards are not yet covered.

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
- This run was discovered from weekly box-office reports, not the seed dataset; credits, awards and opening-night details still need verification.
- The closing date is the last week with a box-office report, not a verified closing date.

Flags: `missing-opening-date`, `no-cast`, `no-credits`, `no-understudies`, `no-wikipedia-match`, `discovered-from-box-office`

## Sources

- `playbill-weekly` — weekly Broadway box-office reports; the run was discovered from these reports because it is missing from the seed dataset.
- `playbill-weekly+corgis-broadway-weekly` — weekly Broadway box-office reports.
- `tonyawards` — [American Theatre Wing Tony Awards](https://www.tonyawards.com/nominees/): nominations and wins by ceremony year.
