## Context

`sweep-family-plots` gave `tran`/`ac` waveform tiles a role bar (family, slices, subset), a family legend with gradient or categorical colours, a selected curve, and family export. An `op` sweep still has only its values tile: the points table, and the CSV/Parquet downloads.

An `op` sweep's results are small and already in the browser. Each finished point in the sweep's `results` carries `probes: { voltage: {net: value}, current: {entry: value} }`, and the UI asks for confirmation above 100 points. So an `op` plot needs no server work: every curve, cursor value and CSV row can be built from data the page holds.

The relevant code:
- `workspace.js` stores tiles as `{ kind: "waveform", study, group, traces, selected, grid?, ac?, sweep? }`. Nearly all waveform behaviour (side bar, traces and chips, Add trace, dragging traces, x-groups, cursors, axis width alignment, export menu) keys off `kind === "waveform"`.
- `WaveformPlot` fetches its data in `load()` (`/api/runs/<id>/waveforms`) or `loadFamily()` (`/api/sweeps/<id>/curves`). It gets exact cursor values from `measure()` (`/api/runs/<id>/measure`).
- `family.js` holds the pure role, subset and colour helpers. `SweepRoleBar` renders the bar.
- `plot.js` builds the uPlot instance from a spec (`xLog`, `xUnit`, formats). It has log ticks (`logSplits`/`logTicks`) and SI ticks.

## Goals / Non-Goals

**Goals:**
- A sweep plot tile for `op` studies that reuses the waveform tile's controls, the role bar and the family legend.
- Roles with an x axis, and lin/log/ordinal x scales.
- Cursor values, crosshair and CSV computed in the browser, exact at points.

**Non-Goals:**
- Server changes, new endpoints, or changes to sweep results.
- Measurements against swept values for `tran`/`ac`. 2-D views.
- Plotting an unswept `op` run.

## Decisions

### 1. A sweep plot tile is a `kind: "waveform"` tile of an `op` study

AC tiles are waveform tiles of an `ac` study. Likewise, a sweep plot tile is a waveform tile whose study is `op`, and `isOpStudy(study)` picks the differences. This gets traces, chips, Add trace, trace dragging, x-group badges, cursors, axis alignment, the overflow menu and layout read/write with no new tile kind.

*Alternative:* a new `kind: "sweepplot"`. It is cleaner on paper, but every `kind === "waveform"` check (about 25) would need to accept it, and old layouts gain nothing.

*Guard:* the places that assume a waveform tile has a run must check the study type first: `load()`, `measure()`, `waveState`, the export choices, and run-time tile adding (`addWaveformTiles` on run).
- Running an `op` study keeps calling only `addTile(... "values")`.
- Add-tile choices for `op` add a waveform tile through `addWaveformTiles` with one item.

### 2. Curves are built in the browser from `sweep.results`

A new pure helper `xyCurves(axes, points, roles, scale, series)` in `family.js` returns `{ x: [...], curves: [{ key, values: [...] }] }`:
- `series` is the list of `(probe, kind)` traces with family `none`, or the selected trace with each family value.
- `x` is the x axis's values in plot order: numeric values sorted for lin/log, and index `0..n-1` in axis order for ordinal.
- Each curve holds one entry per x value: the point's probe value, or `null` when that point failed, has not finished or is missing.

uPlot draws `null` as a gap, so the line breaks at a failed point without extra work. `spanGaps` stays off.

`WaveformPlot` gets a third data source: an `xy` prop with the curves already built. While it is set, `load()`, `loadFamily()` and `measure()` are skipped. Range changes only redraw, since the data is already complete.

### 3. Roles gain `x`, resolved before family and slices

The stored sweep view gains `x` (an axis key) and `scale` (`lin`, `log` or `ordinal`). In `family.js`:
- `resolveXRoles(axes, stored)` returns `{ x, family, slices }`.
  - x is the stored x if present, else the first axis.
  - family is the stored family if present and not x, else the first axis that is not x. It is `null` when there is none, or when the stored family is `null`.
  - The other axes are slices at their stored or first values.
- `setX(stored, axes, key)` swaps by the spec rules. The axis leaving x takes the new x axis's old role. When that role was a slice, it starts at its first value.
- `setFamily` and `setSliceAxis` are reused. Their axis lists exclude x.
- `scaleOptions(axis)` returns `["lin", "log", "ordinal"]`, without `log` unless every value is a positive SPICE number. It returns `["ordinal"]` for a text or zipped axis.
- `resolveScale(axis, stored)` returns the default when the stored scale is not offered.

The `tran`/`ac` paths keep calling `resolveRoles`, so their behaviour is unchanged.

`SweepRoleBar` takes an optional `xAxis` prop. When it is set, the bar starts with the `x` menu and the scale menu, and the family menu leaves x out. With one axis, the family and subset controls are hidden.

### 4. Ordinal axis: indices on a linear uPlot scale with label lookup

An ordinal axis plots x as indices `0..n-1` on a linear scale.
- `splits` returns the integers in range, thinned to every nth when labels would overlap. The label width is estimated from the longest short value at the axis font.
- `values` maps each index to `shortValue(axis.values[i])`.

Navigation stays continuous, so zooming between values works. X cursors snap with `Math.round` in the drag handler and when placed. The crosshair shows the nearest value.

A linear x axis uses `siTicks` with an empty unit. A log x axis reuses `logSplits`/`logTicks` with an empty unit.

### 5. Cursor values: exact at points, interpolated with `≈` otherwise

`xyValueAt(x, curve, scale)` returns:
- `{ value, exact: true }` at a point;
- `{ value, exact: false }` between two adjacent non-null points (linear in x, or in log10 x on a log scale);
- `null` otherwise.

The readout uses the existing `≈` formatting for `exact: false`. With no server measure call, values are final during a drag as well. Gate statistics and 1/ΔX are dropped from the readout rows for `op` tiles. ΔX is also dropped on an ordinal scale.

### 6. x-group sharing keyed by group, x axis and scale

Group state (x range, X cursors) today is keyed by group id. For `op` tiles, the key becomes `group|x|scale`, so tiles in a group share range and cursors only when x and scale match. Slice sharing reuses the existing per-group slice propagation.

`tran`/`ac` tiles keep the plain group key. A tile whose x or scale changes looks up the new key and starts fitted with cursors off when nothing is stored there.

### 7. CSV built client-side

`xyCsv(axes, points, roles, scale, series, range)` returns the CSV text. The x columns hold the points' value texts. The curve columns hold the raw probe numbers via `String(number)` at full precision, with empty cells for missing points.

The file is saved through a `Blob` and an anchor `download`, named per the spec with `sanitizeName`/`kebabName`. The PNG reuses `familyPng` (legend, readout) with markers on.

### 8. Markers

`plot.js` series gain `points: { show: true, size: 5 }` when the spec has `markers: true`, which is set for `op` tiles. Markers take the series colour and dash-free stroke. The highlight width applies to the line, and the marker size grows by 1 px on the selected curve.

## Risks / Trade-offs

- **Hidden `kind === "waveform"` assumptions** (run ids, fetches) could misfire on `op` tiles. *Mitigation:* the guard list in §1, plus a Node layout test and a browser pass that opens every side bar control on an `op` tile.
- **Older app versions** reading a layout with an `op` waveform tile may show it as a broken tran tile. Layouts are per browser and the app is pre-release, so this is acceptable.
- **Ordinal label thinning** depends on a width estimate. *Mitigation:* use the axis font metrics from `measureText` that `yAxisWidth` already uses.
- **Large sweeps:** at most a few hundred points × a few probes, so building curves in the browser on each change is cheap.

## Migration Plan

No data migration. Saved tiles without `x`/`scale` resolve to the defaults. Existing layouts have no `op` waveform tiles. No server or file format changes.

## Open Questions

None. The four open choices (adding, traces, markers, cursors) were settled with the user on 2026-12-16.
