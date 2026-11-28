## Context

See proposal.md for why.

**Server.** Every probe of a `tran` run shares one time array (`Run.times` in `web/runs.py`). `waveform.window()` decimates a single series: when a window holds more than `2 × width` samples, it keeps the indices of each pixel column's minimum and maximum. `GET /waveform` and `GET /csv` serve one probe; `POST /measure` measures one probe.

**Browser.** A waveform tile is `{kind: "waveform", study, probe, probeKind, group}`. `createWaveformPlot` in `plot.js` builds a uPlot with one series, one `y` scale and one value axis, whose width the workspace aligns within each area. `WaveformPlot` in `workspace.js` fetches one probe, builds the plot label and the readout, and calls `/measure` for that probe. Tile drags (from 2a) use pointer events with a 4 px threshold and rectangles taken at the start of the drag.

## Goals / Non-Goals

**Goals:**
- One fetch per chart for all its traces, on the time array uPlot needs.
- Keep a chart with one trace looking and behaving exactly as it does now.

**Non-Goals:**
- Keeping the uPlot instance when traces are added, removed or reordered. Rebuilding it is acceptable.
- More than two value axes. Only volts and amperes exist.

## Decisions

### D1. Decimating several traces into one time array

`window_many(times, series, t0, t1, width)` in `waveform.py`:
- When the window holds at most `2 × width` samples, it keeps every index.
- Otherwise it runs the existing `_min_max_indices` for each series and takes the sorted union of their indices.
- It then adds the two edge indices.

`window()` becomes `window_many` with one series, so the single-probe behaviour stays the same, with the same tests. Because every index is a real sample index, every trace has a recorded value at every returned time: no interpolation, and no gaps in the arrays.

*Alternative:* resample every trace onto a uniform grid. Rejected because it loses the one-sample spikes that min/max decimation exists to keep.

### D2. `POST /waveforms` rather than extending `GET /waveform`

A JSON list of `{probe, kind}` pairs is unambiguous. Repeated query parameters would need probes and kinds matched by position. `GET /waveform` stays as it is, for API users. The cap of 16 traces bounds the response at `16 × 2 × width` points.

### D3. CSV with several columns

`GET /csv` accepts repeated `probe` parameters. `kind` is given either once, applying to all probes, or once per probe. This keeps the endpoint a GET, so the browser can download from it directly, and keeps single-probe URLs working as they are. `Run.csv_rows` takes a list of probes and writes one column each. `csv_name` joins the sanitized labels with `_`.

### D4. The tile model and saved layouts

```
waveform tile = { kind: "waveform", id, study, group,
                  traces: [{ probe, kind, hidden }], selected: "<kind>:<probe>" }
```

The layout stays at version 2. `parseLayout` accepts both tile shapes and converts the old `{probe, probeKind}` into `traces: [{probe, kind: probeKind, hidden: false}]` with that trace selected. A `selected` key that isn't among the traces is reset to the first trace. Code that looked up tiles by probe (`findWaveformTile`, `hasWaveformTiles`, the add-tile choices) now checks `traces`.

*Alternative:* bump the layout to version 3. Rejected because the change only adds a field to one tile kind, and the loader already handles shapes added over time.

### D5. uPlot series, scales and axes

- **Series:** one per trace, in order, each with `scale` set to its unit (`V` or `A`) and `stroke` set to its palette colour.
- **Scales:** `x`, plus one per unit present. `ranges` becomes `{x, V, A}`, with a "zoomed" flag for each value scale, so each axis fits or keeps its zoom on its own.
- **Axes:** the x axis; a left axis on the first trace's unit; and, when both units are present, a right axis (`side: 1`) on the other unit. The left axis draws the horizontal grid; the right axis draws it only while every left-axis trace is hidden. Y cursor labels sit at the left end of their lines, clear of the legend.
- **Hiding:** `u.setSeries(i, {show})` hides a trace without a rebuild. An axis whose traces are all hidden gets `show: false`, and the plot is redrawn.
- **Rebuilds:** adding, removing or reordering traces, or changing the left axis's unit, destroys the uPlot and builds a new one. The x-group view and the Y cursors live outside the plot, so a rebuild keeps them.
- **Gestures:** Shift+wheel and a Y-cursor drag use the scale of the selected trace. A box zoom sets every shown value scale from the box's pixel span, converted with `u.posToVal` for each scale.

### D6. Palette

Each theme gets an ordered set of 8 trace colours. The first is the current trace colour, so a single-trace chart looks the same as now. They're chosen to stay distinct from each other, from the grid, and from the cursor colours, in both themes. Trace `i` takes colour `i mod 8` by its position in the chart. Chips and the PNG key use the same colours, and the PNG always uses the light palette.

### D7. Aligning both value axes in an area

The plot reports a need for each side, `{left, right}`, with `right` 0 when there is no right axis. The workspace keeps the largest on each side for each area and passes both minimums back. A plot that has no right axis while its area needs one adds uPlot `padding` on the right equal to the right width. So the plotting areas line up on both sides, and the label keeps aligning to `bbox.left` as it does now.

### D8. Chips and the plot label

The label stays `pointer-events: none`; its chips set `pointer-events: auto`. Each chip holds:
- the probe, in its colour;
- a toggle button (`visibility` / `visibility_off`);
- a remove button (`close`).

The selected chip gets an outline in its trace colour, and hidden chips are dimmed.

The label has two parts placed from the plot's layout (`left`, `right` and `top` of the plotting area). The head (the study and a position field) sits in a band uPlot leaves above the plotting area (`padding` top, `LABEL_BAND`), at the plotting area's left edge, on one line, and is drawn over the legend when the plot is narrow; only the study name gets an ellipsis when the head is wider than the tile. The legend (the chips, one per row, right-aligned) starts at the plotting area's top-right corner. The PNG export drops the band, since it has its own title row. The position field holds a `trip_origin` ring in the selected trace's colour, then the hover time and the selected trace's value, interpolated from the plotted data, in fixed-width fields, with centred long dashes while there is no hover time. The crosshair's horizontal line uses the same value.

### D9. Readout and measurements

- **Selected trace only:** the readout is a CSS grid of at most two rows: a first row (X1 and X2 times, ΔX, 1/ΔX, Y1, Y2, ΔY), then, while the X cursors are shown and the selected trace is drawn, a row for it (the probe in its colour, then the value at X1 and at X2, min, max, pp, mean and RMS). Every label and every value has its own column, right-aligned, and values keep fixed widths, so the rows line up. This applies to single-trace tiles too, replacing the old one-line readout.
- **Measurements:** on cursor release, or when the run, the selection or the traces change, one `/measure` request is made for the selected trace. That reuses the endpoint as it is.

### D10. Y cursors follow the selected axis

The tile's Y-cursor state gains `unit`. When the selected trace changes to one with a different unit while Y cursors are shown, the cursors are placed again at one third and two thirds of that scale's visible range. A change within the same unit keeps their values.

### D11. Add trace

Add trace is a `Menu` triggered by `vital_signs`, placed after export in `BAR.waveform`. Its items are computed from the study's current probes, minus the tile's traces. When the menu would be empty, the button is disabled, and so are its items in the overflow menu. In the overflow menu its choices are listed directly, as "Add /out" and so on, like the export choices.

### D12. Dragging a trace

The drag reuses 2a's pointer handling: a pending drag on `pointerdown` on a chip outside its buttons, real after 4 px, with pointer capture and Escape to cancel. At the start of the drag:
- **Targets:** the target tiles are worked out once, as waveform tiles of the same study that don't contain the trace's key. Each target gets a `trace-target` class, and the one under the pointer gets `trace-over`.
- **Feedback:** a ghost chip follows the pointer.
- **Drop:** releasing on a target appends `{probe, kind, hidden: false}` to it. Releasing anywhere else cancels.

Tile drags and trace drags can't overlap, because each starts from a different element and captures the pointer.

## Risks / Trade-offs

- **Rebuilding the plot when traces change** can flicker for one frame. → It only happens on add, remove or reorder; hiding uses `setSeries`.
- **Many chips cover the top of the plot.** → The label is translucent and has a maximum width, and the chips wrap. Hiding traces doesn't shrink the label, but removing them does.
- **Larger responses:** 16 traces on a 2000 px plot can return up to 64k points. → The trace cap bounds it, and real charts rarely hold more than 3 or 4 traces.
- **Palette clashing with cursor colours.** → The palette is checked against the cursor colours in both themes, as part of the theme check in the tasks.

## Migration Plan

Saved layouts convert on load (D4), and new layouts are saved with `traces`. An older app that reads a new layout drops the waveform tiles it can't read and keeps the rest, which is acceptable for browser-only state. Both API changes are additive: the new endpoint, and repeated CSV parameters. Existing single-probe requests behave the same.
