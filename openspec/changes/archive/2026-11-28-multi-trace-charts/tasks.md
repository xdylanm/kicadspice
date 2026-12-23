## 1. Server

- [x] 1.1 Add `window_many(times, series, t0, t1, width)` to `src/kicadspice/waveform.py` (design D1), and make `window()` call it with one series. Add tests to `tests/test_waveform.py`:
  - the union keeps a spike in one series and a dip in another;
  - the number of samples stays within `2 × width` per series plus the two edges;
  - the full-resolution window keeps every sample.

  Verify that the existing `window` tests still pass.
- [x] 1.2 Add `Run.waveforms(traces, t0, t1, width)` and `POST /api/runs/{run_id}/waveforms` (D2): a body model with 1 to 16 traces, kind validation, the window checks, and "not found" naming the probe. Add tests to `tests/test_web.py` covering each scenario in "Windowed waveform data for several probes", and verify that they pass.
- [x] 1.3 Extend `GET /api/runs/{run_id}/csv` to accept repeated `probe` and a `kind` given once or once per probe (D3). Update `Run.csv_rows` and `csv_name` to write several columns and join the names. Add tests for the scenario "Server CSV of several probes", a mismatched number of `kind` values (rejected), and a single probe (unchanged), and verify that they pass.
- [x] 1.4 Document `POST /waveforms` and the CSV parameters in `docs/api.md`, matching the style of its existing endpoints. Verify by reading the section against the two server requirements.

## 2. Tile model and layout (workspace.js)

- [x] 2.1 Change the waveform tile to `{traces: [{probe, kind, hidden}], selected}` (D4):
  - `parseLayout` converts single-probe tiles and repairs a stale `selected`;
  - `addWaveformTiles` makes one-trace tiles;
  - `findWaveformTile`, `hasWaveformTiles` and the add-tile choices look at traces.

  Verify in the browser console that a stored single-probe layout loads as one-trace tiles, that `selected` is repaired, and that running a study still adds one tile per probe.

## 3. Plot (plot.js)

- [x] 3.1 Add the light and dark trace palettes (D6), with the current trace colour first. Verify in the browser, in both themes, that four traces are distinct from one another, from the grid, and from the cursor colours.
- [x] 3.2 Build one series per trace, value scales by unit, and a left axis plus an optional right axis (D5). Keep `ranges` and zoom flags for each scale, and fit each axis to its visible traces. Rebuild the plot when the trace list changes; hide with `setSeries`. Verify in the browser:
  - a tile with `/out` and `I(L1)` shows a volt axis on the left and an ampere axis on the right;
  - hiding `I(L1)` hides the ampere axis;
  - a single-trace tile looks unchanged.
- [x] 3.3 Make Shift+wheel, Y-cursor dragging and the crosshair's horizontal line use the selected trace's scale, and make a box zoom set every shown value scale (D5). Verify in the browser the "Plot navigation" scenarios "Shift+wheel follows the selected trace" and "Box zoom".
- [x] 3.4 Report value-axis needs for each side, and take left and right minimums with right padding (D7). Verify in the browser the scenario "Right axes line up".
- [x] 3.5 Draw every visible trace in the PNG, with a key when there are several, in the light palette. Verify that an exported PNG of a tile with `/in` and `/out` shows both traces and the key.

## 4. Chips, selection and Add trace (workspace.js, app.css)

- [x] 4.1 Fetch all of a tile's traces through `POST /waveforms` in `WaveformPlot`. Make a trace missing from the run draw no line and mark its chip. Verify in the browser the scenario "One trace no longer recorded".
- [x] 4.2 Render the chips in the plot label (D8): the probe in its colour, the hover value, the show/hide toggle and the remove button, with the label passing pointer input through outside the chips. Add selecting by click, hiding (dimmed chip, no fit, no readout), and removing (the selection moves on; removing the last trace closes the tile). Add `visibility`, `visibility_off` and `vital_signs` to `icons.js`, `vendor/VERSION.txt` and `SPEC_ICONS`. Verify in the browser every "Chart traces" scenario except the Add trace ones, plus "Label does not block the plot".
- [x] 4.3 Make Y cursors follow the selected axis (D10). Verify in the browser the scenarios "Y cursors follow the selected axis" and "Y cursors keep their values on the same axis".
- [x] 4.4 Add the Add trace side bar `Menu` (D11), with its choices listed directly in the overflow menu, and disabled when nothing is left to add. Verify in the browser the scenarios "Add a trace from the menu" and "Nothing left to add", and that the folded menu lists "Add …" items.

## 5. Readout and export

- [x] 5.1 Build the readout for several traces (D9): a first row, then a row per visible trace with fixed-width columns, three rows visible with vertical scrolling, and one `/measure` request per visible trace under one abort controller. Keep the single-trace readout unchanged. Verify in the browser the scenarios "Values for each trace", "Measurements for each trace" and "Readout with several traces", and that a single-trace tile's readout is unchanged.
- [x] 5.2 Export the visible traces: CSV through the repeated `probe` and `kind` parameters, and file names joined with `_`. Verify in the browser the scenario "Export several traces", and that a single-trace export keeps its old file name.

## 6. Dragging a trace

- [x] 6.1 Add chip dragging (D12):
  - a pending drag outside the chip's buttons, real after 4 px, with pointer capture and Escape to cancel;
  - target tiles of the same study that lack the trace, highlighted, with the one under the pointer highlighted more;
  - a ghost chip;
  - a drop that appends the trace without changing the target's selection.

  Verify in the browser every "Dragging a trace" scenario, and that dragging a tile by its grip still works.

## 7. Docs and regression

- [x] 7.1 Update `docs/usage.md`: charts with several traces, chips (select, hide, remove), Add trace, dragging a trace, the second axis, and the readout and export for several traces. Verify by reading it against the "Chart traces" and "Dragging a trace" requirements.
- [x] 7.2 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice .venv/bin/pytest -q --no-header --tb=short -rfE --disable-warnings`) and `openspec validate multi-trace-charts --strict`, and verify that both pass.
- [x] 7.3 In the browser, in light and dark themes, check every scenario in the change's `specs/web-ui/spec.md` that concerns the UI, including the migration of a stored single-probe layout. Record any that fail before archiving.
