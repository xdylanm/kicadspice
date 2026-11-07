## 1. Config validation

- [x] 1.1 Update `parameters` entry validation in `cli.py`: `ref` required, at least one of `value`/`params`, structural checks on `params`; verify with tests for neither-present, empty/non-object/non-string `params`, and params-only acceptance
- [x] 1.2 Update existing tests that expect "missing value" rejection to the new rule and verify `pytest tests/test_cli.py` passes

## 2. Applying params

- [x] 2.1 In `_prepare_netlist`, apply `value` then each `params` item (`set_instance_param` for `X` refs, `set_param` otherwise) and verify with a test setting `POS` on `XRV1` in `tests/assets/clk_pulse` that the edited netlist contains the new setting
- [x] 2.2 Wrap `SpiceNetlistError` from edits with the `ref` and parameter name, preserving the original message; verify with a test using an unsupported setting (e.g. `value` on a D/Q line) that the study error names the ref and includes netlistmod's text and other studies still run
- [x] 2.3 Verify a simulator failure caused by a setting is reported as that study's error with ngspice's reason, via a test with a setting that makes ngspice fail (skip/mark if ngspice unavailable)
- [x] 2.4 Verify results differ for two `clk_pulse` studies with different `POS` values and are isolated per study

## 3. Documentation

- [x] 3.1 Update the "Parameter Overrides" section of `docs/usage.md` with a `params` example (`XRV1`/`POS`), the value-then-params order, and the error-reporting behavior; verify the example config runs
