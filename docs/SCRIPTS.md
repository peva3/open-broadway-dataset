# Scripts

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
