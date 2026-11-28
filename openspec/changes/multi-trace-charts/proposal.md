## Why

Each waveform tile plots one probe, so comparing an input with an output, or a voltage with the current it drives, means reading across two tiles. A chart that holds several traces of the same study, on shared time and with a second value axis for a second unit, puts them on top of each other. This is phase 2b of the waveform workspace refinement, after split areas (2a). Phase 3 adds a tab per study.

## What Changes

- **Charts with several traces.** A waveform tile holds one or more traces, each a voltage or current probe of the tile's study, drawn in its own colour from a palette for each theme. Running a study still adds one tile per probe.
- **Second value axis.** Voltage traces and current traces in one chart use separate axes. The unit of the first trace goes on the left and the other unit on the right. An axis whose traces are all hidden is hidden too.
- **Trace chips.** The plot label shows the study's name and type, then one chip per trace with the trace's name in its colour. A chip:
  - selects its trace when clicked;
  - shows or hides the trace with a `visibility` / `visibility_off` toggle;
  - removes the trace with `close` (removing the last trace closes the chart);
  - shows the trace's value while the pointer is over the group.
- **Selected trace.** Exactly one trace is selected, at first the first one. Y cursors, Shift+wheel zoom and the crosshair's horizontal line use the selected trace and its axis.
- **Add trace.** A side bar button (`vital_signs`) after the export button opens a menu of the study's probes that the chart doesn't show yet. It folds into the `…` menu like the other controls.
- **Dragging a trace.** Dragging a chip copies its trace into another chart of the same study that doesn't have it yet. The original stays where it was. Traces can't be dropped anywhere else in this change.
- **Readout.** With one visible trace the readout stays one line, as now. With more, a shared line holds the cursor times and the Y cursors, followed by one line per visible trace with its values at X1 and X2 and its gate measurements. The readout scrolls when it has more than two trace lines.
- **Export.** PNG draws every visible trace, with a key. CSV has a time column and one column per visible trace, and the file name lists their probes.
- **Server.** A new `POST /api/runs/<run_id>/waveforms` returns several probes windowed and decimated on one shared time array. `GET /api/runs/<run_id>/csv` accepts several probes. The single-probe waveform endpoint is unchanged.
- **Saved layouts.** A waveform tile saves its list of traces, which ones are hidden, and which is selected. Layouts saved with one probe per tile load as charts with one trace.

### Out of scope

- Dropping a trace onto a workspace edge, area edge or gap to make a new chart.
- Choosing which readout fields show, and a picker for the readout's traces.
- Traces from different studies in one chart.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: waveform tiles hold several traces with chips, a selected trace, a second value axis, an Add trace control and trace dragging. Plot navigation, the crosshair, cursors, the readout, gate measurements and export work per trace or on the selected trace. A new endpoint returns several windowed probes, the CSV endpoint takes several probes, and saved layouts store traces.

## Impact

- **Server:**
  - `src/kicadspice/waveform.py`: decimation of several probes on one time array;
  - `src/kicadspice/web/runs.py`: windowing several probes, and CSV with several columns;
  - `src/kicadspice/web/server.py`: the new endpoint and the CSV parameters;
  - `tests/test_waveform.py` and `tests/test_web.py`.
- **Browser:**
  - `src/kicadspice/web/static/plot.js`: several series, two value scales and axes, a colour palette, and a PNG key;
  - `src/kicadspice/web/static/workspace.js`: the tile model, chips, Add trace, trace dragging, the readout, export, and loading saved layouts;
  - `src/kicadspice/web/static/app.css`.
- **Icons:** `vital_signs`, `visibility` and `visibility_off`, added to `icons.js`, `vendor/VERSION.txt` and `SPEC_ICONS`.
- **Docs:** `docs/usage.md` (charts and traces) and `docs/api.md` (the new endpoint and the CSV parameters).
