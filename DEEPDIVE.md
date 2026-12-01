# DEEPDIVE.md — Broadway Charts

Living architecture narrative. Update it when the shape of the system changes.

## System overview

Broadway Charts is a data project with a website attached, not the other way
round. The canonical artefact is a directory of markdown files, one per Broadway
production. Everything downstream — JSON exports, SQLite, the infographic site,
the Docker image — is derived and disposable.

```
third-party extracts              pipeline                        outputs
────────────────────────          ───────────────────────         ────────────────────────
OBD CSV export            ──▶  obd.Dataset (in memory)   ──▶  data/shows/<year>/<slug>.md
Wikipedia API             ──▶  wikipedia.resolve_all    ──┐
Playbill weekly grosses   ──▶  grosses.load_playbill    ──┼─▶  render.render_show
CORGIS weekly grosses     ──▶  grosses.load_corgis      ──┤
Tony Awards site          ──▶  tony.load / tony.link    ──┤
                                                          │
data/cache/ (gitignored) ◀──  Wikipedia, Playbill, Tony caches ──┘
```

## Data flow

1. `scripts/fetch_sources.py` downloads each pinned source, verifies SHA-256, and
   writes it to `data/raw/` (gitignored). The OBD zip is extracted; the CORGIS
   CSV is written directly.
2. `obd.Dataset.load()` joins the five OBD tables into `Show`, `Person`,
   `Theatre` and `Credit` records. Role names are joined from `role.csv`.
3. `wikipedia.resolve_all()` resolves each production to one English Wikipedia
   article, caches the lead/plot/awards per page under `data/cache/wikipedia/`,
   and writes an index keyed by production id. Candidates are title-qualified
   (`(musical)`, `(play)`, `(year musical)`) and scored; anything below the
   acceptance threshold is left unmatched rather than attached to the wrong show.
4. `grosses.load_playbill()` groups the cached weekly reports by normalised
   title; `grosses.load_corgis()` does the same for the pinned 1990–2016
   fallback. `grosses.merge()` unions them, preferring Playbill per week.
   `grosses.match()` then selects the weeks inside the production's run window,
   which separates an original from a revival of the same title.
5. `discover.candidates()` scans the same weekly reports for titles whose runs
   start after 2020 and do not overlap any seed production, then
   `discover.build()` turns each into a `Show` (`pb-…` ids). Titles that match a
   recently closed production are marked return engagements; older matches are
   revivals. Opening dates are extracted from Wikipedia article text only when a
   dated sentence names a Broadway opening or first preview.
6. `tony.load()` parses the cached ceremony pages; `tony.link()` matches each
   printed production to a `Show` by title and ceremony window and resolves a
   person recipient to `person_id` through that show's cast credits.
7. `render.render_show()` splits credits into cast (grouped by character) and
   departments, separates the New York house from any pre-Broadway venue, and
   writes front matter plus tables.
8. Files land at `data/shows/<opening-year>/<slug>-<year>.md`; undated runs use
   `data/shows/undated/`.

## Key decisions

### 2026-12-01 — Markdown is canonical, not a database

The brief calls for a flat-file database first and relational understanding
later. Keeping markdown canonical means the git history *is* the dataset
history, diffs are reviewable per show, and contributors can fix one show
without a migration. The relational export is a build artefact.

### 2026-12-01 — Seed with Open Broadway Data, record provenance per file

IBDB blocks automated access and its data is not openly licensed. Open Broadway
Data is an IBDB-derived snapshot with no stated licence. The owner directed that
the build proceed across mixed sources without waiting for a single licence, so
the seed is used and every file records its source ids. This is a build-time
decision, not a claim that the compiled dataset carries one open licence.

### 2026-12-01 — Awards are structured records, not prose

The site needs a person timeline ("shows where this actor was nominated") and a
show ledger ("wins by category"), which prose cannot answer. Tony records are
therefore parsed into one object per nominee with explicit `result`,
`recipient_type`, `production_ids` and `person_id`. A record that cannot be
resolved keeps its printed text and an empty id list; that is visible in
`## Data gaps` rather than silently attached to a similarly named show.

### 2026-12-01 — Every field exists before the data does

The front matter is schema-complete from day one: box office, awards, source
material, adaptations, recordings, understudies, replacements and pre-Broadway
engagements all have a place even when the current sources cannot fill them.
This lets trade papers, newspapers and programme scans be added later without a
schema migration, and keeps the renderer's contract stable for the site.

### 2026-12-01 — Broadway is the run; pre-Broadway is a separate block

A production's core identity is its New York run. When the seed records only a
non-New-York venue (a tryout house such as the National Theatre in Washington),
the renderer moves that engagement to `venues.pre_broadway`, leaves
`venues.broadway` empty, and flags `non-new-york-venue`. It does not silently
rewrite the venue or invent a Broadway opening date. Real pre-Broadway data,
when a source supplies it, appends to the same block without displacing the
Broadway run.

### 2026-12-01 — Conservative Wikipedia matching

Titles are ambiguous ("Company", "Chicago", "Rent"), and a wrong article is
worse than no article. The resolver tries qualified titles first, scores each
candidate against the production's year, type and Broadway context, rejects
person/list/disambiguation pages, and requires a minimum score. Unmatched shows
carry `no-wikipedia-match` and an explicit gap instead of a guessed summary.

### 2026-12-01 — Box office is weekly, not a lifetime total

Playbill publishes one row per production per week from 1985 to the present,
and CORGIS republishes the League's 1990–2016 tables. Storing the weekly series
preserves attendance, capacity and performance counts and lets the site chart a
run rather than print one number. Matching uses title plus run dates; a revival
and an original of the same title are separated by their dates. Playbill is
primary because it is current and includes the theatre; CORGIS remains a pinned
fallback and cross-check.

### 2026-12-01 — Discovery fills the seed's 2020 cutoff

The seed ends in 2020, so `discover.py` reads the weekly Playbill reports
directly: any title with a run after 2020 that does not overlap a seed
production becomes a candidate. This found 199 runs (149 new productions, 50
revivals), including 12 return engagements of shows that had closed within
three years. The mechanism is deliberately conservative — a title that is a
substring variant of a still-running show, or whose dates overlap a seed run,
is not duplicated. A variant of a production that closed decades ago does not
suppress a new show of a similar name (for example *The Outsiders*, 2024). Discovered records carry `discovered-from-box-office` and no seed
credits; their opening date is only filled when a dated Wikipedia sentence
confirms it (28 of 199).

### 2026-12-01 — Gaps are data, not omissions

Missing data is named under `## Data gaps` with machine-readable `flags` in
front matter, while the section itself still renders a placeholder. This
prevents the most common dataset failure mode: a blank that a chart renders as
zero.

### 2026-12-01 — Scope starts at *Show Boat*, 1927-12-27

The seed contains productions back to 1732. The project scope is productions
opening on or after the original *Show Boat*, so the generator filters at 1927
and the pre-1927 rows stay available in the raw extract for a later decision.

## Gotchas

- **Tryout theatres.** The seed sometimes files the pre-Broadway tryout venue as
  the Broadway house. *Show Boat* 1927 is filed at the National Theatre in
  Washington DC. The renderer moves it to `venues.pre_broadway` and flags it
  rather than silently correcting it.
- **Lowercased source names.** Person names are lowercase in the CSVs; the
  display name is recovered from the person URL, with a title-case fallback.
  Hyphenated surnames lose their hyphen when the URL is used.
- **Duplicate people.** One actor can hold several person ids ("Robert Faricy" /
  "Robert Farley"). Cast tables can therefore list the same actor twice until
  entity resolution runs.
- **No billing order.** The seed sorts credits alphabetically; "top billing" is
  not recoverable from it.
- **Seed ends in 2020.** Productions opening 2021–2026 are absent and must be
  added before the site can claim to be current.
- **Understudies are a real gap, not a bug.** The seed has no understudy/swing
  coverage. Do not paper over it with guesses.
- **Wikipedia rate limits.** The search API throttles after bursts. The resolver
  uses batched title lookups and an on-disk cache instead of search.
- **Playbill is the box-office spine; CORGIS is the fallback.** Weekly Playbill
  pages are cached from 1985-06-09 onward, and the pinned CORGIS extract
  (1990–2016) fills any week Playbill misses. If a series still stops early, the
  file says so under Box Office; it does not imply the run ended.

## Failure modes to watch

- Treating the compiled dataset as if it carried one blanket open licence.
- Generating "information-rich" files by padding empty sections with template
  text.
- Entity resolution by name string instead of credit overlap.
- Charting a missing gross as `$0`.
- Attaching a Wikipedia article on title alone.
