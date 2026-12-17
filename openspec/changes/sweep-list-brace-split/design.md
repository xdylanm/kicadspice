## Context

`setListText` (sweep.js) reads the list input with `split(",")`; `listText` writes it with `join(", ")`. `shortValue` (family.js) splits a zipped point value on `", "`, rounds plain-decimal parts and rejoins. Both cut through expressions. The Python side never re-splits list text: `values` is a JSON list end to end.

## Goals / Non-Goals

**Goals:** split comma-separated sweep text only at top-level commas; keep `listText`/`setListText` round-tripping.

**Non-Goals:** quoting or escaping in list text; validating brace balance (an unbalanced item is saved as typed and the existing validation reports it); the PWL data parser in stimulus.js (numeric CSV, its own format).

## Decisions

- **One exported helper, `splitTopLevel(text)` in sweep.js**, returning the raw parts between commas at nesting depth 0. `{`/`(` raise the depth and `}`/`)` lower it (never below 0, so a stray closer cannot hide later commas). Brackets are counted as one depth rather than matched per kind: simpler, and a mismatch is an invalid item anyway. family.js already imports from sweep.js, so it reuses the helper rather than duplicating it.
- **Parentheses count outside braces too.** A bare `max(1,2)` is not a valid SPICE number, but keeping it as one item gives the user one clearly bad item to fix instead of two confusing fragments.
- **`shortValue` keeps each part's leading whitespace** and rejoins with `,`, so ordinary zipped values (`1k, 1n`) display exactly as before.

## Risks / Trade-offs

- [An unclosed `{` swallows the rest of the line into one item] → the item fails validation and is highlighted, and the text is still all there to fix.
