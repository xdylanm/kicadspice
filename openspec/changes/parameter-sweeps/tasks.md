## 1. Dependency and fixtures

- [ ] 1.1 Add `pyarrow` to `[project].dependencies` in `pyproject.toml` and install it into the venv. Verify that `pip install -e ".[dev]"` succeeds and `python -c "import pyarrow.parquet"` works. Check that CI's install step picks it up.
- [ ] 1.2 Add sweep test configs (a separate config file beside the asset, or extra studies in it) for `tests/assets/attenuverters`: a 1-D `op` sweep of `{"model": "__RV1", "param": "position"}` from 0 to 1 with `num` 11; a 2-D `op` sweep that adds `.param vin` (an `ina` source with `"DC": "{vin}"` and a nominal `vin` entry); and a `tran` sweep on a small asset (`rc_lowpass` or `param_divider`) over 3 values of one setting. Verify that `kicadspice run` (without `--sweep`) accepts each config once validation lands.

## 2. Sweep model and validation

- [ ] 2.1 Add `src/kicadspice/sweep.py` with sweep validation covering every case in the "Sweep validation" requirement, raising `ConfigError` with diagnostics that name the study. Call it from `validate_config`. Verify with `tests/test_sweep.py` unit tests, one per rejected case, plus a test that `kicadspice run` without `--sweep` rejects an invalid sweep.
- [ ] 2.2 Add point expansion: `step` ranges with the 1e-9·|step| end tolerance, `num` with `lin` and `log` scales, `values` and tuples, an outer product with the first axis outermost, and `%.12g` formatting of generated values. Verify with unit tests for the "Sweep study field" scenarios (nested order, step reaching stop, log range, zipped tuples, expression pass-through) and a negative-going step.
- [ ] 2.3 Add target handling: the default and given column names, uniqueness and reserved names, and turning a (target, value) pair into a one-key `parameters` entry. Verify with unit tests that each target form produces the entry `_apply_parameter` expects and that column names match the "Sweep targets" table.

## 3. Execution

- [ ] 3.1 Refactor `_prepare` in `cli.py` (and `run_operating_point`, `simulate_transient`, `simulate_ac`) so the netlist can be passed in already loaded and edited, without changing the behaviour of the existing callers. Verify that the full existing test suite passes unchanged.
- [ ] 3.2 Add the per-point runner: load the netlist once and apply the base `parameters` (a failure here is a study error); for each point, apply its entries, then prepare, run ngspice and read the probes in a temporary directory of its own; catch `STUDY_ERRORS` per point. Verify with tests: the 1-D attenuverters sweep gives 11 results with `/YA` different at position 0 and 1, an unconvergeable or bad value on one point leaves the other points intact, and a target `R99` fails every point and gives study status `error`.
- [ ] 3.3 Add `--jobs N` with a `ThreadPoolExecutor`, calling `netlistmod_ready()` before the pool starts. Verify with a test that a sweep run with `--jobs 4` writes the same Parquet rows, in the same order, as `--jobs 1`.

## 4. Output

- [ ] 4.1 Write `<stem>.parquet` with `ParquetWriter`: one row group per point, in point order (buffering points that finish early), with the column order and types from "Sweep data files" (numeric target columns when every value reads as a SPICE number, otherwise text). Verify with tests that read the file back with `pyarrow.parquet` for `op`, `tran` (each point holding its own number of samples) and `ac` (`_re`/`_im` columns), and that a failed point has no rows.
- [ ] 4.2 Write `<stem>.sweep.json` (study, sweep as configured, columns with their targets, and per-point values, status and error) and, for `op`, `<stem>.csv`. Plan stems across the selected studies, adding `_<id>` when stems clash. Verify with tests on the sidecar's content for a sweep with a failed point, on the CSV matching the Parquet rows, and on two studies with the same name getting different files.
- [ ] 4.3 Make sure swept `tran`/`ac` studies write no per-probe CSVs, and that studies run without `--sweep` write exactly what they did before. Verify with tests that list the output directory in both cases.

## 5. CLI

- [ ] 5.1 Add `--sweep`, `--force-sweep` and `--jobs` (a positive integer) to `run`. With `--sweep`, check the 100-point limit across the selected studies before any study runs and exit nonzero, listing each study and its point count and mentioning `--force-sweep`. Verify with tests for the "Running sweeps from the command line" scenarios (no flag, flag, 121 points stopped, forced, `--jobs 0` rejected).
- [ ] 5.2 Add the text summary (header with the point count, a table for a 1-D `op` sweep, a per-point list otherwise, then the file paths), the `--json` `sweep` object, and the exit status (nonzero on any study error or any failed point). Verify with tests for each scenario in "Sweep result summary" and for the exit status after one failed point.

## 6. Web UI

- [ ] 6.1 In `web/projects.py` / `web/server.py`, run a study that has a `sweep` at its nominal configuration and add the `notice` to the run response. Show the notice with the study's result in the UI. Verify with a `tests/test_web.py` case for the response's `notice`, and in the browser preview that the notice appears for the attenuverters sweep study.
- [ ] 6.2 Verify with a `tests/test_web.py` case that saving a config with a `sweep` after editing that study's parameters keeps `sweep` unchanged, and that a save with an invalid sweep is rejected and leaves the file untouched.

## 7. Docs and final check

- [ ] 7.1 Document sweeps in `docs/usage.md`: the `sweep` field with examples (a range, log, nested, zipped, a source through a `.param` and the nominal-value rule), the `--sweep`, `--force-sweep` and `--jobs` flags, the output files and their columns, and a short pandas example for loading the Parquet file. Add the sweep functions to `docs/api.md`. Verify that each documented example config passes validation (a small test that loads the examples, or by hand).
- [ ] 7.2 Run the full suite with ngspice 47 (no simulation tests skipped) and `openspec validate parameter-sweeps --strict`. Record the attenuverters 11-point `op` sweep's wall time with `--jobs 1` and `--jobs 4` in the change notes, as a baseline for a possible `.dc` fast path.
