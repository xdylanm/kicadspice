## Why

Tran studies can now be edited in the UI, but they still can't run there. Their results exist only as CSV files written by `kicadspice run`. This change lets a tran study run from the UI and shows its waveforms in the workspace. It is change B1 of the roadmap recorded in the archived `ui-workspace-layout` design (D1, D2, D4–D10, D12, D14, D15, D20). Cursors, measurements and export follow in B2.

## What Changes

- Tran studies become runnable from the UI: the run arrow, **Run selected** and **Run all** include them.
- A UI run of a tran study is a run resource with an id.
  - The run request returns the run id and a short summary (time range, sample count, each probe's min and max) instead of CSV paths.
  - The server parses the run's raw file once and keeps the data in memory. Only the latest run of each study is kept.
  - The run's working files go in a private scratch directory outside `--root`. The directory is created when the server starts and removed when it stops. Results are lost when the server restarts.
  - UI runs write no CSV files. The CLI's CSV output is unchanged.
- A new endpoint returns one probe's waveform for a time window and a plot width in pixels. When the window holds more samples than the plot can show, the server reduces them to the min and max per pixel column, so large runs stay fast to draw.
- The workspace gets **waveform tiles**: one probe of one tran study per tile, plotted in the browser with uPlot (vendored, no build step).
  - Running a tran study that has no tiles adds one tile per probe, stacked, in one **x-group**.
  - Tiles in an x-group share their time axis: zooming or panning one moves all of them.
  - A tile can be moved to another x-group or to a new one.
- Plot navigation:
  - The wheel zooms time around the pointer, and Shift+wheel zooms the y-axis.
  - Dragging pans, and Ctrl/Cmd-drag zooms to a box.
  - Double-click or a Fit button shows the whole run.
- The plots follow the app's light and dark theme.
- The saved workspace layout now records each waveform tile's probe and x-group. Older saved layouts still load.
- **BREAKING** (dependency): `yaml2plot` is removed from the dependencies, and the README's visualization principle is rewritten to say the browser UI plots waveforms.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`:
  - Changed requirements:
    - Root confinement gains an exception for the server's private run scratch directory.
    - Run studies now includes tran studies.
    - Tran studies are no longer "editable but not runnable".
    - Results display covers tran results.
    - Workspace layout persistence also saves waveform tiles and x-groups.
  - New requirements: tran run resources, the windowed and decimated waveform endpoint, waveform tiles, x-groups, and plot navigation.

## Impact

- **Server** (`src/kicadspice/web/`):
  - `projects.py` gains the tran run path and an in-memory run store.
  - `server.py` gains the waveform endpoint and the scratch directory's lifetime.
  - There is a new decimation module.
- **CLI** (`src/kicadspice/cli.py`): the transient run is split so the UI can run it in a directory of its choice and get every probe's data without writing CSVs. The `kicadspice run` output does not change.
- **Static UI** (`src/kicadspice/web/static/`):
  - `workspace.js` gains waveform tiles and x-groups.
  - A new `plot.js` wraps uPlot.
  - `app.js` makes tran studies runnable.
  - uPlot is vendored under `vendor/`.
- **Dependencies:** uPlot 1.6.32 (MIT) is vendored as a static file. `yaml2plot` is dropped from `pyproject.toml`.
- **Docs:** `docs/usage.md`, `docs/api.md` and `README.md`.
- **Tests:** pytest for the run store, the waveform endpoint, decimation and scratch-directory handling. The plot interaction is checked by hand in the browser.
