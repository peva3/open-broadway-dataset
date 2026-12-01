# Design direction

The product is an interactive infographic, not a generic database table with a
theme. Data density is the point, but every chart must remain readable and every
number must be traceable to a source.

## Principles

1. **Editorial, not dashboard.** Warm paper, ink, one accent. Typography and
   rules carry hierarchy; cards, shadows and gradients do not.
2. **One story per page.** A show page answers: what opened, who was in it, what
   it won, how it sold, and what is still unknown.
3. **Charts are evidence.** Every chart has a title, unit, date range, source and
   an accessible table fallback. No chart without a data range.
4. **Gaps are visible.** Missing data is labeled, never smoothed over or filled
   with zero.
5. **Edits are part of reading.** Propose-an-edit is available from the same
   field it changes, but never overwrites without review.

## Tokens

| Token | Value | Use |
| --- | --- | --- |
| `--canvas` | `#f6f1e6` | Page background |
| `--ink` | `#17130f` | Primary text |
| `--muted` | `#6b6156` | Secondary text |
| `--accent` | `#a4262c` | Wins, selected marks, links |
| `--rule` | `#d9cfbf` | Dividers and table rules |

Type: serif display for titles and numbers, sans for interface and body.
Spacing follows a 4px base; page width caps at 1024px until charts need more.

## Page structure

- **Show:** identity header → run facts → plot/summary → cast → replacements →
  understudies → creative/producers/crew/orchestra → Tony timeline → weekly box
  office → sources → gaps → revision history.
- **Person:** identity header → vertical career timeline (year, show, role,
  award markers) → filters for category and decade.
- **Venue:** address/capacity → productions in date order → occupancy history.

## Accessibility

WCAG 2.2 AA. Never encode meaning by color alone; pair accent color with text or
shape. Charts expose a table view and respect reduced motion. Keyboard order
follows reading order. Focus rings are always visible.
