## Context

The UI is a single Vue 3 app in `src/kicadspice/web/static/app.js`. Vue is vendored as an ES module, and there is no build step. `App` renders a top bar, then `.layout`: a resizable left panel (study list; the width lives in `leftWidth` and is dragged through `.splitter`) and `.middle` (the selected study's editors, followed by a Results section). Run state is held in two reactive maps keyed by study id, `statuses` and `results`. `renameStudy` moves their keys when an id changes, and `deleteStudy` removes them. Colours come from CSS variables in `app.css`, with a `prefers-color-scheme: dark` override.

See proposal.md for the motivation. Requirements are in `specs/web-ui/spec.md`.

## Goals / Non-Goals

**Goals:**
- A layout shell and tile workspace that `tran-waveform-plots` can extend by adding a tile kind, without restructuring the workspace.
- A persisted layout format that later changes can extend (x-groups, waveform tiles, 2D splits) without breaking saved layouts.

**Non-Goals:**
- 2D splits, drag-to-dock, or drag-and-drop reordering. Reordering uses move up/down controls.
- Any change to how studies run or to the result payload.

## Decisions

### D-A1: Split `app.js` into native ES modules

The workspace roughly doubles the UI code. Browsers load `import` between files under `static/` natively, so the code can be split without a bundler: `app.js` (shell and state), `editors.js` (the existing study, parameter and source editors, moved as-is), `workspace.js` (the workspace and its tiles), `storage.js` (guarded browser-storage access). *Alternative:* keep one file, which is simpler today but would put waveform code in an even bigger single file in B1.

### D-A2: Tiles read the existing `statuses` and `results` maps

A tile stores only `{ id, kind, study }`. The values tile renders `statuses[study]` and `results[study]`, so no second copy of result state is needed. Renaming a study moves the map keys (as today) and rewrites `tile.study` in the same function. Deleting a study leaves the tile, which then finds the id absent from `config.studies` and renders the "not in the config" state. *Alternative:* copy results into the tile, which would duplicate state and complicate re-run.

### D-A3: Layout model is a tree, A renders one column

```
layout = { version: 1,
           root: { type: "column", children: [ {tile}, {tile}, ... ], sizes: [w0, w1, ...] } }
tile   = { id: "<random>", kind: "values", study: "<study id>" }
```

`sizes` are flex weights, not pixels, so tiles keep their proportions when the window changes size. Dragging a divider moves weight between the two neighbouring tiles only. A renders only a root `column` of tiles. `row` nodes, nested splits and x-group membership come in later changes, as new node types and fields. `version` lets a later change migrate old layouts, and an unknown or unreadable layout falls back to an empty workspace, as the spec requires. *Alternative:* a flat list now and a tree later, which would mean migrating every saved layout.

### D-A4: Storage keys include the server root

`localStorage` is scoped per origin (`127.0.0.1:<port>`), and different `--root` directories can be served on the same port at different times. Keys are therefore `kicadspice:panels` (panel widths and collapsed states, global) and `kicadspice:workspace:<root>:<project path>` (layout). The UI learns the root from a new read-only endpoint, `GET /api/info`, which returns `{ "root": "<resolved root path>" }`. That is the one server addition in this change: no request input, nothing read under the root. Every storage access goes through `storage.js`, which wraps reads and writes in `try`/`catch`, so private windows and blocked storage degrade to defaults.

### D-A5: Panels are flex children with explicit widths; collapsed means a rail

The study list and config panel get pixel widths, from storage or defaults of 300 and 380, with minimums of 160 and 280. The workspace is `flex: 1`. A collapsed panel renders a 28 px rail with a vertical label and an expand button, and keeps its width value for when it expands. Dividers reuse the existing `.splitter` drag logic, generalised to take a target.

### D-A6: The narrow config panel stacks rows into two-line cards

Parameter rows (ref, value, DC, AC, params) and source rows (name, net+, net-, DC, stimulus badge) currently lay out horizontally. At 280 px each becomes a small card: an identifying first line (ref or name, plus a remove button) and a wrapping field line below it. Behaviour and data handling are unchanged, so every existing editing scenario in the web-ui spec must still pass when checked by hand.

### D-A7: Tiles appear when a study runs

`runStudies` adds a tile for each study that has none just before running it, so the "running" status is visible in the tile. A manual "Add tile" menu lists studies that have no tile. Tiles are appended at the bottom with an equal share of weight.

## Risks / Trade-offs

- **The editor reflow could break existing editing behaviour.** → A6 only changes markup and CSS around the same handlers. Tasks include re-checking every web-ui editing scenario by hand.
- **No automated UI tests.** → The new logic that can go wrong (rename, delete, layout parsing and migration) goes in plain functions in `workspace.js` and `storage.js`, which take no DOM and can be checked by hand or, later, by a JS test runner. `GET /api/info` gets a pytest test.
- **A saved layout can reference studies that no longer exist.** → It's shown as "not in the config" per the spec. The user closes those tiles; they're never removed silently.

## Migration Plan

No data migration. Existing configs are untouched. The first load after upgrading starts with an empty workspace and default panel widths. Rolling back means reverting the static files and the endpoint; any stored `localStorage` keys are simply ignored by the old UI.

## Roadmap: decisions for the full transient work

These decisions were made together for the four-change sequence. Changes C, B1 and B2 should build on them and not re-decide them.

| # | Decision | Change |
|---|---|---|
| C1 | Constraint: nothing may rule out streaming waveforms *during* a simulation later (that would need ngspice's shared library, replacing batch mode). | all |
| D1 | The browser renders plots and handles interaction, using **uPlot**. yaml2plot is dropped from `pyproject.toml`, and the README principle is rewritten. | B1 |
| D2 | Decimation is **min/max per pixel column**, on the server. These buckets can be extended incrementally, which suits streaming. | B1 |
| D3 | Measurements are computed **on the server** from full-resolution data. | B2 |
| D4 | A run is a resource with an id. `POST` returns `run_id` and a summary; the waveform is fetched separately with a window `t0`, `t1` and a pixel `width`. | B1 |
| D5 | Run data lives in a per-session scratch directory **outside `--root`**, and is lost on server restart. | B1 |
| D6 | UI runs write no CSVs. The CLI's CSV output is unchanged. | B1 |
| D7 | Scratch is a `tempfile.mkdtemp` directory created at server start and removed on shutdown. The spec states it is outside root confinement. | B1 |
| D8 | Each run's raw file is parsed once into in-memory arrays. | B1 |
| D9 | `op` studies keep the inline result path. | all |
| D10 | Only the **latest run per study** is kept. Run ids are unique, so reference traces can be added later. | B1 |
| D11 | Three panels: study list, config and workspace. The list and config panels can collapse. | **A** |
| D12 | The workspace is independent of selection. Tiles reference `{study_id, probe}`. Tiles in an **x-group** share zoom and cursors. | A (tiles), B1 (x-groups) |
| D13 | The layout is kept in `localStorage` per root and project, as plain JSON (D-A3), so it can move to a sidecar file later. | **A** |
| D14 | Theme: an engineering plot that follows the app's light/dark mode. Colour tokens and the grid strategy are kept separate, so an oscilloscope theme can be added later. | B1 |
| D15 | Gestures: the wheel zooms x around the pointer (Shift+wheel zooms y), drag pans, Ctrl/Cmd-drag zooms to a box, cursors move by their handles, and double-click or a button fits the view. | B1 |
| D16 | Cursors: a hover crosshair synced across the x-group, X1/X2 per x-group (ΔX, 1/ΔX, values per trace), Y1/Y2 per tile (ΔY). Values are interpolated while dragging, then refined to full resolution on release. X1–X2 is the measurement gate. No track or snap modes yet. | B2 |
| D17 | Measurements are gate statistics only (min, max, peak-to-peak, mean, RMS), in a pure Python module. The API carries `options` and returns `markers` so edge timing can be added later. | B2 |
| D18 | Export: PNG per tile (light background by default) and CSV per tile at full resolution from the server. No SVG; the x-group composite image comes later. | B2 |
| D19 | `tran` studies get the same editing as `op` (id, name, probes, parameters, sources with DC), plus `tstep`, `tstop`, `tstart` and `uic` inputs, and the UI can add a tran study. Stimulus stays read-only. | C |
| D20 | Running a tran study that has nothing on screen adds one tile per probe, stacked in one x-group. | B1 |
| D21 | `op` results move into a values tile. | **A** |
| D22 | Analysis inputs take free text such as `1u`. A value the user did not edit keeps its JSON type; `uic` is a checkbox. | C |
| D23 | Order of changes: A `ui-workspace-layout` → C `tran-study-editing` → B1 `tran-waveform-plots` → B2 `waveform-cursors-measurements`. | — |

**Known risk for B1:** uPlot's fast path expects aligned data, with one x array per plot. Traces from different runs have different adaptive timesteps. In decimated views the server should emit every trace on the same bucket grid for the requested window. In full-resolution views it should either join the time axes, with gaps where a trace has no sample, or use uPlot's unaligned `mode: 2`. Spike this early in B1.

**Deferred follow-ups:** oscilloscope theme, cursor track and snap modes, edge-timing, τ and settling measurements, SVG and x-group composite export, stimulus (SIN/PULSE) editing forms, run history and reference traces, 2D workspace splits, AC analysis (needs complex raw-file support), streaming during simulation.
