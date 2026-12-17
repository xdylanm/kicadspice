## 1. Helpers (`static/family.js`)

- [x] 1.1 Add `resolveXRoles`, `setX`, `scaleOptions` and `resolveScale` (design §3). Verify with Node tests:
  - the default roles for one, two and three axes;
  - the x swaps from the spec (with family, with a slice);
  - stale stored x, family or scale falling back;
  - log offered only for all-positive numeric axes, and ordinal only for zipped and text axes.
- [x] 1.2 Add `xyCurves` (design §2). Verify with Node tests:
  - lin x sorted by value, and ordinal x in axis order;
  - family `none` with two traces, and a family axis with the selected trace;
  - `null` for failed, pending and missing points;
  - the slice filter.
- [x] 1.3 Add `xyValueAt` (design §5). Verify with Node tests from the spec scenarios: exact at a point, `≈1.5V` halfway on lin, log-x interpolation, `null` across a failed point and outside the span.
- [x] 1.4 Add `xyCsv` (design §7). Verify with Node tests from the spec scenarios: the family header and rows, the several-traces header, empty cells for failed points, zipped x giving one column per target, and range filtering with no interpolation.

## 2. Plot (`static/plot.js`)

- [x] 2.1 Add `markers` to the plot spec (point markers per series, one size larger on the selected curve), plus a unitless SI x axis and a unitless log x axis. Verify in the browser check (5.1).
- [x] 2.2 Add ordinal x ticks: integer splits thinned to fit, with labels from the axis values (`shortValue`). Export `ordinalSplits` for a Node test of the thinning: 3 values all labelled; 40 long values thinned to every nth with the smallest n that fits.

## 3. Workspace (`static/workspace.js`)

- [x] 3.1 Add `op` sweep plot tiles as `kind: "waveform"` tiles of `op` studies (design §1):
  - add-tile choices list each probe not shown while the study has an enabled sweep axis or its latest result is a sweep;
  - running adds only the values tile;
  - guard `load`, `measure`, `waveState`, the export choices and run-time tile adding.

  Verify with a Node test of the add-tile choices, and an existing-suite run showing `tran`/`ac` unchanged.
- [x] 3.2 Feed `WaveformPlot` an `xy` source built with `xyCurves` from the sweep results, skipping fetches. Statuses: not run, progress, single run ("sweep plots need a sweep run"), error, nothing at these slice values. Fit covers the full x span. Verify in the browser check (5.1).
- [x] 3.3 Extend `SweepRoleBar` with the `x` and scale menus (design §3), with the family menu excluding x and only x + scale for a one-axis sweep. Wire `setX` and the scale to the tile's sweep view. Family `none` draws the traces with chips; a family axis draws family curves with the legend, selection and probe menu. Verify in the browser check (5.1).
- [x] 3.4 Key `op` tiles' x range and X cursors by group, x and scale (design §6), and share slices as for `tran`/`ac`. Verify in the browser check (5.1): two tiles in one group with different x do not share zoom.
- [x] 3.5 Cursors and readout for `op` tiles (design §5): `xyValueAt` values with `≈`, no gate stats and no 1/ΔX, no ΔX on ordinal, ordinal snapping while dragging and when placed, and a crosshair with the nearest ordinal value. Verify in the browser check (5.1).
- [x] 3.6 Export for `op` tiles: PNG with markers, legend and readout, and the three CSV choices via `xyCsv` saved as a Blob with the spec's file names. Verify with a Node test of the file names, and in the browser check (5.1).
- [x] 3.7 Layout: read and write `sweep.x` and `sweep.scale`, keeping only well-typed values. Verify with a Node layout test: a round trip, bad values dropped, and an old tile without them loading unchanged.

- [x] 3.8 After manual testing: the probe comes before the `x` and scale menus; Add trace stays on in family view and switches the family to `none` before adding; the bar's probe menu lists a `Remove` entry per trace; X and Y cursors and the crosshair on linear/log axes snap to a point of the measured curve within 6 px, and the ordinal crosshair's vertical line stays on the value (spec: "Sweep role bar", "Family view"); the x range follows finished points until the user zooms or pans (it stayed at the first point's span when the tile existed before the run). Verify with Node tests and in the browser.

## 4. Docs

- [x] 4.1 Update `docs/usage.md`: sweep plots for `op` studies (adding one, the x role and scales, markers and gaps, cursors and readout, and CSV/PNG export), with a short example.

## 5. Verification

- [x] 5.1 Browser check with a 2-axis `op` sweep (one numeric axis, one zipped or text axis) plus a failed point:
  - add a plot; swap x, family and slice; switch lin/log/ordinal;
  - X1/X2 and Y1/Y2 readouts, with ordinal snapping;
  - group sharing by x;
  - a running sweep filling in;
  - PNG and CSV export;
  - a page reload restoring the roles.
- [x] 5.2 Run the full test suite with ngspice 47 and `openspec validate sweep-xy-plots --strict`.
