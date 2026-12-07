# Cast duplicate cleanup

Date: 2026-12-07
Base commit: `02036b87c`
Script: `scripts/audit_cast_duplicates.py`
Core module: `src/broadway_charts/cast_dedupe.py`
Tests: `tests/test_cast_dedupe.py`
Unresolved list: `reports/cast_duplicates_unresolved.json`

The default is a dry run. The cleanup only writes with `--apply`, and only for
groups whose roles are backed by the per-production Playbill credits cache.

```bash
PYTHONPATH=src python3 scripts/audit_cast_duplicates.py
PYTHONPATH=src python3 scripts/audit_cast_duplicates.py --apply
```

## Evidence used

- `data/cache/playbill_credits/<show-id>.json.gz` — `cast[].name` and
  `cast[].roles`; the strongest role evidence and the only source used for
  deletion decisions.
- `data/cache/official_sites/playbill/<show-id>.html.gz` — joined for
  reporting; not used to invent roles.
- Production `id` and front-matter `sources` — used to select the cache.
- No awards, box office, plot, venue or other field was edited.

Names are joined after stripping accents, punctuation and spacing, so
`J.D. Goldblatt`, `JD Goldblatt` and `J D Goldblatt` match. Roles are compared
after case/punctuation/whitespace normalisation, leading articles, bracketed
variants, and splitting combined labels on `;`, `/`, `&`, `and` and commas. A
combined label is treated as covering its parts; it is never split into
invented rows.

## Before / after

| Measure | Before | After |
| --- | ---: | ---: |
| Productions scanned | 7,360 | 7,360 |
| Cast rows | 172,937 | 155,728 |
| Productions with duplicate groups | 2,518 | 268 |
| Duplicate groups | 17,519 | 519 |

**17,209 duplicate cast rows were removed from 2,418 productions.** That is
9.95% of the original cast rows. The audit estimated 18,486 extra rows; the
remaining difference is mostly the 518 groups left unresolved below plus
groups the audit's broader normalisation counted differently.

Duplicate groups before cleanup (a group can sit in more than one category):

| Category | Groups | Productions |
| --- | ---: | ---: |
| Exact normalised duplicate | 503 | 233 |
| Generic + specific | 6,726 | 1,424 |
| Alias / containment | 10,424 | 1,861 |

After cleanup, 519 groups remain in 268 productions: 518 are unresolved for
lack of decisive source evidence and 1 is a legitimate multi-role group kept
as-is. A further 2,754 same-person multi-row groups were never classified as
duplicates (distinct roles, typo variants, or ensemble labels we cannot prove
are duplicates), so they were not touched.

## Decisions applied

- **Exact duplicate** — keep one row when Playbill confirms the role.
- **Generic + specific** — drop `Unnamed role`, `Singer and Dancer`,
  `Ensemble/Other Roles`, etc. only when Playbill also names the specific role.
- **Containment / alias** — when a fragment (`Dot`) and a fuller source-backed
  label (`Dot, his mistress (Act I)`) describe the same person, keep the fuller
  row. When Playbill lists several roles and the file has one combined row that
  covers all of them, keep the one combined row instead of several overlapping
  fragments.
- **Legitimate multi-role** — if Playbill lists two distinct roles and the file
  has an exact row for each, both rows stay.
- **No guessing** — no cache, a performer absent from the Playbill cast, or a
  Playbill performer with no roles leaves the group unresolved.

## Examples

`data/shows/1984/sunday-in-the-park-with-george-1984.md` (46 → 25 cast rows)

Bernadette Peters (person 9560):

- kept `Dot, his mistress (Act I); Marie, his grandmother (Act II)`
- removed `Dot` and `Unnamed role`
- Playbill roles: `Dot, his mistress (Act I)`; `Marie, his grandmother (Act II)`

`data/shows/1971/follies-1971.md` (64 → 60 cast rows)

Graciela Daniele:

- kept `Singer and Dancer; Young Vanessa`
- removed `Young Vanessa`
- Playbill roles: `Singer and Dancer`; `Young Vanessa`

`data/shows/1971/on-the-town-1971.md` (57 → 45 cast rows)

Carol Petri:

- kept `Dance Ensemble; Flossie`
- removed `Dance Ensemble`
- Playbill roles: `Dance Ensemble`; `Flossie`

Largest cleanups were ensemble-heavy productions:

| Production | Before | After | Rows removed |
| --- | ---: | ---: | ---: |
| Ziegfeld Follies of 1931 | 211 | 133 | 78 |
| Howdy, Mr. Ice (1948) | 151 | 81 | 70 |
| Laffing Room Only (1944) | 141 | 83 | 58 |
| Bless You All (1950) | 118 | 61 | 57 |
| Life Begins at 8:40 (1934) | 138 | 81 | 57 |

## Unresolved remainder (518 groups)

| Reason | Groups |
| --- | ---: |
| Playbill records the performer but not their role | 305 |
| Playbill roles exist, but a specific/fragment row is not safely removable | 200 |
| Performer not found in the Playbill cast | 10 |
| Generic row cannot be dropped without a specific source-backed row | 3 |

The 305 “performer but no role” cases are mostly generic+specific pairs where
Playbill lists the performer as company/ensemble without naming the role. The
specific row may well be right, but without a source-backed role there is no
non-guessing basis for deleting the generic row. These stay in the corpus and
are reported by the script, not silently removed.

## Verification

- Second dry run after application: **0 changed productions, 0 rows removed**
  (idempotent).
- All 2,418 changed files parse as YAML and pass
  `schema/show.schema.json` via `broadway_charts.monthly.validate_front_matter`.
- Every changed file's body `## Cast` table was regenerated from the cleaned
  front matter; verification found 0 missing or stale body rows.
- Only cast rows and the body cast table changed. Git diff for the data:
  2,418 files, 0 insertions, 137,672 deletions (17,209 cast items × 7 lines,
  plus removed body-table lines).
- Full test suite: 210 passed (195 existing + 15 new).
