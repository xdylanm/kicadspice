## Why

A one-target sweep axis in `list` mode is edited as one comma-separated text field, and committing it splits the text on every comma. An expression item that itself holds a comma, such as `{max(n,m)*1k}`, is cut apart: `1k, {max(n,m)*1k}, 4k` is saved as four broken items instead of three (issue #88).

## What Changes

- The sweep list input splits its text only on commas outside `{…}` and outside `(…)`; commas nested inside an expression stay part of the item. The text the input shows (items joined with `, `) reads back as the same items.
- The family plot's short-value display, which splits a zipped value (`1k, 1n`) into its parts to round plain decimals, uses the same nesting-aware split, so a plain number inside an expression's argument list is no longer rounded on its own. This brings it in line with the existing "Short values" requirement (other values shown as they are); no spec change.
- No change to the config format, the Python sweep expansion (it reads `values` as a JSON list and never splits text), the zipped axis table (one input per cell) or the folded summary (display only).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "Sweep section" — the comma-separated list input keeps commas inside `{…}` and `(…)` within one item.

## Impact

- `src/kicadspice/web/static/sweep.js`: a nesting-aware comma split, used by `setListText`.
- `src/kicadspice/web/static/family.js`: `shortValue` uses the same split.
- Tests in `tests/test_web_sweep.py` and `tests/test_web_family.py`.
