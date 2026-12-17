## 1. Config schema and CLI (Python)

- [x] 1.1 In `src/kicadspice/sweep.py`, accept an optional `label` on every target form (`_target_problem`, and the target-forms message). Reject a `label` that is not a string, is blank after trimming, or contains `\n` or `\r`, with a diagnostic saying `label` must be a non-empty single-line string. Labels must not count towards column-name clashes. Verify with new `tests/test_sweep.py` cases: parametrize `test_invalid_sweep_rejected` with `"   "`, `5` and `"a\nb"`, and add a valid case with two targets sharing a label and one labelled `time`.
- [x] 1.2 Add `display_name(target)` (`label.strip()` else `column_name(target)`) next to `column_name`. Verify with a unit test that covers a label with surrounding spaces, no label, and a label together with `name`.
- [x] 1.3 Make the sidecar's `columns` entries `{"name", "label"?, "target"}`, with `target` dropping both `name` and `label`. Leave the Parquet, CSV and `points[].values` keys unchanged. Verify with a `fake_points` run test: the columns stay `__RV1.position`, there is no `Wiper` column, and the sidecar entry matches the spec scenario.
- [x] 1.4 In `render_sweep_text`, show display names in the point lines (`<display>=<value>`). Pass `_op_table` a display header and a separate column key. Leave `--json` `values` keyed by column. Verify by extending `test_one_target_op_sweep_prints_table` and `test_multi_target_sweep_lists_points` with labelled variants, plus a `--json` assertion that the keys are column names.
- [x] 1.5 Confirm that `kicadspice run --sweep` and the web server's `validate_config` accept a labelled config end to end, and that `test_example_configs_are_valid` and `test_documented_sweep_examples_are_valid` still pass. Run `pytest tests/test_sweep.py tests/test_cli.py` with ngspice 47 on PATH (see memory) so that the simulation tests are not skipped.

## 2. Sweep helpers (sweep.js)

- [x] 2.1 Add `displayName(target)` and `setTargetLabel(target, text)` (trim, set, or delete when blank). Verify with a Node test in `tests/test_web_sweep.py` that checks they match Python's `display_name` on the same targets.
- [x] 2.2 Make `assignLine` (moving a line between axes) and `retarget` keep `label` as they keep `name`. `sameTarget` must ignore `label`. Verify by extending `test_assign_lines` and `test_retarget_and_untarget`.
- [x] 2.3 Change `axisSummary` for several targets to `list: (a1, b1), (a2, b2), (a3, b3)[, …] <n>pts`, using `displayValue`. Verify by updating `test_axis_summary`: the zipped case expects `list: (1, 2), (3, 4), (5, 6) 3pts`, and a 4-row case ends `, … 4pts`.

## 3. Icons

- [x] 3.1 Add `check_box` and `check_box_outline_blank` (Material Symbols Outlined, weight 400, 24 px, the same source as the vendored set) to `web/static/icons.js`, and credit them in `vendor/VERSION.txt`. Verify with `tests/test_web.py::test_icons_module_defines_every_spec_icon` and `test_version_txt_credits_every_icon` after adding both names to `SPEC_ICONS`.
- [x] 3.2 Extend `test_icon_names_used_in_templates_exist` to scan `editors.js` as well, and verify that it passes.

## 4. Sweep section layout (editors.js, app.css)

- [x] 4.1 Replace the native enable checkbox with `<button type="button" role="checkbox" :aria-checked aria-label="Enable axis n">` showing `check_box` or `check_box_outline_blank`, keeping its tooltip. Update the `.saxis.off` dimming exemption and the CSS. Verify that `test_old_glyphs_and_inline_svg_are_gone` and the other web tests pass, and check it manually (section 7).
- [x] 4.2 For one-target axes, put the label input (placeholder `label`, `aria-label="Label of <column>"`, `@change` → `setTargetLabel`) followed by the read-only column name `<span>`. The span carries the clash and unlinked warning class, the tooltip (with the generated name when `name` is set, and "change `name` in the config file" on a clash) and the "Add parameter" button. Remove the `name` input and the `setName` wiring. Verify with the manual check.
- [x] 4.3 Always render the second row (mode and range or list) for one-target axes, with no fold toggle. Limit `isOpen`, `toggleOpen` and folding to zipped axes.
- [x] 4.4 For zipped axes: show the targets' display names joined, read-only, in the head row. On the second row put the fold toggle (`expand_content` / `collapse_content`, "Edit axis n" / "Fold axis n", `aria-expanded`) under the enable toggle. Follow it with the summary while folded, or the table while open. Each table column header holds a label input over the read-only column name. Mark an axis as open when `assignLine` zips it during the session. Verify with the manual check.
- [x] 4.5 In the parameter grid's axis-assignment menu, change the `note` to use `displayName`. Verify with the manual check.
- [x] 4.6 Check that a config edited only in labels saves with `values`, `name` and `enabled` unchanged. Verify with a test in `tests/test_web_sweep.py` (or `test_web.py`) that loads, edits a label through `setTargetLabel` and saves through the projects API.

## 5. Display names in plots and tables (family.js, workspace.js)

- [x] 5.1 In `family.js`, add `displayNames(currentStudy, ranStudy)`, which returns a `(column) => name` resolver: the current study's target with that column name (any axis, label or column), then the ran study's target label, then the column. Give `sweepAxes(ranStudy, points, nameOf)` a `label` (the resolved names joined with `, `) beside the column-joined `name`. The fallback axes built from point keys resolve through `nameOf` too. Verify with Node tests in `tests/test_web_family.py`: a current label overrides the ran label; a cleared current label gives the column; a column missing from the current study uses the ran label, else the column; a current target whose `name` changed does not match; and `key`, `name` and `values` are unchanged in every case.
- [x] 5.2 In `workspace.js`, build `nameOf` from `studyById(id)` (the in-memory config, unsaved edits included) and `ranStudyOf(id)` wherever `sweepAxes` is called, so the names react to config edits. Then switch the display sites from `axis.name` to `axis.label`: role bar family, slice and x menus, stepper accessible names and tooltips, head label, legend chips and colour bar, readout, curve tooltips, and PNG titles for family and sweep plot exports. Add a column-name tooltip where the label differs. Keep `axis.name` and the columns in the op sweep plot CSV series headers and in file names. Verify with `tests/test_web_xy.py` and `tests/test_web_family.py`. Add a test that the CSV header built by `family.js` still uses column names for a labelled family axis.
- [x] 5.3 Head the points table's target columns with the same `nameOf` resolver, with the column name in the header tooltip. Verify with the manual check (7.4 and 7.5).

## 6. Docs

- [x] 6.1 In `docs/usage.md` → Parameter Sweeps, document the target `label` (display only, trimmed, not unique, never a column) beside `name`, with an example. In Sweep output files, document the sidecar `columns[].label`. In Sweep summary, note that the text output uses labels and `--json` uses column names.
- [x] 6.2 In `docs/usage.md` → Editing and running sweeps in the web UI, update the ASCII sketch and the description: label input with a read-only column name, icon enable toggle, one-target axes always open, zipped axes folding to a `list: (…), (…) <n>pts` summary, `name` editable only in the config file, and label edits showing on plots and tables at once (data, exports and the sidecar keep column names and the labels as run). Verify with `test_documented_sweep_examples_are_valid`.
- [x] 6.3 Run the full suite (`pytest`) with ngspice 47 on PATH, and confirm `openspec validate sweep-param-labels --strict` passes.

## 7. Manual browser check (orchestrator)

- [x] 7.1 Open a project with a one-target `lin` axis and a zipped axis. The one-target axis shows `[label] column name` with mode and range always visible and no fold toggle. The zipped axis starts folded with the `list: (…), … <n>pts` summary and the fold toggle under the enable toggle. Opening it shows the table with label inputs over the column names.
- [x] 7.2 Tab to the enable toggle: Space and Enter toggle it, the icon switches between `check_box` and `check_box_outline_blank`, the axis dims, and a screen reader or the accessibility tree reports a checkbox named "Enable axis n" with the right checked state.
- [x] 7.3 Type `  Gain pot ` as a label and save. The config has `"label": "Gain pot"`, and the column name text is unchanged and not editable. A hand-written `name` shows as the column name and survives the save.
- [x] 7.4 Run the sweep. The role bar menus, slice steppers, legend or colour bar, readout, head label and points table headers show `Gain pot`, with the column name in tooltips. The PNG export title shows the label. The CSV export header and the file names use the column name.
- [x] 7.5 After a run, change a label in the Sweep section without saving. The role bar, legend, readout, head label and points table rename at once, while the roles, slices and CSV header stay the same. Clear the label, and the column name shows. Set that line to Fixed, and the tiles show the label recorded with the run.
- [x] 7.6 Check narrow config-panel widths (280 px). The label input stays usable, and the column name and summary truncate with an ellipsis.
