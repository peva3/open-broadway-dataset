# Newspaper and microfilm leads for pre-1950 credits

**Status:** provisional research note, 2026-12-02. Nothing here is ingested.
This note exists so the main session can evaluate a targeted pilot without
re-doing the search.

## The question

Can online newspaper archives, microfilm, or review reprints supply the cast,
producer, director and theatre for productions that still have empty credit
buckets, especially 1927–1957?

The short answer: yes for **cast, producer, director and theatre**, and one
free Internet Archive collection is an unusually good fit for 1940–1957. No
newspaper source will supply understudies, orchestra rosters or full crew
lists, because those were not printed in reviews.

## Where the gaps are

Counts are shows with an empty bucket, parsed from `data/shows/**/*.md`.
The totals match the corpus audit: 282 shows without cast, 242 without
producers.

| Decade | Shows | cast | creative | producers | understudies | orchestra | crew |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1920s | 795 | 6 | 3 | 29 | 791 | 785 | 732 |
| 1930s | 1,706 | 100 | 26 | 38 | 1,698 | 1,687 | 1,477 |
| 1940s | 971 | 50 | 25 | 49 | 932 | 947 | 615 |
| 1950s | 692 | 23 | 18 | 24 | 533 | 656 | 60 |
| 1960s | 630 | 15 | 7 | 13 | 232 | 594 | 51 |
| 1970s | 621 | 18 | 13 | 19 | 212 | 548 | 59 |
| 1980s | 479 | 15 | 13 | 12 | 136 | 371 | 42 |
| 1990s | 377 | 3 | 7 | 5 | 101 | 243 | 22 |
| 2000s | 418 | 9 | 2 | 8 | 97 | 249 | 23 |
| 2010s | 419 | 5 | 4 | 8 | 68 | 206 | 13 |
| 2020s | 207 | 3 | 0 | 1 | 15 | 112 | 0 |
| undated | 45 | 35 | 15 | 36 | 44 | 44 | 37 |

The review-shaped gap is concentrated in **1940–1957: 73 missing casts and 73
missing producers**. Pre-1940 adds **106 missing casts and 67 missing
producers**. Reviews can also recover some of the 133 missing creative rows
and the 152 productions with no Broadway venue.

## What a review actually contains

A full opening review in this era normally prints:

- a cast table, often with dotted leaders (`Willy Loman ... Lee J. Cobb`);
- the producing credit (`presented by Kermit Bloomgarden and Walter Fried`);
- the director and often the designers;
- the theatre (`at the Morosco`);
- the opening date in the page header or review dateline.

It does **not** normally print understudies, swings, the orchestra roster, or
stage-management and crew. Do not expect this avenue to move those buckets.

## Ranked leads

### 1. New York Theatre Critics' Reviews — best immediate lead

- **What:** 460 weekly issues, 1940-05-27 through 1957-12-31. Each issue
  reprints complete reviews of the week's openings from the New York *Sun*,
  *Times*, *Herald Tribune*, *Post*, *Daily News*, *World-Telegram*,
  *Journal-American*, *Mirror* and *Star*. The 1940–1942 predecessor was
  titled *Critics' Theatre Reviews*.
- **Where:** Internet Archive collection
  [`pub_national-theatre-critics-reviews`](https://archive.org/details/pub_national-theatre-critics-reviews).
  It is part of `sim_microfilm`, `periodicals` and `uncg_microfilm`.
- **Access:** free download, no key. Every item has `_djvu.txt`, `_djvu.xml`,
  hOCR, PDF, JP2 zip and `scandata.xml`; `_djvu.xml` and hOCR carry word
  coordinates, which is what makes column-aware table parsing possible.
- **Coverage:** 460 issues is about **49% of the weeks** in the 18-year run
  (18–33 issues per year, not a complete 52-week set). Some issues are thin:
  the 1949-02-21 issue has only 7,751 OCR characters, while 1949-02-14 has
  84,527.
- **Evidence:** the 1949-02-14 issue
  ([item](https://archive.org/details/per_national-theatre-critics-reviews_new-york-theatre-critics-reviews_1949-02-14_10_4))
  contains a *Death of a Salesman* cast table naming Lee J. Cobb, Mildred
  Dunnock, Arthur Kennedy, Cameron Mitchell, Howard Smith, Thomas Chalmers,
  Don Keefer and Winifred Cushing, plus `presented by Kermit Bloomgarden and
  Walter Fried`, `staged by Elia Kazan`, and `at the Morosco`.
- **Why it is strong:** the cast table is printed as a table, not buried in
  prose, and the same opening is reviewed by several papers in one issue.
  Multiple OCR copies of the same names can be voted together.
- **Limits:** issue gaps mean it will not cover all 73 missing 1940–1957
  shows; OCR is noisy; reviews sometimes name only the leads. A cast table is
  common but not guaranteed in every review.

**Pilot shape:** enumerate the 460 item metadata records, download only the
text/XML derivatives (not JP2), index by issue date, match the 73 missing
shows by title plus opening date ±7 days, parse the dotted cast table, and
spot-check 20 shows against the page image. This is a few hundred pages, not a
bulk OCR project; the OCR already exists.

### 2. NYPL ProQuest historical newspapers — best pre-1940

- **Titles:** *The New York Times* 1851–2013; *New York Tribune* / *Herald
  Tribune* 1841–1962; *New York Evening Post* 1921–1948; *New York Amsterdam
  News* 1922–1993; ProQuest Northeast Regional Historical Newspapers includes
  the *New York Daily News*.
- **Where:** NYPL Articles & Databases →
  [ProQuest Historical Newspapers](https://www.nypl.org/research/collections/articles-databases);
  NYPL newspaper guide at <https://libguides.nypl.org/newspapers>.
- **Access:** NYPL card required. Some titles are available outside the
  library (the *Times* explicitly has expanded home access; the *Herald
  Tribune* lists “Outside the Library”). Full text and page images, but no
  bulk export or API for this use.
- **Fit:** the 106 missing casts and 67 missing producers in 1927–1939, plus
  venues and opening dates. *Evening Post* 1921–1948 and *Herald Tribune*
  1841–1962 are the best daily complements to the *Times*.
- **Constraint:** search and read through the library interface; do not
  scrape. Save the citation (paper, date, page) with every extracted fact.

### 3. NYPL Billy Rose Theatre Division clipping scrapbooks — best curated pre-1940

- **What:** *Collection of newspaper clippings of dramatic criticism*, call
  number **`*ZAN-*T282`**, NYPL record **b16850897**. 47 microfilm reels,
  1917/18–1972/73.
- **Content:** staff clipped Broadway and Off-Broadway reviews from New York
  newspapers and magazines, mounted them in scrapbooks, and arranged them
  alphabetically by production within each season. The division's onsite card
  catalog indexes the productions.
- **Access:** onsite at NYPL Performing Arts; **Scan & Deliver** is possible
  with a citation and page number. There is no bulk digitization and no online
  full-text route.
- **Fit:** exact production reviews for 1927–1950; this is the most targeted
  way to fill the 1930s cast/producer gaps if someone can visit or request
  scans. It is microfilm, not an online OCR corpus, so it is a manual/assisted
  path rather than an automated one.

### 4. Brooklyn Newsstand / Brooklyn Daily Eagle — free, no card

- **What:** 44 Brooklyn titles and 2.4 million digitized pages, free from
  anywhere through Brooklyn Public Library's Newspapers.com portal:
  <https://bklyn.newspapers.com/>.
- **Coverage:** *Brooklyn Daily Eagle* 1841–1963 and *Brooklyn Life*
  1890–1931; other titles are free onsite.
- **Access:** searchable OCR, page images, clipping and printing. Registration
  is free, but the *Eagle* does not require it. No bulk API or export.
- **Fit:** Broadway reviews and “Amusements” advertisements with cast and
  venue, 1927–1950. The ads are especially useful for the 152 shows with no
  Broadway venue, because they print the house even when the review does not.

### 5. Chronicling America — confirmed dead end for 1927+

- The free bulk OCR and API are real, but the New York dailies are digitized
  only through **1922**: *The Evening World* 1887–1922 (the title ran to 1931),
  *The Sun*, *New-York Tribune*. The NYPL guide confirms 1836–1922.
- No 1927+ New York theatre dailies are in the collection, so this cannot fill
  the gap. The earlier rejection stands; do not spend a pilot on it.
- NYPL microfilm title/date list:
  <https://libguides.nypl.org/ld.php?content_id=62456146> (16-page scanned PDF).

### 6. Trade-press re-OCR — highest technical leverage from existing cache

- **Variety:** the Internet Archive `pub_variety` collection has **3,114
  issues, 1905–1961**, and the project already has page images for part of it.
  The strict regex pass found candidate issues for 70% of the 187 cast-gap
  productions opening 1927–1961, but produced usable rows for only **4 shows /
  5 names**. The bottleneck is table parsing, not source availability.
- A modern vision model or a layout-aware parser on the **already-downloaded
  page images** could recover the cast blocks the regex missed. This is a
  method upgrade, not a new source, and it is the cheapest way to test whether
  the old trade press is worth more than the 5 names already found.
- **Theatre Arts** (`pub_theatre-arts`, 260 issues, 1919–1940-ish) is monthly
  and mostly articles/reviews, not cast tables; low priority.
- **The Billboard** (679 issues) was sampled for 1936 and had no cast blocks;
  low yield.
- **Vaudeville News / New York Star** (Illinois Digital Newspaper Collections,
  286 issues, 1920-04-16–1929-06-08) is a free vaudeville trade paper, niche
  for 1927–1929.
- **The New York Times Theater Reviews 1920–1970** on Internet Archive is
  lending-only (`inlibrary`/`printdisabled`); the print set is useful for
  manual verification, not bulk extraction.
- **Fulton History** is browser-only/406; manual use only, never scrape.

## Novel approaches worth trying

1. **Issue-first matching, not title-first.** For each missing show, compute
   the opening date, pull the issue(s) covering that week, and read every
   review in the issue. Attach a credit only when title, date and theatre all
   agree. This avoids the title-only false positives that killed earlier
   sources.
2. **Column-aware parsing.** The NTTCR `_djvu.xml`/hOCR gives word bounding
   boxes. A dotted cast table can be parsed by x/y position even when the
   plain text order is scrambled. If the text layer is too damaged, crop the
   table from the page image and run a vision model.
3. **Consensus across papers.** One opening is reviewed by several papers in
   the same issue. Extract names independently from each review and keep a
   name when at least two copies agree; this corrects OCR errors without
   guessing.
4. **Review prose as a fallback.** Reviews name the leads and producer in
   prose even when the cast table is missing. Use prose extraction only with
   the same title/date/theatre anchor, and prefer names that already exist in
   the person table.
5. **Advertisements for venue.** Brooklyn Eagle and NYPL papers print
   “Amusements” ads with the theatre and sometimes the cast. These are a good
   tie-breaker for the 152 productions with no Broadway venue and for
   productions whose review omits the house.
6. **Re-OCR Variety with a vision model.** Target the 10 strongest candidate
   issues first, measure cast-row precision against the strict regex, and only
   then decide whether to run the full 3,114-issue set.
7. **Identity resolution after extraction.** Match extracted names to existing
   people by exact name, then by role/character plus production; never create a
   new person from a single review mention. This keeps the duplicate-person
   problem from getting worse.

## Pilot proposal (not started)

**Phase A — NTTCR 1940–1957 (highest yield, lowest risk).**

- Enumerate the 460 items and cache `_djvu.txt` + `_djvu.xml` only.
- Index by issue date; for each of the 73 missing-cast/producer shows, select
  issues within ±7 days of the opening.
- Parse the dotted cast table and the producing/directing/theatre lines.
- Spot-check 20 shows against the page images; record precision per field.
- Expected output: cast, producer, director, theatre, and some designers for a
  substantial share of the 73; not all, because the run is only ~49% of weeks.

**Phase B — pre-1940 sample (20 shows).**

- Sample 20 of the 106 missing-cast 1927–1939 shows across the *Times*,
  *Herald Tribune*, *Evening Post* and Brooklyn *Eagle*.
- Record hit rate, OCR quality, and whether the review prints a full cast table
  or only leads. This decides whether a larger ProQuest/Eagle pass is worth it.

**Phase C — Variety vision re-OCR (10 issues).**

- Pick 10 known candidate issues from the 187 cast-gap productions.
- Run a vision/layout parser on the page images.
- Compare against the strict-regex output (4 shows / 5 names) and measure
  precision/recall.

**Success criteria:** at least 95% precision on sampled names; every attached
credit anchored by title + date + theatre; no title-only matches; no new person
created from an unverified review mention.

## Access, licensing and ethics

- NTTCR items are free to download, but the target is **facts** (names, roles,
  dates, venues), not review prose. Do not commit long review excerpts.
- ProQuest and Newspapers.com are licensed services. Do not scrape, bulk
  export, or bypass their interfaces. Use a library card and the normal search
  UI; save citations, not page dumps.
- NYPL microfilm is accessed through the library. Use Scan & Deliver or an
  onsite visit; do not attempt to bypass access controls.
- Copyright: publications before 1930 are public domain in the US; 1930–1957
  status varies. Facts are not copyrightable, but review text may be. Extract
  the credit facts and link to the source; do not republish the review.
- Match on title + date + theatre, never title alone. Validate every name
  against existing person records before attaching it.

## Open questions for the owner

1. Is a 1940–1957 NTTCR pass worth doing before the 1927–1939 ProQuest/Eagle
   pass? The first is free and automatable; the second needs a library card and
   more manual work.
2. Is there access to an NYPL card or an onsite visit for the Billy Rose
   scrapbooks and ProQuest? That determines whether the 1930s gap is a
   weekend project or a remote-only effort.
3. Is a vision-model re-OCR of Variety acceptable, and is there a local model
   or budget for page images? The pages are already cached, so this is compute
   only.
4. Do we want to store extracted cast facts at all, or only use them to
   validate existing rows? The former fills gaps; the latter avoids new
   provenance burden.

## Links

- NTTCR collection: <https://archive.org/details/pub_national-theatre-critics-reviews>
- NTTCR example issue: <https://archive.org/details/per_national-theatre-critics-reviews_new-york-theatre-critics-reviews_1949-02-14_10_4>
- NYPL newspaper guide: <https://libguides.nypl.org/newspapers>
- NYPL Articles & Databases: <https://www.nypl.org/research/collections/articles-databases>
- NYPL microfilm title/date list: <https://libguides.nypl.org/ld.php?content_id=62456146>
- Brooklyn Newsstand: <https://bklyn.newspapers.com/>
- Chronicling America: <https://www.loc.gov/collections/chronicling-america/>
- Variety collection: <https://archive.org/details/pub_variety>
- Theatre Arts: <https://archive.org/details/pub_theatre-arts>
- Vaudeville News (IDNC): <https://idnc.library.illinois.edu/>
