## 1. Pure helpers

- [x] 1.1 Export `entryKind` (`E`/`M`/`P`) and add `entrySettings(entry)` to `editors.js`.
  - Lines in applied order, each with a stable key.
  - Part `value`/`dc`/`ac` found by case-insensitive key, keeping the existing spelling.
  - The ambiguous-param flag.

  Verify with Node tests for the four example entries in "One line per setting", plus `{"ref": "R1", "params": {"tc1": "1m"}, "value": "47k"}` and `{"ref": "V1", "Dc": "5"}`.
- [x] 1.2 Add `renameSetting`, `addSetting`, `removeSetting`, `setSettingText` and `setSettingAc`.
  - The text and AC setters keep `""` and clear the phase with the magnitude.

  Verify with Node tests for:
  - renaming a param, and a duplicate (case-insensitive) refused;
  - renaming a param into `dc`, and `value` out to a param;
  - an empty name refused on `value`/`dc`/`ac` and allowed on a param;
  - adding into the right slot;
  - removing the last param deleting `params`;
  - key case preserved;
  - an AC with phase, then clearing the magnitude.
- [x] 1.3 Add `resolveKinds`, `kindBlockers`, `convertEntry` and `kindForNewTarget`. Verify with Node tests for every conversion and blocker in "Parameter entry kinds", including the empty-`value` cases, and for the add-row precedence and the `.param` fallback.
- [x] 1.4 Add `moveEntry(list, from, to)`. Verify with Node tests for moving up, moving down, to the ends, and a no-op.
- [x] 1.5 Extend `withoutBlankParameters` to drop blank `value`/`dc`/`ac` on part entries, including `"ac": ""`, but not on `.param` entries. Verify with Node tests, and that the existing blank-parameter tests still pass.

## 2. Combo

- [x] 2.1 Add the optional `notes` prop to `Combo`: a muted, right-aligned note per list item, with filtering and the committed value unchanged. Verify with a static test, and that the existing Combo tests pass.

## 3. ParameterGrid component

- [x] 3.1 Build `ParameterGrid` with:
  - the column grid and per-entry wrappers keyed by object identity;
  - the badge `<select>` (tooltips, disabled kinds with blocker tooltips, mismatch warning);
  - the target Combo wired to the existing suggestion and commit functions;
  - the setting lines (name Combo with suggestions, value input or AC magnitude/`∠` phase, `remove` button, the existing warnings);
  - the single value line for `.param` entries, with a blank name cell, and the `[value]` label on a part's own value.

  Verify with a static test of the template structure and accessible names.
- [x] 3.2 Add the "+ param" line, shown while focus is in the entry, with commit, duplicate message and focus to the new value. Also add the entry-actions overlay (reset and `delete` "Remove entry <target>", shown on hover or focus and kept in the tab order). Verify in the browser.
- [x] 3.3 Add the add row (a new part also starts with its netlist value, which the server now returns as `values` in the netlist info): a combined suggestion list with kind notes, commit via `kindForNewTarget`, append through `edit`, autopopulate or fill, then focus the new entry. Verify with a static test, and in the browser on `attenuverters`, `clk_pulse` and `param_divider`.
- [x] 3.4 Add reordering:
  - a `drag_indicator` handle;
  - a pointer drag with the 4px threshold, a bar at boundaries (not the two next to the dragged entry), a dimmed entry, and Escape or a release elsewhere cancelling;
  - ArrowUp/ArrowDown on the handle, keeping focus.

  Verify in the browser, including saving the new order.

## 4. Panel integration

- [x] 4.1 Replace the parameters template in `app.js` with `ParameterGrid`, and remove the three add buttons, `addParameter`, `addModelParameter`, `addParamEntry`, `addParam`, `renameParam` and `removeParam`, plus their exports. Keep `CopyPrompt` and copy-from. Update the static tests that referenced the old template (the param remove-button and reset tests). Verify that the full suite passes.
- [x] 4.2 Style the grid in `app.css`:
  - 12px rows and thin entry separators;
  - the badge, the hover actions and the drag bar;
  - warnings, in light and dark themes.

  Keep the `.param` box rules, which the harness sources still use until `compact-sources`. Verify in the browser at 380px and 280px.
- [x] 4.3 Browser walkthrough of every scenario in the new and modified requirements, including:
  - reset and Ctrl+Z still working;
  - copy-parameters with Skip/Overwrite still landing in the grid;
  - an empty `dc` omitted from the saved file;
  - `kicadspice run` accepting the saved configs.

## 5. Docs and checks

- [x] 5.1 Rewrite the Parameters part of the web UI walkthrough in `docs/usage.md`: the grid, badges, the add row, "+ param", hover actions and reordering. Verify that the text matches the spec.
- [x] 5.2 Run the full test suite with `NGSPICE_EXE` set to ngspice 47, and confirm that it passes.
