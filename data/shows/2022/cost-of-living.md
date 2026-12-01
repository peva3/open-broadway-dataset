---
schema_version: 2
id: "pb-costofliving-2022-09-18"
title: "Cost of Living"
slug: "cost-of-living"
aliases: []
show_type: "play"
production_type: "original"
is_revival: false
status: "closed"
dates:
  preview_start: null
  opening: null
  closing: "2022-11-06"
counts:
  previews: null
  performances: 40
  intermissions: null
runtime_minutes: null
venues:
  broadway:
    - name: "Samuel J. Friedman Theatre"
      city: "New York"
      start: null
      end: "2022-11-06"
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
  first_week: "2022-09-18"
  last_week: "2022-11-06"
  weeks: 8
  total_gross: 1555476
  total_attendance: 28891
  total_performances: 40
  average_ticket: 53.84
  average_capacity_pct: 76.0
  best_week: "2022-10-30"
  best_week_gross: 263193
  coverage_end: "2026-11-22"
  weekly:
    - week: "2022-09-18"
      gross: 120787
      attendance: 2977
      capacity_pct: 79.39
      performances: 0
    - week: "2022-09-25"
      gross: 137796
      attendance: 3613
      capacity_pct: 82.58
      performances: 0
    - week: "2022-10-02"
      gross: 139968
      attendance: 4210
      capacity_pct: 84.2
      performances: 0
    - week: "2022-10-09"
      gross: 168683
      attendance: 4021
      capacity_pct: 80.42
      performances: 8
    - week: "2022-10-16"
      gross: 224121
      attendance: 3082
      capacity_pct: 61.64
      performances: 8
    - week: "2022-10-23"
      gross: 261508
      attendance: 3455
      capacity_pct: 69.1
      performances: 8
    - week: "2022-10-30"
      gross: 263193
      attendance: 3797
      capacity_pct: 75.94
      performances: 8
    - week: "2022-11-06"
      gross: 239420
      attendance: 3736
      capacity_pct: 74.72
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
  - id: "tony-2023-best-play-03"
    award: "tony"
    year: 2023
    category: "Best Play"
    result: "nominated"
    recipient: "Cost of Living"
    recipient_type: "show"
    person_id: null
    productions:
      - "Cost of Living"
    production_ids:
      - "pb-costofliving-2022-09-18"
    note: "Author: Martyna Majok"
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-performance-by-an-actor-in-a-featured-role-in-a-play-04"
    award: "tony"
    year: 2023
    category: "Best Performance by an Actor in a Featured Role in a Play"
    result: "nominated"
    recipient: "David Zayas"
    recipient_type: "person"
    person_id: null
    productions:
      - "Cost of Living"
    production_ids:
      - "pb-costofliving-2022-09-18"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-performance-by-an-actress-in-a-featured-role-in-a-play-03"
    award: "tony"
    year: 2023
    category: "Best Performance by an Actress in a Featured Role in a Play"
    result: "nominated"
    recipient: "Katy Sullivan"
    recipient_type: "person"
    person_id: null
    productions:
      - "Cost of Living"
    production_ids:
      - "pb-costofliving-2022-09-18"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-performance-by-an-actress-in-a-featured-role-in-a-play-04"
    award: "tony"
    year: 2023
    category: "Best Performance by an Actress in a Featured Role in a Play"
    result: "nominated"
    recipient: "Kara Young"
    recipient_type: "person"
    person_id: null
    productions:
      - "Cost of Living"
    production_ids:
      - "pb-costofliving-2022-09-18"
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2023/category/any/show/any/"
  - id: "tony-2023-best-direction-of-a-play-02"
    award: "tony"
    year: 2023
    category: "Best Direction of a Play"
    result: "nominated"
    recipient: "Jo Bonney"
    recipient_type: "person"
    person_id: null
    productions:
      - "Cost of Living"
    production_ids:
      - "pb-costofliving-2022-09-18"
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

# Cost of Living

*Original play · opened date unknown at the Samuel J. Friedman Theatre, New York*

## Run

| Field | Value |
| --- | --- |
| Opened | unknown |
| Previewed from | — |
| Closed | 2022-11-06 |
| Performances | 40 |
| Intermissions | unknown |
| Runtime | unknown |
| Broadway theatre | Samuel J. Friedman Theatre, New York |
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
| Reported weeks | 8 |
| First report | 2022-09-18 |
| Last report | 2022-11-06 |
| Total gross | $1,555,476 |
| Paid attendance | 28,891 |
| Reported performances | 40 |
| Average ticket | $53.84 |
| Average capacity | 76.0% |
| Best week | 2022-10-30 · $263,193 |

The full weekly series is embedded in `box_office.weekly` in the front matter.
The weekly source ends on 2026-11-22; later weeks are not recorded.

## Awards

Tony Awards: 0 wins, 5 nominations.

| Year | Category | Recipient | Result |
| --- | --- | --- | --- |
| 2023 | Best Play | Cost of Living | nominated |
| 2023 | Best Performance by an Actor in a Featured Role in a Play | David Zayas | nominated |
| 2023 | Best Performance by an Actress in a Featured Role in a Play | Katy Sullivan | nominated |
| 2023 | Best Performance by an Actress in a Featured Role in a Play | Kara Young | nominated |
| 2023 | Best Direction of a Play | Jo Bonney | nominated |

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
