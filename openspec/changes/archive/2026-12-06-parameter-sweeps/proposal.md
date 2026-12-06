## Why

Designing a circuit means asking how it behaves across a range of settings (a pot's wiper position, a resistor value, an input level), not just at one nominal point. Today each configuration needs its own hand-written study, and the results land in separate files with no record of which parameters produced them. Issue #72 asks for parameter sweeps that run a study across many configurations and record the probe results as one parameterized dataset for analysis.

This is phase 1 of three: running sweeps and writing their data. Viewing swept tran/ac curves in the web UI (phase 2) and per-point measurements (phase 3) build on it.

## What Changes

- A study MAY declare a `sweep`: a list of axes combined as an outer product. Each axis has a `name`, one or more `targets` (each naming a setting the study's `parameters` entries can set: a component `value`, `dc` or `ac`, an element or instance param, a `.model` param, or a top-level `.param`), and either a range (`start`, `stop` with `step`, or `num` with `scale` `lin` or `log`) or a `values` list (one value per point, or one tuple per point when the axis has several targets, which gives zipped sweeps).
- Harness sources are swept indirectly: a source value references a `.param` (e.g. `"DC": "{vin}"`) and the sweep targets that `.param`. That `.param` needs a nominal value, from a `parameters` entry or the netlist (a documented rule, not validated).
- `kicadspice run` gains:
  - `--sweep`: sweep each selected study that has a `sweep`. Without it, such a study runs once at its nominal `parameters`, exactly as today.
  - `--force-sweep`: run a sweep that expands to more than 100 points. Without it, such a sweep stops before running with a message giving the point count.
  - `--jobs N` (default 1): run up to N points at once.
- The controller runs ngspice once per point (no `.step`, `.control` or `.dc`). A failed point is recorded and the remaining points still run.
- A swept study writes `<stem>.parquet` (long format: one row per point and sample, with the axis values as columns) and `<stem>.sweep.json` (axes, targets, and each point's values and status) to the output directory. A swept `op` study also writes `<stem>.csv`, the same table. Swept `tran` and `ac` studies write no per-probe CSV files.
- The text summary prints a table for a 1-D `op` sweep, and otherwise lists the parameter tuples that ran with each one's status. `--json` reports the written files and the per-point status.
- `pyarrow` (Apache-2.0) becomes a dependency.
- The web UI keeps a study's `sweep` when it saves a config. Running a study that has a `sweep` from the UI runs its nominal configuration and says that the UI does not run sweeps yet.

## Non-goals

- Viewing swept tran/ac curve families in the web UI, and editing `sweep` in the config editor (phase 2).
- Per-point measurements such as rise time or settling time plotted against a parameter (phase 3).
- A `.dc` fast path for `op` sweeps.

## Capabilities

### New Capabilities
- `parameter-sweeps`: the `sweep` study field and its validation, point expansion (ranges, lists, tuples, nesting), the `run --sweep`, `--force-sweep` and `--jobs` flags, per-point execution and failure isolation, the Parquet, sidecar JSON and `op` CSV outputs, and the sweep text and JSON summaries.

### Modified Capabilities
- `web-ui`: saving a config keeps a study's `sweep`. Running a study that has a `sweep` runs its nominal configuration and says the sweep was not run.

## Impact

- `src/kicadspice/cli.py`: config validation for `sweep`, the new `run` flags, and dispatch to the sweep runner. The per-study run path is reused for each point.
- New module `src/kicadspice/sweep.py`: axis validation, point expansion, the per-point runner (serial or parallel), and the output writers.
- `src/kicadspice/web/projects.py` and `web/server.py`: the nominal run of a sweep study and its notice. Save validation picks up the new field.
- `pyproject.toml`: add `pyarrow` to the dependencies.
- Tests: a sweep on the `attenuverters` asset (`__RV1 position` as an `op` sweep), a 2-D sweep, zipped tuples, log spacing, the point limit, a failed point, and a `tran` sweep checking the Parquet layout.
- Docs: `docs/usage.md` (sweep config, flags and output files) and `docs/api.md`.
