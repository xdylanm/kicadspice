## 1. Simulation and decimation core

- [x] 1.1 Add `simulate_transient(..., work_dir)` to `cli.py` returning `(times, {probe: values})`, and make `run_transient` a wrapper around it (D-B2); verify the existing CLI tran tests pass unchanged
- [x] 1.2 Add `kicadspice/waveform.py` with the window/decimation function (D-B4); verify with new unit tests for: full-resolution window with edge neighbours, decimated window of 100000 samples at width 500 (≤ 1002 points, spike and extremes kept), window at the run edges (no neighbour beyond), single-sample columns

## 2. Server: run store, scratch and endpoint

- [x] 2.1 Add `web/runs.py` with `RunStore` (latest run per project path and study id, lookup by run id, lock) and the scratch directory lifecycle in `create_app` (mkdtemp outside root, lifespan + atexit removal) (D-B3); verify with tests that the scratch is outside root and is gone after the `TestClient` context exits
- [x] 2.2 Make `run_project_study` run `tran` studies through `simulate_transient` in `scratch/<run_id>/`, store the run, delete the run's work directory, and return the summary; discard the previous run before running; keep `op` unchanged (D-B5); verify with simulation tests that a tran run returns `run_id`, `t0`, `t1`, `points` and per-probe min/max, writes no CSV or other file under the root, and that a failed re-run returns `error` and discards the old run
- [x] 2.3 Add `GET /api/runs/{run_id}/waveform` with `probe`, `t0`, `t1`, `width` validation and 404s for unknown run or probe (D-B5); verify with tests for each error case, a decimated response, a full-resolution response, and that a superseded run id returns 404

## 3. Browser plotting

- [x] 3.1 Vendor uPlot 1.6.32 (`uPlot.esm.js`, `uPlot.min.css`) under `static/vendor/`, record it in `VERSION.txt`, and link the CSS in `index.html`; verify the files load in the browser pane with no console errors
- [x] 3.2 Add `static/plot.js` wrapping uPlot: SI tick formatter, theme tokens read from CSS with recreate on colour-scheme change, wheel / Shift+wheel / drag / Ctrl-Cmd box / double-click handlers that report ranges instead of applying them, `ResizeObserver` (D-B6, D-B10); add the `--plot-*` tokens to `app.css`; verify by hand in the browser pane in light and dark

## 4. Workspace: waveform tiles and x-groups

- [x] 4.1 Extend `workspace.js` layout functions: `waveform` tile kind with `probe` and `group`, `parseLayout` accepting it (still version 1), `findWaveformTile`, `addWaveformTiles(layout, study, probes)` in one new group, `setTileGroup`, and stable group labels (D-B7, D-B9); verify an old saved layout and a layout with waveform tiles both load in the browser pane
- [x] 4.2 Render waveform tiles in `Workspace`: header with study, id, probe, status and x-group select; body states (running, error, not run yet, probe not in latest run) and the plot; x-group view state and per-tile y state; debounced, abortable fetching keyed by run id, range and width (D-B7, D-B8); verify each "Waveform tile" and "X-groups" scenario by hand
- [x] 4.3 Make `tran` studies runnable in `app.js` (run arrow, checkbox, Run selected, Run all, tran badge beside the run arrow, remove the "not available yet" note), add waveform tiles on first run, and list tran probes in "+ Add tile…" (D-B11); verify the "Editing and running op and tran studies", "Run studies" and "Results display" scenarios by hand

## 5. Dependencies and docs

- [x] 5.1 Remove `yaml2plot` from `pyproject.toml` and rewrite the README visualization principle (D-B12); verify `pip install -e ".[dev]"` succeeds and `grep -ri yaml2plot` finds no remaining code or docs reference outside archived changes
- [x] 5.2 Update `docs/usage.md` (running tran studies, waveform tiles, x-groups, navigation gestures) and `docs/api.md` (tran run summary, waveform endpoint with an example `curl`); verify the examples match the implemented responses

## 6. Verification

- [x] 6.1 Run the full test suite with ngspice 47 on PATH and verify no failures and no skips
- [x] 6.2 In the browser pane, run a tran study on a scratch copy of a test asset and check every web-ui scenario in this change (including "Plot navigation", "Theme followed", "Waveform tiles restored" and "Run files stay out of the root"), plus a long run (≥ 10⁵ samples) to confirm zoom and pan stay responsive
