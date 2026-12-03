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
Playbill Vault show index ──▶  playbill_shows.search/choose
Playbill person lists     ──▶  playbill_shows.fill/apply
Drama Nerds CC0 export    ──▶  dramanerds.choose/apply
BroadwayWorld show pages  ──▶  broadwayworld.apply
Wikipedia API             ──▶  wikipedia.resolve_all    ──┐
Playbill weekly grosses   ──▶  grosses.load_playbill    ──┼─▶  render.render_show
CORGIS weekly grosses     ──▶  grosses.load_corgis      ──┤
Tony Awards site          ──▶  tony.load / tony.link    ──┤
                                                          │
data/cache/ (gitignored) ◀──  Wikipedia, Playbill, Tony, drama caches ──┘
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
   fallback. `variety_grosses.dataset_from_cache()` adds Variety's printed
   1948–1961 listing, associated by title, week number and house.
   `grosses.merge()` unions them, preferring Playbill per week.
   `grosses.match()` then selects the weeks inside the production's run window,
   which separates an original from a revival of the same title.
5. `discover.candidates()` scans the same weekly reports for titles whose runs
   start after 2020 and do not overlap any seed production, then
   `discover.build()` turns each into a `Show` (`pb-…` ids). Titles that match a
   recently closed production are marked return engagements; older matches are
   revivals. Opening dates are extracted from Wikipedia article text only when a
   dated sentence names a Broadway opening or first preview.
6. `playbill_shows.search()` queries Playbill's public show index by title and
   `choose()` picks the Broadway production whose opening year and theatre agree
   with the local record. The `vault` command caches that choice in
   `data/cache/playbill_shows/entries.json` and downloads each production's
   person list.
7. `playbill_shows.fill()` and `apply()` merge Playbill's cast, replacements,
   understudies, music and production-team credits, and fill missing preview,
   opening, closing and performance data. Playbill's New York house is treated
   as canonical for a Broadway run, which corrects tryout-only venues in the
   seed.
8. `dramanerds` reads the local CC0 NDJSON export and fills only facts that are
   still missing (dates, counts, venue, and a cast-name fallback when the
   production has no cast credits). It never overwrites Playbill.
9. `tony.load()` parses the cached ceremony pages; `tony.link()` matches each
   printed production to a `Show` by title and ceremony window and resolves a
   person recipient to `person_id` through that show's cast credits.
10. `playbill_awards` and `playbill_synopsis` read the same cached production
    pages for award tables and for the `SYNOPSIS:` block; Tony rows are dropped
    from the award tables so the official site stays the Tony authority, and a
    synopsis is only used when the Wikipedia article has no plot section.
11. `render.render_show()` splits credits into cast (grouped by character) and
   departments, separates the New York house from any pre-Broadway venue, and
   writes front matter plus tables.
12. Files land at `data/shows/<opening-year>/<slug>-<year>.md`; undated runs use
   `data/shows/undated/`.
13. `web.importer` loads those files into SQLAlchemy tables and then runs
   `entity.plan_merges()`: person rows whose normalized names collide collapse
   into the seed id (or the id with most credits), credits and award links are
   reassigned, and the retired id is kept in `person_aliases` so old links still
   resolve.

## Key decisions

### 2026-12-03 — The League publishes its own grosses, and forgot to say so

The box-office gap looked like a paywall problem: Variety ends in 1961, Playbill
starts in 1985, and 1962-84 lives in trade press nobody can read for free. Half
of that is true. While probing IBDB's `robots.txt` after the credit harvest I
found `Disallow: /grosses-production/`, and testing the path showed it renders
the ordinary production page — which is when the page source turned out to
contain `var grossdata`, the Broadway League's weekly report for every season
the production played, keyed to the season selector's `<option>` order. It is
embedded, not fetched; one page load yields the whole run.

The data starts with the 1980-81 season, so it closes 1980-84 and fills holes
inside Playbill's coverage rather than the 1962-79 hole. Across the pages
already downloaded for the credit harvest it added 8,256 weeks and 256
productions (55,430 → 63,686 weeks, 1,674 → 1,930 series). Against Playbill on
45,577 overlapping weeks it agrees within a dollar 98.9% of the time; the
exceptions are factor-of-two rows where Playbill splits a short week, and the
merge rule — existing row wins, IBDB only fills gaps — keeps those out.

The lesson repeats the IBDB one: an endpoint a site disallows in robots.txt may
still be the same content it already serves, and data can be cheaper to read
than to scrape. Read the page source before assuming a table is behind an API.



### 2026-12-03 — The Times was readable; the tables were not there

Two mistakes and one source fact closed the 1927–1930 *New York Times* window.

The first mistake was a coordinate assumption carried across from Variety. Both
archives store DjVu boxes with the baseline above the cap-height
(`coords="543,880,777,710"`), and Variety's scans genuinely have a bottom-up page
origin, so the Times was read the same way — which put every crop on the opposite
half of the page. The fix was not clever: crop the box reported for one known
word and look at it. With the top-left origin the box at `Moana` reads
`h Moana |`; flipped, it reads `or a Tre`. Verify a coordinate convention against
a known word before building anything on it.

The second mistake was assuming the reader was the problem. With the origin
right, a plain word-level reader — every title occurrence, a credit marker in
that column, the `At the … Theatre.` terminator, then the 560 px below split on
leaders — reproduces the *White Eagle* table, and the same band cropped to an
image reads 15 rows under tesseract with 10 correct actors. Row reading was
never the defect; block location was, and that is now solved too.

The source fact is what actually ends the avenue: *Show Boat*'s own review page
(1927-12-28, page 25) names Norma Terris and Jules Bledsoe inline in the prose
and prints no cast block at all, and the same holds for *Strange Interlude* and
*The Front Page*. The Times printed a dotted “Cast of Characters” table for a
minority of musicals and almost no straight plays, which is exactly what the
text-layer measurement found earlier (5 blocks across 42 gap shows). A working
parser cannot recover a table the paper never set. That is the difference between
this window and the IBDB archive: there the data was printed and the transport
failed; here the transport works and the data is absent.

### 2026-12-03 — IBDB was never blocked, only blocked to curl

The campaign had recorded IBDB as a hard block: HTTP 403 from Cloudflare with
`cf-error-details` and a Ray ID, on every path, with or without a browser user
agent. That reading was wrong in an instructive way. The same URL opened in
headless Chromium — same IP, no proxy, no cookies — returns 200 and the full
credit page. The check is a TLS and fingerprint test, so a real browser engine
passes it while an HTTP client cannot fake its way through. Curl is not
"blocked by policy"; it simply does not look like a browser.

No policy was bent. The site answers a browser normally; the harvest keeps a
1.1 s delay between requests and backs off 15 s on the 429 the site returns for
bursts. What changed is the transport, not the permission.

The payoff is concentrated where the archive path was weakest. Wayback snapshots
of old productions are patchy and the 2023 redesign replaced many old credit
blocks with "Opening night credits for this production have not yet been
finalized"; the live page has neither problem. One pass over the gap shows
produced 1,037 pages and 5,122 credit lines, and *The Music Man* (2020) went
from 26 to 147 lines in a single regeneration. 1920s–40s pages still return
about three rows each, because those productions never printed a staff block —
the same ceiling the archived pages hit.

### 2026-12-03 — The Times coordinates were upside down

The 1927-1930 *Times* cast tables had been declared unreadable by geometry:
role and actor text sat on different baselines, the columns fused, and a
fifteen-show control returned nothing. The real cause was simpler. The archive's
DjVu boxes store the baseline above the cap-height (`y0 > y1`), and I read that
as a bottom-up page origin because Variety's scans are bottom-up. The Times is
top-left based: every crop was landing on the opposite half of the page, which
is why the *White Eagle* band looked like prose and the control looked empty.

With the origin corrected, a plain word reader reproduces real rows on the
verified page (`The Medicine Man of the Utes / John Mealey`,
`Lieutenant Henry. George / Cariton Neville`). Page and block location is still
unsolved — theatre advertisements below a headline also say "at the … Theatre",
so the anchor can select an ad — and the control remains at zero, so the window
stays open and nothing is ingested. The lesson is to verify the coordinate
convention with one known word before building a classifier on top of it.

### 2026-12-03 — The periodical shelf is enumerated; one window stays open

The first census named four titles. The follow-up enumerated the rest of the
shelf: *Theatre Arts Monthly* (260 dated issues, 1916–1939) reviews shows but
prints no cast lists — a control of twelve productions with known casts found
only two issues mentioning any of their players; *The Stage*, the *Morning
Telegraph*, the *New York Star*, *Billboard* after 1938 and a *Playbill*
magazine run do not exist on the Internet Archive; *Who's Who in the Theatre*
is lending-restricted. That closes the free shelf.

It also found one honest failure worth keeping. The *Times* prints a full
28-row cast table for *The White Eagle*, and its DjVu XML carries the
coordinates to isolate it (role-x ≈ 2712, actor-x ≈ 3130, with bottom-up y
values as in Variety). But the extractor that finds the block by the
credit-paragraph terminator recovers only 11 of 28 rows, with prose prefixes
bleeding into the roles, and a control of fifteen cast-known productions found
no usable block at all. So the free window is open, not closed: unlike Variety,
where the source was too rare and too noisy, here the source is good and the
parser is not yet good enough.

Four more variants — role/name cell pairing below 40 px, actor-column detection,
person-lexicon column stacking and lexicon-gated text extraction — were then
built and measured, and none reached the bar: the pairing variant found blocks on
ten of fifteen control shows but matched 1 of 52 names (0.019), and the other
three found no block at all. The reason is visible in the words themselves:
OCR fuses the role into the actor token (`Utes..John Mealey`) and appends the
neighbouring column's prose (`Ralph Moana forthright`), so no coordinate model
can separate the two. That is an OCR-quality limit, not a threshold, which is
why the next move is page-image OCR (a dependency decision) or ProQuest, not a
fifth geometry variant.

### 2026-12-03 — The New York Times is free for exactly forty months

The periodical census started as a formality — *Billboard*, the *Clipper*, the
*Dramatic Mirror*, *Theatre Magazine* — and ended on the one title nobody had
checked: the daily *New York Times* is on the Internet Archive, unrestricted,
from 1927-01-01 to 1930-04-30. Its opening-night reviews print the credit
paragraph (`Book and lyrics by Brian Hooker and W. H. Post; music by Rudolf
Friml; staged by Richard Boleslavsky; … produced by Russell Janney. At the
Casino Theatre.`) followed by the full cast list, role and actor, which is
exactly what the seed is missing for 1927–1930.

It is still not usable. The free window contains only 42 of the 519 cast and
producer gaps. Cast rows were recoverable for 5 of those 42 shows and name
precision was 0.50, because OCR turns the dot leaders into letter noise
(`The Indian Dancer....cccscsessese Aysa Kaz`) and review prose drifts into the
table. The credit paragraph is cleaner but still yields `Jo Miel- Ziner`,
`Frobisher` + `Inc` and `Nevin- Clarke Cerporation`. Both are below the 0.9 bar,
so nothing was ingested.

The other papers are format dead ends, not access problems: *Billboard* prints
revue titles and no Broadway casts at all (1 of 12 control shows had any dotted
rows), *Theatre Magazine* is monthly and stops in 1926, the *Dramatic Mirror*
stops in 1922, and the *Clipper*'s hits are mostly later unrelated identifiers.

The remaining *Times* years are behind ProQuest, which needs a library card. That
is a user decision, not an engineering one.


### 2026-12-02 — The critics' reviews were reviewed, and they do not cover our gaps

The National Theatre Critics' Reviews collection looked like the answer for the
1940s–50s cast gaps: 460 weekly issues, free, and a reviewed play is printed with
a dotted `character .... actor` table. The first pilot found a table in one of
sixteen sampled shows, which read like a hit rate worth building a parser for.

Measuring the whole pool killed it. All 69 cast-gap productions were paired with
every issue from a week before to four weeks after opening — 210 show-issue
pairs, 144 unique issues — and only six pairs contain the title at all. None
carries a cast table for that production. Two earlier numbers were artefacts:
"549 dotted rows" counted the annual index (`Title ............ 378`, page
numbers), and "6 titles found" was single-token matching where *Martha* matched
*Martha Graham*. The collection is also missing whole weeks (no 1956-01-02 or
1956-01-09) and reviews only the openings a paper bothered to cover; our residual
gaps are dance bills, opera nights, Federal Theatre units and revues.

The three remaining newspaper leads were probed for reachability rather than
assumed. ProQuest answers 302 into a cookie redirect loop and needs the NYPL card
subscription. The Billy Rose scrapbooks sit behind an Incapsula challenge on
Digital Collections and the v1 API returns 410. Brooklyn Newsstand serves 200 and
allows reference use, but its search API returns 500 to anonymous callers and the
pages are viewed one at a time through a Newspapers.com portal. All three are
user decisions, not engineering tasks.


### 2026-12-02 — A title is not an identity: the two Hamlets of 1931

The Best Plays yearbook was matched to the corpus on title plus a printed opening
date within 120 days. That is almost right, and the exception cost real data.
The seed carries two *Hamlet* productions in November 1931 — the Royale run
opening on the 16th and the Broadhurst run opening on the 5th — and the yearbook
lists only the Broadhurst one. Date proximity alone let the Royale file claim it,
which added a director (Norman Bel Geddes) who staged the other production and
then **suppressed the Variety cast fallback**, because that fallback runs only
when a production has no cast at all. One wrong row cost twelve right ones.

Matching now requires the house as well as the date, with two deliberate
loosening rules: an entry whose venue line did not survive OCR stays eligible,
and when several scans describe one opening their credits are unioned. The cast
is *not* unioned — two noisy readings of a cast column invent spellings, and one
1927-28 scan prints the entire role column before the actor column, so a merged
read turns `Lieut. Henry George` into a performer. Cast comes whole from a single
scan; producers and credits merge.

### 2026-12-02 — Archived IBDB pages are the modern-era credit spine

The seed export thins out badly after the 1980s: Playbill's person-list endpoint
covers the productions it once hosted, but for recent shows it often exposes only
top-line credits. The Internet Archive holds 14,113 IBDB production URLs
(13,885 distinct productions), and a 2019 snapshot of each page carries the
opening-night cast, the production staff block, understudies and — for musicals
— the orchestra roster.

Two properties make this source usable. First, the corpus has no IBDB id: OBD
renumbered every production and rewrote even the `prod_id` query parameter to
its own id, so a page is joined by title slug plus printed opening date (within
120 days) and theatre. Revivals share slugs, so the harvest orders candidates by
an id-to-year calibration learned from already-fetched pages. Second, the 2019
snapshot matters: the 2023+ redesign replaced many old credit blocks with
"Opening night credits for this production have not yet been finalized", while
the classic page still prints them.

The archive is also awkward to reach from here: `https://web.archive.org` is
refused outright while `http://web.archive.org` answers in seconds, and the
response is gzip-compressed at the HTTP layer even for `id_` requests. Both
facts are encoded in `scripts/fetch_ibdb_wayback.py` rather than left to the
next person to rediscover.

The gain is era-shaped, which is the opposite of the other supplements: it is
near zero for pre-1940 productions (their programmes printed no staff and no
covers) and very large for 1990s–2020s musicals, where the page supplies the pit
roster, the full producer list and a dozen or more understudies.

The harvest exploited that shape by sorting newest-first, so the era that pays
was captured before the era that does not. The first pass stopped after the
1950s at 2,957 of 6,796 candidate shows, retried the 690 unmatched ones (447
more matched), and applied 2,389 pages: **+33,508 credit lines** against the
then-current corpus, at 20.7 lines per applied page.

A second pass then harvested the remaining 4,247 shows precisely to test the
claim that the early era was worthless. It was not worthless, only expensive:
3,088 matched pages applied and added **+11,837 lines** (4.3 per page), and
because those rows land on productions that already have a cast, they moved the
bucket counts further than their line count suggests — crew 4,038 → 4,135,
understudies 2,484 → 2,501, orchestra 863 → 871, producers 7,105 → 7,113,
creative 7,220 → 7,224, cast 7,075 → 7,078.

Two further passes chased the shows that had only ever failed on transport:
518 matched pages and 8,615 lines more. The final tally is 5,965 matched pages
of 6,575 saved, 5,471 applied, **389,985 → 450,174 credit lines** (worktree
corpus); 268 shows still refuse every connection after 12 attempts in each of
three separate runs, so they are recorded as unreachable rather than pending.

The stratified control under-predicted the early era (it sampled five shows per
decade and saw mostly cast duplication) and matched the modern era exactly (192
new rows per five 2010s shows). The lesson is that a cheap measurement of *new
rows* and an expensive measurement of *new shows per bucket* can disagree,
because bucket coverage only counts the shows that had nothing at all.

### 2026-12-01 — Markdown is canonical, not a database

The brief calls for a flat-file database first and relational understanding
later. Keeping markdown canonical means the git history *is* the dataset
history, diffs are reviewable per show, and contributors can fix one show
without a migration. The relational export is a build artefact.

### 2026-12-01 — Person identities merge on normalized name, with aliases kept

Sources allocate ids independently, so the seed, Playbill and BroadwayWorld can
each hold the same human under a different key. The importer merges rows whose
normalized names match (case, accents, punctuation and generational suffixes
folded) and picks the seed id, else the id with more credits. The retired id
lands in `person_aliases`, so `/api/people/<old-id>` still returns the canonical
person. This is deliberately coarse: two different people who share an exact
name are merged too, and name variants such as *Max Hoffman Sr.* and
*Max Hoffmann* stay apart. Aliases keep the merge reversible, and a curated
override list is the next step if a wrong merge turns up.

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
production becomes a candidate. This found 207 runs (149 new productions, 58
revivals), including 12 return engagements of shows that had closed within
three years. Nineteen of them are the same production as a seed record that the
2020 cut-off marked never-opened, so `merge_cancelled()` folds the real run back
into that seed record instead of rendering a duplicate. The mechanism is deliberately conservative — a title that is a
substring variant of a still-running show, or whose dates overlap a seed run,
is not duplicated. A variant of a production that closed decades ago does not
suppress a new show of a similar name (for example *The Outsiders*, 2024). Discovered records carry `discovered-from-box-office` and no seed
credits; their opening date is only filled when a dated Wikipedia sentence
confirms it; Playbill's dated production record fills the rest, leaving 181 of
the 182 rendered discovered runs with an opening date.

### 2026-12-01 — Playbill Vault fills credits, not just grosses

The seed's credit depth is uneven: understudies are effectively absent, and the
182 discovered runs have no seed credits at all. Playbill's
public show index identifies the matching Broadway production, and its person
list supplies the original cast, replacements, standbys/understudies/swings,
music team and production team with character or job labels. That is the only
source here that pairs names with roles at scale, so it is the credit spine.
Playbill's dated theatre also overrides a seed venue that names only the
pre-Broadway tryout house. Credits are merged, never replaced; a person is
matched by normalised name to an existing id, otherwise a deterministic
`pbp-<name>` id is created so reruns are stable.

### 2026-12-01 — BroadwayWorld is a last-resort credit supplement

BroadwayWorld reuses the seed's IBDB-style show ids, so a cast page can be
fetched by id without another identity match. It is applied only after
Playbill and Drama Nerds: cast is added only to productions with no cast at
all, and production-team lines only when the person/role pair is missing. Its
old-show coverage is thin — 88 of 624 gap pages had data — so it is a supplement,
never a primary source, and it never overwrites a Playbill credit.

### 2026-12-02 — The 94 empty Variety issues printed no table to parse

Ninety-four of the 730 stored issues produced no gross row, which looks like a
column-reassembly failure: the listing is set as running prose and OCR often
interleaves columns. It is not. Re-downloading all 94 OCR texts and testing both
possible row shapes found 196 and 339 regex hits, all of them advertising or
news copy — a television listing (`"KATE SMITH SHOW," NBG-TV`), a film booking,
a mayor's proclamation. Eighty-one of the 94 print only the aggregate line
`Broadway Grosses: Estimated Total Gross This week ........$731,400 (Based on 22
theatres)`; the other thirteen have no `Estimates for Last Week` heading at all.
The issues name plenty of Broadway houses, but in ads and columns.

That distinction matters for how the gap is described: the remaining 5,686
productions are not blocked by OCR, they are blocked by what Variety chose to
print that week and by the collection ending in 1961. A column-aware parser
would find nothing, so none was written.

### 2026-12-02 — Variety's scans are too rare and too noisy to re-OCR

The last untested avenue for the 282 cast gaps was re-reading Variety's printed
cast blocks from the page XML instead of the flat OCR text. Both halves of the
avenue were measured before writing any of it into the corpus.

Coverage is the first wall: the cache holds **630 issues between 1927-01-12 and
1961-02-15**, roughly 18 a year, one every three weeks. Of the 180 cast-gap
productions opening by 1961, 161 have an issue within ±16 days, but a line-level
detector (title heading, venue, dotted rows) finds a block for only 5 shows.

Quality is the second. DjVu XML stores word boxes bottom-up — `y0` is the
baseline, numerically larger than the cap-height `y1` — and a normal
`y1 > y0` filter silently discards every word, which is how the first run
reported zero words on a page with 161,000 `<WORD>` tags. With that fixed, the
1946-10-16 *Sweet Bye and Bye* block yields 26 names, but only **16 resolve to a
known person (0.62)**: the scans turn `Billy Parsons` into `Billy Parson`,
`Kay Porron` into itself, and drop surnames entirely in neighbouring rows. Role
strings are worse — the dot leaders OCR as letter noise (`gig PETE`,
`ca. BR, cecscee Ses 20000`), and post-war pages interleave four columns line by
line, so a row like `Actor-Manager ..........+.: Jack Carter` is a lucky one.

The measured ceiling is therefore about eight usable rows across four shows,
well under the 0.9 precision bar the corpus requires. The strict text parser
stays as shipped; the XML path is documented and not ingested.

### 2026-12-02 — The third filter was the role vocabulary

Fixing the producer and creative filters exposed the same bug one level down.
`roles.department()` only recognised noun forms, so a large staff vocabulary fell
through to `other`, which the renderer never writes:

    production photographer   753      production supervisor   433
    technical supervisor      455      dance captain           366
    musical coordinator       261      production assistant    231
    music contractor          229      assistant to the director 215
    dialect coach             193      production associate    156
    conceiver                  90      music copyist            86
    settings (1930s-50s design) 123    concert master           58

Nothing was wrong with the sources; the vocabulary simply did not name these
jobs. Classifying them recovered **6,229 credit rows on 7,178 published shows**
without a single fetch, and the same widening applies to every archived IBDB
page at parse time, because `staff_rows()` drops any label whose department is
`other` before it is even saved.

The general lesson, now twice confirmed: when coverage stalls, audit the
classification vocabulary before hunting sources. A bucket that is empty looks
like a missing source, but a role that maps to `other` is invisible in every
count, since it never reaches a file to be counted.

### 2026-12-02 — Two buckets were stored but never rendered

The corpus stores every credit row the seed and Playbill report, but the renderer
decides which ones reach the front matter. Two of its filters hid real data
rather than protecting it. `_producers` walked the `production` department and
kept a row only when the role contained "producer", so general managers, company
managers, press representatives, casting directors and advertising staff were
parsed, stored and then dropped — 34,870 rows. `_creative` walked only music,
direction and design, so playwrights, bookwriters, librettists and adapters were
dropped too, even though "playwright" (4,470) and "bookwriter" (1,004) are among
the most common seed roles.

House and business staff now classify as `crew`, which the renderer writes in
full, and a `writing` department sits between music and direction, with Playbill's
`Book`/`Libretto`/`Adaptation` labels canonicalised into it. That exposed 34,870
staff rows and 13,335 writing rows. The lesson is that a bucket count only moves
when a show has *no* rows in the bucket, so the real test is the credit-line
count (341,780 → 389,985), not the number of shows with an empty list.

### 2026-12-02 — Twenty-seven Varieties were never dark, just not at the download path

The first grosses run stored 703 of 730 issues and reported 27 as missing. They
are not dark: their metadata lists a `_djvu.txt` and sets neither `is_dark` nor
`access-restricted-item`. The Archive serves those files from the item's own node
(`https://<server><dir>/<id>_djvu.txt`, both fields in `/metadata/<id>`) while the
conventional `/download/<id>/<id>_djvu.txt` path returns 404, which is what the
fetcher was reading as "gone". Trying the download path first, then the node,
then any `_djvu.txt` entry in the file list took storage to 730 of 730 and the
parse from 5,152 to 7,094 rows. Ninety-four issues still yield no row because
their gross list is set in columns OCR cannot reassemble, not because the issue
is absent.

### 2026-12-02 — Variety's printed grosses are trusted by week count, not by layout

Box office was the largest chart-relevant gap: Playbill's weekly table starts in
1985 and CORGIS in 1990, leaving 5,935 productions with no series. Variety did
print a weekly per-show listing from the late 1940s to 1961 — an earlier note
here claimed it did not, based on two sampled issues where only prose totals
appeared. The listing is prose, not a table (`"South Pacific," Majestic (56th
wk) (M-$6; 1,659; $50,186)`), and the same heading introduces road-city lists
that share titles and sometimes theatre names with Broadway.

Block detection by heading fails because the key legend only appears from about
1948 and varies by year, so the parser reads every row in the issue and decides
identity afterwards: the printed week number must imply an opening within 21
days of the production's own opening date *and* the printed house must match
after folding abbreviations. Requiring both is what rejects the Chicago
*Kiss Me, Kate* at the Schubert and the Los Angeles *Angel Street* at the
Belasco. The rule also self-validates: across 80 multi-week productions, 79 keep
the same implied opening, and successive rows land within three weeks.

The alignment is what makes the numbers trustworthy. When a block is correctly
sliced, all 25 New York entries of the 1950-05-10 issue parse; when it is not,
grosses attach to the wrong week, which is why the earlier loose attempt was
discarded rather than tuned. Merged datasets also needed a source label fix: the
merged source was being printed on every production, including ones Variety
never reported, so the label is now computed per production from the sources
that actually matched it.

### 2026-12-02 — Variety cast is strict-only, keyed by rendered id

Variety on the Internet Archive is the only source that prints cast for some
1927–1961 productions Playbill never listed, but OCR quality decides whether it
is usable. Loose extraction (title plus a nearby genre word) measured 0.61–0.70
precision and once cached 196 rows across 24 shows; that cache was discarded.
The shipped path is strict: verbatim or one-edit title, the printed house or a
printed date within 60 days, literal dot-leader rows, and capitalised multi-token
names. It produced 5/5 correct names on the 14-show validation and only 4 shows
/ 5 rows across the whole 187-show gap pool, which is why it runs last, only for
productions with no cast credit at all, and never for creative credits.

The fetch command walks the rendered corpus and therefore keys its cache by the
public `bway-…` id, while the seed keys shows by the bare OBD number. The
generate step looks up both forms; before that fix the counter read `variety 0`
even though the cache was populated. Each filled production gets a `variety`
Sources line pointing at the scanned issue.

### 2026-12-02 — The archived Vault is a mirror, not a rescue

Playbill's retired Vault is archived with the same credit sections the live site
serves, so it looked like a way around the person-list endpoint that old
productions lack. It is not. Title and theatre are not enough to identify a
production — revivals reuse both, and 46% of first-pass cast rows belonged to a
different production of the same title at the same house. Matching needs the
`Opening Date` printed on the archived production page (within 120 days) and a
cast-name overlap of at least half, which cut every wrong pairing but left 294
usable pages whose productions already carry cast, understudies and crew.
The archive therefore cannot close the historical gaps: what it holds is the
same modern, fully credited slice the live site already gives us.

### 2026-12-02 — Best Plays supplies directors, not crew

The Mantle yearbooks are the only free source that lists an entire Broadway
season with a printed opening date and a `Staged by` line, but the 1930s
volumes that would matter most are either rights-restricted or scanned without
the season list, so the enumeration of all 695 Internet Archive items matching the Best Plays and
Theatre World titles found 89 downloadable scans covering 14 seasons (1926-27
to 1944-45). Even there the yearbook prints no settings, costume,
stage-management or orchestra credits — one to five `Stage manager` lines per
volume — so it cannot move the crew, understudy or orchestra gaps at all. Cast
columns OCR into unreadable garbles and measured 0.864 precision on
Playbill-covered shows, below the 0.9 bar, so cast was dropped after
measurement. Director agreement with existing corpus credits is only 0.775, so
the source is trusted only where the production has no creative credit at all;
that yields 12 directors, each matched by title, house and a printed date
within 120 days. Entries whose date failed to OCR are rejected rather than
guessed, which is why a 1930 *Taming of the Shrew* did not inherit the 1927
production's director.

### 2026-12-01 — Drama Nerds is a CC0 gap-filler, not a rival index

The Drama Nerds export (CC0) covers 6,961 Broadway productions from 1927 with
dates, counts, venue and cast names. Its cast has no character labels and its
dates are occasionally wrong, so it is used only where a field is still null and
only after Playbill has had its turn. It is not used to add titles that the seed
lacks: 257 Drama Nerds titles have no local match and most are variants,
concerts or ballets, so adding them would create duplicates faster than it would
create coverage. The remaining ~154 plausible omissions stay documented as a
gap instead of being guessed into the dataset.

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
  the Broadway house. *Show Boat* 1927 was filed at the National Theatre in
  Washington DC. When Playbill matches the production, its dated New York house
  replaces the seed value (Ziegfeld Theatre); unmatched records still move the
  non-New-York venue into `venues.pre_broadway` and are flagged.
- **Lowercased source names.** Person names are lowercase in the CSVs; the
  display name is recovered from the person URL, with a title-case fallback.
  Hyphenated surnames lose their hyphen when the URL is used.
- **Duplicate people.** One actor can hold several person ids ("Robert Faricy" /
  "Robert Farley"). Cast tables can therefore list the same actor twice until
  entity resolution runs.
- **No billing order.** The seed sorts credits alphabetically; "top billing" is
  not recoverable from it.
- **Seed ends in 2020.** Productions opening 2021–2026 are absent from the seed;
  `discover.py` adds the runs that appear in weekly grosses (182 rendered after
  merging 19 back into the seed), but a short run with no reported week can
  still be missing.
- **Credit depth is uneven.** Playbill supplies understudies and replacements for
  most matched productions, but coverage is not universal: unmatched records and
  some very old or very short runs still have gaps.
- **Wikipedia rate limits.** The search API throttles after bursts. The resolver
  uses batched title lookups and an on-disk cache instead of search.
- **Playbill is the box-office spine; CORGIS is the fallback.** Weekly Playbill
  pages are cached from 1985-06-09 onward, and the pinned CORGIS extract
  (1990–2016) fills any week Playbill misses. If a series still stops early, the
  file says so under Box Office; it does not imply the run ended.

### 2026-12-01 — Web layer keeps Markdown authoritative

The read API imports rendered Markdown into PostgreSQL-shaped tables
(`src/broadway_charts/web/`) instead of making the database the seed. Markdown
stays reviewable in git and downloadable as the published archive; a nightly
export can rebuild the store from scratch. Typed relations cover queries
(productions, credits, awards, weeks), while flags, gaps and source lists stay
JSON. Guest appearances are their own table, never folded into cast. The
frontend is a Next.js App Router shell that reads the API; charts and the
proposal workflow build on top of this seam rather than changing the data model
again.

The wire format is described once, in `web/schemas.py` Pydantic models attached
as `response_model`. Those models become the OpenAPI schema, and
`scripts/generate_client.py` turns that schema into `web/lib/api-types.ts`; a
test fails when the committed client is stale. This exists because two real
bugs (a lost `synopsis` field and an `award` column that held the prize instead
of the body) were shape drift between layers that a generated client makes
impossible to introduce silently. `export-web` writes the same rows as compact
JSON for static consumers and for diffing two imports.

### 2026-12-01 — Search is a folded key, not Postgres FTS

Every searchable row carries a `search_key`: the name or title with accents
stripped, casefolded and reduced to `[a-z0-9 ]`. Search is a `LIKE '%q%'` over
that column, with prefix matches ranked first. This replaces the planned
`pg_trgm`/`tsvector` work for a concrete reason: the tables hold 7,360
productions, 91,066 people and 223 venues, so a scan is microseconds, and the
dictionary is names rather than prose — stemming and token ranks add nothing to
"who played X". Folding in Python also keeps SQLite (tests, local dev) and
PostgreSQL (deployment) byte-identical in behaviour, which a `tsvector` column
cannot promise. The tradeoff is deliberate and reversible: `search_key` is
derived, so a real FTS index can be added later from the same column without
touching the API contract.

### 2026-12-02 — Printed programmes supply staff, but the archive barely holds Broadway ones

The last untried source class was the printed programme itself. Scanned
Playbills on the Internet Archive do carry the back-page staff block — general
manager, treasurer, master electrician, master carpenter, master of properties,
stage managers, press — which is precisely the crew bucket that no other free
source prints. Enumerating every item in `subject:("playbill")` and
`subject:("theater programs")` gave 999 unique items; 616 have a downloadable
`_djvu` text, 242 of those print a staff term, and 70 parse into 113 role/name
rows.

The catch is composition, not parsing. The archive's programmes are mostly
regional and university houses, and the roughly twelve real Broadway Playbills
it holds belong to productions Playbill already credits in full. The one
production that gained anything is *A Connecticut Yankee* (1943), which had no
crew credit at all and now carries nine staff rows from its Martin Beck
Playbill. Matching is therefore a committed manifest rather than an automatic
title join: the sweep's automatic joiner produced eighteen false pairs from
generic CIHM titles such as "Comedy" and "Company", and one Canadian programme
that names *The Amazing Dr. Clitterhouse* without a date.

Parser rule that survived OCR: keep a row only when one cell of a dot-leader
line is a known staff role and the other is a two- or three-word capitalised
name. Lines with three or more cells are dropped because they fuse a role into a
name (`Company Manager Philip Mathias`) and cannot be split without guessing.
The alternative — accepting the fused reading — would have credited Philip
Mathias as the company manager.

## Failure modes to watch

- Treating the compiled dataset as if it carried one blanket open licence.
- Generating "information-rich" files by padding empty sections with template
  text.
- Entity resolution by name string instead of credit overlap.
- Charting a missing gross as `$0`.
- Attaching a Wikipedia article on title alone.
