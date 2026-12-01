# TODO.md — Broadway Charts

Legend: ✅ Complete · 🔄 In Progress · ⬜ Not Started · ⛔ Blocked

**Current focus:** Phase 1 (source licensing) and Phase 3 (schema v2), because
both decide what the rest of the build can honestly claim.

---

## Phase 0 — Bootstrap ✅

- [x] Install the Anchor rule bundle and platform configs
- [x] Create private GitHub repo `broadway-charts` and push the initial state
- [x] Project structure: `src/`, `tests/`, `docs/`, `research/`, `data/`
- [x] `scripts/fetch_sources.py` — checksum-pinned source download
- [x] Seed reader (`src/broadway_charts/obd.py`) with role/credit joins
- [x] Markdown renderer (`render.py`) + role classifier (`roles.py`)
- [x] CLI: `generate`, `stats`
- [x] Tests for slugging, classification, rendering, name recovery
- [x] Generate one data file per production, 1927+ (7,114 files)

## Phase 1 — Source inventory and licensing 🔄

The dataset is the product; the licence decides whether "open" is true.

- [x] Evaluate the Open Broadway Data export (13,825 productions, 112k people, 321k credits)
- [x] Confirm IBDB blocks automated access (Cloudflare 403 on `ibdb.com` and `m.ibdb.com`)
- [x] Review the Kaggle Broadway datasets (weekly grosses, Tony winners)
- [x] Confirm Wikipedia/Wikidata APIs are reachable and openly licensed
- [ ] Decide the licensing posture for IBDB-derived data (CC0 claim is **not** ours to make)
- [ ] Add `docs/SOURCES.md` licence table with attribution strings per source
- [ ] Identify an openly licensed backbone (Wikidata/Wikipedia) for fields we must publish
- [ ] Ask the owner which sources are acceptable before bulk enrichment

## Phase 2 — Canonical production index 🔄

- [x] Seed index of productions with an opening date, 1927-01-01 → 2020 (7,114)
- [x] Stable ids (`bway-<seed id>`) and file slugs (`<slug>-<year>`)
- [ ] Reconcile the seed's end date (2020) against current Broadway (2026) — new productions are missing
- [ ] Verify the *Show Boat* 1927 opening house (seed says National Theatre, Washington DC; opened at the Ziegfeld)
- [ ] Find and merge an authoritative list of openings 2021–2026
- [ ] Deduplicate productions that the seed splits or merges (revivals vs. transfers)

## Phase 3 — Flat-file schema v2 ⬜

Current files carry dates, house, performances and credits. The schema still
needs the fields the site is built on.

- [ ] Run/venue timeline: pauses, transfers, re-openings, limited engagements
- [ ] Weekly box office: gross, potential gross, attendance, capacity %
- [ ] Ticket prices: average and top price per week
- [ ] Casting timeline: who played which role, with start/end dates
- [ ] Understudies, standbys, swings and alternates per production
- [ ] Orchestra: player, instrument, chair, and whether onstage
- [ ] Stage crew and departments
- [ ] Creative team with function (book, music, lyrics, direction, choreography)
- [ ] Producers, general managers, investors where public
- [ ] Awards and nominations per production
- [ ] Plot summary with source attribution
- [ ] Schema documentation in `docs/SCHEMA.md` + a JSON Schema for validation

## Phase 4 — Wikipedia enrichment ⬜

- [ ] Resolve each production to a Wikipedia article (title search + infobox match)
- [ ] Import plot/synopsis with CC BY-SA attribution
- [ ] Import production history prose and extract dated facts (pauses, transfers)
- [ ] Cache API responses under `data/cache/` (gitignored) for reproducibility
- [ ] Record per-field provenance so prose and structured data stay separable

## Phase 5 — Box office and attendance ⬜

- [ ] Ingest weekly grosses 1985→present (Broadway League / Playbill-derived sets)
- [ ] Match grosses rows to production ids (title + theatre + week)
- [ ] Compute lifetime gross, average ticket, capacity, attendance per production
- [ ] Mark pre-1985 productions as "no reported grosses" rather than zero

## Phase 6 — Credits depth ⬜

- [ ] Understudies/swings: scrape or transcribe from Playbill/IBDB programme pages
- [ ] Replacement cast dates: derive from opening-night and replacement notices
- [ ] Orchestra rosters from Playbill credits and pit reports
- [ ] Crew and department credits from opening-night programmes
- [ ] Flag every production where depth is still missing

## Phase 7 — Validation and QA ⬜

- [ ] Invariants: closing ≥ opening, previews ≤ opening, performances > 0
- [ ] Theatre must be a New York house for a Broadway production
- [ ] Cross-field checks against Wikipedia infobox dates
- [ ] Duplicate-person detector (name similarity + shared credits)
- [ ] Coverage report per field, per decade; publish it in the repo
- [ ] Golden-file tests for the renderer

## Phase 8 — Relational export ⬜

- [ ] Canonical `people/`, `theatres/`, `characters/` entity files
- [ ] Export shows + credits + runs to SQLite and JSON
- [ ] Stable public ids for people and characters (the front-end timeline depends on them)
- [ ] Document the export contract for the front end

## Phase 9 — Front end ⬜

- [ ] Design tokens and a `DESIGN.md` (contrast matrix, type scale, motion tokens)
- [ ] Show page: run timeline with pauses and transfers
- [ ] Person page: vertical career timeline (show → role → dates)
- [ ] Decade/genre/venue infographics in the usefulcharts.com register
- [ ] Accessibility: WCAG floors, reduced motion, keyboard navigation
- [ ] Render/score/revise loop per Anchor Section 79

## Phase 10 — Packaging and deployment ⬜

- [ ] Docker image for the site + data bundle
- [ ] Static build pipeline from markdown → JSON → site
- [ ] Health endpoint and container checks
- [ ] Deployment runbook

---

## Open questions for the owner

1. **Licensing:** the seed is IBDB-derived with no licence. Do we publish it as-is,
   rebuild from Wikidata/Wikipedia only, or keep the seed internal and publish
   derived facts? This blocks bulk enrichment.
2. **Scope of "every show":** 1927 start is set. Do we include productions that
   opened out of town and never reached Broadway?
3. **Grosses:** only reported from 1985. Pre-1985 shows will show "no reported
   grosses" — acceptable, or should we estimate (we will not, unless told)?
4. **Off-Broadway:** separate corpus after Broadway, or interleaved from day one?
