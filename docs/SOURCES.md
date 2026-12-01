# Sources

Every dataset used here, what it covers, and what its licence actually permits.
A source is only listed as usable once its terms have been read, not assumed.

## In use

### Open Broadway Data — database-use export

- **What:** 13,825 productions (1732–2020), 112,669 people, 3,004 role types,
  438 theatres, 321,731 person–production–role credits.
- **Where:** `https://github.com/Open-Broadway-Data/static-website`
  (`assets/data/all_open_broadway_data_database_use.zip`, pinned by SHA-256).
- **Origin:** the export is IBDB-derived (Internet Broadway Database).
- **Licence:** **none stated.** The repository has no licence file and the data
  page states no terms. This means we have no grant to redistribute it.
- **Use here:** seed only. It populates ids, dates, houses, performances and
  credits. It does **not** get published as the project's open dataset until the
  licensing question is resolved (TODO Phase 1).
- **Quality notes:** tryout venues are sometimes recorded as the Broadway house
  (*Show Boat* 1927 → National Theatre, Washington DC, instead of the Ziegfeld);
  understudies/swings are essentially absent; orchestra credits cover ~6% of
  productions; duplicate person records exist for individual actors.

### Wikipedia / Wikidata

- **What:** plot summaries, production history, infobox dates, awards, aliases.
- **Licence:** CC BY-SA 4.0 (Wikipedia text), CC0 (Wikidata statements).
- **Use here:** planned primary enrichment source (Phase 4). Text must carry
  attribution and share-alike notice; structured facts from Wikidata are CC0.
- **Access:** `en.wikipedia.org/w/api.php` and `query.wikidata.org/sparql` are
  reachable from the build environment.

### Broadway League / Playbill weekly grosses

- **What:** weekly gross, potential gross, attendance, capacity %, average and
  top ticket price, from June 1985 onward.
- **Licence:** reported figures are factual; the *compilations* are published by
  the League/Playbill and their terms vary. Review before redistribution.
- **Use here:** Phase 5. Pre-1985 productions are marked "no reported grosses".

## Evaluated and rejected

| Source | Why not |
| --- | --- |
| IBDB direct scrape | Cloudflare returns 403 for `ibdb.com` and `m.ibdb.com`, with or without a browser UA. Respect the block; do not work around it. |
| Kaggle "Broadway Datasets" | Requires an account/API token; mostly Tony winners and weekly grosses already covered elsewhere. |
| Kaggle "Broadway Shows data" | Playbill-scraped grosses 1985–2022, licence "Unknown"; Playbill asks that content not be used to train models. |
| Apify Playbill scraper | Paid third-party service. Out of scope (Section 36.4). |
| `yuxinlg/musical_database_ibdb` | Scraper code only; explicitly ships no data and requires the same IBDB access that is blocked. |
| CORGIS `broadway.csv` | Weekly grosses from 1990 only; usable as a cross-check, not a backbone. |

## Rules for adding a source

1. Read the terms; record the licence and the attribution string in this file.
2. Pin the exact URL and a SHA-256 in `scripts/fetch_sources.py`.
3. Never commit the raw extract; commit the fetch script and this note.
4. If the licence is unclear, the source can inform a file but cannot be the
   published dataset.
