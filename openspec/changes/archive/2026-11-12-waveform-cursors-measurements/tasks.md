## 1. Measurement core

- [x] 1.1 Add `kicadspice/measure.py` with `value_at` and `gate_stats` (D-C1). Verify with new unit tests in `tests/test_measure.py` covering: a ramp (min 0, max 1, pp 1, mean 0.5, RMS 1/√3); time-weighting on non-uniform steps (the 0.9005 V scenario); interpolated gate edges included in min and max; a gate partly outside the run; zero-width overlap and a gate outside the run (all None); `value_at` at a sample, between samples, at a step, and outside the run (None)

## 2. Server endpoints

- [x] 2.1 Give `Run` a `study` field set by `RunStore.add`, and add `Run.measure(probe, times, gate)` and `Run.csv_rows(probe, t0, t1)` (D-C2, D-C3). Verify that the existing run-store tests still pass
- [x] 2.2 Add `POST /api/runs/{run_id}/measure` with a pydantic body, 400s for `t0 >= t1`, unknown `options` keys and more than 16 `times`, and 404s for an unknown run or probe (D-C2). Verify with simulation tests on the INVERTER tran study: `values` (one inside the run, one outside giving null), gate statistics that agree with `measure.gate_stats` on the stored arrays, `markers == []`, each error case, a superseded run id answered with 404, and no file written under the root
- [x] 2.3 Add `GET /api/runs/{run_id}/csv` streaming `time,<probe>` rows with `Content-Disposition` `attachment; filename="<study>.<sanitized probe>.csv"` (D-C3). Verify with tests for: whole run (row count equals `points`), a window (inclusive bounds, rows match the stored samples exactly), an empty window (header only), `t0 >= t1` giving 400, unknown probe or run giving 404, and no file written under the root

## 3. Plot overlay

- [x] 3.1 Extend `plot.js`: a `draw` hook for the crosshair and the X and Y cursor lines with labelled handles; `setOverlay`; `pointermove`/`pointerleave` hover reporting through `onHover`; handle hit-testing ahead of pan and box zoom, with `onCursorDrag` and `onCursorRelease`; resize cursors over handles; and an `interpolate(time, values, t)` helper (D-C5). Verify by hand in the browser pane that lines and handles draw in light and dark, dragging a handle does not pan, and Ctrl-drag over a handle still box-zooms
- [x] 3.2 Add `toPng({ title })` to `plot.js`, which redraws offscreen with `LIGHT_TOKENS` and the overlay without the hover line (D-C7), with cross-reference comments in `plot.js` and `app.css`. Verify by hand that a PNG exported in dark mode has a light background, the title and the shown cursors

## 4. Workspace: cursors, readout and export

- [x] 4.1 Extend `views[group]` with `hover` and `cursors`, and add per-tile `ycursors` in `Workspace`. Wire the crosshair sync, the header X1|2 and Y1|2 toggles (first show at ⅓ and ⅔, later shows reuse the positions), cursor drags across the group, and a moved tile adopting its new group's cursors (D-C4, D-C8). Verify the "Hover crosshair", "X cursors" and "Y cursors" scenarios by hand
- [x] 4.2 Add the readout strip and the measure fetching: approximate `≈` values while dragging, then one abortable `measure` request per tile on release, when cursors are first shown, and on a run-id change (D-C6). Verify the "Values refined on release", "Gate measurements" and "Measurements follow the cursors" scenarios by hand, comparing a value against a direct `curl` of the measure endpoint
- [x] 4.3 Add the Export menu: PNG, CSV (visible range), CSV (whole run), and CSV (X1–X2) only while X cursors are shown; disabled unless the tile is plotting; blob download; server errors shown in the tile; a JS port of the probe-name sanitizing for file names (D-C3, D-C8). Verify every "Waveform export" scenario by hand, including that no file appears under the root
- [x] 4.4 Add cursor, handle and readout styles to `app.css` with light and dark tokens. Verify the readout fits a narrow workspace without overflowing the tile

## 5. Docs

- [x] 5.1 Update `docs/usage.md` (the crosshair, X and Y cursors, gate measurements, export, and the handle-drag gesture) and `docs/api.md` (the measure and CSV endpoints with example `curl`s, and `markers` and `options` noted as reserved). Verify the examples match the implemented responses

## 6. Verification

- [x] 6.1 Run the full test suite with ngspice 47 on PATH and verify no failures and no skips
- [x] 6.2 In the browser pane, on a scratch copy of a test asset, check every web-ui scenario in this change (including "Cursors not restored" and "Dragging a handle moves the cursor"), plus releasing a cursor and exporting a whole-run CSV on a long run (≥ 10⁵ samples) to confirm both stay responsive
