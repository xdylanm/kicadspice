## Context

A `tran` or `ac` sweep keeps one run per finished point in the `RunStore`. A point's entry in the sweep's progress results carries that run's `run_id`. Today, the waveform tiles of a sweep study plot one point at a time, chosen per study by the points table. `Workspace.points[studyId]`, `pointOf` and `pointResult` turn that choice into an ordinary run result. The `WaveformPlot` component then fetches it with `POST /api/runs/<run_id>/waveforms`, which decimates on the server with `waveform.window_many`. `window_many` puts several series on one shared time array, but only for one run's own samples: different points have different time steps.

Relevant pieces already in place:
- **Run results:** `results[id].ranWith` holds `canonical(study as it ran)`. `canonical` is JSON, so the sweep's axes as they ran can be recovered with `JSON.parse`.
- **Columns:** a point's `values` are keyed by target column name, and `sweep.js` `columnName(target)` gives the same names. An axis with several targets is zipped.
- **Plot series:** `plot.js` series take a palette index and an optional dash. Colours come from the `--plot-trace-<n>` CSS tokens, with light and dark variants. The PNG is always drawn in `LIGHT_TOKENS`.
- **Readout:** it measures the selected trace through `POST /api/runs/<run_id>/measure` on the tile's `result.run_id`.

## Goals / Non-Goals

**Goals:**
- **Fetch cost:** one request per family tile redraw, whatever the number of curves, with data sized to the pixel width.
- **Reuse:** the single-run path (family `none`) keeps today's plotting, readout and export code unchanged. Only the source of its `result` moves from the study to the tile.
- **Testable without a browser:** keep the role and subset logic and colour choice in a pure module.

**Non-Goals:**
- Caching curves across zoom levels, or streaming them.
- Any change to the CLI or the Parquet layout.

## Decisions

### 1. Resampling: two samples per column at its quarter points

`waveform.resample_curves(curves, x0, x1, width, log)` takes curves that each have their own `(xs, ys...)`. It returns one `x` array and the values of each curve's series on it.
- **Columns:** the window is split into `width` columns (equal in log10 for a log scale). Each column contributes two `x` entries, at ¼ and ¾ of its width.
- **Columns with samples:** a curve's two values are its in-column minimum and maximum, in the order they occur. The ¼ entry gets the earlier one and the ¾ entry the later one, so the line still shows a rise or a fall. A column with only one sample keeps it in the entry nearer to it and interpolates the other entry; repeating it in both made a staircase when a curve had about one sample per column (found in the browser check).
- **Columns without samples:** both values are interpolated at those x positions, in log10(f) for a log axis.
- **Ends:** the window's ends `x0` and `x1` are added, interpolated. Values outside a curve's own span are `None`.
- **Cost:** each curve is walked once over its in-window samples, using `bisect` for the column edges. That is O(samples + width) per curve.
- **AC:** an `ac` curve resamples magnitude and phase independently.

*Alternatives considered:*
- **Union of each curve's min/max indices**, as `window_many` does. It needs a shared sample grid, which `tran` points don't have.
- **One value per column** at the centre. That loses either the peaks or the line's direction.
- **Client-side merge** of per-point `/waveforms` responses. That means N requests and N different x arrays, which uPlot can't share without a costly client-side join.

### 2. Endpoints live on the sweep, resolve through the sweep job

- **Store method:** `RunStore.curves(sweep_id, probe, kind, points, window, width)` finds the `SweepJob`. It maps each requested point to its finished result: `ok` with a `run_id`, `error`, or not finished (`pending`). It fetches each `ok` run with `get()` and calls the resampler.
- **Window defaults:** come from the `ok` runs' spans.
- **Server routes:**
  - `server.py` adds `POST /api/sweeps/{sweep_id}/curves`, with a pydantic body validated like `WaveformsBody`, plus the same `_only` check for window fields of the wrong type.
  - It also adds `GET /api/sweeps/{sweep_id}/curves/csv`. That route checks that the sweep is `ac`, that each point is `ok`, and that the points' `frequency` arrays are equal. It then streams rows, reusing `AcRun.csv_rows`' formatting.
- **Probe check:** a probe missing from any `ok` run is `RunNotFound` (404), as for a single run.
- **File name:** comes from the sweep's stem (as kept for the sweep files) plus `_<sanitized probe>_by_<sanitized column>`.

### 3. A pure `static/family.js` module owns roles, subsets and colours

Exports, all pure and tested under Node:
- **`sweepAxes(ranStudy, points)`:** returns `[{ key, columns, name, values, numeric }]`.
  - `key` is the first column. `values` are the tuples seen in the finished points, in point order, kept as display strings.
  - `numeric` is true for one target whose values all pass `spiceNumber`.
- **`resolveRoles(axes, stored)`:** returns `{ family, slices: {key: valueText} }`. Stored keys or values that the axes don't have fall back to the defaults (family = first axis, slices = first values).
- **`setFamily(roles, axes, key, selectedValue)` and `setSliceAxis(...)`:** implement the swaps in the spec.
- **`pointAt(axes, points, family, slices, familyValue)`:** finds the point whose values match.
- **`subsetValues(values, subset)` and `thin(indices, limit)`:** subsets and thinning. `thin` uses the smallest n for which the every-nth-plus-ends count is at most the limit (20 for All, 200 otherwise).
- **`curveStyle(rank, count, scheme, theme)`:** returns `{ colour, dash }`.
  - Gradient colours come from a 256-entry viridis table embedded in the module. Rank is mapped into a clip range for each theme: light `[0, 0.82]` drops the pale yellow end, and dark `[0.18, 1]` drops the near-black end.
  - Categorical colours return a palette index and a dash pattern (`[]`, `[6, 3]` or `[1.5, 3]`).

*Alternative considered:* putting this inside `workspace.js`, which is already about 2,650 lines and hard to test.

### 4. The tile's sweep view is stored on the tile; the selected curve is not

- **Stored form:** `tile.sweep = { family?: key | null, slices?: { key: valueText }, subset?: { mode: "all" | "nth" | "range" | "pick", n?, from?, to?, pick? }, colours?: "gradient" | "categorical" }`.
  - `family: null` means `none`; an absent `family` means the default.
- **Reading:** `readTile` keeps `sweep` only when it is an object, dropping unknown fields and keeping only fields of the right type. Values are resolved against the axes at render time, not at load time, because the sweep's axes aren't known until results arrive.
- **Not stored:** the selected curve is view state like cursors, so it lives in `Workspace` data keyed by tile id.

### 5. `Workspace` resolves each tile's view; `WaveformPlot` gets either a single result or a family

- `Workspace.familyOf(tile)` returns `null` (not a sweep) or `{ axes, roles, subset, shown, curves, thinned, scheme, selected }`. Each curve has `{ point, run_id, status, error, label, style }`.
- **Family `none`:** `resultOf(tile)` returns the matched point's result, built by the existing `pointResult` logic, now keyed by point number instead of `points[studyId]`.
- **Family set:**
  - `WaveformPlot` gets a new `family` prop. Its fetch path switches to `POST /api/sweeps/<id>/curves` for the selected trace's probe, building one series per curve (two for AC).
  - Its fetch key covers the sweep id, probe, kind, `ok` point list, range and width. As points finish during a run, the key changes and the tile refetches through the existing debounce.
  - The readout keeps its existing code by being handed the selected curve's point result as `result`. Its `runId` therefore switches to that point's run when the selection changes.
- **Removed:** `points`, `selectPoint` and `pointKey`, and the table's `role=grid`, `tabindex`, `aria-selected` and handlers.
- **Slice sharing:** `Workspace.setSlice(tile, key, value)` writes the value to every tile in the same `group` whose axes include `key`. `regroup` copies the group's shared slices into the joining tile.

### 6. `plot.js` takes explicit styles and a focus series

- **Series styles:** a trace may give `stroke` (a CSS colour) and `dash` (an array) in place of a palette index. `width` stays 1.25.
- **Highlight:** `plot.focus(index | null)` redraws with that series at width 2.5 and the others at 35% alpha. It uses uPlot's `focus.alpha`, setting the series width before `redraw()`.
- **Nearest curve:** the hover handler reports the series whose drawn y at the cursor's index is nearest the pointer, in pixels, over series that are shown and not null.
- **Click to select:** a pointer that goes down and up within `DRAG_START_PX` without dragging emits `pick` with that series.
- **PNG:** `toPng` gains a `legend` argument, either `{ chips: [{label, colour, dash, failed}] }` or `{ bar: { stops, name, first, last, marks } }`, drawn in the key's place in light colours.

### 7. The role bar is a small component under the tile header

`SweepRoleBar` holds the family menu, the subset menu (with its inline n, range or pick editor), a slice group per non-family axis, and the "showing n of N" note. It uses the existing `Menu` component for the axis menus. It emits `family`, `slice-axis`, `slice` and `subset`, and `Workspace` applies them to `tile.sweep`, which saves the layout through the existing deep watch. The colour scheme choice goes into the tile settings popover next to grid.

## Risks / Trade-offs

- **[Large `tran` sweeps]** 200 curves × 100k samples could take a noticeable time to resample in Python. → The client asks for at most 20 curves by default, the resampler walks only in-window samples, and the request is debounced and aborted on change. If needed later, a numpy path can replace the loop without changing the API.
- **[Interpolated values in zoomed-in plots]** Plotted values between samples are not recorded samples. → The cursor readout is measured exactly on the point's run, as the spec requires. The crosshair value is labelled from plotted data, as today when decimated.
- **[Per-tile point choice]** Tiles of one study can now show different points, which could confuse someone who expects the table to drive them. → x-groups share slice values, the head label names the point or slice, and the points table no longer looks selectable.
- **[Values appear as points finish]** During a run, axis value lists grow, and a saved slice value may not exist yet. → `resolveRoles` falls back to the first value until it appears. It doesn't overwrite the stored value, so it snaps back once the value appears.
- **[Theme clip ranges]** The viridis clip ends are a judgement call. → They are constants in `family.js`, checked visually in both themes during the browser check.

## Migration Plan

- **Old layouts:** they have no `tile.sweep`, so their tiles open with the default roles. With these defaults, a 1-axis sweep opens as a family instead of the first point. That is intended, and noted in `docs/usage.md`.
- **Rollback:** reverting the change drops `tile.sweep` on the next save, because `readTile` ignores unknown fields.

## Revisions after manual testing

- **Highlight:** only the selected curve is highlighted. Hover highlighting (plot, chips, marks) was dropped: it made dragging a cursor highlight whichever curve the pointer last passed. Unselected curves are drawn at 80% opacity rather than 35%, since the thicker line already marks the selection.
- **Role bar:** native `<select>`s instead of the pill `Menu`, to match the UI's other drop-downs. The bar starts with the plotted probe (a menu of the tile's traces when there are several), and on an AC tile its magnitude and phase toggles, since the family legend replaced the trace chips that carried them.
- **Short values:** `shortValue` in `family.js` rounds long plain decimals for display (3 decimal places, or 3 significant digits below 0.1); tooltips and exports keep the full text. The slice value field has a fixed width.
- **Log frequency ticks:** uPlot's log splits start at the view's left edge, so a zoomed axis had no ticks on decades and lost every label (this also affected single runs). `plot.js` now supplies its own splits at m x 10^k (finer mantissa steps when zoomed far in) and labels decades, 1/2/5, or every tick depending on the span.

## Open Questions

- The exact viridis clip ends for each theme. They are tuned during the browser check without affecting the specs.
