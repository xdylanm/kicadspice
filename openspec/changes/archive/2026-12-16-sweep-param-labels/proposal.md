Source: https://github.com/xdylanm/kicadspice/issues/79

## Why

A sweep axis is named everywhere by its target's column name, such as `__RV8.position`. That names the setting but says nothing about what it means in the circuit ("Gain pot"). The Sweep section's one editable field is the column-name override (`name`), with the generated name as its placeholder. As a result the property being swept is hidden as soon as the user types a name, and the name the user types has to be a valid, unique output column. The Sweep section also folds every axis on load, so a one-line range has to be opened before it can be edited. Its native checkbox doesn't match the Material icons used everywhere else.

## What Changes

- New optional `label` on each sweep target: free display text (trimmed; must be a non-empty string when present). Configs without it load and run unchanged. `kicadspice run --sweep` validates and accepts it.
- The label is the name the user sees for a swept target: in the web UI's role bar (family, x and slice menus and steppers), the legend and colour bar, the readout and head label, plot and PNG titles, the sweep points table headers, the parameter grid's axis menu, and the CLI's text output. Where there is room, the column name stays visible next to it or in a tooltip. Without a label, the column name is used, as today.
- Data stays keyed by the column name. Parquet and CSV columns, `--json` `values`, the sweep CSV resources and client-side CSV headers do not change. The sidecar's `columns` entries also record `label` when it is set.
- Sweep section layout:
  - Each target row shows `[label input] <column name>`. The column name is read-only text.
  - The enable control becomes a `check_box` / `check_box_outline_blank` icon toggle (`role="checkbox"`, `aria-checked`).
  - One-target axes (lin, log, step and list) are always open, so they have no fold toggle.
  - Zipped axes fold to a one-line summary of their table, with the fold toggle on the second row under the enable toggle.
- **BREAKING (UI only):** the Sweep section no longer edits a target's `name` (its column-name override). A `name` already in a config is still honoured, shown as the read-only column name, and saved unchanged. To set or clear one, edit the config file.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `parameter-sweeps`: targets gain an optional `label`. Validation covers it, the sidecar records it, and the text output shows it.
- `web-ui`: Sweep section layout (label input, read-only column name, icon enable toggle, folding only for zipped axes, zipped summary). The labels are used as axis display names in the role bar, legend, readout, titles, points table and axis menu. Two icons are added. Op sweep plot CSV headers are pinned to column names.

## Impact

- `src/kicadspice/sweep.py`: target validation, a display-name helper, the sidecar `columns`, and `render_sweep_text`.
- `src/kicadspice/web/static/sweep.js`: `setTargetLabel`, a `displayName` helper, the zipped `axisSummary`, and `label` kept by `assignLine` and `retarget`.
- `src/kicadspice/web/static/editors.js`: the `SweepEditor` template and the axis-assignment menu note.
- `src/kicadspice/web/static/family.js` and `workspace.js`: axis display names, and points table headers.
- `src/kicadspice/web/static/icons.js`, `vendor/VERSION.txt` and `app.css`.
- Tests: `tests/test_sweep.py`, `tests/test_web_sweep.py`, `tests/test_web_family.py`, `tests/test_web_xy.py` and `tests/test_web.py` (the icon list).
- `docs/usage.md`, in the Parameter Sweeps config reference and the Sweep section description.
- No new dependencies. No change to netlist editing.
