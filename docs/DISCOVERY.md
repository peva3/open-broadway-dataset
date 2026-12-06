# Discovery, search and AI access

The dataset has one canonical home and several machine-readable surfaces. Keep
them aligned when counts or scope change.

## Canonical identity

- Name: **Open Broadway Dataset**
- Short names: Open Broadway, Open Broadway DB, OPDB
- Site: <https://peva3.github.io/open-broadway-dataset/>
- Repository: <https://github.com/peva3/open-broadway-dataset>
- Scope: Broadway productions in New York opening on or after 1927-12-27.

Use the full name in titles, descriptions, citations and repository metadata.
Do not describe the dataset as a current-season listings service or as a
complete replacement for IBDB.

## Web surfaces

| Surface | Purpose |
| --- | --- |
| `/index.html` | Production search and the canonical dataset landing page |
| `/shows/<slug>.html` | One page per production, with full credits |
| `/people.html` | People search; credits load from `/data/people/` shards |
| `/venues.html` | Theatre index and one page per venue |
| `/coverage.html` | Measured coverage and gaps by decade and year |
| `/about.html` | Scope, data model, sources, citation and FAQ |
| `/submit.html` | Guided evidence submission |

The generator adds `WebSite` and `Organization` JSON-LD to every page. The home
page and About page carry `Dataset` JSON-LD; About also carries `FAQPage`.
Production pages carry `TheaterEvent` with cast, director, venue, dates,
`sameAs` Wikipedia and a `BreadcrumbList`. Venue pages carry `CollectionPage`,
`ItemList` and breadcrumbs.

## Machine-readable files

| File | Purpose |
| --- | --- |
| `/llms.txt` | Concise LLM index with the canonical facts and links |
| `/llms-full.txt` | Extended context: schema, counts, caveats and citation |
| `/data/dataset.jsonld` | schema.org `Dataset` record |
| `/data/shows.json` | Production summary index |
| `/data/people.json` | People summary index |
| `/data/stats.json` | Totals, coverage, sources |
| `/sitemap.xml` | Every HTML page and discovery file |
| `/robots.txt` | Crawl policy and AI content signals |

`llms.txt` is the primary AI entry point. It should always name the dataset,
state the date range and counts, link the canonical repository and explain that
a missing credit is unknown, not zero.

## Crawl policy

Search and retrieval crawlers are allowed. Training-only crawlers are
disallowed because the corpus mixes public-domain facts, CC BY-SA Wikipedia
text and source material with different terms. `Content-Signal` states
`search=yes, ai-input=yes, ai-train=no`. Revisit this only after the data
licence position changes.

## Social and citation metadata

- Open Graph and Twitter cards point to `/assets/social-card.png`.
- `CITATION.cff` provides a dataset citation for reference managers.
- The repository's GitHub social preview must be uploaded manually under
  **Settings → Social preview** using `scripts/site_assets/social-card.png`.
  GitHub exposes no API for that setting.
- README uses the full dataset name and links the live site, LLM files and JSON
  indexes near the top.

## Publishing checklist

1. `python3 scripts/build_site.py --out site`
2. `scripts/publish_site.sh`
3. `python3 scripts/ping_indexnow.py`
4. Check the live `/llms.txt`, `/data/dataset.jsonld`, `/sitemap.xml` and a
   production page.
5. Update counts in `README.md`, root `llms.txt` and `CITATION.cff` when the
   corpus changes materially.
