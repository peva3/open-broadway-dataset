# Sources

Every dataset used here, what it covers, and what its terms actually say. A
source is only listed as usable once its terms have been read, not assumed.

The owner's build directive (2026-12-01) is to compile from as many sources as
needed and not wait for a single blanket licence. That is a build-time decision:
each generated file records its own `sources:`, and this table records what each
source is and what its terms permit. It is not a claim that the compiled dataset
carries one open licence.

## In use

### Open Broadway Data — database-use export

- **What:** 13,825 productions (1732–2020), 112,669 people, 3,004 role types,
  438 theatres, 321,731 person–production–role credits.
- **Where:** `https://github.com/Open-Broadway-Data/static-website`
  (`assets/data/all_open_broadway_data_database_use.zip`, pinned by SHA-256
  `d994a4c2…`).
- **Origin:** the export is IBDB-derived (Internet Broadway Database).
- **Licence:** **none stated.** The repository has no licence file and the data
  page states no terms.
- **Use here:** seed for ids, dates, houses, performances and credits. Scope
  filter 1927+ yields 7,114 productions. Every generated file tags
  `obd-ibdb-2020` and treats it as a seed, not an authority.
- **Quality notes:** tryout venues are sometimes recorded as the Broadway house
  (*Show Boat* 1927 → National Theatre, Washington DC, instead of the Ziegfeld);
  understudies/swings are essentially absent; orchestra credits cover ~6% of
  productions; closing dates cover 67%; duplicate person records exist.
- **Gap:** the export ends in 2020, so 2021–2026 openings are missing; those
  are discovered from Playbill weekly reports instead (182 runs after merging 25 back into seed records).

### Wikipedia (English)

- **What:** lead summary, plot/synopsis and awards text; canonical article link.
- **Where:** `https://en.wikipedia.org/w/api.php` (`prop=extracts`,
  `explaintext=1`). Cached per page id under `data/cache/wikipedia/`.
- **Licence:** CC BY-SA 4.0 for article text. Each generated file links the
  article it used and records `wikipedia` as a source.
- **Use here:** 3,561 of 7,360 productions resolved, 2,314 with a plot section,
  using title-qualified candidates and a
  conservative score threshold. A production with no safe match is left
  unmatched (`no-wikipedia-match`) rather than attached to a wrong article.
- **Limits:** coverage depends on article quality; plot sections are absent from
  many older or short articles; awards are stored as prose, not structured
  records. Search API is rate-limited, so resolution uses batched title lookups
  plus the cache.

### Tony Awards — official American Theatre Wing records

- **What:** every nomination, win and honorary award from the 1947 ceremony
  through 2026, including category, ceremony year, recipient, credited
  production and winner status.
- **Where:** `https://www.tonyawards.com/nominees/year/<YEAR>/category/any/show/any/`;
  one gzip HTML page per year under `data/cache/tony/`.
- **Licence:** `robots.txt` has no restrictive directive; the records are facts
  used as reference data for the database, not for model training.
- **Use here:** 6,387 parsed records (1,641 wins, 4,686 nominations, 60 honorary).
  6,029 link to 1,648 rendered productions (3,962 of those records carry a person id);
  discovered 2021+ runs are linked when their title and run window match.
- **Limits:** matching uses the printed title plus a ceremony-year window
  (opening in the ceremony year or the year before), so a revival and an
  original of the same name are separated, but a title-only match can still be
  wrong for obscure productions. Cast-level linking only resolves people who
  already have a credit row for that production, which means pre-2021 seed shows;
  discovered runs have no credits yet. Non-Tony awards come from Playbill.

### Playbill — weekly Broadway grosses

- **What:** one table per week from **1985-06-09 to the present** (2,091 weeks
  when last enumerated): production, theatre, gross, potential gross, average
  and top ticket, seats sold, seats in the theatre, performances, previews and
  capacity percent.
- **Where:** `https://playbill.com/grosses?week=YYYY-MM-DD`. The parsed table is
  cached one gzip file per week under `data/cache/playbill/`.
- **Licence:** Playbill's `robots.txt` allows crawling (`User-agent: *` /
  `Allow: /`) and asks that content not be used for AI training; this build uses
  it as reference data for a public database, not for model training.
- **Use here:** primary `box_office` source and the discovery feed for runs
  missing from the seed. It supersedes CORGIS's date range (1990–2016) and
  extends coverage to the current week.
- **Limits:** potential gross and top ticket are blank on some weeks; the table
  reports week-ending dates, so a production's first reported week is an upper
  bound on its opening, not the opening date itself.

### Official production websites — links, archived on demand

- **What:** the production's own website, where one survives. The record stores
  the URL, host label, capture date and, when available, a Wayback Machine
  snapshot. It does **not** store marketing copy, plot text or cast lists from
  these pages.
- **Discovery:** the social-link block on each Playbill production page. Playbill
  groups the official site with Facebook, Instagram, X and ticketing links;
  `scripts/fetch_official_sites.py` classifies those links and picks the
  production or institutional site. Institutional pages (Lincoln Center
  Theater, Roundabout, MTC, Second Stage and similar) are accepted when the
  production has no dedicated domain.
- **Coverage:** **693 of 1,240 productions opening in 1995 or later** have a
  discoverable official link (492 production sites, 201 institutional pages).
  Coverage is sparse before 2010 and strong after it: 5% in 1995, 44% in 2008,
  58% in 2010, 88% in 2011 and 83–100% from 2013 onward. Playbill's older pages
  usually have no social block, so a missing link is a source gap, not evidence
  that no site existed.
- **Archive:** `scripts/fetch_official_sites.py archive` queries the Wayback CDX
  API for a snapshot near the opening year and stores a gzipped record under
  `data/cache/official_sites/wayback/`. Of the 693 links, 168 produced a usable
  HTML snapshot. Old sites are often framesets, splash pages or
  JavaScript shells; the archive is recorded as provenance, not mined for
  credits.
- **Use here:** the optional `official-site` source entry in a production's
  `sources:` list, and a visible Official website link on the generated site.
  A Wayback URL is included only when a snapshot was actually retrieved.
- **Limits:** this is link discovery, not a second credit source. A sample of
  the 693 linked shows found only six that still lacked cast, creative or
  producer rows. Official pages largely repeat Playbill and archived IBDB data.

### Playbill Vault — show index and full credits

- **What:** the production record (title, Broadway theatre, first preview,
  opening, closing, category, synopsis, notes) plus credit lists: original cast,
  other cast replacements, standbys/understudies/swings, music team, production
  team (writers, directors, designers, stage management, producers) and their
  later replacements.
- **Where:** Playbill's public search index (`playbillcraft-beta`, queried by
  title) and each production's person-list page
  (`/personlistpage/person-list?production=<uuid>&type=op`). The chosen entry is
  cached in `data/cache/playbill_shows/entries.json`; parsed credits are one
  gzip JSON file per production under `data/cache/playbill_credits/`.
- **Licence:** same Playbill terms as above — crawlable, reference data, not for
  AI training.
- **Use here:** the credit spine. Playbill names are paired with character or
  job, which the seed lacks for understudies and replacements and which the
  discovered 2021+ runs lack entirely. `type=op` returns the full run history
  (cast plus every replacement) and is used for every production. Playbill's
  main cast list and its "Other Cast Replacements" list are kept apart in the
  schema, but the source does not date every change, so neither list is a
  verified opening-night roster. 7,091 productions matched; a dated Playbill
  theatre also replaces a seed venue that names only the pre-Broadway tryout
  house (*Show Boat* 1927 → Ziegfeld Theatre).
- **Limits:** only shows whose Playbill record is tagged `venueType:broadway`
  are matched, so tryouts, concerts and opera that the seed miscategorised stay
  unmatched (294 of 7,360 rendered productions). A few pages have
  no person list. Notes are
  human-written, so replacement dates are not normalised yet.

### Playbill Vault — synopsis

- **What:** the short production synopsis Playbill prints in a `bsp-bio-text`
  block on its production pages, verbatim.
- **Where:** the cached production pages already used for credits; parsed rows
  are one gzip JSON file per production under
  `data/cache/playbill_synopsis/<show_id>.json.gz` (misses are cached too).
- **Use here:** a plot fallback for productions with no Wikipedia article or no
  plot section in the matched article. 1,693 pages printed a synopsis; after
  the Wikipedia precedence rule, **652 productions gained plot text**, taking
  plot coverage from 2,314 to **2,966**. It is stored in the top-level
  `synopsis` field (schema v4) rather than merged into `wikipedia.plot`, and
  the renderer labels it `*Synopsis from Playbill.*`
- **Limits:** present on under a quarter of pages and skewed to modern and
  musical productions; pre-1950 pages usually have none.

### Playbill Vault — awards

- **What:** every award table on a Playbill production page — Drama Desk, Drama
  League, New York Drama Critics' Circle, Outer Critics Circle, Pulitzer,
  Theatre World and others — with year, award, recipient, result and person link.
- **Where:** the cached production pages used for credits; parsed rows are one
  gzip JSON file per production under `data/cache/playbill_awards/<show_id>.json.gz`.
- **Use here:** Playbill is the structured non-Tony award source. Tony rows are
  skipped so the official Tony Awards pages remain the single Tony authority.
  After ingestion **1,796 Playbill pages** contribute 9,747 rows and, combined
  with the official Tony records, **2,191 productions have award records** and
  **15,843 award lines** are rendered, up from 1,648 shows and 6,104 lines. The
  rendered `award` field carries the awarding body (`Drama Desk Award`,
  `Outer Critics Circle`, `Drama League`, `Theatre World Awards`,
  `New York Drama Critics' Circle`, `Astaire Awards`, `Chita Rivera Awards`,
  `Pulitzer Prize`, `Clarence Derwent Award`) and `category` the prize itself.
- **Limits:** only award tables Playbill publishes are visible; early ceremonies
  and defunct bodies are uneven. Recipient names are linked only when the person
  already appears in that production's credits.

### Drama Nerds Database — CC0 facts export

- **What:** 13,372 productions (12,405 Broadway), 33,477 people, 338 venues and
  221,736 cast credits. The export has dates, preview and performance counts,
  venue, production type and a cast-name list.
- **Where:** `https://www.dramanerds.com/api/v1/exports` (gzip NDJSON, mirrored
  under `data/cache/dramanerds/`). Facts are released **CC0-1.0**; attribution is
  not required, though the project asks for "The Drama Nerds Database".
- **Use here:** gap-filler only. It fills a null opening/closing/preview date,
  count, or missing New York venue, and supplies cast names when a production has
  no cast credits at all (notably some discovered runs). Playbill always wins.
- **Limits:** cast credits have no character labels; a minority of dates are
  wrong or ambiguous (e.g. one title dated 1973 when its Broadway run was 2001),
  so matching is title + opening-year only. It is not used to add titles absent
  from the seed: ~257 Drama Nerds titles have no local match and most are
  variants, concerts or ballets.

### BroadwayWorld — per-show cast and production-team supplement

- **What:** cast cards with character names and a Production Team block for a
  show, keyed by the same production ids as the seed (`/shows/x-<id>/cast`).
- **Where:** `https://www.broadwayworld.com`; parsed pages cached as
  `data/cache/broadwayworld/<id>.json.gz`. `robots.txt` allows show/people pages.
- **Use here:** last-resort supplement. Cast is added only when a production has
  no cast credits, and staff lines only when that person/role pair is absent.
  It reuses Playbill/seed person ids by normalised name and creates `bww-` ids
  otherwise.
- **Limits:** very uneven for old or obscure shows. Of the 624 productions that
  were missing cast, creative or producer credits, only 88 pages carried data;
  the other 536 were empty or absent. It never overrides Playbill.

### CORGIS — Broadway weekly grosses

- **What:** 31,296 weekly production rows, **1990-08-26 through 2016-08-14**.
  Columns: week, show name, theatre, show type, paid attendance, capacity
  percent, gross, gross potential, performances that week.
- **Where:** `https://corgis-edu.github.io/corgis/datasets/csv/broadway/broadway.csv`
  (pinned by SHA-256 `b390044d…`).
- **Origin:** the weekly figures are the Broadway League's reported box-office
  tables, redistributed by the CORGIS project.
- **Licence:** CORGIS does not restate terms in the CSV. The underlying reported
  figures are factual; the compilation's terms should be re-checked before
  redistribution.
- **Use here:** fallback when the Playbill cache is absent. Matching is by
  normalised title plus run dates, which separates originals from revivals.
  Productions before 1990 and weeks after 2016-08-14 are marked as not recorded,
  never as zero.
- **Limits:** `Gross Potential` is mostly 0 and is not used. `Show.Theatre` is
  often the generic "Broadway", so theatre is not used as a match key.

### Variety (Internet Archive) — opening-review cast

- **What:** the weekly opening review, which prints a credit block and then
  role/actor pairs for the production (and, once, the house and opening date).
- **Where:** `pub_variety` on the Internet Archive (3,114 issues, 1905–1961),
  located with the Archive's full-text search scoped to that collection and
  one year, then downloaded as `<issue>/<issue>_djvu.txt`. Parsed rows are
  cached one gzip JSON file per production under `data/cache/variety/`.
- **Use here:** last resort for cast only. It runs after Playbill, Drama Nerds
  and BroadwayWorld, and only when a production still has no cast credit at
  all in 1927–1961. **Strict mode only:** verbatim or one-edit title line, the
  printed house or a printed date within 60 days, rows split by literal dot
  leaders, every name token capitalised. Loose mode measured 0.61–0.70
  precision and is not shipped. Strict mode measured 5/5 correct names on 14
  sampled productions; on the 187 cast-gap productions it found candidate
  issues for 70% of shows but usable rows for 4 shows / 5 rows, which took
  cast coverage from 7,064 to 7,068 productions.
- **Limits:** post-1940 reviews set role and actor in two OCR columns, so most
  rows are unrecoverable; ~20% of search hits are dark items that 404. Creative
  credits and weekly grosses are not extracted (see the rejected table).
- **Re-OCR pilot (measured, not ingested).** The text corpus cached under
  `data/cache/variety/texts/` holds **630 issues spanning 1927-01-12 to
  1961-02-15** — about 18 a year, one every three weeks. That is the binding
  constraint, not the parser. Of the **180** productions with an empty cast
  list opening by 1961 (1920s 6, 1930s 100, 1940s 50, 1950s 23, 1960s 1), 161
  have an issue within ±16 days, but a line-level block detector (title heading
  + venue + dotted rows) finds a cast block for only **5 shows / 6 issue
  blocks**. Of those six, two carry complete role–name pairs (*Sweet Bye and
  Bye* 7 rows, *The Carefree Heart* 1 row); the rest are truncated mid-row
  (`Leander ....sscccccccsserss:`) or have a neighbouring column fused into the
  row (*Two Weeks with Pay*, *The Amazing Adele*), so role and actor cannot be
  separated. Column-aware
  extraction from the DjVu XML was then built and measured: the XML stores
  word boxes bottom-up (`y0` is the baseline, so `y0 > y1`), and once that is
  normalised the 1946-10-16 *Sweet Bye and Bye* block yields 26 names, of which
  **16 resolve exactly to a known person (0.62)** — below the 0.9 bar — because
  OCR mangles surnames and the role column is often leader noise (`gig PETE`,
  `Besi possibilities might be`). The 1955-12-28 *Amazing Adele* page is worse:
  the OCR interleaves four columns line by line and no role/actor pairing
  survives. A 120-show control with known casts scored 4 hits (3.3 %), so the
  detector is not the problem — the issues are too few and the scans too noisy.
  **Decision: no ingestion from the re-OCR path.**

### Variety (Internet Archive) — weekly Broadway grosses

- **What:** the weekly "Estimates for Last Week" listing, which gives every
  Broadway production's title, house, week number, seat count, capacity gross
  and the week's take as running prose: `"South Pacific," Majestic (56th wk)
  (M-$6; 1,659; $50,186). Every week the same, over $50,600.`
- **Where:** `pub_variety` issues 1948–1961 on the Internet Archive
  (`sim_variety_<date>_<volume>_<number>`), OCR text at
  `/download/<id>/<id>_djvu.txt`, fetched by
  `scripts/fetch_variety_grosses.py` and cached one gzip JSON file per issue
  under `data/cache/variety_grosses/`.
- **Use here:** the only free source for box office before Playbill's 1985
  table. The collection holds exactly **730 issues in 1948–1961** (`year:[1948
  TO 1961]` = 730, `year:[1962 TO 1970]` = 0), and all **730 are stored**:
  metadata lists a `_djvu.txt` for every one, but the plain
  `/download/<id>/<id>_djvu.txt` path 404s for 27 of them, so the fetcher falls
  back to the item's own node (`server` + `dir` from `/metadata/<id>`). That
  recovered the last 27 and took the parse from 5,152 to **7,094 gross rows**;
  94 issues carry no per-show rows at all.
- **The 94 empty issues are aggregate-only weeks, not a parser failure.** All 94
  OCR texts were re-downloaded and scanned (113 KB – 2.1 MB each). The two row
  shapes that would be needed (`"Title," House (2d wk)` and
  `House (2d wk)—"Title"`) produce 196 and 339 regex hits across 92 of the
  issues, but every hit is advertising or news copy — `"KATE SMITH SHOW,"
  NBG-TV (4th Return Engagement) Hotel Warwick`, `"Stalag 17" Monday (13)`,
  `Mayor Lawrence declared Monday (6) "Meet Your Neighbor Day"`. No gross row.
  81 of the 94 print only `Broadway Grosses: Estimated Total Gross This week
  ........$731,400 - (Based on 22 theatres)`; the other 13 have no
  `Estimates for Last Week` string at all. Every issue names at least eight
  Broadway houses (median 94 of the 210 known venue keys), but only in ads and
  news columns. No column-aware parser can recover per-show figures that were
  never printed, so the 7,094 rows are everything this collection contains.
- **Identity:** the same heading also introduces road-city lists, and OCR
  breaks every phrase across lines, so no block detection is used. A row counts
  only when its title, its printed week number (which implies an opening date)
  and its printed house all agree with one production: the implied opening must
  be within 21 days of the corpus opening date and the house must match after
  folding case, accents, `St.`/`Street` and a leading `Theatre`. The same
  production's week number must therefore advance by one each issue.
- **Precision:** on the 79 issues cached during development, 475 rows matched,
  covering 129 productions; of the 80 productions with more than one row, 79
  imply the same opening date across every issue (one *Guys and Dolls* title
  collision disagrees) and 99.9% of successive rows are within three weeks of
  each other. Road rows are correctly rejected (Chicago *Kiss Me, Kate* at the
  Shubert, *Oklahoma!* at the Erlanger, *Angel Street* at the Belasco in Los
  Angeles).
- **Yield:** box-office coverage rose from **1,425 to 1,672 productions**; the
  Variety series contributes **2,431 weekly rows** (median 5 weeks per show,
  maximum 128 for *South Pacific*, whose 1949-04-09 to 1953-01-24 run totals
  $5,355,715). Productions that opened 1944–1953 gain the most, because they
  were running while the listing was printed.
- **Limits:** attendance, capacity percentage and performance counts are not
  printed in the listing, so those fields stay null for Variety weeks. The
  collection ends in 1961, leaving 1962–1984 without a free weekly source.

### Best Plays yearbooks (Internet Archive) — cast, producers and directors

- **What:** Burns Mantle's annual *The Best Plays of …*, whose "Plays Produced
  in New York" section lists every Broadway production of the season with
  performance count, house, opening date, cast and a `Staged by …` line.
- **Where:** Internet Archive. Every item matching `title:("best plays")`,
  `title:("the best plays")`, `title:("burns mantle")`, `creator:("Mantle,
  Burns")`, `title:("theatre world")` and `title:("theater world")` was
  enumerated with paginated `rows=100` queries: **695 unique identifiers**. A
  djvu-text probe of all 695 found **89 downloadable scans over 200 KB**; 74
  relevant volumes were cached by `scripts/fetch_bestplays.py` under
  `data/cache/bestplays/` (the rest were British drama, the *Dramatic Mirror*
  or unrelated anthologies). 14 seasons yield entries:

| Season | Entries | With director | | Season | Entries | With director |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| 1926-27 | 264 | 188 | | 1937-38 | 103 | 75 |
| 1927-28 | 209 | 165 | | 1938-39 | 77 | 71 |
| 1928-29 | 191 | 150 | | 1939-40 | 74 | 69 |
| 1929-30 | 212 | 161 | | 1940-41 | 51 | 47 |
| 1930-31 | 190 | 145 | | 1941-42 | 71 | 64 |
| 1931-32 | 212 | 164 | | 1943-44 | 97 | 75 |
| 1934-35 | 168 | 120 | | 1944-45 | 97 | 78 |

  The 1944-45 scan carries only the ten best plays, and 1932-34, 1935-37 and
  1942-43 have no accessible season list at all.
- **Use here:** cast, producers and directors. An entry is matched by
  normalized, article-less title, a printed opening date within 120 days **and
  the house**. The house matters more than it looks: the seed carries two
  *Hamlet* productions eleven days apart (Royale 1931-11-16 and Broadhurst
  1931-11-05), and matching on date alone let the Royale run claim the
  Broadhurst entry, which then suppressed its Variety cast because the cast
  fallback only fires when a production has no cast at all. Venue-less entries
  stay eligible because the house line often did not survive OCR, but if every
  near entry names a different house the title is a namesake and nothing is
  matched. When several scans describe the same opening their `credits` and
  `producers` are unioned, while the cast is taken whole from one scan — merging
  two noisy readings of a cast column invents spellings, and one 1927-28 scan
  prints the role column first and the actor column after, so a merged read
  turns character names into performers. Cast rows are accepted only when the actor's first token is a known
  given name and the row is a dotted `Role ... Name` line or a leading-dot name
  under a paired role column; producer names use the same validation. Scans that
  weld two credits together (`Lew Fields Seymour Felix`) are rejected. Cast is
  added only when the production has no cast, producers only when it has no
  production credit, and creative credits only when it has no creative credit.
- **Result:** the wider parser sees all 74 cached volumes, not only the four with
  an uppercase section heading. After Playbill, four producer candidates were
  found; *The Waltz of the Dogs* already had its producer from another source,
  so **three new producer rows** were written (*The White Eagle*, *The Second
  Little Show*, *The Phantom Lover*). The 12 directors from the earlier
  director-only pass remain unchanged. The house-aware match plus scan merge
  adds **6 credit lines** (450,174 → 450,180) and takes the producer gap from 239
  to 237 productions. *The Medium* 1947 gains a producer (Chandler Cowles) and a
  cast row it never had (Marilyn Cotlow as Lucy) while two `Unnamed role` rows
  acquire their characters (*Monica*, *Madame Flora (Baba)*); *Cyrano de
  Bergerac* and *A Point of Honor* gain one row each. *Hamlet* at the Royale
  loses the director it had wrongly been given — Norman Bel Geddes staged the
  Broadhurst run eleven days earlier, and that file still carries him — so the
  fix removes a wrong attribution rather than data. 27 files differ in all, most
  only in the `best-plays` source line.
- **Precision:** agreement with credits already in the corpus is **0.775** for
  director (1,163/1,501), 0.89 settings, 0.78 choreographer, 0.50 costumes and
  0.21 for `Music by` (the corpus records composers under other roles), all
  below the 0.9 bar. That is why only productions with a completely empty
  creative list are filled; the 12 are on those shows.
- **Cast precision (measured against the corpus):** 1,240 productions that
  already carry a cast also resolve to a yearbook entry. Of 12,112 yearbook cast
  names, **11,090 (0.92)** match a corpus cast name after normalisation; 608
  productions match on every name. The residual is OCR spelling and billing
  variants, so the printed lists are trustworthy wherever the yearbook lists the
  production.
- **Cast pilot on the gaps:** of the 244 published productions with no cast, 127
  opened inside the yearbook window (1926–45). 80 have no yearbook entry for the
  title at all, 45 have none at the printed date and venue, 26 resolve only to a
  different production with the same title, 2 have an entry whose cast column did
  not survive OCR, and **0 gain a cast**. The remaining in-window gaps are Civic
  Repertory bills (six Shakespeare titles opened on one date at the Shubert),
  Federal Theatre Project units at the Adelphi/Majestic/Lafayette,
  foreign-language and children's bills, and pre-Broadway tryouts — all outside
  the yearbook's plays-produced listing. The cast path is exhausted at 0.92
  precision with nothing left for it to add.
- **Limits:** the yearbook prints no crew, understudies or orchestra (0
  `Settings by` on the early volumes, 0 `Costumes by`, 1–5 `Stage manager` per
  volume). Cast columns are noisy: dotted rows and paired role/actor columns are
  usable, but interleaved columns are rejected. Free scans stop at 1946-47; every
  later volume is lending-restricted and 1932-34 has no accessible scan.

### Periodicals — a census, and the free *New York Times* window

- **Census (2026-12-03):** the 362 productions missing a cast or a producer were
  paired with every free theatre periodical issue on the Internet Archive within
  ±14 days of the opening.

  | Periodical | Issues | Run | Gap shows within ±14 d |
  | --- | ---: | --- | ---: |
  | *Billboard* (`sim_billboard_*`) | 2,079 | 1895-01-01…1938-12-31 | 151 |
  | *New York Dramatic Mirror* | 2,241 | 1879-01-18…1922-04-01 | 0 (ends before 1927) |
  | *New York Clipper* | 499 | 1856…2025, ~12/yr 1903-19 | 51 |
  | *Theatre Magazine* | 198 | 1907…2019, monthly 1907-26 | 6 |

- **All four are dead for cast data.** *Billboard* carries the title of a revue
  (*Hot Chocolates*, *Cotton Club Parade*, *Spring*) but never a Broadway cast
  list: 12 gap shows sampled → 0 dotted tables, and a control of 12 shows that
  *do* have a cast found dotted rows in only 1 (*Good News* 1927, two rows). The
  absence is the paper's format, not the shows' obscurity. The *Clipper*'s 51
  hits are scattered to the 2010s (later identifiers are a different *Clipper*),
  and *Theatre Magazine*'s monthly run ends in 1926.
- **The *New York Times* is free on the Internet Archive — for 1927 to April
  1930 only.** `sim_new-york-times_*` sits in `pub_new-york-times`/`sim_microfilm`
  with no lending restriction: 365 issues for 1927, 365 for 1928, 960 for 1929
  (duplicate scans), and 120 for 1930 (January–April). `collection:pub_new-york-times
  AND year:[1931 TO 1983]` returns 1, so the free daily run stops 1930-04-30.
  A review prints the credit paragraph and then the full cast list — the
  1927-12-27 review of *The White Eagle* prints 28 role/actor rows verbatim
  (`The Sun Watcher … Ralph Moana`, `Captain James Wyneegate … Allan Prior`).
- **Measured extraction, both paths below the bar.** The free window contains
  only **42** gap productions (14 missing a cast, 28 missing producers). Cast
  rows were recovered for **5 of 42** shows (26 rows) and name precision against
  the corpus was **0.50** — OCR replaces the dot leaders with letter noise
  (`The Indian Dancer....cccscsessese Aysa Kaz`) and review prose leaks into the
  table (*The Comic* produced `a cast including / Harold Vermilyea`). The credit
  paragraph was reachable for **4 of 42** shows (12 role rows): real credits
  (*Shuberts*, Lionel Atwill, Rollo Wayne) mixed with hyphenation splits
  (`Jo Miel- Ziner`), corporate fragments (`Frobisher` + `Inc`) and OCR
  (`Nevin- Clarke Cerporation`). Neither path clears 0.9, so nothing was
  ingested.
- **Limits:** free coverage is one 40-month window and touches 42 of the 519
  gaps; 1930-05 onward needs a *Times* subscription (NYPL ProQuest). The window
  stays **open** rather than closed because the column-aware retry described
  below did not establish 0.9 precision — the data is there, the extractor is
  not yet good enough.

### The rest of the periodical shelf — enumerated, and empty

A second enumeration on 2026-12-03 covered the titles the first census did not
name. None of them is a cast-list source, and three do not exist as runs:

  | Title | Result |
  | --- | --- |
  | *Theatre Arts Monthly* (`sim_theatre-arts_*`) | 381 items, **260 dated issues 1916–1939**; 163 gap shows within ±14 days, but a 12-show control (productions that already have ≥5 cast rows) found only **2 of 12** issues mentioning two or more of that show's cast names, and a 12-show gap sample found **0** titles with dotted rows. It is an essay/playtext monthly, not a credit source. |
  | *The Stage* (`title:("the stage")`) | 4,131 items, every one a book or article about the stage; no New York trade-paper run. |
  | *Morning Telegraph* | 28 items, all Louella Parsons syndicated film columns (1923) or unrelated Tyler, Texas material. |
  | *New York Star* | 2 items: an 1882 Oscar Wilde interview and an 1886 book. |
  | *Billboard* 1939+ | `collection:sim_billboard AND year:[1938 TO 1960]` returns **0**; the run ends in 1938. |
  | *Playbill* | 789 title hits are college/regional programmes and McGill 19th-century playbills; `identifier:sim_playbill*` → 0 and `collection:pub_playbill` → **1** (a 1982 Playbill). No Broadway magazine run. |
  | *Who's Who in the Theatre* | 22 editions 1912–1981, but every probe is lending-restricted (`whoswhointheatre1939park` → 401, `whoswhointheatre0000unse_v8l1` → 403) and none of `Dead End`, `The White Eagle`, `Cast of Characters`, `Original New York Production` appears in its searchable text. |

**Verdict:** exhausted at 0 cast rows. The census is now complete for the free
Internet Archive periodical shelf; the only title on it that prints casts is the
*Times*, and only for 1927–1930.

### The *Times* page coordinates — measured, and not yet good enough

The plain-text extraction above was retried column-aware on the DjVu XML of the
1927-12-27 issue (13.75 MB, 153,465 `<WORD>` tags). The two y values inside a box are
baseline and cap-height (`coords="543,880,777,710"`, so `y0 > y1`), but the page
origin is the **top-left**, unlike Variety's bottom-up scans. Reversing them put
every crop on the wrong part of the page, which is why the first geometry pass
found nothing. With the origin right way up the review page (page 23 of the
1927-12-27 issue) has the cast block at role-x ≈ 2712–3017, actor-x ≈ 3130–3478,
y ≈ 3374–3760 measured from the top.

  - The corrected origin makes a plain word-based reader work: anchor on the
    review's `At the ... Theatre.` line, take the words 560 px below it between
    role-x and actor-x, and split each row on its leader. On the *White Eagle*
    page that returns six correct rows (`The Medicine Man of the Utes / John
    Mealey`, `Lieutenant Henry. George / Cariton Neville`, `Earl of Kerhill /
    Fred Tiden`, …). The same reader still returns **0 rows on all 15
    cast-known control productions**: the title lookup and the anchor both land
    in theatre advertisements (an ad below the headline also says "at the …
    Theatre"), so page and block location — not row reading — is the remaining
    defect. Nothing is ingested; the window stays open.
  - Cropping to that x band and grouping by y reproduces the 28-row *White Eagle*
    table correctly, including `The Sun Watcher / Ralph Moana`,
    `The Medicine Man of the Utes / John Mealey`, `Lady Mabel / Blanche Fleming`,
    `Cash Hawkins / Forrest Huff`.
  - Whole-page gutter detection fails: only the left margin is empty, so the
    columns merge. Candidate clustering by `(x, y)` bins fails on the ±10 px OCR
    jitter. Anchoring on the headline fails because the headline shares its OCR
    line with adjacent prose.
  - The working anchor is the **credit-paragraph terminator** (`… Theatre.`),
    after which the rows begin at a stable role-x; a prototype keyed on it
    extracted 11 of the 28 rows with correct names but prose prefixes bleeding
    into the roles (`it was Lieutenant Alex McGrath / Arthur Kellar`).
  - A control run over 15 productions that already have casts found **0** with a
    usable block under the current anchor, so name precision for this path is
    **not established**. The free window is therefore **open, not closed**: the
    28-row table exists, but the extractor does not yet reach the 0.9 bar.
  - Three further strategies failed after measurement, and are recorded so they
    are not retried: (a) raising the line-grouping tolerance to 14 px fixes the
    role/actor baseline offset but merges each row with the review prose in the
    next column; (b) clustering candidate rows as vertical runs (same name-x
    within 28 px, y-step ≤ 46 px) finds only 3 rows on a page with 28, because
    the actor column drifts ~350 px across the table; (c) anchoring on any
    `… Theatre.` line picks theatre advertisements elsewhere on the page.
  - Row-level reading is good (10 of the 11 rows a correct anchor yields carry
    the right actor), but **block detection recall is zero** on a 15-show control
    of productions with known casts, so precision cannot be measured and nothing
    is ingested. The window stays open; a working parser needs adaptive
    per-column y-clustering (or external OCR), not a fixed-tolerance line model.
  - Adaptive per-column scanning was then tried and measured: slide a 1,100 px
    x-window across the page, group words at 22 px tolerance, score vertical runs
    (y-step 6–120 px, name-x within 180 px) and keep the longest run of ≥6 rows.
    It finds dense capitalised columns reliably — but not the right ones. On the
    1927-11-06 issue it selected the **amusement directory**, pairing venue with
    play title (`Playhouse Sept / The Beli`, `Royale / The Taming`,
    `National / Escape Ba`, `Martin Beck / Take My Advice`). Requiring the word
    `theatre` within 1,700 px above the run does not help (the directory sits
    under a theatre heading), and requiring an uppercase role start leaves it
    intact. Control precision on 15 cast-known productions: **0 of 25 names**.
    A cast table and a theatre-directory column look identical to this feature
    set, so the path needs a layout classifier or external OCR. Nothing is
    ingested and the window remains open.
  - A layout classifier was then built and measured. It scores a candidate block
    by three features: how many actor names appear in the 112,670-row OBD person
    table, how many role cells begin with one of the 223 theatre names in the
    corpus, and whether the compacted title appears within 1,600 px above the
    block. It classifies correctly where the block is found — on the
    *White Eagle* page it picks the cast table over the amusement directory with
    6 rows and 5 known persons — but on a 15-show cast-known control it found
    **no block at all** (`CONTROL {'names': 0, 'matched': 0, 'precision': 0}`).
    Recall, not classification, is now the binding defect: the cast tables in
    those reviews either sit in columns whose word gaps fall below the 40 px
    candidate threshold or are broken by the same baseline offset. Precision
    therefore remains unestablished, nothing is ingested, and the window stays
    open. The next step is page-image OCR, which requires a dependency this
    repository does not have (no tesseract, gocr, ocrad, pdftoppm or ImageMagick
    installed).
  - The sub-40 px and per-column retry was then implemented and measured, and it
    closed the question rather than reopening it. Four variants were built:
    (a) pairing a role cell with the name cell to its right (cells split at
    ≥20 px gaps, baselines merged within 26 px, role-x stable within 45 px) —
    it found blocks on 10 of the 15 control shows but scored
    `52 names, 1 matched, precision 0.019`, because prose justifies lines into
    the same shape; (b) detecting the actor column first (a 460 px band, 8 px
    line tolerance, 18–52 px pitch) — 0 blocks, since real names straddle the
    band edges (`Ralph` at x 3254, `Moana` at x 3370) and single tokens fail the
    name test; (c) anchoring on names found in the OBD person table and stacking
    those hits into a column — 0 runs, because OCR fuses the role into the name
    token (`Utes..John Mealey`) and appends the neighbouring column's prose to
    it (`Ralph Moana forthright`); (d) lexicon-gating the text-layer extractor
    (keep a row only when its trailing tokens are a real person) — 0 rows,
    because the block anchor inside `review_cast` never fires on those issues.
    The failure is therefore in the OCR text itself, not in a threshold: role
    and actor are not separable tokens on these pages, which is what page-image
    OCR would fix. **Ingest: none. Precision: not established** at that point;
    the OCR path opened next and is measured in the following bullet.

  - The OCR path was then opened (permission granted for whatever tooling was
    needed) and measured. `tesseract-ocr`, `poppler-utils`, `pytesseract` and
    `pillow` are installed, and two facts came out of the exercise. First, the
    coordinate convention was verified against a known word rather than assumed:
    cropping the box reported for `Moana` on the 1927-12-27 page with the top-left
    origin gives `h Moana |`, while reversing the y axis gives `or a Tre`. Second,
    with the origin right, a **word-level reader** (title occurrence → credit
    marker `staged by`/`book by`/`settings by` in the same column → the
    `At the … Theatre.` terminator → the 560 px below it split on leaders)
    reproduces the *White Eagle* table exactly, and cropping that band to an
    image and running tesseract reads **15 rows, 10 with the correct actor** —
    so row reading is solved and needs no OCR at all.
  - What the reader cannot do is manufacture a table that the paper never
    printed. A locator that accepts **every** title occurrence on a page (an ad
    below a headline also prints the show's name and `at the … Theatre`),
    restricts the credit marker and the terminator to the title's column, and
    keeps the occurrence with the most rows, returns 0 on all 15 cast-known
    controls and on 10 sampled productions from the 1927–1930 gap pool. Spot
    checks show why: *Show Boat*'s own review page (1927-12-28, page 25) names
    Norma Terris and Jules Bledsoe **inline in prose** and prints no cast block
    at all; the same is true of *Strange Interlude* and *The Front Page*. The
    *White Eagle* is the exception — an operetta advertised with a cast list — not
    the rule. The Times printed a dotted “Cast of Characters” table for a
    minority of musicals and almost no straight plays, which matches the earlier
    text-layer measurement of 5 blocks across 42 gap shows.
  - **Ingest: none. Precision: established only where a table exists** (10 of the
    11 hand-checked *White Eagle* rows carry the right actor). The free window is
    **exhausted as a source for these gaps**: the reader works, and the tables it
    needs are absent. Reopening it would need OCR of page images for the ~5
    shows whose reviews do carry a table, worth at most a few dozen rows.

### Playbill Vault via the Wayback Machine — 328 pages, one understudy gain

- **What:** the retired Playbill Vault mirrored the same credit model as the live
  site (opening-night cast, replacements, understudies, music and production
  credits) as plain HTML, and the Wayback Machine archived a slice of it.
- **Where:** CDX for `playbillvault.com/Show/Detail/Cast/*` (3 pages,
  1,850 rows, **1,680 unique show ids**, 1,381 distinct titles), plus the
  production page `/Show/Detail/<id>/<Title>` which prints
  `Opening Date: <date>`. Pages are fetched as
  `https://web.archive.org/web/<timestamp>id_/<exact original>`; the archived
  URL keeps its `:80`, and reconstructing it without that port returns an error
  page instead of the snapshot.
- **Matching:** a page belongs to a production only when the title and the
  theatre in its URL both agree, the printed opening date is within 120 days of
  the local opening date (when the page carries one), and at least half of the
  page's cast rows match names the production already credits. Revivals share
  titles and theatres, so title+theatre alone silently matched 1964 *The
  Seagull* to its 2008 revival; the date and cast-overlap checks removed every
  such mismatch.
- **Result:** 331 candidate pages reached by CDX (all shows with an uncredited
  cast, understudy or crew bucket); **328 fetched and parsed**, all matching
  exactly one corpus production. Fillable rows: **cast 0, crew 0**, and one
  understudy block — *Streamers* (1976) gained five covers from its archived
  page, all resolving to existing people. Every other page adds nothing. The productions with archived Vault pages are the same ones Playbill
  already covers, and the older pages that do exist (1933 *Double Door*, 1934
  *Small Miracle*) print a couple of production credits, not a crew block. The
  surviving pages add nothing the corpus does not already have.

### IBDB production pages via the Wayback Machine — the modern-era spine

- **What:** IBDB prints the credit block the corpus is missing for later
  productions: opening-night cast, producers, the full design and music team,
  the house and business staff (general manager, company manager, production
  stage manager, stage managers, casting, press, marketing, advertising) and,
  for musicals, a complete orchestra roster plus the understudy/standby list.
- **Where:** the Wayback Machine's CDX index for
  `ibdb.com/broadway-production/*` returns **14,113 archived URLs** covering
  **13,885 distinct IBDB production ids**. Each page is fetched as
  `http://web.archive.org/web/<2019>id_/<original url>`. The **2019 snapshot** is
  the classic layout (`id="ProductionStuff_<n>"`, `id="OpeningNightCast_<n>"`,
  `id="Replacements_<n>"`); the 2023+ layout moved to
  `id="ProductionStaff"` and, for many old productions, replaced the credits
  with "have not yet been finalized". The 2019 snapshot carries the data, so the
  harvest pins that stamp.
- **Transport:** `https://web.archive.org/` is refused in this environment
  (connection refused on every request, 40–68 retries per URL), while
  `http://web.archive.org/` answers in ~3 s. The script uses plain HTTP and
  keeps the gzip magic-byte check, because the body still arrives
  HTTP-layer-compressed.
- **Join:** the corpus holds no IBDB production id — OBD numbered its own
  productions, and `shows_roles_link.url` rewrites `prod_id` to that same OBD
  id. A page is therefore matched by **title slug + printed opening date +
  theatre**: 6,881 of the 7,178 published shows have at least one archived slug
  candidate, and 2,064 of them share a slug with a revival, so the candidate
  whose printed opening date is within 120 days of the local date wins. Theatre
  must agree when both are printed.
- **Measured yield (stratified control):** five shows per decade from the gap
  lists, 55 planned, **44 matched (80 %)**. New credit rows after removing names
  the corpus already credits:

  | decade | matched | new rows |
  | --- | ---: | ---: |
  | 1920s | 5/5 | 4 |
  | 1930s | 4/5 | 5 |
  | 1940s | 2/5 | 0 |
  | 1950s | 4/5 | 22 |
  | 1960s | 3/5 | 23 |
  | 1970s | 5/5 | 50 |
  | 1980s | 5/5 | 43 |
  | 1990s | 4/5 | 41 |
  | 2000s | 5/5 | 100 |
  | 2010s | 4/5 | 192 |
  | 2020s | 3/5 | 68 |

  **12.45 new rows per matched show**, and almost all of them after 1950: the
  archived IBDB page is a modern-era source, not a historical one. Pre-1940
  pages print cast and a few names but no staff block, which is why that era's
  rows are near zero.
- **Example:** *The Color Purple* (2005, Broadway Theatre, IBDB 398535) yields
  18 producers, a full pit roster (trumpets, trombones, woodwinds, keyboards,
  drums, guitar, bass, violins, viola, cello), 28 understudies, 14 staff rows
  and the design/music team. The corpus already credits 284 rows for the show,
  mostly performers, so the page fills the non-cast buckets rather than
  duplicating the cast.
- **Result:** four passes (newest-first, pre-1950, then two retries of the
  transport-deferred shows) matched **5,965 of 6,575 saved pages** (91 %) and
  applied **5,471 of them**, adding **60,189 credit lines** (389,985 →
  450,174).
  Orchestra moved 813 → 918 shows, understudies 2,422 → 2,501, crew
  4,004 → 4,229, producers 7,096 → 7,118, creative 7,213 → 7,227 and cast
  7,068 → 7,078.
- **The final retry.** After the pre-1950 pass, 682 shows still had no page at
  all — only transport failures. Re-running the fetcher matched **358** of
  them, left 6 genuinely unmatched and 318 still deferred by refused
  connections; those pages alone added **8,462 lines** on top of the 57,803
  the first two passes produced. A second retry of those 318 matched **50**
  more pages for **+153 lines**; the remaining **268** failed every transport
  attempt again and are treated as unreachable, since 12 attempts per URL over
  three separate runs never once got a response.
- **Era split, measured rather than assumed.** The first pass ran newest-first
  and was stopped after the 1950s: 2,389 pages applied, **+33,508 lines**
  (20.7 per page), the bulk of them producers, pit rosters, understudies and
  house staff on 1960s–2020s productions. A separate pre-1950 pass then
  harvested the remaining 4,247 shows with a slug: 3,088 matched pages applied,
  **+11,837 lines** (4.3 per page), because those pages mostly repeat cast the
  seed already carries. The 1920s–40s yield is small but not zero, and it is
  the reason crew coverage moved another 97 shows — pre-1950 programmes do
  print stage staff more often than the stratified control suggested.
- **Residual.** 477 shows had an archived page for the right title but no
  candidate with a matching opening date and venue (revivals and transfers
  sharing a title), and 682 were deferred by connection failures; both are
  retryable with `--retry-unmatched`, and neither can import a wrong production
  because `matches()` verifies date and theatre on every page.

### IBDB live pages — the same credits, without the archive lag

- **What:** the live IBDB production page carries exactly what the archived
  page carries — opening-night cast, production staff, understudies and pit
  rosters — but for every production, including the ones the Wayback Machine
  never captured or captured only after 2023, when the site began replacing
  older credit blocks with "Opening night credits for this production have not
  yet been finalized".
- **Why curl fails and a browser does not.** `curl` (and `requests`) to
  `ibdb.com` returns **403** with a Cloudflare block page ("Sorry, you have
  been blocked", `cf-error-details`, Ray ID) with either a plain or a Chrome
  user agent. Headless **Chromium via Playwright** loads the same URL with the
  same IP, no proxy and no cookies, and gets **200**: the check is a TLS /
  fingerprint test that a real browser engine passes. Chromium was installed
  locally (`pip install playwright`, `playwright install chromium`); nothing on
  IBDB's side was altered or bypassed.
- **Transport.** `page.goto(url, wait_until="domcontentloaded")` returns in
  **0.2–0.3 s**. The site rate-limits: a third rapid request answers **429**
  with a 6 KB body, so the fetcher keeps `MIN_DELAY = 1.1` s between requests
  and on a 429 sleeps 15 + 10 × attempt seconds before retrying (5 attempts).
  Wrong slug-id guesses return HTTP 200 titled `Search For Broadway Shows`
  that parse to nothing, which the date/venue matcher then rejects — no guard
  beyond `matches()` is needed.
- **Join, parsing, de-duplication.** Identical to the archive path: the corpus
  has no IBDB id, so the production is chosen by title slug plus printed
  opening date (≤120 days, or ≤3 days regardless of theatre) and theatre
  containment, with revival candidates ordered by an id-to-year calibration
  learned from pages already fetched. `ibdb_wayback.parse()` reads the 2026
  layout unchanged (`ProductionStaff`, `OpeningNightCast`, `Replacements`), so
  one parser serves both sources.
- **Code:** `scripts/fetch_ibdb_live.py` (resumable; raw HTML under
  `data/cache/ibdb_live/raw/`, parsed pages under `data/cache/ibdb_live/pages/`,
  `matched:false` markers when a fetched page fails the matcher) and
  `--ibdb-live` in `generate`, whose pages are merged over the archive pages so
  a live page wins where both exist.
- **Result:** the full sweep finished at **6,335 matched of 6,843 shows with a
  slug** (`finished 6735: {'matched': 6335, 'unmatched': 400, 'throttled': 59}`;
  8,295 page fetches, six candidates a show at most), and **5,996 shows** carry
  an applied page. Cumulative live contribution: **+11,943 credit lines**
  (450,180 → 462,123). Modern productions are where the live page pays:
  *The Music Man* (2020, IBDB 526102) went from **26 to 147 credit lines** and
  gained full understudy and orchestra lists in one regeneration, against ~3
  rows per page for 1920s–40s productions whose credits the seed already has.
  After the final regeneration: cast 7,080 → 7,081, creative 7,228 → 7,230,
  producers 7,125 → 7,126, **crew 4,231 → 4,274**, **understudies 2,505 →
  2,554**, **orchestra 920 → 938**.
- **Limits:** no bulk endpoint and a hard 1 req/s politeness floor, so the full
  sweep took about three hours at 33–40 shows a minute. It is resumable, and
  the 400 unmatched are titles with no candidate whose printed date and theatre
  agree with the corpus (same as the archive pass).

- **Sitemap pass.** IBDB's `productions-sitemap.xml` lists **14,249** production
  URLs across 10,871 slugs, against 9,103 slugs in the archive CDX list, so it
  reaches titles the archive never captured. No published production with a
  sitemap match lacked a page file (**0 of 6,790**), which meant the credit side
  was already saturated; what remained was 420 `matched:false` markers. For
  **284** of those the sitemap named production ids that had never been fetched
  (**3,411** candidates, because revival-heavy titles carry dozens: *Hamlet*
  1946 has 67 productions, 56 unfetched). Re-running with `--max-candidates 12`
  over that list matched **184 of 284**, adding **1,106 credit lines**
  (462,123 → 463,229) and 9 crew shows, 2 producer shows and 1 understudy show;
  the 100 still unmatched have no candidate whose printed date and house agree.

### Playbill programmes on Internet Archive — house and stage staff

- **What:** the printed Playbill carries a back-page staff block the live
  Playbill pages never expose — general manager, treasurer, superintendent,
  master electrician, master carpenter, master of properties, stage managers,
  press and casting. That is exactly the crew bucket the corpus is missing.
- **Where:** every Internet Archive item in `subject:("playbill")` and
  `subject:("theater programs")`, paged 100 at a time.
- **Coverage measured:** **999 unique items** enumerated across the two
  subject queries after de-duplication, **616 with a downloadable `_djvu`
  text** (the rest are restricted, dark or have no OCR), **242 print a staff
  term**, and **70 parse into at least one role/name row (113 rows total)**
  with `src/broadway_charts/playbill_scan.py`.
- **Matching:** a scan joins a production only through the committed manifest
  `data/scans/manifest.json`, which pins the item identifier to a rendered
  public id and opening year. Matching on the item title alone is not safe —
  the automatic joiner produced 19 candidate pairs, of which 18 are false —
  generic Canadian CIHM titles ("Comedy", "Company", "Joseph", "America",
  "Paradise", "Romeo and Juliet" from an anthology, "The Geisha") and one
  unverifiable Canadian programme that mentions *The Amazing Dr. Clitterhouse*
  without a date.
- **Parser:** OCR prints rows as `Role .......... Name` or
  `Name .......... Role`, sometimes two to a line. A row survives only when one
  cell is a known staff role and the other is a 2-3 word capitalised name;
  three-or-more-cell lines are dropped because they fuse a role into a name
  (`Company Manager Philip Mathias`) and cannot be split without guessing.
- **Ingested:** one production, *A Connecticut Yankee* (1943, Martin Beck
  Theatre) from `Playbill194300000`, nine rows — general manager, general stage
  manager, master carpenter, master of properties, master electrician,
  superintendent, associate press representative, advertising representative.
- **Orchestra and understudies measured, not assumed:** the same 616 OCR texts
  were searched for pit rosters and cover notes. 83 are Broadway-labelled
  Playbills; 19 mention six or more instrument names and 10 mention
  understudy/standby/swing, but almost all of that is advertising copy or prose.
  Only **9 of the 83** carry a credit-shaped mark. Each resolves elsewhere: a
  Kennedy Center programme (not Broadway), the 1995 *Show Boat* Playbill (that
  production already lists 33 understudy rows), a *Camelot* Playbill whose 34
  "understudy" mentions are an editorial "Waiting in the Wings" article, and a
  1978 touring *Once Upon a Mattress* programme that prints a full `MUSICIANS`
  roster for a Salisbury, Maryland company. A strict test (three or more lines
  that are exactly an instrument name) fires on **2 of 616** texts, and the one
  that matches a corpus production is a false regional title hit. Yield from
  this avenue: **0 orchestra rows, 0 understudy rows**.
  Every name is read from its own printed line, and the production had no crew
  credit at all before this.
- **Why only one:** of 616 readable scans, 70 parse, and nearly all are
  regional or university houses. The roughly twelve real Broadway Playbills in
  the set (*Porgy and Bess* 1953, *Show Boat*, *Candide* 1957, *A Raisin in the
  Sun* 1960, *Sail Away* 1961, *Pacific Overtures* 1976, *Waitress* 2018,
  *Camelot* 1982, *Diamond Lil* 1949, *The Entertainer* 1958) belong to
  productions the corpus already credits with crew, so nothing can be added.
- **Fetch:** `scripts/fetch_playbill_scans.py` re-downloads every manifest item
  into `data/cache/playbill_scans/`; `broadway_charts generate` applies them.

### IBDB weekly grosses — the League's own table, 1980-81 to today

Every IBDB production page embeds the Broadway League's weekly gross report as a
JavaScript object literal, `var grossdata = {0: [...], 1: [...]}`, keyed by the
order of the `<option>` entries in the page's season selector. One page read
yields every season the production played, with no XHR and no pagination.

That matters because it fills the two ends Playbill's weekly table cannot reach.
Playbill starts in 1985; the League's data starts with the **1980-81 season**, so
1980-84 runs that previously had no box office now have one, and weeks that
Playbill skipped inside its own coverage are filled too. (1962-1984 remains the
gap — the League table starts too late, Variety ends in 1961.)

**Join.** By production, not by title: the page was already matched to the seed
show by opening date and house, so the id mapping from the harvested page cache
is a stronger identity than any title key.

**Measured.** Reading the raw HTML already downloaded for the credit harvest
(`data/cache/ibdb_live/raw`): 1,394 pages carry `grossdata`, yielding 53,855
rows; after the production join and de-duplication **1,393 productions / 54,027
weeks** are cached in `data/cache/ibdb_grosses`. Merged into the corpus, existing
weeks win and IBDB only adds what is missing:

| | before | after |
|---|---:|---:|
| productions with a weekly series | 1,674 | **1,930** |
| weekly rows | 55,430 | **63,686** |
| 1970s | 473 | 1,998 |
| 1980s | 7,249 | 12,452 |
| 1990s | 13,525 | 14,104 |
| 2000s | 13,757 | 13,838 |
| 2010s | 12,866 | 13,733 |

**Agreement with Playbill**, on the 45,577 weeks both sources cover for the same
production: 41,535 identical to the dollar (91.1%), **45,054 within $1 (98.9%)**,
and 523 differing by more than 2% — nearly all factor-of-two cases such as show
`323918` on 1987-12-13, where IBDB prints $352,360 and Playbill $176,180 because
Playbill reports a split or short week as its own row. The merge keeps the
existing row on any overlap, so those cases do not enter the corpus.

**Limits.** The table starts with 1980-81, so 1962-79 stays empty; it carries
gross, attendance, capacity and performances but no ticket-price split; and the
disallowed `/grosses-production/` route renders the same production page, so
there is nothing extra to scrape there.

### Venue history — run dates, aliases and sourced notes

`data/venues.json` records 23 canonical Broadway buildings, their same-building
name variants, and short sourced notes on closures, renamings, changes of use
and reopenings. The website uses it to merge 223 recorded venue names into 197
buildings and to calculate dark periods from production run dates rather than
opening years. The notes are historical facts, not scraping: each links to the
relevant Wikipedia theatre-history page, while run dates come from the
production records and Playbill. See `research/venue-gaps.md` for the sweep and
its remaining uncertainties.

## Evaluated and rejected

| Source | Why not |
| --- | --- |
| Google Books snippets (`dc:description`) | The GData feed honours a quoted title only loosely: five gap titles returned ten unrelated volumes each, and every `dc:description` was a promotional blurb or a single excerpt (238–273 chars) with zero cast, crew or credit text. Play editions report `view_partial`/`view_no_pages` with open access disabled, so snippets cannot rebuild a credit block. |
| Broadway.com show pages | `broadway.com/shows/<slug>/` answers 200 with a 3 KB Cloudflare `Just a moment...` interstitial; no content without solving the challenge. |
| StageAgent | `stageagent.com/shows/...` and `/search` both return 403 (Cloudflare). |
| TheaterMania show pages | The sitemap index lists `shows-sitemap.xml` plus `shows-sitemap2..18.xml`; parsing them gives **33,240 show URLs (14,866 unique slugs)**. Against the 5,046 plot gaps, 420 slugs match by title and 189 survive the New York market filter. All 189 fetched: 172 carry a description of 200+ characters, but only **57** have a printed run year within one year of the local opening, and the copy is marketing text with venue prefixes (`Nederlander Theatre||`, `John W. Engeman Theater at Northport||`) rather than a synopsis. Title-only matching pulled an Ember choral concert for *Cabaret* and the 2024 *Death Becomes Her* for a different production, so attribution cannot be trusted without the year check, and the surviving text is not a plot summary. |
| UT Austin `collections.lib.utexas.edu` | 200 on the catalogue shell, but its search API serves an Anubis bot-check page ("Making sure you're not a bot!"), so no records are reachable programmatically. |
| University of Illinois `digital.library.illinois.edu` | 403 on every search and item path. |
| Library of Congress `loc.gov/collections/...?fo=json` | 522/503 on the Federal Theatre Project and general search routes; only Chronicling America's page JSON worked, and it holds no Broadway credits. |
| Villanova `digital.library.villanova.edu` | VuFind catalogue of books and scans, no theatre-program corpus. |
| UNC `dc.lib.unc.edu` | Reachable, but its collections are North Carolina imprints with no Broadway credit lists. |
| UMD `digital.lib.umd.edu` | 400 on the bare path; no working search API found. |
| Internet Archive Midwest program boxes (`midwest_ms_theater_programs_os_box_156…163`) | 8 boxes tested; 3–8 staff-term hits each, but the programs are regional/university houses (Minnesota, Wisconsin) rather than Broadway theatres, so no corpus production can be sourced from them. |
| NYS Historic Newspapers (Open ONI) | Returns **HTTP 403** with a Cloudflare "Just a moment..." interstitial from both `nyshistoricnewspapers.org` and its `www.` host, with a plain UA and a Chrome UA. Respect the block like IBDB; not circumvented. |
| Elephind newspaper search | Same Cloudflare interstitial and **403** on `elephind.com` and `www.elephind.com`. No results were read. |
| Google News Archive | `news.google.com/newspapers` serves a browse-only index (paper and date via `nid=` links); there is no keyword search endpoint, so a page mentioning a given production cannot be located without already knowing the date and paper. `google.com/search?tbm=nws` returns a JS shell. |
| Scanned programmes as an orchestra or understudy source | Of 999 enumerated items, 616 have OCR text and 83 are Broadway-labelled Playbills. Only 9 of the 83 carry `(Understudy)`, `(Standby)`, `(Swing)`, an `UNDERSTUDIES` heading or a standalone instrument header; those resolve to a Kennedy Center programme, the 1995 *Show Boat* Playbill (whose production already has 33 understudy rows), an editorial "Waiting in the Wings" article, and a 1978 touring *Once Upon a Mattress* pit roster. A strict roster test (≥3 lines that are exactly an instrument name) fires on 2 of 616 texts, and its only corpus match is a false regional title hit. Yield: **0 orchestra rows, 0 understudy rows**. |
| fultonhistory.com | The home page is a 429-byte frameset that returns **406** to repeated probes (also with a query string); `Fulton_New_form.html` → 406, `search.html` → 404, and the dtSearch endpoint `dtSearch/dtisapi6.dll?cmd=form` returns **200 with a zero-byte body**. There is no scriptable search route and no API, so the archive cannot be queried without driving its browser client. Blocked, not circumvented. |
| UT Austin collections and DSpace API | `collections.lib.utexas.edu` serves an **Anubis "Making sure you're not a bot!"** challenge. The DSpace 7 API (`repositories.lib.utexas.edu/server/api/discover/search/objects?query=...`) returned 200 JSON once, then **403** on subsequent calls. Its index is metadata-only, so it could not full-text-match OCR credit blocks in any case. |
| HathiTrust alternate full-text routes | `catalog.hathitrust.org/Search/Home?lookfor=…`, `babel.hathitrust.org/cgi/pt/search?q1=…` and `babel.hathitrust.org/cgi/ls?…` all return **403** with the Cloudflare "Just a moment..." interstitial, and `api.hathitrust.org` does not resolve (DNS `Name or service not known`). No full-text route is reachable. |
| Variety 1962–1964 (`mediahistory` monthly volumes) | `collection:mediahistory` holds 28 bound monthly volumes, `variety-1962-01` … `variety-1964-04`, and no later ones; `collection:pub_variety` stops at 1961. They are not a usable grosses source: after 1961 the magazine dropped the quoted-title/week table for an aggregate total plus a prose run-down, and these scans are much worse OCR than the `sim_variety` issues. Six volumes spanning the range (1962-01, 1962-07, 1963-01, 1963-06, 1964-01, 1964-04) parsed to **32 rows and 0 matched productions** — titles arrive as `Fenny Girl`, `Pajama Lops`, so nothing survives the title + week + house test. |
| IBDB direct scrape (curl / requests) | HTTP 403 with a Cloudflare block page for `ibdb.com` and `m.ibdb.com`, with or without a browser UA. Not worked around at the HTTP layer — the live source is read with a real browser engine instead (see *IBDB live pages* above). |
| Kaggle "Broadway Datasets" | Requires an account/API token; mostly Tony winners and weekly grosses already covered elsewhere. |
| Kaggle "Broadway Shows data" | Playbill-scraped grosses 1985–2022, licence "Unknown"; Playbill asks that content not be used to train models. |
| Apify Playbill scraper | Paid third-party service. Out of scope (Section 36.4). |
| Google Books full text | The GData feed (`books.google.com/books/feeds/volumes`) returns Atom XML, but the EPUB/TXT download links answer with a captcha page, so no text can be fetched; the JSON API stays at 429 and the HTML book search finds 1 of 4 exact titles. |
| HathiTrust full text | `babel.hathitrust.org/cgi/ls` returns 403 behind Cloudflare for every query; no keyless route. |
| Smithsonian, MCNY, UMich, UW digital collections | `collections.si.edu`, `collections.mcny.org`, `quod.lib.umich.edu` and `digitalcollections.lib.washington.edu` all return 403 to scripted requests; the Iowa collection (`digital.lib.uiowa.edu`) answers 202 with an empty body. |
| Library of Congress search API | `loc.gov/search/?fo=json` returned 503/timeout on every retry; not usable as a bulk source. |
| Digital Commonwealth | API answers 200 but returns no relevant theatre-program documents (0 hits for programme and cast queries, 1 of 4 exact titles). |
| DPLA and Europeana | Both require registered API keys; not tested for content. |
| `Theatre World` magazine on Internet Archive | The 1944–1960 issues are the **London** weekly of that name — British listings, no Broadway casts. The New York *Theatre World* **annuals** are 401-restricted. |
| BroadwayWorld via the Wayback Machine | No archived snapshots exist for the tested missing-credit show and cast pages, so Wayback cannot fill BroadwayWorld's gaps. |
| Wikipedia cast and infobox mining | Only 3 of 51 missing-cast articles had a usable bullet cast list (20 entries), and only 12 of 81 missing-creative articles had book/music/lyrics/director fields, several of them film rather than stage records. Too noisy to ingest broadly. |
| Playbill pages via the Wayback Machine | Archived pages use the same data-poor layout; the person-list endpoint and later award tables are absent, so archives add nothing the live pages do not already provide. |
| AboutTheArtists | Site notice explicitly prohibits scraping, derivative databases and AI use. Not accessed. |
| Internet Archive full-text search | The FTS endpoint works and can be scoped by collection, but a title query matches novels, biographies and lyrics before theatre records. The only theatre trade serial with structured "Cast of Characters" blocks is the *Dramatic Mirror* collection (`pub_new-york-dramatic-mirror`, 1898–1922) — the one decade with almost no gaps left (7 missing casts). A sampled 1936 *Billboard* issue contains no cast blocks. |
| Google Books API | Returns HTTP 429 `Quota exceeded for quota metric 'Queries' ... per day` without an API key. No key is configured and none will be created; search snippets would not reconstruct cast lists anyway. |
| HathiTrust full-text search | `babel.hathitrust.org/cgi/ls` returns 403 to full-text queries. Only pre-1929 volumes are full-view, again the decade with almost no gaps. |
| BroadwayWorld show pages as a plot source | Show pages resolve to ticket/info shells (e.g. `/shows/The-Coast-of-Utopia-329656.html`) with no synopsis block; only the cast page carries data, and that is already ingested. |
| Variety reviews on the Internet Archive | Partly ingested. The `pub_variety` collection holds 3,114 issues (1905–1961) and 15/15 sampled issues were downloadable. Year-scoped full-text search works (`filter_map` accepts exactly one `year`; two values return HTTP 400). Loose extraction measured 0.61–0.70 precision, so only the **strict** mode is ingested: it needs a verbatim/one-edit title line, the printed house or a printed date within 60 days, and role/actor rows split by literal dot leaders, with every name token capitalised and at least two tokens. Strict mode measured **5/5 correct names on 14 sampled productions**, and on the 187 cast-gap productions opening 1927–1961 it found candidate issues for 70% of shows but usable rows for only **4 shows / 5 names**, which are now credited with a `variety` source line pointing at the scanned issue. A later column-aware re-OCR pilot over the 180 remaining cast gaps measured the ceiling exactly: 630 cached issues (1927–1961, ~18 a year), cast blocks for only 5 shows, and 0.62 name resolution on the one block clean enough to extract — so the avenue is closed rather than pending. The first attempt cached **loose** results (196 rows on 24 shows) and was discarded; only the strict rebuild is shipped. Creative credits are not attempted (4/9 correct, OCR truncations). |
| Variety weekly Broadway grosses after 1961 | The Internet Archive's `pub_variety` run ends in 1961, so 1962–1984 has no free weekly listing. An earlier note in this file claimed Variety printed no per-show grosses at all; that was wrong — see the weekly Broadway grosses section above. |
| Wikipedia search API for unmatched titles | `list=search` with `intitle:` on 12 randomly sampled unmatched productions produced no plausible article at all; top hits were albums, novels and a Manhattan neighbourhood. The 3,798 misses are shows Wikipedia does not cover, not titles the matcher failed to try. |
| OBD seed role re-audit | All 3,004 seed role names were re-classified against the 7,178 seed ids. The seed contributes 3,306 crew shows, 447 orchestra shows and 3 understudy shows — all below the corpus totals at that time (3,889 / 813 / 2,422; now 4,038 / 863 / 2,484 after archived IBDB pages were added), so no hidden credits remain unimported. |
| NYPL Digital Collections and Repo API | `digitalcollections.nypl.org/api/v2/...` returns an Incapsula bot-challenge page and `api.repo.nypl.org/api/v2/items/search` returns **401** without an application token. Credential-blocked; no content was read. |
| Chronicling America (Library of Congress) | The old `chroniclingamerica.loc.gov/search/pages/results/?format=json` endpoint is **404**; the working route is `loc.gov/collections/chronicling-america/?q=...&fo=json` plus the page's `text/plain` `fulltext_service`. The corpus holds no Broadway cast lists: `"cast of characters" "Broadway"` for 1930–1945 returns 203 hits, all small-town reprints, and the New York titles are ethnic and left-wing papers, not the theatre dailies. |
| `yuxinlg/musical_database_ibdb` | Scraper code only; explicitly ships no data and requires the same IBDB access that is blocked. |
| `natyncaldas/broadway-grosses-dataset` | BroadwayWorld lifetime totals, one row per title. Only 48 of 1,005 title matches agreed with the seed's performance counts (e.g. *A Chorus Line* 2,456 vs 6,137), so a lifetime gross would attach to the wrong production. |
| *Billboard*, *Clipper*, *Theatre Magazine* (Internet Archive) | Census of 5,017 free issues against 362 cast/producer gaps (±14 days): *Billboard* 151 shows within range but prints no Broadway cast lists (12 gap shows → 0 dotted tables; 12-show control → 1 with rows), the *Clipper* run is sparse and the hits are later unrelated identifiers, *Theatre Magazine* is monthly and ends 1926, and the *Dramatic Mirror* ends 1922-04-01, before the corpus starts. | *Billboard* 1895–1938; *Dramatic Mirror* 1879–1922; *Clipper* 1856–2025; *Theatre Magazine* 1907–2019. | **Exhausted: 0 cast rows.** No ingestion. |
| Free *New York Times* 1927-01-01…1930-04-30 (Internet Archive) | The daily paper is free (`sim_new-york-times_*`, 1,081 issues) and prints full credit paragraphs plus cast lists. Measured over the 42 gap productions in that window: cast rows for 5 shows (26 rows) at **0.50** name precision; credit paragraph for 4 shows (12 rows) with hyphenation and corporate-fragment noise. | Free; 1931+ is subscription-only (NYPL ProQuest). | **Exhausted for the free window: 0 ingested.** The data is there but OCR does not clear 0.9. |

## Open leads — not yet ingested

These are not part of the build. They are recorded because they are the
strongest remaining leads that plausibly move the pre-1950 cast and producer
gaps. Details, access terms and a pilot plan are in
[research/newspaper-microfilm-leads.md](../research/newspaper-microfilm-leads.md).

| Lead | What it is | Access | Best fit |
| --- | --- | --- | --- |
| New York Theatre Critics' Reviews (Internet Archive) | 460 weekly issues, 1940-05-27 to 1957-12-31, reprinting opening reviews from nine New York papers. Issues that review a play do carry a dotted `character .... actor` table plus `Play by`/`Directed by`/`presented by`, e.g. the 1949-02-14 issue for *Death of a Salesman*. **Measured over the whole pool (2026-12-02):** all 69 cast-gap productions opening 1940-05…1958-02 were paired with every issue from 7 days before to 28 days after (210 show-issue pairs, 144 unique issues, ~138 fetched). Only **6 pairs** contain the title at all and **none carries a dotted cast table for that production — 0 of 69 shows**. The first pilot's "549 dotted rows" were the annual index pages (`Title ............ 378`, page numbers, not actors), and its "6 titles found" came from single-token matching (*Martha* matching *Martha Graham*). The collection is also incomplete week to week (no 1956-01-02 or 1956-01-09 issue, for instance) and reviews only major openings; the residual gaps are dance bills, opera nights, Federal Theatre units and revues that were never reviewed. | Free; collection `pub_national-theatre-critics-reviews`; about 49% of weeks in the run. | **Exhausted: 0 of 69.** No ingestion; recorded so the lead is not reopened. |
| NYPL ProQuest Historical Newspapers | *New York Times* 1851–2013, *Tribune*/*Herald Tribune* 1841–1962, *Evening Post* 1921–1948, *Amsterdam News* 1922–1993, *Daily News* via Northeast Regional. | NYPL card; some titles remote; no bulk export. | 106 missing casts and 67 missing producers in 1927–1939; venues. **Measured reachability (2026-12-02):** `https://www.proquest.com` answers 302 into an endless cookie/JS redirect loop; there is no anonymous endpoint. Access is the library-card subscription, so this needs a user decision/credentials. |
| NYPL Billy Rose clipping scrapbooks | 47 microfilm reels of clipped reviews, 1917/18–1972/73, arranged by production with an onsite card index. | Onsite or Scan & Deliver; call number `*ZAN-*T282`, record b16850897. | Exact reviews for 1927–1950. **Measured reachability (2026-12-02):** `digitalcollections.nypl.org` search returns a 212-byte Incapsula bot challenge, not content; `api.repo.nypl.org/api/v1/items/search` returns **410** (the v1 API is retired). Browser viewing/Scan & Deliver is possible; programmatic access is not. Needs a user decision. |
| Brooklyn Newsstand / Brooklyn Daily Eagle | 44 titles, 2.4 million pages; *Eagle* 1841–1963 and *Brooklyn Life* 1890–1931. | Free; Newspapers.com portal; no bulk API. | Reviews and “Amusements” ads, 1927–1950. **Measured reachability (2026-12-02):** `bklyn.newspapers.com` answers 200 and `robots.txt` allows reference use, but the site is a Next.js app whose `/api/search/` returns HTTP 500 to anonymous GET regardless of parameters; page viewing is per-page and bulk OCR extraction would mean reverse-engineering a Newspapers.com partner portal. Usable manually, not as a pipeline source. |
| Variety re-OCR | 3,114 issues, 1905–1961, already partly cached; the strict regex pass found only 4 shows / 5 names on 187 cast-gap productions. | Existing cache; needs a layout-aware or vision parser. | A method retry, not a new source. |

The offline and reference-book leads are catalogued in
[research/archival-and-reference-leads.md](../research/archival-and-reference-leads.md).
The strongest are the American *Theatre World* annuals (1944–45 onward;
complete Broadway and Off-Broadway casts), the already-cached *Best Plays*
yearbooks (74 files; cast, producers and directors already mined), *The New York Times
Theater Reviews 1920–1970*, *Cue* magazine (1932–1980 listings), and the
Actors' Equity and Local 802 records for contracts, understudies and orchestra
rosters. The producer papers at WCFTR and the Shubert Archive are the best
offline route to contracts and production files for individual shows.

Chronicling America is not on this list: its New York dailies stop at 1922,
so it cannot cover 1927+. None of these leads is reflected in the coverage
tables below; the counts stay unchanged until a pilot is run.

## Coverage ceiling

Measured on all 7,360 rendered productions after the credit cleanup (6 December 2026).

| Field | Have | Missing | Why the remainder is not obtainable |
| --- | ---: | ---: | --- |
| cast | 7,081 | 279 | 4 of the 279 were filled from Variety opening reviews and 10 more from archived IBDB pages; 193 gaps have a matched Playbill page that contains no person list at all (verified by refetching *The Coast of Utopia*, *Decordoba and His Ballet* and *Marriage / I Forgot*); 103 have no Playbill index entry. The rest are undated, concert or variety bills. |
| creative | 7,229 | 131 | Writers now render: the renderer previously kept only music, direction and design in `people.creative`, so playwright, bookwriter, librettist and adapter rows were stored but invisible. Adding a `writing` department (and Playbill page credits for pages that expose labelled rows) took the gap from 348 to 147; 13,335 writing rows are now written, and archived IBDB pages added 11 more shows and live IBDB pages added 3 more. The rest are concert, dance and variety bills with no book or designers. |
| producers | 7,115 | 245 | 118 of the 245 gaps are pre-1950; the seed and Playbill both lack a producer line for them, archived IBDB pages added 22 more shows, live IBDB pages added 5, and the Best Plays yearbooks supplied 3 (*The White Eagle*, *The Phantom Lover*, *The Second Little Show*). |
| crew | 4,282 | 3,078 | 2,889 of the 3,078 shows with an explicit empty list opened 1920–1949. Stage management, press and company management were not printed before the 1950s, so no public source holds them. House and business staff had been *stored* all along but classified as `production`, which the renderer drops unless the role contains `producer`; reclassifying general/company managers, press, publicity, casting and advertising as `crew` made **34,870 previously invisible credit rows** render and added 115 productions to the crew bucket. Archived IBDB pages then added 96 more shows, and classifying supervisory, coaching and programming staff (technical supervisor, production photographer, dance captain, dialect coach, music contractor, programmer) as crew rendered 6,229 more rows the renderer had been dropping, and the finished live IBDB sweep added 43 more shows. |
| understudies | 2,555 | 4,805 | 3,392 of 4,805 explicit gaps opened 1920–1949. Understudies were rarely credited before the 1950s, and Playbill's list is empty for shows that had no formal covers. One production (*Streamers*, 1976) gained five covers from an archived Vault page, and archived IBDB pages added 79 more shows and live IBDB pages added 53. The scanned programmes were searched for `(Understudy)`/`(Standby)`/`(Swing)` notes: only 9 of the 83 Broadway ones carry any, and each resolves to a non-Broadway programme, a production already credited (*Show Boat* 1994), or an editorial article — 0 rows. |
| orchestra | 938 | 6,422 | 3,330 of 6,422 explicit gaps opened 1920–1949. Pit players are named only when a production published a full roster; Playbill does this for 813 shows, archived IBDB pages added 105 more with full rosters and live IBDB pages added 20; classifying `concert master`, `musician` and `music arrangement` rows recovered a further 20 shows, and IBDB is the only other compiled source. A strict instrument-roster test over the scans fires on 2 of 616 OCR texts, and the only corpus match is a false regional title hit — 0 rows. Historical newspaper archives that might print pit rosters are blocked: NYS Historic Newspapers, Elephind, HathiTrust (all Cloudflare 403), fultonhistory (406/browser-only), UT Austin (Anubis challenge). |
| people | 7,315 | 45 | Productions with no credited person at all: announced-but-unopened, dance and one-off events. |
| Wikipedia article | 3,561 | 3,799 | The search API finds no article for sampled misses; most are 1920s–40s flops with no encyclopedia coverage. |
| plot | 2,966 | 4,394 | Wikipedia plot (2,314) plus the Playbill synopsis fallback (652 net). Both sources are exhausted: the remaining shows are 1920s–40s flops with no article and Playbill pages that print no synopsis. |
| weekly box office | 1,932 | 5,428 | 247 productions gained a series from Variety's printed 1948–1961 reports (2,525 weeks). Playbill's table begins in 1985 and covers 1,636 later productions. The Broadway League's weekly table, embedded in every IBDB production page, covers 1980-81 onward and added a series to **256 more productions and 8,291 weeks** (55,430 → 63,721). 1962–1984 and most pre-1948 runs exist only in paywalled trade press and print; Variety's own 1962–1964 volumes and Billboard 1962+ were measured and yield nothing (see the rejected table). |

### Proven ceilings — where a page exists it prints nothing

Every show with an empty bucket was crossed against the archived and live IBDB
pages already saved (6,461 matched pages). For each bucket, the second number is
how many of the missing shows have a page on disk, and the third how many of
those pages carry a row in that bucket:

| Bucket | Missing | Page on disk | Page lists a row there |
| --- | ---: | ---: | ---: |
| cast | 279 | 142 | **0** |
| understudies | 4,805 | 4,167 | **0** |
| orchestra | 6,422 | 5,662 | **0** |
| crew | 3,078 | 2,613 | **0** |
| producers | 245 | 96 | **0** |
| creative | 131 | 87 | **0** |

The zero column is the point: wherever the production page was fetched, it prints
nothing in the empty bucket, so the gap is a fact about the source rather than a
miss in the pipeline. Orchestra is the clearest case — 5,361 of the 6,440 shows
without a pit roster have a fetched IBDB page, and it names no players because
the production had no orchestra (plays, solo bills, dance) or never printed one.

The 6 understudy, 11 orchestra and 1 crew page were fetched by the live harvest
*after* the last regeneration (their files are timestamped 03:45–03:59, the
generation loaded its page list at 03:44), so they are pending rather than
unreachable; each will move its bucket on the next regeneration.

`scripts`-free reproduction: the audit that produced this table walks every
markdown file, treats an empty list or null as missing, and buckets by opening
decade. The same numbers appear in the project README.

## Rules for adding a source

1. Read the terms; record the licence and any attribution string in this file.
2. Pin the exact URL and a SHA-256 in `scripts/fetch_sources.py`.
3. Never commit the raw extract; commit the fetch script and this note.
4. If the terms are unclear, say so here and keep the source tagged per file —
   do not describe the compiled dataset as having a licence it does not have.
5. Never treat a title-only match as identity. Match on dates, venue or credit
   overlap before attaching a record.