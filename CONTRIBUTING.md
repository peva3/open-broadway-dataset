# Contributing

See [AGENTS.md](AGENTS.md) Sections 33–36 for PR standards.

- PRs under 800 lines, one logical change.
- Run before committing: `python3 -m pytest` and `ruff check .` (if installed).
- Human-sounding, WHY-focused commit messages (Section 15).
- Data fixes: change one production file per commit where practical, and cite
  the source in the file's `## Sources` section.
- Never invent a value to fill a gap. Add it to `## Data gaps` instead.

## Adding or changing a source

1. Read the source's terms and add a row to [docs/SOURCES.md](docs/SOURCES.md).
2. Pin the URL and SHA-256 in `scripts/fetch_sources.py`.
3. Keep raw extracts out of git (`data/raw/` is ignored).
