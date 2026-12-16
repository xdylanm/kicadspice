## 1. Resampling

- [x] 1.1 Add `resample_curves` to `src/kicadspice/waveform.py` (design §1): `width` columns (lin or log10), two entries per column at ¼ and ¾ holding the in-column min/max in occurrence order, interpolation in empty columns, window ends added, `None` outside a curve's span, several series per curve. Verify with unit tests in `tests/test_waveform.py`: shared x length ≤ 2·width+2, a one-sample spike survives, interpolated values when zoomed in, `None` outside the span, log columns, and min/max order kept.

## 2. Server

- [x] 2.1 Add `RunStore.curves(...)` in `runs.py`, resolving points through the `SweepJob` (`ok` → run, failed → `error`, not finished → `pending`), with window defaults from the `ok` runs and the errors listed in "Sweep curves resource". Verify with store-level tests in a new `tests/test_web_family.py`.
- [x] 2.2 Add `POST /api/sweeps/{sweep_id}/curves` in `server.py`, with a body model, the 1–200 point and 1–10000 width bounds, and wrong-type window fields rejected. Verify with endpoint tests for a `tran` and an `ac` sweep (ngspice): curve lengths match `x`; failed and pending entries; a probe that is not recorded gives 404; an unknown sweep gives 404; `op` sweep, 201 points, unknown point, bad window and `f0` on `tran` give 400; and a running sweep returns its finished points.
- [x] 2.3 Add `GET /api/sweeps/{sweep_id}/curves/csv`: `ac` only, every point `ok`, equal frequency arrays, `column` names checked, header `frequency,<probe> <col>=<value>_re,...`, `f0`/`f1` window, and download name `<stem>_<probe>_by_<column>.csv`. Verify with tests for the header and row count, a `tran` sweep refused with the Parquet hint, a failed point refused, an unknown column refused, and the `Content-Disposition` name.

## 3. Family helpers (`static/family.js`)

- [x] 3.1 Implement `sweepAxes`, `resolveRoles`, `setFamily`, `setSliceAxis` and `pointAt` (design §3), including zipped axes and fallbacks for stored keys or values the sweep lacks. Verify with a Node test (run from pytest like the existing JS tests): default roles, the swap cases from the spec scenarios, the zipped axis as one entry with tuple values, and stale stored roles falling back without being overwritten.
- [x] 3.2 Implement `subsetValues` and `thin`: all, every nth with ends, range, pick, a soft limit of 20 and a cap of 200. Verify with a Node test: 101 values give 18 shown, every 4th of 10 gives the 1st, 5th, 9th and 10th, and a pick above 200 is thinned.
- [x] 3.3 Implement `curveStyle` with an embedded viridis table, clip ranges for each theme, a single curve at the middle, categorical palette index plus dash after 8 and dotted after 16, and the default scheme from `numeric`. Verify with a Node test: rank positions 0, ⅓, ⅔ and 1 map to the clip ends and between, the 9th categorical curve is dashed, and a text axis defaults to categorical.

## 4. Layout

- [x] 4.1 Read and write `tile.sweep` in `readTile` (design §4), keeping only well-typed fields. Verify with a Node layout test: a tile with a full sweep view round-trips, bad fields are dropped, and an old tile without `sweep` loads unchanged.

## 5. Plot

- [x] 5.1 Extend `plot.js` series with an explicit `stroke` colour, a `dash` array, and `focus(index)` for highlight (thicker) and dim (alpha). Verify by its use in 6.2 and in the browser check (7.1).
- [x] 5.2 Report the nearest series on hover and emit `pick` on a click without drag, leaving pan, cursor drag and double-click fit unchanged. Verify in the browser check (7.1).
- [x] 5.3 Add a `legend` (chips or colour bar) to `toPng`, drawn in light colours. Verify by exporting a family PNG in the browser check (7.1) and opening it.

## 6. Workspace

- [x] 6.1 Replace study-level point choice with a per-tile view:
  - remove `points`, `selectPoint` and `pointKey`, and the table's selection attributes and handlers;
  - add `familyOf(tile)`;
  - make `resultOf(tile)` return the matched point for family `none`;
  - set the head label from the point or the slice values.

  Verify with the existing sweep Node test updated: there is no row selection, and with family `none` the tile's result is the slice point.
- [x] 6.2 Add the family path to `WaveformPlot`:
  - a `family` prop and a fetch via `/curves` with its fetch key;
  - one series per curve (two for AC, with the selected trace's mag/phase toggles);
  - styles from `curveStyle`, gaps for failed and pending points, fit to the drawn span;
  - the readout fed with the selected curve's point result.

  Verify in the browser check (7.1).
- [x] 6.3 Add the `SweepRoleBar` component:
  - the family menu, slice menus with steppers (accessible names "Previous/Next <axis> value", disabled at the ends), and the subset menu with its n, range and pick editors;
  - the "showing n of N" note;
  - the colour scheme choice in tile settings.

  Wire its events to `tile.sweep`. Verify in the browser check (7.1).
- [x] 6.4 Add the family legend in place of trace chips (chips, or a colour bar with marks; failed and pending marks), selection by chip, mark or curve click, hover highlight, and the selected-curve fallback when it stops being shown. Disable Add trace in family view. Verify in the browser check (7.1).
- [x] 6.5 Share slice values within an x-group (`setSlice`), and copy them on `regroup`. Verify with a Node test of the helper or the workspace function: stepping one tile moves its group's tiles that share the axis, and tiles in other groups are unchanged.
- [x] 6.6 Family export menu:
  - PNG with the legend, and a title naming the probe, family axis and slices;
  - `ac` CSV visible / whole sweep / X1–X2 through `/curves/csv`, when the shown curves share a grid;
  - Parquet (whole sweep) otherwise, disabled while running;
  - file names `<stem>_<probe>_by_<column>`.

  Verify in the browser check (7.1), including the saved file names and the CSV header.

## 7. Check and docs

- [x] 7.1 Browser check in light and dark themes, then record the outcomes and set the viridis clip ends:
  - **Test project:** a `tran` sweep of 2 axes (3 × 2 points) with one failing point, and an `ac` sweep of 1 axis.
  - **Roles:** default roles, stepping, swapping, and family `none`.
  - **x-groups:** slice sharing across two tiles.
  - **Subsets:** every subset mode, and a 25-value axis thinned to "showing n of 25".
  - **Colours and legend:** a gradient with more than 8 curves shows the colour bar; categorical colours show dashes; a failed point is marked.
  - **Highlight and readout:** hover and click; the readout matches the selected curve's exact X1/X2 values.
  - **Live updates:** curves appear while the sweep runs.
  - **Exports:** PNG, `ac` CSV and `tran` Parquet.
  - **Persistence:** reload keeps the roles.
- [x] 7.2 Update `docs/api.md`, adding both sweep curve requests with JSON and curl examples, and `docs/usage.md`, covering the role bar, subsets, colours, legend, export, and the points table no longer choosing a point. Verify by reading the rendered docs against the spec.
- [x] 7.3 Run the full test suite with ngspice 47 and `openspec validate sweep-family-plots --strict`. Verify both pass.

## 8. Fixes from manual testing

- [x] 8.1 Role bar: native drop-downs for probe, family, subset and slice axis; the plotted probe first (a menu when the tile has several traces) with an AC tile's magnitude and phase toggles; a wider n box; fixed-width slice values. Verify in the browser.
- [x] 8.2 Highlight only the selected curve (no hover highlight in the plot or legend, including while dragging a cursor); draw unselected curves at 80% opacity. Verify in the browser.
- [x] 8.3 Log frequency axis: ticks at round values and labels kept at any zoom. Verify with a Node test of zoomed ranges and in the browser.
- [x] 8.4 Shorten long swept values (3 decimals, full value in tooltips; exports keep full values) in the role bar, head label, legend and readout. Verify with a Node test and in the browser.
- [x] 8.5 Update the spec, docs and tests, and run the full suite and `openspec validate --strict`.

