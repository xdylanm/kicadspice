## 1. Add-row helper

- [x] 1.1 Change `addSource(name)` in `editors.js` to:
  - trim the name and append `{ name, type: "V", nets: ["", "GND"] }`, creating `sources` if needed;
  - return the new index;
  - change nothing for an empty or blank name and return `-1`.

  Verify with Node tests for an append onto an empty study, onto an existing list, and a blank name refused.

## 2. Source table markup

- [x] 2.1 In `app.js`, replace the `div.param.source` cards with a `.stable` source table. It has:
  - a header row (`name | + net | − net | DC | AC | ∠ | `);
  - one wrapper per source (`data-source="<i>"`), holding a grid field line and a stimulus line;
  - the expanded editor below the lines;
  - the "+ source" add row.

  Each input keeps its tooltip, and its `aria-label` becomes "<field> of <name>". Verify with a static test for the header, `data-source`, "+ source", and that neither "+ Add source" nor `class="param source"` appears.
- [x] 2.2 Show the stimulus line only when the source has a `stimulus`, or when it is the focused source (`focusedSource` index, set on `focusin`, cleared on `focusout` outside the wrapper). Reset `focusedSource` in `removeSource`, on study change and after a copy. Verify in the browser that focusing a DC-only source's DC cell shows "DC only", and that tabbing out hides it.
- [x] 2.3 Wire the add row: Enter or blur commits through `addSource(name)`, then focuses the new source's positive net on `nextTick`. Escape clears the row. Verify in the browser by adding `in` and checking it gets `GND` and that focus is in its "+ net".
- [x] 2.4 Mark the expanded source with an accent left bar (`.open`). The editor spans the table's width below the lines. Verify in the browser.
- [x] 2.5 Keep the unknown-AC badge across the AC and ∠ cells (`grid-column: span 2`), and keep the unknown-stimulus badge in place of the picker. Verify with the existing preserved-AC and preserved-stimulus tests, and a static check for the span.

## 3. Styles

- [x] 3.1 Add the `.stable` styles to `app.css`:
  - `--src-cols` grid tracks;
  - header in muted 11–12 px;
  - 12 px inputs;
  - thin row separators;
  - stimulus-line flex layout with the summary ellipsized;
  - the `.open` accent bar;
  - the `warnwrap`/`warn` states on cells.
- [x] 3.2 Remove the `.param`, `.param .row`, `.param .kv`, `.param .src*`, `.config .param …` and `.param.source …` rules. First check with `grep` that no template uses `class="param"`. Keep the `.analysis .src` part of the shared typography rule. Verify with a static test that `app.css` has no `.param` selector.
- [x] 3.3 Check the layout in the browser at 380 px and at 280 px. Use a study with three sources (one with AC `1` ∠ `90`, one with a `PULSE`). Check that the columns line up, no field line wraps, and the light and dark themes match. Take a screenshot.

## 4. Reordering sources

- [x] 4.1 Move the parameter grid's handle drag and arrow-key logic into a shared `createRowDrag(host, opts)` in `editors.js`, and use it from `ParameterGrid`. Verify with a Node test of the arrow-key moves, and that the grid's drag and keyboard tests still pass.
- [x] 4.2 Give each source a `drag_indicator` handle column ("Move source <name>"), with the dimmed source and the drop bar, using `createRowDrag` over `study.sources`. Verify with a static test, and in the browser: a drag, ArrowUp keeping focus on the handle, and the parameter grid still reordering.

## 5. Focused cell

- [x] 5.1 Mark the focused input or picker in the probe tables, parameter grid and source table with an accent border (2 px via an inset shadow) and a faint accent tint inside the cell, no outer ring; keep warning backgrounds. Verify with a static test, and in the browser that a focused source name between two stimulus lines overlaps neither.

## 6. Tests and docs

- [x] 6.1 Update the existing `tests/test_web.py` checks that match the old source markup or captions. Run the full suite with ngspice 47 (`NGSPICE_EXE=… .venv/bin/python -m pytest -q`) and confirm it passes.
- [x] 6.2 Update the sources part of `docs/usage.md` to cover the table, the stimulus line, the "DC only" line on focus and the "+ source" row.
- [x] 6.3 Run `openspec validate compact-sources --strict` and confirm it is valid.
