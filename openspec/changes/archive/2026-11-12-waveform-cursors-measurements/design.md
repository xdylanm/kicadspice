## Context

The roadmap decisions D1–D23 are recorded in the archived `ui-workspace-layout` design and are not re-decided here. This design turns the ones tagged B2 (D3, D16, D17, D18) into concrete choices. The proposal covers the motivation, and `specs/web-ui/spec.md` holds the requirements. The user chose the CSV ranges (visible, whole run, X1–X2) and light-only PNG when this change was proposed.

What B1 left in place:
- **Server:**
  - `web/runs.py` has `RunStore`, which keeps the latest `Run` per `(project, study id)`. A `Run` holds `run_id`, `times`, and `{probe_lower: (probe, values)}`, all as `array('d')`.
  - `Run.waveform` calls `kicadspice/waveform.py`'s pure `window()` for min/max decimation.
  - `server.py` maps `RunNotFound` to 404 and `ProjectError` (with `BadRequest` as 400) to `{"error"}`.
- **CLI:** names tran CSVs `<study>.<sanitize_probe_name(probe)>.csv` with the header `time,<probe>`.
- **Browser:**
  - `plot.js` wraps uPlot with one series per plot. It turns the uPlot cursor off (`x: false, y: false`), binds its own wheel, pointer and dblclick listeners on `u.over`, and reports ranges through `onXRange`, `onYRange` and `onFit` instead of applying them. It rebuilds the uPlot instance when the colour scheme changes.
  - `workspace.js` keeps `views[group] = { x }` per x-group (not saved) and a per-tile `y` state inside `WaveformPlot`.

## Goals / Non-Goals

**Goals:**
- Cursor and crosshair state lives beside the existing x-group view state, so one code path keeps every tile of a group in sync, as zoom does.
- Measurements and CSV read the same in-memory full-resolution run as the waveform endpoint (D3). Nothing is recomputed from decimated data.
- The measure API can gain edge timing, τ and settling later (D17) by adding `options` keys and filling `markers`, with no change to the existing fields.

**Non-Goals:**
- Track or snap cursor modes, edge timing, and τ or settling measurements (deferred, D16 and D17).
- Measuring across tiles, such as the delay from `/in` to `/out`.
- SVG, x-group composite images, or a dark-theme PNG (D18 and the user's choice).
- Saving cursors with the layout.

## Decisions

### D-C1: A pure `measure.py` beside `waveform.py`

The new module `kicadspice/measure.py` holds two functions, neither with web imports:
- `value_at(times, values, t)` returns the linear interpolation between the bracketing samples (found with `bisect`), or `None` outside `[times[0], times[-1]]`. At an exact sample time it returns that sample. Where two samples share a time (a step), it returns the later one.
- `gate_stats(times, values, t0, t1)` clips the gate to the run. It returns all-`None` statistics when the overlap has zero width. Otherwise it builds the piecewise-linear segments over the overlap, using the interpolated edge values and the samples inside, and accumulates:
  - min and max over the segment end points (edges included);
  - `∫v dt = Σ (va + vb)/2 · dt`;
  - `∫v² dt = Σ (va² + va·vb + vb²)/3 · dt`, which is exact for a straight segment.

  `mean = ∫v/T` and `rms = sqrt(∫v²/T)`. `pp = max − min`.

`gate_stats` returns a small `NamedTuple`.

- *Why the exact segment integral:* the trapezoid rule on v² overestimates RMS on coarse segments. The exact form costs no more and keeps the ramp scenario (RMS = 1/√3) exact.
- *Why pure Python:* one pass over the gate's samples, like the decimation. For 10⁶ samples it takes about 0.3 s, which only runs on cursor release, not while dragging.
- *Alternative considered:* numpy, rejected for the same reason as in D-B4.

### D-C2: One `measure` endpoint for cursor values and gate statistics

`POST /api/runs/{run_id}/measure` takes the body `{probe, times: [float], gate: {t0, t1} | null, options: {}}`, validated by a pydantic model.
- One request per tile per cursor release covers both the refined X1 and X2 values and the gate statistics, so a release in a 4-tile group costs 4 requests.
- `options` is a `dict[str, Any]`. B2 supports no keys, and any key gives a 400 that names it. Unknown measurements are rejected rather than ignored, so a newer UI talking to an older server fails loudly.
- `markers` is always `[]` for now. Its future element shape is `{t, label}`, documented in `docs/api.md` as reserved.
- `times` is capped at 16 entries with a 400, as a sanity bound.
- The response floats are plain JSON numbers, and `None` becomes `null`.

POST is used, not GET, because the body is structured and will grow with `options`. The request reads data only and writes no file.

*Alternative considered:* a separate `value` endpoint for the cursors. It needs twice the round trips and two code paths for the same interpolation.

### D-C3: A streamed CSV endpoint

`GET /api/runs/{run_id}/csv?probe&t0&t1` uses `bisect` to find `[t0, t1]` inclusive. It returns a `StreamingResponse` with media type `text/csv` and the header `Content-Disposition: attachment; filename="<study>.<sanitized probe>.csv"`.
- Rows come from a generator over the slice. Each value is formatted with `repr(float)`, which matches the precision of the CLI's `csv.writer`.
- `Run` gains a `study` field, set by `RunStore.add` from the key it already gets, so the server can name the file. The sanitizing reuses `cli.sanitize_probe_name`.

The browser fetches the URL. On an error (404 or 400) it shows the server's message in the tile. On success it turns `response.blob()` into an object URL and clicks a temporary `<a download>` with it.
- This buffers the file in browser memory: a 10⁶-sample CSV is about 40 MB, which is acceptable.
- The data is fetched once, and the error handling stays simple.
- *Alternative considered:* navigating a plain `<a download href>` to the endpoint. It avoids the buffering, but an error then arrives as a downloaded JSON file instead of a message. Checking first would fetch the data twice.

### D-C4: Cursor state lives in the Workspace, beside `views`

- `views[group]` grows from `{ x }` to `{ x, hover: t | null, cursors: { shown, x1, x2 } | null, dragging: false }`.
- Per-tile Y cursors live in `ycursors[tile.id] = { shown, y1, y2 } | null`. They are in the Workspace, not in `WaveformPlot`, so the Y-cursors header toggle and the readout can reach them.
- None of this is in the layout object, so it is never saved (spec: "Cursors not restored").

The flow follows B1's pattern:
1. `plot.js` reports gestures: `onHover(t | null)`, `onCursorDrag(name, value)` and `onCursorRelease(name)`.
2. The Workspace updates `views[group]`.
3. Every tile of the group receives the new view and redraws.

The time cursors therefore have one source of truth per group, just like `x`.
- **First show:** `x1` and `x2` are placed at one third and two thirds of `views[group].x`.
- **Later shows:** the stored times are reused (`shown` toggles only).
- **Moving a tile to another group:** the tile reads the new group's view, so it shows that group's cursors with no extra code.

### D-C5: Drawing the crosshair and cursors in `plot.js` with uPlot hooks

- The cursor lines and the crosshair are drawn on the canvas in a uPlot `draw` hook, using `u.valToPos`.
  - A handle is a small labelled tab: at the top edge of the plotting area for X cursors, and at the right edge for Y cursors.
  - Handles are hit-tested in the existing `pointerdown` listener before pan or box-zoom is chosen. A press within 6 px of a handle starts a cursor drag. Pressing on the line itself pans as before (D15: cursors move by their handles).
  - The pointer becomes `ew-resize` or `ns-resize` over a handle.
- The crosshair uses `pointermove` and `pointerleave` on `u.over` and calls `onHover`.
- The new `setOverlay({ hover, xCursors, yCursors })` stores the state and calls `u.redraw(false)`, which reruns the draw hook without rebuilding paths.
- Drawing on the canvas, not with DOM elements, means the PNG export (D-C7) gets the cursors for free and nothing goes stale on resize.

*Alternative considered:* uPlot's built-in cursor and its `sync` groups. They give a hover line, but not two draggable cursors per group or our own handles. Mixing the two would mean two sources of truth for hover.

### D-C6: The readout and refining values on release

Each waveform tile renders a one-line readout strip under the plot when the crosshair, the X cursors or the Y cursors are active. It is shown in this order:
1. The crosshair's `t` and value.
2. X1, X2, ΔX, 1/ΔX, V(X1) and V(X2).
3. Y1, Y2 and ΔY.
4. The gate statistics: min, max, pp, mean and RMS.

Numbers use `siFormat`. The strip takes height from the plot area, and the plot's ResizeObserver already copes.

Where the values come from:
- **Crosshair and dragging values** are interpolated in JS from the tile's current plotted `time`/`values`, using a small `interpolate` helper in `plot.js`. While the data is decimated these values are approximate, and they are shown with a `≈` prefix.
- **On release**, and when a group's cursors are first shown, or when a run id or a gate changes:
  - Each tile in the group sends one `measure` request for its probe, with `times: [x1, x2]` and the gate.
  - The request is aborted when a newer one starts, using the same `AbortController` pattern as the waveform fetch.
  - The response replaces V(X1), V(X2) and the statistics, and the `≈` prefix is dropped.
- **A tile whose study is not plotting a run** shows no readout values.

### D-C7: PNG by redrawing in light colours offscreen

- `plot.js` gains `toPng({ title })`. It builds a temporary uPlot instance in a detached `div`, with the same size, data, scales and overlay state, but with **light theme tokens**.
- The light colours come from a constant `LIGHT_TOKENS` in `plot.js`, because CSS custom properties can't be read for a theme that isn't active.
- It then composes a canvas: a white background, the title text, and `u.ctx.canvas`. It calls `canvas.toBlob('image/png')` and destroys the temporary instance.
- The crosshair is excluded because the overlay is passed with `hover: null`.
- The file name is `<study>.<sanitized probe>.png`. A JS port of the CLI's `[A-Za-z0-9._-]` rule goes in `workspace.js`.

*Alternative considered:* capturing the live canvas. It would carry dark colours in dark mode, so the user's light-only choice needs the redraw.

The plot keeps `LIGHT_TOKENS` in sync with `app.css` by hand. A comment in each file points at the other.

### D-C8: The header controls

The waveform tile header gains three controls beside Fit:
- **X cursors** (`X1|2`): a toggle that shows the group's state, pressed when shown.
- **Y cursors** (`Y1|2`): a toggle for the tile's own Y cursors.
- **Export ▾**: a `<select>` styled as a menu, like "+ Add tile…", with PNG, CSV (visible range), CSV (whole run) and CSV (X1–X2). The X1–X2 entry is present only while the group's cursors are shown.

The export menu is disabled while the tile's state is not `ok`, which means it is not plotting a run. The CSV ranges map to `t0`/`t1` as follows: visible is `views[group].x`; the whole run omits both; X1–X2 is `[min(x1, x2), max(x1, x2)]`. When X1 equals X2, that range is the single time, `t0 = t1`. The server rejects it with a 400, and the UI shows that error.

## Risks / Trade-offs

- **[Values shown while dragging on decimated data are approximate]** → They are marked `≈` and replaced with exact values on release (D16 accepts this).
- **[A measure request per tile on every release]** → Only on release, never while dragging. Requests are aborted when superseded and cost O(samples in the gate).
- **[The light PNG tokens can drift from `app.css`]** → They are kept in one constant with cross-reference comments, and the PNG scenario is checked by hand in dark mode.
- **[A large CSV is buffered in the browser]** → About 40 bytes per sample, so 10⁶ samples is about 40 MB, which is acceptable. The server streams, so a later change could switch to a direct download link without touching the API.
- **[The handle hit-test competes with pan and box zoom]** → It runs first and only within 6 px of a handle. Ctrl/Cmd-drag still box-zooms anywhere, including over a handle.
- **[No automated UI tests]** → The measurement maths and both endpoints are covered by pytest. Interaction is checked by hand against each scenario, as in B1.

## Migration Plan

No data migration. Saved layouts are unchanged (still version 1) and start with cursors off. Rollback is a code revert. The new endpoints are additive.
