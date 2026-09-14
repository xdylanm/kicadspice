## 1. Config validation

- [ ] 1.1 Add a `parameters` shape check to `validate_config`: if a study's `parameters` field is present, it must be a list of objects each with non-empty `ref` and `value`; otherwise raise `ConfigError`. Verify with unit tests covering a non-list `parameters`, a non-object entry, and an entry missing `ref` or `value`.

## 2. Applying overrides during simulation

- [ ] 2.1 Extend `run_operating_point` and `run_transient` to accept a `parameters: list[dict[str, str]]` argument and apply each entry via `editor.set_component_value(entry["ref"], entry["value"])` on the temp-copied netlist, before `add_instruction`. Verify with a unit test that overriding `R1`'s value in `basic_R_divider` changes the reported `/Vout` voltage from the unmodified-netlist result.
- [ ] 2.2 Thread each study's `parameters` (default `[]` when absent) from `run_study` into the `run_operating_point`/`run_transient` call for that study.
- [ ] 2.3 Broaden `run_study`'s exception handling to catch `spicelib.editor.editor_errors.ComponentNotFoundError` and `ValueError` alongside the existing `RuntimeError`/`LookupError`/`SpiceReadException`, reporting them as that study's error. Verify with a unit test using a `parameters` entry whose `ref` does not exist in the netlist, asserting an error outcome for that study and a nonzero exit code while other studies still succeed.

## 3. Integration coverage

- [ ] 3.1 Add a test using `bjt_inverter` that overrides `R1`'s divider resistance and confirms the op-study probe value changes accordingly, exercising the existing `.model __Q1 NPN` netlist unmodified. Verify the test passes with `pytest tests/test_cli.py`.
- [ ] 3.2 Add a test confirming two studies in the same config with different `parameters` values for the same `ref` each report results consistent with their own override (not the other study's). Verify with `pytest tests/test_cli.py`.

## 4. Documentation

- [ ] 4.1 Document the `parameters` field (shape, per-study scope, and the "error if `ref` is absent from the netlist" behavior) in [docs/usage.md](../../../docs/usage.md), including a short example overriding `R1`. Verify by reading the rendered section for accuracy against the implemented behavior.
