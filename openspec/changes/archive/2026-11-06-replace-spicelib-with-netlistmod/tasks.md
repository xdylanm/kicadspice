## 1. Environment

- [x] 1.1 Install Python 3.13, recreate `.venv` on it, and verify `.venv/bin/python --version` reports 3.13
- [x] 1.2 Install `../netlistmod` editable into `.venv` and verify `python -c "import netlistmod"` succeeds; note the netlistmod commit in the change notes
- [x] 1.3 Load `tests/assets/basic_R_divider/basic_R_divider.cir` and `bjt_inverter.cir` with `Netlist.load(..., dialect=Dialect.NGSPICE)`, apply a `set_value` and `directives.add`, and verify both parse and `save` produces the expected text (including slash-prefixed nets and the Q device)

## 2. Raw reader

- [x] 2.1 Capture real ngspice ASCII raw files for an `.op` and a `.tran` run as test fixtures
- [x] 2.2 Implement `kicadspice/rawfile.py` (header, variables, values, `RawReadError`) and verify unit tests parse both fixtures, are case-insensitive on variable names, and reject complex or truncated files

## 3. Runner

- [x] 3.1 Implement `kicadspice/ngspice.py` (executable lookup via `NGSPICE_EXE`/`PATH`, batch run, timeout, log-tail error text) and verify unit tests with a fake executable cover success, nonzero exit, timeout, missing raw file, and missing ngspice

## 4. CLI migration

- [x] 4.1 Rewrite `run_operating_point` and `run_transient` to use netlistmod, the runner, and the reader; verify the existing op/tran/parameters integration tests in `tests/test_cli.py` pass unchanged
- [x] 4.2 Update `run_study` exception handling to `SpiceNetlistError`, `RawReadError`, `RuntimeError`, `LookupError`; update the spicelib-based test at `test_run_reports_raw_result_failure` and verify unknown `ref` and bad `value` still isolate to one study
- [x] 4.3 Add tests for the new spec scenarios (netlist cannot be loaded; simulator failure includes output) and verify the full suite passes
- [x] 4.4 Run `grep -ri spicelib src tests` and verify no matches

## 5. Packaging and docs

- [x] 5.1 In `pyproject.toml` remove `spicelib`, set `requires-python = ">=3.13"`, trim classifiers, and add the netlistmod dependency as available; verify `pip install -e .` succeeds in the new venv
- [x] 5.2 Replace the spicelib bullet in `README.md` with netlistmod (only that bullet) and update `openspec/config.yaml` context so netlistmod is the only boundary for editing netlists; verify no remaining spicelib references outside archived changes
- [x] 5.3 Run `openspec validate replace-spicelib-with-netlistmod` and verify it passes

## Notes

- Tested against netlistmod commit d9a25def9f17fbc8a8bfac955c29f109299b8286 (editable install from `../netlistmod`), Python 3.13.18, ngspice-42.
- 5.1: netlistmod is not added to `pyproject.toml` dependencies yet (unreleased, not on PyPI; listing it would break `pip install -e .`). It is installed editable into `.venv`.
