## Context

The roadmap decisions D1–D23 are recorded in the archived `ui-workspace-layout` design and are not re-decided here. This design turns the ones tagged B1 into concrete choices. The proposal covers the motivation, and `specs/web-ui/spec.md` holds the requirements.

Current state:
- `projects.run_project_study` rejects any study that isn't `op`, then calls `cli.run_study`.
- For tran, `cli.run_study` calls `run_transient`, which:
  - runs ngspice in a `TemporaryDirectory`;
  - parses the ASCII raw file with `rawfile.read_raw`;
  - returns `{probe: [(t, v), ...]}`, which `run_study` writes out as CSV files.
- In the UI:
  - `app.js` keeps the run state in two reactive maps, `statuses` and `results`, keyed by study id.
  - `workspace.js` has one tile kind, `values`, and a version-1 layout tree: a root `column` of tiles with flex-weight `sizes`.
  - Static files are native ES modules with no build step, and Vue is vendored under `static/vendor/`.

## Goals / Non-Goals

**Goals:**
- A run, waveform and tile model that B2 can extend:
  - cursors use the same x-group view state;
  - measurements and CSV export read the same in-memory run;
  - nothing rules out streaming later (C1).
- Large runs stay responsive. The browser never receives more than about two samples per pixel column.

**Non-Goals:**
- More than one trace per tile, or overlaying traces from different runs.
- Cursors, the hover crosshair, measurements and export (B2).
- Persisting zoom, or keeping more than one run per study.
- Any change to `kicadspice run` output.

## Decisions

### D-B1: One trace per tile in B1, which defers the aligned-data risk

The roadmap flagged a risk: uPlot's fast path wants one shared x array per plot, but traces from different runs have different adaptive timesteps. In B1 a waveform tile plots exactly one probe of one run, so each uPlot instance has one x array and one series, and the risk doesn't arise. An x-group shares only the **x scale range**, synced in JS, not data arrays, so tiles in a group can come from runs with different time axes. When overlays arrive (reference traces, several probes in one tile), the waveform endpoint will grow a multi-probe form that returns every trace on one bucket grid when decimated. *Alternative:* overlays now, using uPlot `mode: 2`, which is more work and not needed for D20.

### D-B2: Split the transient run so the UI picks the work directory and keeps raw arrays

`cli.py` gains `simulate_transient(netlist_path, probes, analysis, parameters, sources, work_dir)`. It does what `run_transient` does today inside the given directory and returns `(times, {probe: values})` as float sequences. `run_transient` keeps its signature and output: it calls `simulate_transient` inside a `TemporaryDirectory` and zips the result. That keeps the CLI and its tests unchanged (D6). The UI path calls `simulate_transient` with `scratch/<run_id>/` and then deletes that directory once the data is in memory (D8). The raw file is parsed once and never read again. Errors are classified exactly as `run_study` does today (`SpiceNetlistError`, `RawReadError`, `RuntimeError`, `LookupError` become a `status: "error"` result).

### D-B3: An in-memory run store, owned by the app

A new module, `web/runs.py`, holds `RunStore`:
- `_latest: {(project_path, study_id): Run}` and `_by_id: {run_id: Run}`, guarded by a `threading.Lock`. FastAPI runs the plain `def` handlers in a thread pool.
- `Run` holds `run_id`, `times` and `{probe_lower: (probe, values)}`, all stored as `array('d')` (8 bytes per sample, compared with about 32 for a list of floats).
- `run_id` is `uuid4().hex`.
- `replace(key, run_or_none)` removes the old run from both maps, before the new run starts, so a failed re-run also discards it (spec: "Failed run discards the previous run").
- `get(run_id)` raises `NotFound`.

`create_app(root)` builds one store and one scratch directory per app.
- The scratch directory comes from `tempfile.mkdtemp(prefix="kicadspice-")`.
- `create_app` checks that it is not inside the resolved root, and fails to start if it is.
- A FastAPI `lifespan` handler removes it with `shutil.rmtree` on shutdown, and an `atexit` hook does the same as a fallback.

Tests use `with TestClient(app)` so the lifespan runs. *Alternative:* a module-global store, which leaks state between test apps.

### D-B4: Decimation in a pure-Python module, without numpy

The new module `kicadspice/waveform.py` has `window(times, values, t0, t1, width) -> (time, values, decimated, points)`:
1. Find the window's sample indices with `bisect` on `times`.
2. If the window holds at most `2*width` samples, slice it.
3. Otherwise, walk the slice once, assigning each sample to column `floor((t - t0) / (t1 - t0) * width)`, which is clamped. Track each column's min and max index, and emit them in index order.
4. Prepend the sample just before `t0` and append the one just after `t1`, when they exist.

The function is pure and has no web imports, so it's directly unit-testable, and B2's measurements module can sit beside it. The cost is O(samples in the window) per request. For 10⁶ samples that's about 0.3 s in CPython, which is acceptable for B1. If it isn't, a precomputed min/max pyramid per run is a drop-in replacement, and its buckets can be extended incrementally, which suits streaming (D2, C1). *Alternative:* numpy, which would be faster but adds a heavy dependency for one loop.

### D-B5: API shape

- `POST /api/projects/run` keeps its path and body.
  - `op` results are unchanged (D9).
  - A `tran` study now returns the summary from the spec ("Tran run resource").
  - The type check becomes "op or tran". `validate_config` already rejects any other type, so that rejection names the type through the existing `InvalidConfig` path.
- `GET /api/runs/{run_id}/waveform` is new.
  - Its query parameters are `probe: str`, `t0: float | None`, `t1: float | None` and `width: int`, with `Query(ge=1, le=10000)` on `width`.
  - Out-of-range values come back as FastAPI's 422.
  - `t0 >= t1` gives a 400 `PathError`-style `ProjectError`.
  - An unknown run id or probe gives a 404 whose message names it.
  - Probe lookup is case-insensitive, as SPICE names are.
  - The response is JSON number arrays. Python's float repr round-trips, which meets "full precision".

The polling-free design suits streaming later: a growing run only moves `t1`, and the same window queries work.

### D-B6: Vendor uPlot 1.6.32 and wrap it in `plot.js`

- `static/vendor/uPlot.esm.js` and `uPlot.min.css` are pinned to 1.6.32 (MIT) and recorded in `vendor/VERSION.txt`, like Vue.
- `index.html` links the CSS.
- `plot.js` exports `createWaveformPlot(el, {onXRange, onYRange})`, which returns `{setData, setX, setY, resize, destroy}`.
  - uPlot is configured with two series (time, volts), `scales.x.time = false` (seconds, not dates), and `cursor.drag` disabled.
  - Its cursor points and lines are hidden; B2 turns them on as the crosshair.
  - Tick labels go through a shared SI formatter (`1.5m`, `200µ`), so the time axis reads in seconds and the y-axis in volts.
- Navigation (D15) is done with native listeners on `u.over`:
  - `wheel` zooms around the pointer, with factor 1.2 per notch.
  - Shift+wheel zooms y.
  - Pointer drag pans, and Ctrl/Cmd+drag draws a box with uPlot's select rectangle.
  - `dblclick` fits the view.
- `plot.js` never changes x by itself. It reports the requested range through `onXRange`, and the workspace applies it to the whole group (D-B7). That way one code path keeps every tile in a group in sync.
- A `ResizeObserver` on the tile body calls `u.setSize`.

### D-B7: X-group view state lives in the Workspace and is not persisted

- A waveform tile is stored as `{ id, kind: "waveform", study, probe, group }`, where `group` is a random id.
- `Workspace` keeps a reactive `views: { [group]: { x: [min, max] | null } }` and a per-tile `y: { manual, range }`, neither saved (spec: zoom is not persisted).
- When a tile reports an x range, the Workspace sets `views[group].x`, and every tile in that group applies it and refetches its data.
- A group with `x: null` adopts `[t0, t1]` from the first run summary one of its tiles sees.
- Fit sets `x` to the union of `[t0, t1]` over the group's tiles' current runs and clears `y.manual` on the tile that was fitted. The spec says double-click fits that tile's y and the group's time range.
- Moving a tile between groups (a header `<select>` listing "X1…Xn" and "New group") only changes `tile.group`. Labels are numbered by the order in which groups first appear in the layout, so they stay stable across reloads.

### D-B8: Data fetching per tile

- Each waveform tile fetches `/api/runs/<run_id>/waveform` for its group's x range at `Math.round(plot width in CSS px)`.
- Fetches are debounced by about 60 ms while zooming or panning. An `AbortController` cancels a stale request, and the last data stays drawn until new data arrives, so the plot doesn't flicker.
- The `run_id` comes from `results[study]`. A change of run id (a re-run) triggers a fetch.
- A 404 for the probe shows "not in the latest run". A 404 for the run, which can happen when the server restarted, shows "not run yet".
- While y is not manual, it is fitted to the fetched data with a 5 % margin. A flat trace gets ±0.5 V, or ±10 % of its value if that's larger.

### D-B9: Layout format stays at version 1

The waveform tile adds a kind and two string fields, so every saved version-1 layout is still valid and loads unchanged. `parseLayout` accepts `kind: "waveform"` only when `probe` and `group` are strings, and still drops anything else it can't read. An older UI reading a newer layout drops the waveform tiles, which is acceptable. A version bump is saved for a change that isn't additive, such as 2D splits.

### D-B10: Theme tokens are separate from grid strategy

`app.css` gains plot tokens: `--plot-bg`, `--plot-grid`, `--plot-axis`, `--plot-text` and `--plot-trace`, with a dark override. `plot.js` reads them with `getComputedStyle` when it creates a plot. It listens to `matchMedia("(prefers-color-scheme: dark)")` and on a change destroys and recreates its uPlot instance, keeping the current data and ranges. That's simpler than restyling uPlot in place, and it's rare. Grid density and tick spacing are uPlot axis options kept in one constant, so an oscilloscope theme (D14, deferred) only adds a second token set and grid constant.

### D-B11: Tile creation on run

`runStudies` handles `op` as it does now. For a `tran` study with no waveform tile, before sending the request, it creates one group id and adds one tile per probe (D20) with an equal height share. A tran study that already has tiles gets none added. Tiles whose probe is missing from the summary show the "not in the latest run" state. The "+ Add tile…" menu lists `op` studies without a values tile, as now, plus a `study › probe` entry for each tran probe without a waveform tile.

### D-B12: Drop yaml2plot

`yaml2plot` is removed from `pyproject.toml` dependencies. Nothing imports it. The README principle becomes: waveforms are plotted in the browser UI (uPlot), from data the server decimates.

## Risks / Trade-offs

- **[Pure-Python decimation is slow for very long runs]** → The cost is O(samples in the window) only, and every request is debounced and cancellable. A min/max pyramid is a local replacement inside `waveform.py` if profiling shows a need.
- **[Memory for large runs]** → `array('d')` storage, only the configured probes are kept, and only the latest run per study. A 10⁶-sample run with 4 probes holds about 40 MB.
- **[ASCII raw parsing builds Python float lists before they're converted to arrays]** → Peak memory is briefly higher during a run. A binary raw reader can come later without changing the API.
- **[Custom gestures conflict with uPlot's built-in cursor handling]** → Disable `cursor.drag` and bind our own listeners on `u.over`. B2 adds cursor handles in the same place.
- **[No automated UI tests]** → Layout parsing, group labelling and SI formatting are plain functions. Server-side behaviour (run store, endpoint, decimation, scratch) is covered by pytest. Plot interaction is checked by hand against each spec scenario.
- **[The scratch directory survives a hard kill]** → It's a `kicadspice-*` directory in the system temp directory, which the OS cleans up. It is never inside the root.

## Migration Plan

No data migration. Saved version-1 layouts load as before. After upgrading, `pip install -e .` stops installing yaml2plot, and an existing install can uninstall it by hand. Rollback is a code revert. Waveform tiles in saved layouts are then dropped by the old parser.
