# TODO.md — Broadway Charts

Legend: ✅ Complete · 🔄 In Progress · ⬜ Not Started · ⛔ Blocked

**Current focus:** Phase 4 (Wikipedia enrichment) and Phase 7 (validation), then
closing the 2021–2026 gap in the production index.

---

## Phase 0 — Bootstrap ✅

- [x] Install the Anchor rule bundle and platform configs
- [x] Create private GitHub repo `broadway-charts` and push the initial state
- [x] Project structure: `src/`, `tests/`, `docs/`, `research/`, `data/`
- [x] `scripts/fetch_sources.py` — checksum-pinned source download
- [x] Seed reader (`src/broadway_charts/obd.py`) with role/credit joins
- [x] Markdown renderer (`render.py`) + role classifier (`roles.py`)
- [x] CLI: `generate`, `enrich`, `stats`
- [x] Tests for parsing, matching, rendering, name recovery
- [x] Generate one data file per production, 1927+ (7,360 files incl. 182 discovered runs)

## Phase 1 — Source inventory and licensing ✅

The owner directed that the build proceed across mixed sources (OBD, IBDB,
Wikipedia, trade papers) without waiting for one blanket licence. The posture is:
compile broadly, record provenance per file, and never claim a licence the
compiled dataset does not have.

- [x] Evaluate the Open Broadway Data export (13,825 productions, 112k people, 321k credits)
- [x] Confirm IBDB blocks automated access (Cloudflare 403 on `ibdb.com` and `m.ibdb.com`)
- [x] Review the Kaggle Broadway datasets (weekly grosses, Tony winners)
- [x] Confirm Wikipedia/Wikidata APIs are reachable and openly licensed
- [x] Record each source's terms and limits in `docs/SOURCES.md`
- [x] Record source ids per generated file (`sources:` in front matter)

## Phase 2 — Canonical production index 🔄

- [x] Seed index of productions with an opening date, 1927-01-01 → 2020 (7,114)
- [x] Stable ids (`bway-<seed id>`) and file slugs (`<slug>-<year>`)
- [x] Reconcile the seed's end date (2020) against current Broadway (2026) — 207 runs discovered, 25 merged back into cancelled seed records, 182 rendered
- [ ] Verify the *Show Boat* 1927 opening house (seed says National Theatre, Washington DC; opened at the Ziegfeld)
- [x] Find and merge an authoritative list of openings 2021–2026 (Playbill weekly reports; 24 openings confirmed from article text)
- [ ] Deduplicate productions that the seed splits or merges (revivals vs. transfers)

## Phase 3 — Flat-file schema v2 ✅

- [x] Run/venue timeline fields: Broadway run plus separate pre-Broadway engagements
- [x] Weekly box office: gross, attendance, capacity %, performances
- [x] Casting timeline fields (billing, start, end) present, awaiting data
- [x] Understudies, standbys, swings and replacements fields present
- [x] Orchestra: instrument, performer, chair (chair awaiting data)
- [x] Stage crew and departments
- [x] Creative team with department (music, direction, design)
- [x] Producers, general managers and management
- [x] Awards, source material, adaptations and recordings fields present
- [x] Plot summary and Wikipedia article link with attribution
- [x] `docs/SCHEMA.md` + `schema/show.schema.json` for validation

## Phase 4 — Wikipedia enrichment 🔄

- [x] Resolve each production to a Wikipedia article (qualified titles + scoring)
- [x] Import lead summary, plot and awards text with CC BY-SA attribution
- [x] Cache API responses under `data/cache/` (gitignored) for reproducibility
- [x] Record per-field provenance (`wikipedia` source entry)
- [x] Full run over 7,178 productions: 3,561 articles matched, 2,314 with a plot section
- [x] Retry unmatched productions with accent folding, case fixes, colon stems and alias titles
- [ ] Optional: import production-history prose and dated facts (pauses, transfers)

## Phase 5 — Box office and attendance 🔄

- [x] Ingest weekly grosses 1985-06-09 → present (Playbill; CORGIS kept as fallback)
- [x] Match grosses rows to production ids (title + run window; revivals separated)
- [x] Compute lifetime gross, average ticket, capacity, attendance per production
- [x] Mark pre-1990 productions as "no reported grosses" rather than zero
- [ ] Import potential gross, average and top ticket per week into the weekly series
- [x] Add 2021–2026 productions discovered in the weekly reports to the index (188 runs)

## Phase 5b — Tony Awards ✅

- [x] Ingest official ceremony pages 1947–2026 (80 pages, 6,387 records)
- [x] Parse modern attribute lines, older person-first and show-first lines, and honorary awards
- [x] Link records to productions by title and ceremony window; separate revivals
- [x] Link person recipients to `person_id` through each production's cast credits
- [x] Render awards into front matter and the show page, with source provenance
- [x] Add tests for every parse style, linking, and rendered output
- [ ] Link person recipients for discovered 2021+ runs once their cast credits exist
- [ ] Add other awards (Drama Desk, Olivier, Pulitzer, Grammy) when sources are settled

## Phase 6 — Credits depth 🔄

- [x] Understudies/swings: import Playbill person lists (`type=op` full history for every run)
- [x] Cast and production-team credits from Playbill, with character and job labels
- [x] Cast-name fallback from the CC0 Drama Nerds export when no cast credits exist
- [x] Playbill search depth raised to 100 hits per title, recovering pre-1950 productions
- [x] BroadwayWorld cast/production-team supplement for records still missing credits
- [x] Separate Playbill's main cast list from "Other Cast Replacements"
- [ ] Replacement cast dates: Playbill notes carry dates, but they are not normalised yet
- [ ] Orchestra rosters from Playbill music credits and pit reports
- [ ] Crew and department credits beyond the Playbill production team
- [x] Flag every production where depth is still missing

## Phase 7 — Validation and QA 🔄

- [x] Unit tests for CSV parsing, role classification, Wikipedia scoring, gross matching, rendering, CLI
- [x] YAML front matter parsed back in tests (schema completeness)
- [x] Full-corpus check: all 7,360 files parse and match `schema/show.schema.json` keys
- [x] Tony record invariants: every rendered award references a rendered production id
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

1. **Scope of "every show":** 1927 start is set. Do we include productions that
   opened out of town and never reached Broadway?
2. **Grosses:** resolved — Playbill weekly tables are the primary series
   (1985-06-09 onward, cached locally) with the pinned CORGIS 1990–2016 extract
   as a fallback. Open: whether to publish the cache itself so rebuilds are
   offline, since Playbill pages are not checksum-pinned.
3. **Off-Broadway:** separate corpus after Broadway, or interleaved from day one?
