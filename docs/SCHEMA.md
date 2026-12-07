# Production record schema (version 4)

One markdown file per production, under `data/shows/<year>/<slug>-<year>.md`. The
file is YAML front matter (delimited by `---`) followed by a human-readable body.
Every key below is **always present**. `null` means "not recorded yet" and an
empty list means "none recorded". The schema is deliberately complete so later
sources — trade papers, newspapers, theatre archives — can fill fields without a
migration.

The machine-readable form is `schema/show.schema.json`. Version 2 introduced the
complete field set, the Broadway / pre-Broadway split and embedded weekly box
office. Version 3 adds a distinct bucket for documented guest appearances, so a
one-night cameo or walk-on never has to masquerade as a company credit.

## Top-level keys

| Key | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | `4` for this layout; 3 added guest appearances, 4 adds `synopsis`. |
| `id` | string | Stable record id. `bway-<seed id>` for seed productions, `pb-<slug>-<first week>` for runs discovered from box office. |
| `title` | string | Production title as catalogued. |
| `slug` | string | Filename stem, `slugify(title)-<opening year>`; the year is omitted when unknown. |
| `aliases` | string[] | Alternative titles recorded by the seed source. |
| `show_type` | string \| null | Lower-cased form: musical, play, revue, special, other. |
| `production_type` | string \| null | Lower-cased form: original, revival, return engagement. |
| `is_revival` | boolean | True only for a new staging of an earlier work. Return engagements of the same production stay false. |
| `status` | string | `closed`, `open-ended` or `never-opened`. |
| `dates` | object | `preview_start`, `opening`, `closing` — ISO `YYYY-MM-DD` or null. |
| `counts` | object | `previews`, `performances`, `intermissions` — integers or null. |
| `runtime_minutes` | integer \| null | Running time in minutes. |
| `venues` | object | `broadway`, `pre_broadway`, `tours` — see below. |
| `people` | object | Cast and creative credits — see below. |
| `box_office` | object | Lifetime totals plus the full weekly series. |
| `wikipedia` | object | Matched article metadata, lead summary, plot and awards text. |
| `awards` | object[] | One record per Tony nomination, win or honorary award. |
| `source_material` | object | `work` and `author` the production adapts. |
| `adaptations` | object[] | Film, television or other adaptations. |
| `recordings` | object[] | Cast recordings and video releases. |
| `flags` | string[] | Machine-readable state markers (see below). |
| `gaps` | string[] | Human-readable list of what is still missing and why. |
| `sources` | object[] | `{id, fields}` entries naming which source supplied which field group; optional `title`, `url`, `archived_url` and `retrieved` record a source link and archive snapshot. |

## `venues`

```yaml
venues:
  broadway:            # New York houses; usually one, more for transfers
    - {name, city, start, end, note}
  pre_broadway:
    flagged: false     # true when a tryout is known to exist, even if unrecorded
    engagements: [{name, city, start, end, note}]
  tours: []            # reserved; touring engagements are not imported yet
```

Broadway-in-New-York is the core of the dataset. A venue outside New York is
never placed in `broadway`: the seed's non-New-York records are moved to
`pre_broadway.engagements` with a note explaining that the Broadway house still
needs verification, and the record is flagged `non-new-york-venue`. `tours` is
present but empty; national tours are out of scope for now.

## `people`

```yaml
people:
  cast:          [{character, performer, person_id, billing, start, end, note}]
  understudies:  [{character, performer, person_id, covers, start, end}]
  swings:        []   # reserved
  standbys:      []   # reserved
  creative:      [{department, role, name, person_id}]   # department: music | writing | direction | design
  producers:     [{role, name, person_id}]
  crew:          [{role, name, person_id}]
  orchestra:     [{instrument, performer, person_id, chair}]
  replacements:  [{role, name, person_id, character}]   # later cast replacements
  guest_appearances:
                 [{name, person_id, role, character, start, end, note, source}]
```

`person_id` is the seed identifier. `billing`, `start`, `end`, `covers`,
`chair` and the swing/standby arrays exist so later sources can add billing
order and change dates without changing the schema. `replacements` holds the
performers Playbill files under "Other Cast Replacements", separate from its
main cast list. Playbill does not date most changes and its main list already
spans a long run's role history, so the split follows the source rather than a
verified opening-night roster. Exact replacement dates are not published, so
`start`/`end` are not part of this array yet.

`guest_appearances` is deliberately not part of `cast`. It records named,
documented limited appearances — a one-night return, a benefit cameo, or a
credited walk-on — with the date window and a source URL. Guests never count
toward cast coverage and are never rendered as principal company. Undocumented
walk-ons are omitted rather than inferred. A standalone one-night programme that
is its own production stays its own record.

## `box_office`

```yaml
box_office:
  source: playbill-weekly            # or corgis-broadway-weekly, or both joined by "+"
  first_week: 2003-10-12
  last_week: 2026-11-22
  weeks: 950
  total_gross: 1234567890
  total_attendance: 9876543
  total_performances: 8000
  average_ticket: 109.18
  average_capacity_pct: 97.8
  best_week: 2013-12-29
  best_week_gross: 3201333
  coverage_end: 2026-11-22
  weekly:
    - {week, gross, attendance, capacity_pct, performances}
```

`gross`, `attendance` and `performances` are weekly totals in US dollars and
people. `capacity_pct` is reported capacity as a percentage (0–100+).
`coverage_end` is the last week the source covers; when `last_week` is more than
60 days earlier, the body adds a note that the run may have continued past the
source's coverage.

## `wikipedia`

```yaml
wikipedia: {title, url, pageid, match_score, summary, plot, awards_text}
```

All values are null when no article matched. Matching is conservative: a wrong
article is worse than none, so `match_score` records the confidence and the
`no-wikipedia-match` flag marks misses.

## `synopsis`

```yaml
synopsis:
  text: "Two families in 1870s Russia argue about the future."
  source: "playbill"
  url: "https://playbill.com/production/the-coast-of-utopia-..."
```

Playbill's own production synopsis, used when the matched Wikipedia article has
no plot section (or no article matched at all). It is never merged into
`wikipedia.plot`: the two texts have different provenance, and the renderer
labels a Playbill synopsis with `*Synopsis from [Playbill](url).*`. All three
values are null when Playbill printed no synopsis, and the file then keeps its
"no summary or plot" gap.

## `awards`

```yaml
awards:
  - id: "tony-2004-actress-musical-00"
    award: "tony"
    year: 2004
    category: "Actress (Musical)"
    result: "won"          # won | nominated | honored
    recipient: "Idina Menzel"
    recipient_type: "person"  # person | show | other
    person_id: "48089"     # null when the recipient is not a credited person
    productions: ["Wicked"]
    production_ids: ["bway-7848"]  # empty when the show could not be matched
    note: null
    source: "tonyawards"
    url: "https://www.tonyawards.com/nominees/year/2004/category/any/show/any/"
```

`recipient_type: show` marks a production-level award (Best Musical, Best
Revival, Best Score). `other` covers special, honorary and regional-theatre
awards that belong to no single production. `production_ids` always uses the
same public id as the file's `id` field. A record whose production or person
could not be resolved keeps the printed text with no id rather than guessing.


`award` names the awarding body — `tony` for the official Tony records, or the
table heading Playbill prints (for example `Drama Desk Award`, `Outer Critics
Circle`, `Pulitzer Prize`, `Theatre World Award`). `category` is the award
itself, so a Playbill row keeps both: body in `award`, prize in `category`.
`source` records where the record came from (`tonyawards`, `playbill`). A
Playbill record uses its production page as `url` and sets `production_ids` to
the single production it was read from:

```yaml
  - id: "playbill-2605-1933-pulitzer-prize-00"
    award: "Pulitzer Prize"
    year: 1933
    category: "Pulitzer Prize for Drama"
    result: "won"
    recipient: "Maxwell Anderson"
    recipient_type: "person"
    person_id: "12345"
    productions: ["Both Your Houses"]
    production_ids: ["bway-2605"]
    note: null
    source: "playbill"
    url: "https://playbill.com/production/both-your-houses-..."
```

## Flags

| Flag | Meaning |
| --- | --- |
| `never-opened` | Announced production that never opened; filed under `undated/`. |
| `missing-opening-date` | No verified opening date. |
| `theatre-unknown` | No New York house recorded. |
| `non-new-york-venue` | The only recorded venue is outside New York. |
| `pre-broadway-engagement` | The seed flags a tryout; venue/dates may be absent. |
| `no-cast` | No cast credits. |
| `no-credits` | No credits of any kind. |
| `no-understudies` | No understudy, standby or swing credits. |
| `no-box-office` | No weekly grosses matched. |
| `no-wikipedia-match` | No article matched. |
| `discovered-from-box-office` | Run found in weekly reports but absent from the seed. |
| `return-engagement` | Same production returning after a recent closure, not a revival. |

## Identity and file placement

- Seed productions keep their seed id and are filed under the opening year.
- Discovered runs use the first reported box-office week in their id and are
  filed under their opening year when Wikipedia confirms one, otherwise under
  the first reported week's year.
- Undated never-opened productions are filed under `undated/`.
- Duplicate slugs within a year get `-<id>` appended.

## Sources and provenance

| Source id | Supplies |
| --- | --- |
| `obd-ibdb-2020` | Dates, venues, production type, credits, performance counts. |
| `playbill-weekly` | Discovery, weekly grosses, attendance, capacity, theatre and performance counts for recent runs. |
| `corgis-broadway-weekly` | Fallback weekly grosses 1990–2016. |
| `tonyawards` | Tony nominations, wins and honorary awards 1947–2026. |
| `wikipedia` | Summary, plot, awards text. |
| `official-site` | The production's official website, with an optional Wayback snapshot. |

Most source entries are just an id and the field list:

```yaml
sources:
  - id: wikipedia
    fields: [summary, plot]
```

When a source has a durable link, the entry may carry extra metadata. The
`official-site` entry uses this shape:

```yaml
sources:
  - id: official-site
    fields: [website]
    title: hamiltonbroadway.com
    url: https://hamiltonbroadway.com/
    archived_url: https://web.archive.org/web/20160306000000id_/http://hamiltonbroadway.com/
    retrieved: 2026-12-06
```

`url` and `archived_url` are optional; `retrieved` records when the link was
captured. Only the link and archive metadata are stored from an official site,
not its marketing copy.

The seed is treated as a starting point, not an authority. See
`docs/SOURCES.md` for coverage, licences and known defects.
