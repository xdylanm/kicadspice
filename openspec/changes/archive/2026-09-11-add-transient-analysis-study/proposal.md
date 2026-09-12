## Why

The `run` command only supports `"op"` (operating-point) studies, which report a single scalar per probe. Transient analysis is the next study type the config schema anticipates (per the design principles in the README), and it needs a different kind of output: a waveform per probe rather than a single value. To keep scope tight, this change limits transient output to writing each probed waveform to its own CSV file, deferring visualization (e.g. yaml2plot) to later work.

## What Changes

- Add a `"tran"` study type alongside `"op"` in the study configuration schema. A `"tran"` study SHALL declare an `analysis` object with the transient timing parameters ngspice's `.tran` statement needs (`tstep`, `tstop`, and optionally `tstart`, `uic`).
- Running a `"tran"` study executes one ngspice transient simulation and writes one CSV file per probe, each with a header row and two columns: `time` and the probe name.
- CSV filenames follow the pattern `<study-id>.<sanitized-probe>.csv`, where "sanitized" means every `/` or other filesystem-unsafe character in the probe name is replaced with `_` (e.g. probe `/Vout` in study `tran` writes `tran._Vout.csv`).
- Add a `--output-dir <dir>` flag to the `run` subcommand controlling where CSV files are written; it defaults to the config file's directory.
- The per-study result for a successful `"tran"` study reports the list of CSV file paths written, one per probe, in both text and `--json` output (replacing the node-to-voltage map used by `"op"` studies).
- Config-level validation extends to `"tran"` studies: a missing or malformed `analysis` object (missing `tstep`/`tstop`) is a config-level failure, consistent with existing required-field checks.

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-node-voltage`: Add the `"tran"` study type, its `analysis` config fields, the `--output-dir` flag, per-probe CSV waveform output, and the corresponding config-level validation and per-study result reporting.

## Impact

- Affects `src/kicadspice/cli.py`: adds a transient simulation path (add `.tran` to the netlist, read all probed traces from the resulting raw file), a probe-name-to-filename sanitizer, CSV writing, `--output-dir` argument handling, extended config validation, and extended text/JSON rendering for `"tran"` results.
- Adds `"tran"` coverage to `tests/test_cli.py` (config validation, CSV file contents and naming, `--output-dir` behavior) using the existing KiCad test assets.
- No new dependencies: CSV writing uses the stdlib `csv` module; simulation continues through the existing `spicelib`/`ngspice` path.
- Updates `docs/usage.md` to document the `"tran"` study type, its config shape, and the `--output-dir` flag.
