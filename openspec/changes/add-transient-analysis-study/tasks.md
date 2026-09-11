## 1. Config schema and validation

- [ ] 1.1 Add `"tran"` to `SUPPORTED_STUDY_TYPES` and extend `validate_config` to require an `analysis` dict with `tstep` and `tstop` for `"tran"` studies; verify with unit tests covering a valid `"tran"` study, a missing `analysis` object, and an `analysis` object missing `tstep`/`tstop`
- [ ] 1.2 Update the unsupported-type error message to name both supported types; verify with a unit test asserting the message on an unrecognized `type`

## 2. Transient simulation

- [ ] 2.1 Implement `run_transient(netlist_path, node_names, analysis) -> dict[str, list[tuple[float, float]]]`, mirroring `run_operating_point`'s temp-copy/`SimRunner`/`RawRead` pipeline but adding `.tran <tstep> <tstop> [<tstart>] [uic]` and reading each probe's full time/value trace; verify with a unit test against the `basic_R_divider` fixture asserting the returned waveform has more than one time point
- [ ] 2.2 Raise the same `LookupError` behavior as `run_operating_point` when a requested probe is absent from the transient results; verify with a unit test

## 3. CSV output and filename sanitization

- [ ] 3.1 Implement a `sanitize_probe_name` helper that replaces every character outside `[A-Za-z0-9._-]` with `_`; verify with a unit test asserting `/Vout` sanitizes to `_Vout`
- [ ] 3.2 In `run_study`, for `"tran"` studies write one CSV file per probe (header `time,<probe>`, one row per time point) to `<output_dir>/<study_id>.<sanitize(probe)>.csv`, and build the study's `probes` result as a map of probe name to written file path; verify with a unit test asserting `tran._Vout.csv` is created with the expected header and row count

## 4. CLI wiring for --output-dir

- [ ] 4.1 Add an `--output-dir <dir>` argument to the `run` subparser; verify with `kicadspice run --help` showing the flag
- [ ] 4.2 In `report_run`, resolve the effective output directory (`--output-dir` value, or the config file's parent directory when omitted), create it if missing, and pass it through to `run_study`; verify with a unit test asserting CSV files land in the config's directory by default and in the given directory when `--output-dir` is passed

## 5. Result rendering

- [ ] 5.1 Update `render_text` and `render_json` so a successful `"tran"` study's `probes` entries are presented as file paths rather than formatted as volts; verify with unit tests for both text and `--json` output on a successful `"tran"` study
- [ ] 5.2 Verify a failed `"tran"` study (e.g. missing probe) still renders an `error` message and does not prevent other studies from running, via a unit test with a multi-study config mixing `"op"` and `"tran"` studies

## 6. Test fixtures and documentation

- [ ] 6.1 Add a `"tran"` study entry (with `analysis.tstep`/`analysis.tstop`) to a test config fixture using the existing `basic_R_divider` or `bjt_inverter` assets; verify `tests/test_cli.py` runs it end-to-end and asserts the produced CSV's contents
- [ ] 6.2 Document the `"tran"` study type, its `analysis` fields, the CSV output naming convention, and the `--output-dir` flag in `docs/usage.md`
