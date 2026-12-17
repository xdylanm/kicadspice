## Why

An `op` sweep shows its results only as rows in the points table, or in the CSV and Parquet downloads. To see how an output depends on a swept value, such as a bias voltage against a resistor, the user has to read the column of numbers or export it to another tool. A plot of the probe against the swept value, with one curve per value of a second axis, shows that directly.

This is the last of the changes that follow `sweep-runs` (after `sweep-reattach` and `sweep-family-plots`). It reuses the family plots' role bar, legend, colours and highlight. 2-D views, small multiples and measure-vs-swept-value plots for `tran`/`ac` are still left to external tools reading the Parquet file.

## What Changes

**Sweep plot tile.** A new tile for `op` studies that plots probe values against a swept axis.
- **Adding:** the tab's **+ Add tile…** lists each probe of the `op` study as a sweep plot while the study has an enabled sweep axis or its latest result is a sweep. Running still adds only the values tile.
- **Behaviour:** it is a waveform tile with the swept axis in place of time. Traces, chips, Add trace, x-groups, navigation, the side bar, Y cursors, the grid setting and the theme work as they do for a `tran` tile, except as below.
- **Data:** the curves come from the sweep's point results, which the browser already has. No new server request. Curves grow as points finish.
- **Drawing:** straight lines between the simulated points, with a marker at each point. A failed point breaks the line and has no marker.
- **Status:** a study whose latest result is a single `op` run, or that has not run, shows a message in place of the plot.

**Roles.** The role bar gains an **x** role: `x: [R1 v] [lin v]  family: [C1 v]  slice: [V1 v] < 5 >`.
- **x:** one axis, required. With a one-axis sweep, x is the only role.
- **Family and slices:** as in `tran`/`ac` family plots. Family `none` draws each trace as one curve at the slice values. With a family axis, the tile draws one probe, chosen from the probe menu.
- **Swapping and defaults:** choosing an axis that has another role swaps the roles. Defaults follow sweep order: x is the first axis, the family the second (or `none`), slices start at their first value.
- **Saved per tile:** x axis and x scale are saved with the rest of the tile's sweep view.

**x scale.** Linear, logarithmic or ordinal, chosen per tile.
- Linear is the default for a numeric axis. Log is offered when every value is positive and uses the AC tiles' log ticks.
- Ordinal spaces the values evenly in axis order with a tick label per value. It is the only choice for a text or zipped axis.

**Cursors and readout.**
- Hover crosshair, X1/X2 and Y1/Y2 cursors, with the readout for the selected curve or trace.
- Values between points are interpolated linearly and marked `≈`. On an ordinal axis the X cursors snap to the values.
- No gate statistics and no 1/ΔX. On an ordinal axis there is no ΔX either.

**Export.**
- **PNG:** as for family plots, with the legend and readout.
- **CSV:** a wide table built in the browser. x columns (one per target of the x axis), then one column per drawn curve or visible trace. Choices for the visible range, the whole sweep, and X1–X2.

## Non-goals

- Plots of `tran`/`ac` measurements against a swept value.
- 2-D views (image or contour) of two swept axes.
- More than one probe per family plot.
- Plotting a single (unswept) `op` run.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `web-ui`:
  - new requirements for the sweep plot tile, its roles, its x scale, its cursors and readout, and its export;
  - "Workspace tiles": the add-tile menu of an `op` study lists its probes as sweep plots;
  - "Workspace layout persistence": sweep plot tiles and their x axis and x scale are saved.

## Impact

- **`src/kicadspice/web/static/workspace.js`:**
  - a sweep plot tile kind using the waveform plot component, with series built from the sweep results;
  - the role bar's x role and x scale menu;
  - add-tile choices for `op` studies;
  - cursors, crosshair and readout values computed in the browser;
  - layout read and write for the new tile kind and roles.
- **`src/kicadspice/web/static/family.js`:** roles with an x axis (defaults, swaps, resolving), curve building from points, interpolation and ordinal snapping. Pure functions, tested under Node.
- **`src/kicadspice/web/static/plot.js`:** point markers, ordinal x ticks, a plain (unitless) SI x axis, and log x ticks reused from AC tiles.
- **`src/kicadspice/web/static/app.css`:** role bar x menu.
- **Server:** no changes expected.
- **Tests:** Node tests for the roles, curves, interpolation, ordinal ticks and CSV building; layout reading; a browser check of a 2-axis `op` sweep.
- **Docs:** `docs/usage.md` (sweep plots for `op` studies).
