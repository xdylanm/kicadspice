## 1. CLI: the `enabled` flag

- [x] 1.1 In `sweep.py`, have `_axis_problem` reject a non-boolean `enabled` with a message saying it must be true or false. Make column-name clash checks include disabled axes. Verify with `tests/test_sweep.py` tests for `"enabled": "no"`, a disabled axis with `"step": 0`, and a clash between an enabled and a disabled axis.
- [x] 1.2 Add `active_axes(sweep)`. Use it for point counting, targets, expansion, the sidecar columns and point values, and the summaries, while the sidecar's `sweep` still records every axis. Verify with a test for the "Disabled axis left out" scenario: 2 points, `b` at its nominal value, and no `b` column in the Parquet table or sidecar values.
- [x] 1.3 In `cli.py`, base `_check_point_limit` and stem planning on the enabled axes, and run a study with no enabled axis through the unswept path. Verify with tests: an enabled 11-point axis plus a disabled 11-point axis runs without `--force-sweep`, and an all-disabled sweep run with `--sweep` writes the same files as the study without `sweep`.
- [x] 1.4 Document `enabled` in the "Parameter Sweeps" section of `docs/usage.md`, with an example. Verify that the documented-examples test in `tests/test_sweep.py` still parses and validates every example.

## 2. Sweep helpers in the browser

- [x] 2.1 Add the sweep math (SPICE number parsing, `axisLength` and `axisValues` for `step`, `num` lin/log and `values`, and `%.12g`-style formatting) to a new `web/static/sweep.js`. Verify with a pytest that runs one shared list of axes, including a negative step, a `stop` overshot within the tolerance, a log range, and `1Meg` against `1m`, through both `sweep.axis_values` and the JS functions under Node, and requires identical values.
- [x] 2.2 Add the line/target key helpers (`lineKey`, `targetKey`, `targetForLine`), `axisOfLine`, `unlinkedTargets` and the column-name clash check (other columns in any axis, `point`, `time`, `frequency`, probe columns). Verify with Node-run tests covering each row of the key table in design.md, a param named `value` not matching the `value` field, and each kind of clash.
- [x] 2.3 Add the sweep edit operations:
  - assign a line to a new or existing axis, or set it to fixed (adding a target turns a range into a list and fills the new column with the nominal value; dropping to one target makes a flat list; an empty axis is removed);
  - mode changes between `lin`, `log`, `step` and `list`;
  - list item edits (a plain decimal number is saved as a number, anything else as text);
  - enable or disable (`enabled` is written only as `false`);
  - reorder and remove axes;
  - `retarget` and `untarget`.

  Verify with Node-run tests for the "Sweep axis assignment" and "Sweep section" scenarios that change data: new axis, settings of one entry on different axes, back to fixed, range written out as a list, zipping turning a range into a table, unedited values keeping their type, and disabling an axis.

## 3. Parameter grid axis column

- [x] 3.1 Add the axis cell to `ParameterGrid`: it shows the axis number (dimmed for a disabled axis), with an empty cell on the "+ param" line and the add row. Clicking it opens a keyboard-operable menu of the axes (each with its column names), "New axis" and "Fixed". When a line goes onto an axis with an empty value, fill it from the netlist information. Verify in the browser on the `attenuverters` sweep config: `wiper_vin` shows `1` and `2` in the right cells, and putting `Rnb1` on a new axis fills `100k`.
- [x] 3.2 Call `retarget` or `untarget` from the five grid paths that change a line's key: committing a target, renaming a setting, changing the kind, removing a setting, and removing an entry. Verify with Node-run tests, one per path, that the sweep target follows the line or leaves its axis. Also verify that copying parameters from another study leaves the sweep unchanged.
- [x] 3.3 Highlight a swept line with an empty value as missing a setting. Block the save with an error that names the entry and setting and says a swept setting needs a nominal value. Verify with a Node-run test of the save check, and in the browser by clearing a swept value and saving.

## 4. Sweep section

- [x] 4.1 Add the `SweepEditor` component and the Sweep `ConfigSection` between Parameters and Test harness sources for `op`, `tran` and `ac` studies, with the empty-state hint and collapse remembered like the other sections. Verify in the browser that the section order matches the "Config panel sections" scenarios, and that collapsing Sweep persists across a reload.
- [x] 4.2 Build the axis block:
  - a drag handle (reusing `createRowDrag`) and keyboard reordering;
  - the enabled checkbox, the axis number, and dimming;
  - the mode picker and range inputs;
  - a values table for list and zipped axes, with "+ value" / "+ point" rows, a remove button per row, and collapsing above 4 rows;
  - column name inputs with generated-name placeholders and clash highlighting;
  - the per-axis point count and the remove-axis button.

  Verify in the browser on `attenuverters_sweep.json`: `wiper_vin` shows `list` then `list`, and `all_wiper_vin` shows its zipped tables. Disable, re-enable, reorder and remove an axis and check the saved JSON after each.
- [x] 4.3 Show unlinked targets with the warning tooltip and an "Add parameter" action that adds a matching line, filled from the netlist. Verify with a web test that loading a hand-written sweep with no `parameters` causes no unsaved edit, and in the browser that "Add parameter" on `R5` adds `E R5 [value]` with axis cell `1`.
- [x] 4.4 Add the section summary: `(none)`, `off`, `<n> points` / `1 point`, `<n1> × <n2> = <N> points`, and `?` for an axis whose count can't be worked out, with the warning style and tooltip above 100 points. Verify with Node-run tests of the summary function for each form, and in the browser that 11 × 11 shows the warning.

## 5. Round trip and docs

- [x] 5.1 Add web tests that save a config whose sweep was edited in the UI (a new axis, a disabled axis, a zipped axis, a target `name`) and check that `kicadspice run` accepts the saved file. Also check that the server's sweep validation message comes back for an invalid range. Verify that the full test suite passes with `NGSPICE_EXE` pointing at ngspice 47.
- [x] 5.2 Add a short "Editing sweeps in the UI" part to `docs/usage.md`: the axis column, the Sweep section, and the rule that a swept setting needs a parameter line. Verify that the docs build or lint step, if any, passes, and that the examples match the UI's saved JSON.

## 6. Layout revisions from review

- [x] 6.1 Fold each axis to one header row (name, summary such as `lin: 100m..2 7pts`, fold, delete) with the mode and range or list on a second row when open; start folded on load and open for a new axis; drop the per-axis point count. Verify with Node tests of `axisSummary` and in the browser.
- [x] 6.2 Edit a one-target list as one comma-separated input, keeping unchanged items' saved type. Verify with a Node test of `setListText`.
- [x] 6.3 Highlight a committed range input that can't be used (a `num` that isn't a whole number of at least 2, a non-numeric start, stop or step), and show numbers smaller than 1e-2 in scientific notation. Verify with Node tests of `rangeFieldBad` and `displayValue`.
- [x] 6.4 Draw the fixed axis cell with a solid grey border and light grey fill. Verify in the browser.
- [x] 6.5 Match the mode picker's height to the inputs, stretch the range inputs to end where the list input does, and mark focus inside the field as the dense tables do. Verify in the browser.
