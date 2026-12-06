## Why

Phase 1 of parameter sweeps (#72) added a study's `sweep`, but it can only be written by hand in the JSON file: the web UI keeps it on save and shows nothing of it. A sweep is closely tied to the study's parameters (each swept setting replaces a nominal one), so it belongs next to the parameter grid, where the targets, their nominal values and the netlist's suggestions already are.

This is the first of two phase 2 changes. It adds editing a study's sweep in the UI, plus an `enabled` flag on an axis so an axis can be switched off without losing its values or its place. Running sweeps from the UI (background runs, progress, results and a Parquet download) follows in `sweep-runs`. Plotting sweep results is deferred.

## What Changes

- **Parameter grid, axis column.** Each setting line of the grid gets an axis cell. Blank means the setting is fixed at its nominal value. The cell's menu puts the setting on an existing axis, on a new axis, or back to fixed. Settings on the same axis are zipped (they move together); settings on different axes are nested. Several settings of one entry can go on different axes.
- **Swept settings are parameter rows.** In the UI, every sweep target is a setting line of the parameter grid, so its nominal value is always visible. Putting a line on an axis fills an empty nominal value from the netlist. A swept line with an empty value is a save error. Renaming a line's target or setting renames its sweep target; removing a line removes it from its axis, and an axis left with no targets is removed. This rule is enforced by the UI only: the config format and `kicadspice run` do not require a matching `parameters` entry.
- **Sweep section.** A new config panel section after Parameters lists the axes in order, one row per axis, with:
  - a drag handle to reorder axes;
  - an enabled toggle;
  - the axis's targets, each with its column name (the generated name shown in muted text until the user types one; a clash with another column or a probe column is flagged as it is typed);
  - its values, as a range (`start`/`stop` with `num` lin or log, or with `step`), a list, or, for an axis with several targets, a table with one column per target and one row per point.
  The title bar's summary shows the point count, e.g. `3 × 11 × 2 = 66 points`, and warns above 100.
- **Converting values.** Adding a target to a range axis turns its range into a list, and fills the new target's column with its nominal value. Switching a range to a list writes out the range's values.
- **Hand-written sweeps.** A sweep target with no matching grid line is shown as unlinked, with an action that adds the line. Loading a config never changes it.
- **`enabled` on an axis (CLI).** An axis MAY have `"enabled": false`. A disabled axis is still validated, but it is left out of the points: its targets keep their nominal values, it adds no factor to the point count and no columns to the output. A study whose axes are all disabled runs as if it had no `sweep`, even with `--sweep`.

## Non-goals

- Running sweeps from the UI, and showing their results (the `sweep-runs` change).
- Plotting sweep results.
- Copying a sweep between studies. Copying parameters does not copy axis assignments.
- Generated short column names (e.g. `pos_1`, `pos_2`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `parameter-sweeps`: an axis's optional `enabled` flag, its validation, and how a disabled axis affects the points, the point limit, the output columns and the summaries.
- `web-ui`: the parameter grid's axis column, the new Sweep section and its place among the config panel sections, the rules that link swept settings to parameter lines, and the save rules for a sweep.

## Impact

- `src/kicadspice/sweep.py`: validate `enabled`; expand points, count points and name columns from enabled axes only; a study with no enabled axis takes the unswept path.
- `src/kicadspice/cli.py`: the point limit and stem planning use the enabled axes.
- `src/kicadspice/web/static/editors.js`: the axis column in `ParameterGrid`, a new `SweepEditor` component, the sweep-linking helpers, and save checks.
- `src/kicadspice/web/static/app.js` and `app.css`: the Sweep section and its summary.
- Tests: `tests/test_sweep.py` for `enabled`; web tests for saving a sweep edited in the UI.
- Docs: `docs/usage.md` (the `enabled` flag, and editing sweeps in the UI).
