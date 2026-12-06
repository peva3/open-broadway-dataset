# Contributing

The corpus is a flat-file dataset. A useful contribution is a sourced
correction, not a rewrite.

## Ways to contribute

- **No GitHub experience:** use the [evidence submission page](https://peva3.github.io/open-broadway-dataset/submit.html).
  Fill in the production, the correction and the source, then open a
  pre-written GitHub issue. The form keeps a draft while you create a free
  account.
- **Small correction:** open an issue from the same page. You do not need to
  edit YAML or run anything locally.
- **Ready to edit the record:** follow the pull-request steps below, or use the
  pencil button on the Markdown file in GitHub's web editor.

- Keep changes small and focused: one production per commit where practical.
- Run `python3 -m pytest` before committing, and `ruff check .` if installed.
- Write commit messages that say what changed and why.
- Data fixes: cite the source in the file's `## Sources` section and in
  front-matter `sources:` where the renderer supports it.
- Never invent a value to fill a gap. Add it to `## Data gaps` instead.
- Do not edit generated files by hand and then regenerate over them; change the
  parser or source data, then run the generator.

## Adding or changing a source

1. Read the source's terms and add a row to [docs/SOURCES.md](docs/SOURCES.md).
2. Pin the URL and SHA-256 in `scripts/fetch_sources.py`.
3. Keep raw extracts out of git (`data/raw/` is ignored).
4. Prefer facts (names, dates, venues, credits) over copied prose. Record the
   citation, not the article text.


## What to send with a correction

1. The production title, opening date and theatre. A title alone is often
   ambiguous across revivals.
2. The field that is wrong or missing, and the corrected value.
3. A source that someone else can check: publication, date, page or URL, or an
   archive collection and call number.
4. A short quotation or description of the relevant entry. Do not paste a whole
   review or a full scan.
5. Whether you can provide a scan or photograph if a maintainer asks.

Never invent a value to fill a gap. If the evidence is incomplete, say what is
missing; a documented gap is better than an unsourced guess.
