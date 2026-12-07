# Scripts

## Monthly maintenance

Two local, repeatable jobs keep the corpus current between full rebuilds. Both
are **dry-run by default**: they stage proposed Markdown under
`data/cache/monthly/stage/` and write nothing to `data/shows/` until `--apply`
is passed. `data/cache/` is gitignored, so staged files cannot be committed by
accident. The scripts never publish the site, never push to git and do not use
GitHub Actions.

```bash
# Discover productions that opened since the last successful run (or 45 days).
PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py --limit 20

# Same, as a deterministic JSON report; run it twice and diff the output.
PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py --json > /tmp/discover.json

# Refresh open-ended, future-closing and recently opened records.
PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --limit 25

# Apply a reviewed batch. Discovery only creates new paths; backfill backs up
# each file under data/cache/monthly/backup/<date>/ before writing it.
PYTHONPATH=src .venv/bin/python scripts/monthly_discover.py --since 2026-10-01 --apply
PYTHONPATH=src .venv/bin/python scripts/monthly_backfill.py --show galileo --apply
```

The shared implementation lives in `src/broadway_charts/monthly.py`; the two
scripts are thin argument wrappers. Tests are in `tests/test_monthly.py` and use
fixtures only — they never touch the network.

### Flags

| Flag | Discovery | Backfill | Meaning |
| --- | :---: | :---: | --- |
| `--since YYYY-MM-DD` | ✓ |  | Discovery cutoff. Default: last successful run, else 45 days before `--today`. |
| `--today YYYY-MM-DD` | ✓ | ✓ | Override the clock for reproducible runs. |
| `--limit N` | ✓ | ✓ | Process at most N candidates/targets. |
| `--show FRAGMENT` | ✓ | ✓ | Restrict to matching id, title, slug or theatre fragment. |
| `--shows DIR` | ✓ | ✓ | Canonical corpus (default `data/shows`). |
| `--cache DIR` | ✓ | ✓ | Cache root (default `data/cache`). |
| `--data DIR` | ✓ | ✓ | Seed CSV directory used for existing person ids/theatres. |
| `--schema FILE` | ✓ | ✓ | Schema v4 contract (default `schema/show.schema.json`). |
| `--workers N` | ✓ | ✓ | Parallelism for bounded network prefetch with `--fetch`. |
| `--fetch` | ✓ | ✓ | Allow network access for missing Playbill credits (and, for discovery, Wikipedia). Off by default. |
| `--apply` | ✓ | ✓ | Write the staged changes. Without it the command is a dry run. |
| `--json` | ✓ | ✓ | Print a deterministic JSON report (no timestamps). |
| `--report FILE` | ✓ | ✓ | Also write the JSON report to a file. |
| `--state FILE` / `--no-state` | ✓ | ✓ | Read/write or ignore the last-success state file. |
| `--stage-dir DIR` / `--backup-dir DIR` | ✓ | ✓ | Override staging/backup locations. |
| `--recent-days N` / `--horizon-days N` |  | ✓ | Expand backfill to recently opened or recently closed records. |

### Safety model

- **Matching** uses title + opening date/year + theatre. A title alone is never
  enough. `find_existing_production` requires a date or theatre agreement; a
  same-title/same-year record at another house is reported as ambiguous and is
  not overwritten or duplicated.
- **Revivals** are matched by their own Playbill id, uri and credit cache. A new
  `Hair` cannot inherit the 1990 production's cast. New `pbp-`/`ibdbp-` ids are
  created only by the existing `playbill_shows.fill`/`ibdb_wayback.fill`
  helpers, so existing numeric person ids are reused when a name resolves.
- **Discovery is anchored.** A new record is only generated when a Playbill
  production entry supplies an opening date and theatre. A box-office-only run
  is reported as `no-playbill-anchor` instead of being turned into a record with
  guessed dates.
- **Nothing is overwritten.** Discovery aborts a candidate whose target file
  already exists. Backfill never shortens a closing date, never replaces an
  existing weekly gross, never deletes a credit, and never rewrites a source
  entry unless the official-site registry is demonstrably newer.
- **Validation.** Every new or changed record is parsed back with `yaml`, checked
  against the schema v4 contract (a small built-in draft-2020-12 subset), and
  round-tripped through the renderer's YAML serializer before it can be staged.
- **Idempotency.** A second run with unchanged caches produces no changes and
  the same JSON report. The state file is written only on a successful
  `--apply`; `--no-state` leaves it untouched.

### Source coverage and limitations

- Discovery reads `data/cache/playbill_shows/entries.json`, the Playbill weekly
  gross cache, `data/cache/playbill_credits`, `data/cache/wikipedia/index.json`
  and `data/cache/official_sites/registry.json`. It does not refresh those
  caches itself. Refresh them with the existing commands before a monthly run:
  `python -m broadway_charts boxoffice`, `python -m broadway_charts vault`,
  `python -m broadway_charts enrich` and
  `python scripts/fetch_official_sites.py`.
- With `--fetch`, only missing Playbill credit lists/synopses and Wikipedia
  matches for discovery are fetched. The existing helpers provide retries,
  timeouts and on-disk caching. Official websites and box-office weeks stay
  cache-only; use their dedicated scripts to refresh them.
- Backfill updates a conservative subset: missing opening/preview/closing dates,
  missing performance/preview counts, new weekly box-office rows, new cast,
  understudy, replacement, creative, producer, crew and orchestra credits, and
  a missing official-site source. It does not recompute awards, plot text,
  source material, adaptations, recordings, or historical credits it cannot
  attribute to the matched Playbill entry.
- A record that already has a future closing date is not shortened; a record
  with a manual official-site URL is not replaced by an older registry row.
  These cases are surfaced as unchanged rather than silently "corrected".
- The schema validator is intentionally a local subset of JSON Schema. It checks
  the keywords used by `schema/show.schema.json` and is covered by the test
  suite; it is not a general-purpose validator.
- These scripts are maintenance tools, not a full rebuild. If source schemas or
  the seed change materially, run the documented full pipeline instead.

## Play texts

Full-length scripts for public-domain productions live beside the dataset but
never inside the show file: a play can run to 200 KB of OCR text, while the
markdown record is mostly structured credits.

## Layout

```
data/scripts/manifest.json          # what has been approved for download
data/scripts/1927/the-plough-and-the-stars-1927.md
data/scripts/1928/the-front-page-1928.md
data/scripts/1926/the-desert-song-1926.md
data/scripts/<year>/<slug>.pdf      # when only a scan (sheet music, plates) is usable
```

The path is derived from the show's `opening` year and `slug`, so
`data/shows/1927/the-plough-and-the-stars-1927.md` and
`data/scripts/1927/the-plough-and-the-stars-1927.md` are siblings by name.

Each markdown script starts with front matter naming the show, the Internet
Archive identifier, the edition year, and `public_domain: true`. The body is the
raw OCR text, not corrected against page images, and says so at the top.

## Copyright gate

A US work published in 1930 or earlier is public domain (95 years: 1930 + 95 =
2025, freely distributable from 2026). `script_text.check_public_domain` refuses
any edition later than 1930, and `save` calls it before writing. The gate is on
the **edition year**, not the production's opening year: a 1928 play reprinted
in 1965 is not public domain.

PDFs are stored only when the scan is the artefact itself (sheet music, plates,
typescript facsimile). Text-only sources are normalised into markdown so the
scripts are grep-able and diff-able.

## Finding copies

Internet Archive metadata search is the working route:

```
title:("The Front Page") AND mediatype:texts
```

then confirm three things before adding an entry:

1. the metadata `date`/`year` is 1930 or earlier;
2. the item's djvu text contains repeated act/scene headings
   (`script_text.looks_like_script`), so we are not storing a novel, a program
   or a review collection;
3. the title and credited author match the production, not a same-title film,
   song or neighbourhood.

Measured on a 15-title sample of the 1927–1930 corpus: 3 titles produced a
usable public-domain text (20%), 6 produced only post-1930 editions or
lending-library scans, and 6 produced nothing relevant (same-title novels,
sheet-music selections, a theatre program, a film screenplay). Scaling the same
procedure across the 1,046 productions that opened 1927–1930 would be expected
to yield in the low hundreds of scripts; each needs the three checks above, so
this is a curated batch job, not a blind crawl.

`data/scripts/manifest.json` is the review list: every stored script has an entry
naming the identifier and edition year, so the corpus can be rebuilt with

```
PYTHONPATH=src .venv/bin/python scripts/fetch_scripts.py
```

## Sources considered

| Source | Status |
| --- | --- |
| Internet Archive texts | Working route; PD editions downloadable as `_djvu.txt` or PDF. |
| Project Gutenberg | Not yet sampled; catalogue skews to literary drama and is thin on Broadway commercial plays. |
| Wikisource | Thin coverage of 20th-century commercial theatre. |
| HathiTrust | Full-text search returns HTTP 403 without institutional access; no downloads. |
| Google Books | API quota exhausted (HTTP 429 without a key). |
| Playbill / IBDB | Credits only; no script text. |
