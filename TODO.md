# TODO.md — Open Broadway Dataset

Legend: ✅ Complete · 🔄 In Progress · ⬜ Not Started · ⛔ Blocked

**Current focus:** finish validation and publish the dataset. Every known
production has a record and the identity fields are 95–99% populated. Remaining
holes are archival content: understudies, orchestra rosters and pre-1950 crew,
which no free source currently prints in bulk.

---

## Phase 0 — Bootstrap ✅

- [x] Project structure: `src/`, `tests/`, `docs/`, `research/`, `data/`
- [x] `scripts/fetch_sources.py` — checksum-pinned source download
- [x] Seed reader (`src/broadway_charts/obd.py`) with role/credit joins
- [x] Markdown renderer (`render.py`) + role classifier (`roles.py`)
- [x] CLI: `generate`, `enrich`, `stats`
- [x] Tests for parsing, matching, rendering, name recovery
- [x] Generate one data file per production, 1927+ (7,360 files incl. 182 discovered runs)
- [x] Split the read API and frontend into the private `open-broadway-web` repository
- [x] Publish this corpus publicly as the Open Broadway Dataset

## Phase 1 — Source inventory and licensing ✅

The posture is: compile broadly, record provenance per file, and never claim a
licence the compiled dataset does not have.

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
- [x] Discover official production websites for 1995+ shows from Playbill, with Wayback Machine snapshots where available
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
- [x] Ingest Variety's printed weekly Broadway grosses 1948–1961 (all 730 collection issues stored, 7,094 rows; 247 productions added)
- [x] Ingest the Broadway League's weekly tables embedded in IBDB production pages (+8,256 weeks; 1962–1984 window reduced)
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
- [x] Remove the corrupt seed person record (`id: 80`) and exact duplicate credit rows
- [x] Make award ids unique when one award is shared by several productions
- [ ] Invariants: closing ≥ opening, previews ≤ opening, performances > 0
- [ ] Theatre must be a New York house for a Broadway production
- [ ] Cross-field checks against Wikipedia infobox dates
- [ ] Duplicate-person detector (name similarity + shared credits)
- [ ] Coverage report per field, per decade; publish it in the repo
- [ ] Golden-file tests for the renderer

## Phase 8 — Public website ✅

- [x] Static generator (`scripts/build_site.py`) with no runtime framework
- [x] Per-production pages with full credits, awards and weekly box office
- [x] Lazy-loading year index with one statistics page per season
- [x] Run-based venue occupancy, alias merging and sourced closure notes
- [x] Show search with filters, sorting and URL state
- [x] People search across 102,081 credited identities, with credit side sheet
- [x] Public evidence-submission page with a pre-written GitHub issue flow
- [x] Venue search index and one page per theatre
- [x] Global search across productions, people and venues
- [x] Coverage dashboard by decade and year
- [x] Sitemap, JSON-LD, `.nojekyll` and a 404 page
- [x] SEO and AI discovery: Dataset/FAQ JSON-LD, Open Graph cards, `llms.txt`, AI-crawler policy and IndexNow submission
- [x] Manual `gh-pages` publisher (`scripts/publish_site.sh`); no GitHub Actions
- [x] Publish at <https://peva3.github.io/open-broadway-dataset/>

---

## Open questions for the owner

1. **Scope of "every show":** 1927 start is set. Do we include productions that
   opened out of town and never reached Broadway?
2. **Grosses:** Playbill weekly tables are the primary series (1985-06-09
   onward, cached locally) with the pinned CORGIS 1990–2016 extract as a
   fallback, plus Variety 1948–1961 and the League's embedded tables. Open:
   whether to publish the cache itself so rebuilds are offline.
3. **Off-Broadway:** separate corpus after Broadway, or interleaved from day one?
4. **Guest appearances:** documented cameos and credited walk-ons live in
   `people.guest_appearances`, separate from principal cast. Undocumented
   walk-ons are omitted. A standalone one-night programme is its own production.
5. **Archival access:** should the project request *Theatre World* annuals and
   NYPL scans through the owner's library account, accepting a multi-week wait?
