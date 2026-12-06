# Contributing

The corpus is a flat-file dataset. A useful contribution is a sourced
correction, not a rewrite.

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
