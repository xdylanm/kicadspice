## Why

A `tran` or `ac` sweep's waveform tiles plot one point at a time, picked from the points table. To see how an output changes with a swept value, the user has to step through the rows and compare plots from memory. A family of curves, one per value of a swept axis on one plot, shows that directly. It is the plot users reach for first with a sweep.

This is the second of three changes that follow `sweep-runs`, after `sweep-reattach`. Sweep plots for `op` sweeps (`sweep-xy-plots`) come next and will reuse this change's role bar and legend. 2-D views, small multiples, per-curve measurement tables and measure-vs-swept-value plots are left to external tools reading the Parquet file.

## What Changes

**Role bar.** A `tran` or `ac` sweep study's waveform tile gets a bar above its plot, e.g. `family: [R1 v]  slice: [C1 v] < 10n >`.
- **Family:** one swept axis, whose values become the curves. It can also be `none`, which plots a single point.
- **Slices:** every other axis, each with its own stepper that walks its values. With family `none`, the steppers choose the point.
- **Swapping:** choosing an axis that already has another role swaps the two roles.
- **Zipped axes:** a zipped axis is one entry, and its stepper walks the value tuples.
- **Defaults:** follow the sweep order. The family is the first axis, and each slice starts at its first value.
- **Saved per tile:** roles are kept with the tile in the saved layout, naming axes by column name. They resolve against the sweep as it ran and fall back to the defaults.
- **x-groups:** tiles in one x-group share their slice values. They do not share family or subset.

**Family view**
- **One probe:** the tile plots its selected trace's probe for every curve. Add trace is disabled while a family is shown.
- **Failed points:** a failed point leaves a gap, and its legend entry is marked failed.
- **While running:** curves appear as the sweep's points finish.
- **Subset control:** all, every nth (always keeping the first and last values), a range, or a picked list of values.
  - Showing all is limited to 20 curves. Above that, the family is thinned to every nth value, with a note "showing n of N".
  - No request asks for more than 200 curves.
- **Colours:**
  - A numeric single-target family axis gets a viridis gradient by rank, clipped for the light and dark themes.
  - A text or zipped axis gets the existing 8 categorical colours, with dash patterns once colours repeat.
  - Each tile can switch between gradient and categorical.
- **Legend:** a chip per curve, up to 8 gradient curves or any number of categorical ones. Above 8 gradient curves, a colour bar labelled with the first and last values.
- **Highlight:**
  - Hovering a curve or its chip draws it thicker and dims the rest.
  - Clicking a curve or its chip makes it the selected curve.
- **Readout:** the hover value, the X1/X2 values and the gate statistics are those of the selected curve only.

**Server.** A new sweep curves request returns one probe's curves for a list of points, resampled onto one shared x grid for the tile's pixel width.
- **Columns with samples:** each column keeps the curve's minimum and maximum, so peaks survive when zoomed out.
- **Columns without samples:** the curve is interpolated linearly, for when zoomed in.
- **Cursor values** stay exact, because they are measured on the point's own run.

**Points table.** It becomes a read-only listing. **BREAKING:** clicking a row, Enter, and ↑/↓ no longer choose the point the waveform tiles plot. Choosing points moves to the role bar, so two tiles of a study can show different points. A saved layout's per-study point choice was never saved, so no stored data is lost.

**Export**
- **PNG:** includes the legend, as chips or the colour bar, and the slice values in its title.
- **`ac` families on one frequency grid:** CSV as a wide table. Columns are frequency, then real and imaginary columns for each shown curve, named by probe and family value. The visible range, whole sweep and X1–X2 choices stay.
- **`tran` families:** CSV is not offered, because each point has its own time steps. The export menu offers the sweep's Parquet file instead.
- **Family `none`:** exports work as today for the single point plotted.

## Non-goals

- **Sweep plots for `op`** (a swept value on x). That is `sweep-xy-plots`.
- **More than one probe** per family plot, and more than one family axis.
- **Measuring every curve:** per-curve readout tables and measurement-vs-swept-value plots.
- **Formatting swept values:** linear-range values still show as long floats (e.g. `1050.84745763`). That predates this change and is a separate fix.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `web-ui`:
  - a sweep curves resource and a family CSV resource;
  - the role bar, family view, colours and legend, highlight and readout, and family export;
  - the points table no longer selects points (replacing "Plotting a sweep point");
  - layout persistence saves each tile's sweep view.

## Impact

- **`src/kicadspice/waveform.py`:** a new resampler that puts several curves, each with its own x samples, on one shared column grid (min/max or interpolated, lin or log columns).
- **`src/kicadspice/web/runs.py`, `server.py`:**
  - `POST /api/sweeps/{sweep_id}/curves`;
  - `GET /api/sweeps/{sweep_id}/csv` for `ac` families on a shared grid;
  - the point runs resolve through the sweep job.
- **`src/kicadspice/web/static/workspace.js`:**
  - the role bar, the family fetch and the series in the waveform plot component;
  - the legend, highlight and readout;
  - the export menu;
  - layout read/write for the sweep view;
  - x-group slice sharing;
  - removal of the points table's row selection (`points`, `selectPoint`, `pointKey`).
- **`src/kicadspice/web/static/plot.js`:** series with explicit colours, dash patterns and widths (highlight and dim), and a PNG legend with chips or a colour bar.
- **`src/kicadspice/web/static/app.css`:** gradient end points for each theme, and role bar and legend styles.
- **New helper module** (e.g. `static/family.js`): role defaults and swaps, axis values from points, subsets and thinning, and colour by rank. It is pure, so it can be tested under Node.
- **Tests:**
  - web tests for the curves and CSV requests (tran, ac, failed and unknown points, cap, grid mismatch);
  - unit tests for the resampler;
  - Node tests for the helper module and layout reading;
  - a browser check of a 2-axis `tran` sweep and an `ac` sweep.
- **Docs:** `docs/api.md` (the two requests) and `docs/usage.md` (family plots, the role bar and export).
