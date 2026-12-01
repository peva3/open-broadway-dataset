# DEEPDIVE.md — Broadway Charts

Living architecture narrative. Update it when the shape of the system changes.

## System overview

Broadway Charts is a data project with a website attached, not the other way
round. The canonical artefact is a directory of markdown files, one per Broadway
production. Everything downstream — JSON exports, SQLite, the infographic site,
the Docker image — is derived and disposable.

```
third-party extracts          pipeline                     outputs
─────────────────────         ─────────────────            ─────────────────────────
OBD CSV export      ──▶  obd.Dataset (in memory)  ──▶  data/shows/<year>/<slug>.md
(Wikipedia, later)    ──▶  roles.classify           ──▶  entity files (planned)
(grosses, later)      ──▶  render.render_show       ──▶  SQLite / JSON (planned)
```

## Data flow

1. `scripts/fetch_sources.py` downloads a pinned archive, verifies SHA-256, and
   extracts CSVs to `data/raw/` (gitignored).
2. `obd.Dataset.load()` joins the five tables into `Show`, `Person`, `Theatre`
   and `Credit` records. Role names are joined from `role.csv`.
3. `render.render_show()` splits credits into cast (grouped by character) and
   departments (music, direction, design, production, crew, orchestra,
   understudies), then writes front matter plus tables.
4. Files land at `data/shows/<opening-year>/<slug>-<year>.md`.

## Key decisions

### 2026-12-01 — Markdown is canonical, not a database

The brief calls for a flat-file database first and relational understanding
later. Keeping markdown canonical means the git history *is* the dataset
history, diffs are reviewable per show, and contributors can fix one show
without a migration. The relational export is a build artefact.

### 2026-12-01 — Seed with Open Broadway Data, publish nothing yet

IBDB blocks automated access and its data is not openly licensed. Open Broadway
Data is an IBDB-derived snapshot with no stated licence. Using it as a seed is
defensible for internal structuring; claiming the output is "open source" is not
until Phase 1 resolves it. Every file therefore records its source id, and the
README states the licence is unsettled.

### 2026-12-01 — Gaps are data, not omissions

A section with no data is dropped from the body and named under `## Data gaps`,
with machine-readable `flags` in front matter. This prevents the most common
dataset failure mode: a blank that a chart renders as zero.

### 2026-12-01 — Scope starts at *Show Boat*, 1927-12-27

The seed contains productions back to 1732. The project scope is productions
opening on or after the original *Show Boat*, so the generator filters at 1927
and the pre-1927 rows stay available in the raw extract for a later decision.

## Gotchas

- **Tryout theatres.** The seed sometimes files the pre-Broadway tryout venue as
  the Broadway house. *Show Boat* 1927 is filed at the National Theatre in
  Washington DC. The renderer flags any non-New-York city rather than silently
  correcting it.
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

## Failure modes to watch

- Treating IBDB-derived data as openly licensed.
- Generating "information-rich" files by padding empty sections with template
  text.
- Entity resolution by name string instead of credit overlap.
- Charting a missing gross as `$0`.
