## Context

Phase 1 (`parameter-sweeps`) defined a study's `sweep`: a list of axes, each with `targets` and one value form (`start`/`stop`/`step`, `start`/`stop`/`num` with `scale`, or `values`). It lives in `sweep.py`, and `validate_config` checks it. The web UI keeps `sweep` on save but has no editor for it.

The config panel's Parameters section is the `ParameterGrid` component in `editors.js`. It shows one line per setting (handle, badge, target, setting, `=`, value, remove), and edits flow through `edit(fn)` callbacks and the helpers that rename, add and remove settings. `GET /api/projects/netlist` already returns the nominal values the editor needs: `values` (component values), `param_defs` (`.param` definitions), and `params.components` / `params.models` (element and model param settings).

Front-end logic is tested from pytest by running small Node scripts against `editors.js` (see `tests/test_web.py`). The same approach covers the new helpers.

## Goals / Non-Goals

**Goals:**
- Edit every part of a sweep from the config panel, with each swept setting tied to a parameter grid line.
- Make the `enabled` flag a CLI feature, so a disabled axis behaves the same in the CLI now and in UI runs later.
- Show the point count the CLI would run, using the CLI's own expansion rules.

**Non-Goals:**
- Running sweeps from the UI (`sweep-runs`), and plotting.
- Requiring a parameters entry per target in the config format or the CLI.
- Copying sweeps between studies, and generated short column names.

## Decisions

### 1. A line and a target match by a canonical key

Both sides reduce to one lowercase key:

| Grid line | Sweep target | Key |
|---|---|---|
| `P vin` | `{"param": "vin"}` | `p:vin` |
| `M __RV1 position` | `{"model": "__RV1", "param": "position"}` | `m:__rv1:position` |
| `E R5 [value]` / `dc` / `ac` | `{"ref": "R5", "field": "value"}` | `e:r5:=value` |
| `E XRV1 pos` | `{"ref": "XRV1", "param": "pos"}` | `e:xrv1:pos` |

The `=` marks the part's own keys, so a param named `value` (already shown as ambiguous by the grid) never matches the `value` field. Swept status, axis numbers and unlinked targets are all computed from these keys on each render. Nothing extra is stored.

*Alternative considered:* storing an axis index on each parameter entry. That changes the config format and the CLI's view of `parameters`, which the user ruled out.

### 2. Renames are carried over explicitly, not by diffing

The grid's mutation paths that can change a line's key are: committing a target, renaming a setting, changing the kind, removing a setting, and removing an entry. Each of these calls a sweep hook with the old and new keys: `retarget(old, new)` or `untarget(key)`. The hooks are provided through the `editors` object (`useStudyEditors`), which already has the study. `retarget` rewrites the matching target in place, keeping its `name`. `untarget` removes it, and removes its axis if that leaves it empty.

Other ways a line disappears (a copy that overwrites an entry, or a hand edit to the file) don't call a hook, so the target is left unlinked. That is visible and safe.

*Alternative considered:* comparing the keys before and after every grid edit, and guessing renames from the difference. That is ambiguous when two lines change at once, for example a kind change that moves several params.

### 3. Axis mode is read from the JSON

An axis's mode is `step` when it has `step`, `log` when it has `num` and `"scale": "log"`, `lin` when it has `num` otherwise, and `list` when it has `values`. The editor keeps no separate state for it. Switching mode rewrites the axis's keys: a range becomes `values`, and `values` becomes `start`/`stop` plus `num` or `step`. An axis with several targets is always `list`. `enabled` is written only as `false`; enabling an axis deletes the key.

### 4. Expansion in the browser matches `sweep.py`, checked by shared cases

The point count and the range-to-list conversion need the CLI's rules:
- SPICE number parsing;
- the step tolerance of 1e-9·|step|;
- log spacing;
- generated values formatted with 12 significant digits (`%.12g`).

A small `sweepmath` section in `editors.js` (or a new `sweep.js` module) implements `axisLength` and `axisValues`. A pytest feeds one list of axes to both `sweep.axis_values` and the JS functions (through Node), and requires identical output. That keeps the two from drifting.

*Alternative considered:* a server endpoint that expands an axis. That would be one source of truth, but the summary updates on every keystroke, and a round trip per keystroke for a count is unnecessary when the rules are this small.

### 5. Layout

```
v Parameters                                           (4)
  :: P vin            =  1                      [1]  x
  :: M __RV1 position =  0.2                    [2]  x
  ::   ...   tol      =  0.05                   [ ]  x
  :: E R5   [value]   =  10k                    [3]  x
  :: E R6   [value]   =  10k                    [3]  x
     + new

v Sweep                             3 x 11 x 2 = 66 points
  :: [x] 1  vin   list: -5, 0, 5 3pts             [edit] del
  :: [x] 2  pos_____                              [fold] del
            [lin v] [0      ] [1      ] [11  ]
  :: [ ] 3  R5, R6  2pts                          [fold] del
            | R5       | R6       |
            | 10k      | 10k      | x
            | 4.7k     | 22k      | x
            + point
```

- The axis cell is narrow (about 2 characters) and sits before the remove button, so the existing columns keep their widths.
- The Sweep section reuses `createRowDrag` for reordering axes, and the dense-table styles for the values tables, as the probe and source tables do.
- Each axis is one header row (handle, checkbox, number, name, summary while folded, fold, delete) with its value editing folded below, so the name input keeps its width in a narrow panel. Axes start folded on load; one made with "New axis" starts open. A one-target list is one comma-separated input; a zipped axis's names are its table's column headers.
- Numbers smaller than 1e-2 are shown in scientific notation, so a range written out as a list stays readable (`1e-4`, not `0.0001`).

### 6. Nominal fill

When a line goes onto an axis with an empty value, the value is filled from the netlist information:
- a `.param` line from `param_defs`;
- a part's `value` line from `values`;
- a model or element param from `params.models` or `params.components`.

There is nothing to fill a source's `dc`/`ac` from, so those stay empty and are highlighted. The new axis's single value, and the new column of a zipped axis, use the line's value at that moment. For an `ac` line whose value is `{mag, phase}`, the `mag` is used, since a target with `field: "ac"` sets the AC magnitude.

### 7. Save checks

`withoutBlankParameters` already drops blank lines when saving. A swept line with an empty value is checked before that and blocks the save, with a message naming the entry and setting. This mirrors the existing "missing setting" errors, and stops the blank-line cleanup from silently unlinking a target. Everything else (bad ranges, empty list items, duplicate column names) is left to the server's validation, which returns phase 1's messages. The editor only highlights what it can see locally: column-name clashes and empty cells.

### 8. CLI: `enabled`

In `sweep.py`:
- `_axis_problem` checks that `enabled`, when present, is a boolean.
- `validate_sweep` still checks every axis, including column-name clashes across disabled axes. Re-enabling an axis can then never make a saved config invalid.
- A new `active_axes(sweep)` returns the enabled axes. `point_count`, `sweep_targets` and `expand_points` take its result, which drives the point limit, the columns, the sidecar's columns and the summaries.
- A study whose `active_axes` is empty takes the unswept path in `report_run`, as if it had no `sweep` (normal CSVs, no Parquet).

## Risks / Trade-offs

- **The JS and Python expansions could drift** (for example SPICE suffix parsing or rounding at the step tolerance). → The shared-case test from decision 4 runs both on the same inputs, including edge cases (a negative step, a `stop` that the step overshoots slightly, `1Meg` versus `1m`).
- **A rename path could miss its hook**, leaving a target unlinked after a rename. → It fails visibly: the unlinked warning and its "Add parameter" action. Tests cover each of the five paths.
- **Duplicate entries** (two grid entries with the same target, which the grid allows) both match one target. → The first line in grid order is the linked one; the duplicate shows an empty axis cell. This is acceptable for a case the grid already treats as unusual.
- **Long lists make the panel tall.** → A one-target list is one comma-separated input, and axes start folded to a one-line summary.
- **All-disabled runs unswept.** A user might expect a single-point Parquet file instead. → This is documented, and it matches what "run nominal" will mean in `sweep-runs`.
