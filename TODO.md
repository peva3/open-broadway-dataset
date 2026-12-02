# TODO.md — Broadway Charts

Legend: ✅ Complete · 🔄 In Progress · ⬜ Not Started · ⛔ Blocked

**Current focus:** M5/M6 (show, person and venue pages), with M7 next. The guest-appearance bucket is complete, M2 (person identity) merges
537 duplicate ids with alias redirects, and M4 (frontend shell) passes its
build gate. The dataset is complete enough to
build on: every known production has a record and identity fields are 95–99%
populated. Remaining holes are archival content, which the Phase 10 edit workflow
is designed to close over time.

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
- [x] Verify the *Show Boat* 1927 opening house — Playbill confirms the Ziegfeld Theatre, New York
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
- [x] Playbill production synopsis as a plot fallback (schema v4 `synopsis` field, 1,693 pages)
- [x] Variety opening-review cast as a last-resort cast source for 1927–1961 gaps (strict mode, 4 shows / 5 rows, per-file issue provenance)
- [x] Best Plays yearbooks mined for directors, cast and producers (14 seasons; +3 producer rows, cast/director candidates already covered)
- [x] Playbill Vault via the Wayback Machine ingested (328 archived pages; date+cast-overlap matching; 5 understudy rows on *Streamers*)
- [x] Internet Archive Playbill programmes enumerated (999 items, 616 readable, 70 parsed) and *A Connecticut Yankee* (1943) crew ingested from `Playbill194300000`
- [x] Google Books snippets, Broadway.com, StageAgent and TheaterMania show pages probed; all rejected with measured hit rates (57 year-verified blurbs, marketing copy)
- [ ] Optional: import production-history prose and dated facts (pauses, transfers)

## Phase 5 — Box office and attendance 🔄

- [x] Ingest weekly grosses 1985-06-09 → present (Playbill; CORGIS kept as fallback)
- [x] Match grosses rows to production ids (title + run window; revivals separated)
- [x] Compute lifetime gross, average ticket, capacity, attendance per production
- [x] Mark pre-1990 productions as "no reported grosses" rather than zero
- [x] Ingest Variety's printed weekly Broadway grosses 1948–1961 (all 730 collection issues stored, 7,094 rows; 247 productions added) — the last 27 came from the item node URL after `/download/` returned 404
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
- [x] Add other awards from Playbill production pages (Drama Desk, Pulitzer, Drama League, etc.; Tony stays sourced from the official site)

## Phase 6 — Credits depth 🔄

- [x] Understudies/swings: import Playbill person lists (`type=op` full history for every run)
- [x] Cast and production-team credits from Playbill, with character and job labels
- [x] Cast-name fallback from the CC0 Drama Nerds export when no cast credits exist
- [x] Playbill search depth raised to 100 hits per title, recovering pre-1950 productions
- [x] BroadwayWorld cast/production-team supplement for records still missing credits
- [x] Separate Playbill's main cast list from "Other Cast Replacements"
- [ ] Replacement cast dates: Playbill notes carry dates, but they are not normalised yet
- [ ] Orchestra rosters from Playbill music credits and pit reports
- [x] Evaluate pre-1950 newspaper review leads: NTTCR 1940–1957 downloaded (460 issues) and matched; post-Playbill cast gain ~0, one producer candidate; NYPL/Eagle remain access-blocked. See `research/newspaper-microfilm-leads.md`
- [x] Mine the cached *Best Plays* yearbooks for cast/producer/theatre (+3 producers; cast/director candidates already covered)
- [ ] Request American *Theatre World* annuals via ILL for 1945–1980 cast/producer/theatre data; see `research/archival-and-reference-leads.md`
- [x] Crew and department credits beyond the Playbill production team (*A Connecticut Yankee* 1943, from its printed programme)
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

## Web build milestones

Executable slices of Phases 8–13. Each milestone ends with a gate that must pass
before the next starts. Status legend: ⬜ not started, 🔄 in progress, ✅ done.

| Milestone | Phase | Deliverable | Gate |
| --- | --- | --- | --- |
| M1 Schema and importer | 8 | ✅ Two full imports into the same DB returned identical counts: 7,360 productions, 100,603 people, 450,180 credits, 15,843 award lines, 55,430 weeks, 223 venues, 1,690 synopses | Re-import twice yields identical counts; venue, credit and award rows match the corpus |
| M2 Entity resolution | 8 | ✅ 670 duplicate person ids merged into their canonical row; `person_aliases` keeps every retired id and `/api/people/<alias>` resolves it. Re-import is idempotent: people 100,603, credits 450,180 | Duplicate-name detector reports 0 remaining groups; alias lookups return the canonical person |
| M3 Read API and search | 8 | ✅ Folded `search_key` + `LIKE` search ranked by prefix match, Pydantic response models, generated `web/lib/api-types.ts`, and `export-web` JSON dump (7,360 productions, 91,066 people, 223 venues) | Contract tests pass; pagination, filters and 404 behaviour covered; `test_client_types` fails if the client is stale |
| M4 Frontend shell | 9 | ✅ Next.js App Router, design tokens, layout, typed API client, error state | Type-check and production build pass |
| M5 Show page | 9 | 🔄 Identity, credits, awards, stats and gaps render; charts and run timeline pending | Renders against the real API; keyboard and screen-reader smoke test |
| M6 Person and venue pages | 9 | 🔄 Person career timeline landed; venue page and award markers pending | Every credit links to a rendered show; filters work |
| M7 Charts and accessibility | 9 | visx/D3 chart primitives, data-table fallbacks, reduced motion | WCAG 2.2 AA checks and visual regression pass |
| M8 Authentication and roles | 10 | GitHub OAuth, proposer/moderator roles, sessions | Proposer cannot approve; admin-only routes enforced |
| M9 Proposals and diffs | 10 | Typed field/credit/award changes, mandatory explanation + source URL, diff preview | Invalid URL or missing explanation rejected; stale bases rejected |
| M10 Moderation and revisions | 10 | Queue, approve/reject with note, transactional apply, revision history, audit log | Approval bumps revision once; rejection changes nothing |
| M11 Editing security | 11 | Authorization, validation, XSS, concurrency, invariant and abuse tests | Full security suite passes; rollback verified |
| M12 Deployment and backups | 12 | API/web images, Compose + Caddy, migrations, `pg_dump`, restore test, runbook | Restore reproduces counts and revisions |
| M13 Homepage and discovery | 13 | Infographic homepage, global search, filters, decade/genre/venue views | Performance budget met; empty/loading/error states designed |

**Current focus:** M5 and M6 (show, person and venue pages). M1–M4 are done;
M7 (chart primitives and accessibility) is next after the remaining pages.

## Phase 8 — Database and read API ⬜

Stack: PostgreSQL 16, FastAPI, SQLAlchemy 2 + Alembic, Pydantic v2. The
Markdown/YAML corpus remains the seed and published export; PostgreSQL becomes
the canonical store once edits go live. Python keeps the API and ETL in the same
language as the existing pipeline.

- [x] Add `compose.yaml`: PostgreSQL, API and web images with a shared network and named volume
- [x] Schema: `productions`, `venues`, `people`, `credits`, `awards`, `award_productions`, `box_office_weeks`, `sources` (runs, characters, flags/gaps tables still pending)
- [ ] Schema: `users`, `sessions`, `roles`, `change_proposals`, `proposal_changes`, `revisions`, `audit_log`
- [ ] Keep flexible/rare fields as `JSONB`; keep every queryable relation typed
- [x] ETL: parse `data/shows/**/*.md` into the relational schema without losing provenance
- [x] ETL: load venues, box-office weeks, Tony records, Wikipedia metadata, source ids
- [ ] Canonical person entity resolution: merge seed `id`, `pbp-`, `pbd-`, `bww-` duplicates into one person + aliases + redirect ids
- [ ] Canonical theatre and character entities with stable public ids
- [ ] Public URL ids: `/show/{slug}-{year}`, `/person/{person-slug}`, `/venue/{slug}`
- [x] Read API: list/filter shows, show detail, person detail, venue detail, health counts
- [x] Read API: credits, awards, weekly box office and sources embedded in detail responses
- [ ] Search: PostgreSQL full-text (`tsvector`) + `pg_trgm` fuzzy title/person matching
- [ ] Generate a typed TypeScript client from the OpenAPI schema
- [x] Contract tests: show/people/venue/search payloads; 404s, pagination, filters and idempotent import
- [x] Rebuild/import job is idempotent and reports row counts vs. corpus counts: second import returned 7,360 productions / 91,603 people / 341,625 credits / 6,104 awards / 52,874 weeks / 223 venues
- [ ] JSON export of the canonical database for repo backup, static archive and offline rebuilds

## Phase 9 — Read-only show and person pages 🔄

- [x] `DESIGN.md`: colour tokens, type scale, spacing, chart palette, motion tokens
- [x] Next.js App Router + TypeScript shell, server components, ISR for show pages
- [x] Show page: identity header, status, run dates, venue, pre-Broadway engagements
- [ ] Show page: interactive run timeline (previews, opening, closing, pauses, transfers)
- [x] Show page: cast table with characters, replacements, understudies, creative, producers, crew, orchestra
- [ ] Show page: award timeline with wins/nominations and recipient links
- [ ] Show page: weekly box-office chart (gross, attendance, capacity) with honest coverage labels
- [x] Show page: plot, sources, data gaps, last-updated and revision link (revision link arrives with Phase 10)
- [ ] Person page: vertical career timeline (show → role → dates → award markers)
- [ ] Person page: filter by cast / creative / crew / awards; link every credit back to its show
- [ ] Venue page: production history and seat/capacity context
- [ ] Chart primitives in `visx` + D3 scales; custom SVG, no default chart-library styling
- [ ] Accessibility: WCAG 2.2 AA, keyboard navigation, reduced motion, chart data tables
- [ ] SEO/social: metadata, canonical URLs, JSON-LD for productions and people
- [ ] Playwright smoke tests + visual regression for show, person and venue pages
- [ ] Render → score → revise loop per Anchor Section 79 on real pages, not mockups

## Phase 10 — Edit proposals and moderation ⬜

Rules: no anonymous writes. Every proposal carries an explanation and a factual
source URL, and only an admin can approve it. The live record never changes until
approval.

- [ ] Authentication: GitHub OAuth first, email magic link later; no paid provider required
- [ ] Roles: anonymous reader, registered proposer, moderator/admin
- [ ] Proposal model: target entity, base revision, typed field/credit changes, explanation, source URL
- [ ] Require explanation (minimum length) and a valid `http(s)` source URL on every proposal
- [ ] Field-level edit UI: dates, venue, show type, counts, runtime, Wikipedia link
- [ ] Credit edit UI: add/remove cast, replacement, understudy, creative, producer, crew, orchestra
- [ ] Award edit UI: add nomination/win, recipient, category, year, link to person
- [ ] Diff preview before submit: old value → proposed value, per field
- [ ] Conflict detection: reject or rebase when the base revision is stale
- [ ] Moderation queue: filter by show, age, field, proposer; approve/reject with reviewer note
- [ ] Approval applies all changes in one transaction and writes a new revision
- [ ] Revision history: per-field history, who changed it, when, explanation, source
- [ ] Audit log for approvals, rejections, role changes, and person merges
- [ ] Rate limiting, duplicate-proposal detection and basic spam controls
- [ ] In-app notifications for proposer on decision; no paid email service in v1
- [ ] Seed the first revisions from the imported corpus so history starts at a known baseline

## Phase 11 — Editing QA, security and data integrity ⬜

- [ ] Authorization tests: proposer cannot approve, admin-only routes, CSRF/session protection
- [ ] Input validation and sanitisation on every writable field; URLs restricted to `http(s)`
- [ ] XSS tests for free text, notes and source labels; sanitise rendered Markdown
- [ ] Concurrency tests: two proposals on one field, stale base revision, rollback on failure
- [ ] Invariant checks run before approval: closing ≥ opening, previews ≤ opening, performances > 0
- [ ] Verified-NY-venue rule enforced on venue edits; pre-Broadway stays secondary
- [ ] Person merge tool with undo and redirect preservation
- [ ] Proposal abuse tests: oversized payloads, duplicate URLs, rate-limit enforcement
- [ ] Accessibility tests for every edit form and the moderation queue
- [ ] Backup/restore test: restore a snapshot and verify counts plus revision history

## Phase 12 — Deployment and operations ⬜

- [ ] Production Docker images for API and web; single Compose stack behind Caddy
- [ ] PostgreSQL volume, migrations on deploy, least-privilege database roles
- [ ] Nightly `pg_dump` plus periodic off-host copy; documented restore procedure
- [ ] Health endpoint (liveness + readiness incl. database) and container health checks
- [ ] Structured logs, request ids, basic metrics; no paid observability service
- [ ] Deployment runbook and rollback steps
- [ ] No GitHub Actions or other hosted automation without explicit approval

## Phase 13 — Homepage, search and discovery (phase two) ⬜

Only after the show/person pages and edit workflow are tested.

- [ ] Homepage as an infographic entry point, not a generic marketing page
- [ ] Global search across shows, people, venues, characters and awards
- [ ] Filters: decade, genre, venue, award, run length, box-office coverage
- [ ] Decade/genre/venue infographics in the usefulcharts.com register
- [ ] Timeline and comparison views; shareable URLs for every view
- [ ] Saved views or collections if a real user need appears
- [ ] Performance budget for dense views; canvas/WebGL only if measurement requires it
- [ ] Empty, loading and error states designed alongside the happy path

---

## Open questions for the owner

1. **Scope of "every show":** 1927 start is set. Do we include productions that
   opened out of town and never reached Broadway?
2. **Grosses:** resolved — Playbill weekly tables are the primary series
   (1985-06-09 onward, cached locally) with the pinned CORGIS 1990–2016 extract
   as a fallback. Open: whether to publish the cache itself so rebuilds are
   offline, since Playbill pages are not checksum-pinned.
3. **Off-Broadway:** separate corpus after Broadway, or interleaved from day one?
4. **Guest appearances:** resolved — documented cameos and credited walk-ons live
   in `people.guest_appearances`, separate from principal cast. Undocumented
   walk-ons are omitted. A standalone one-night programme is its own production.
5. **Edit accounts:** GitHub OAuth only for v1, or public email registration with
   a moderation queue? The former is cheaper and less spam-prone.
6. **Editable scope:** all show fields in v1, or start with credit/date corrections
   and add the rest after the moderation flow is proven?
