## Why

Study configurations currently run a fixed, exported netlist as-is. Comparing behavior across a component variation (e.g. a different R1 resistance in a divider, or checking sensitivity to a component's value) requires hand-editing the `.cir` file or maintaining a separate KiCad project per variant. Letting a study declare component value overrides removes that duplication and keeps the netlist as the single source of truth for topology.

## What Changes

- Add an optional `parameters` list to each study in the JSON configuration. Each entry names a component reference (e.g. `R1`) present in the resolved netlist and the value to set on it before that study's simulation runs (e.g. `47k`).
- Apply a study's parameter overrides to a private working copy of the netlist immediately before running that study's analysis, via spicelib's existing component-value editing API (`SpiceEditor.set_component_value`) — no local netlist parsing is added.
- A `parameters` entry whose `ref` does not exist in the netlist causes that study to fail and report an error, isolated from other studies, consistent with the existing per-study failure-isolation model. This is not a config-level validation failure: resolving whether a reference exists requires spicelib to load the netlist, which already happens per-study.
- Config-level validation is extended only to check the *shape* of `parameters` (a list of objects each with non-empty `ref` and `value` fields) before any study runs; it does not check whether `ref` exists in the netlist.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `cli-node-voltage`: study configuration objects gain an optional `parameters` field for overriding named-component values before simulation; config-level validation covers the new field's shape; per-study execution applies overrides and treats an unresolvable component reference as a study-level failure.

## Impact

- Affected code: `src/kicadspice/cli.py` (`validate_config`, `run_operating_point`, `run_transient`, `run_study`, and the JSON config schema they consume).
- Affected specs: `openspec/specs/cli-node-voltage/spec.md`.
- Affected tests: `tests/test_cli.py`, and the `tests/assets/basic_R_divider` and `tests/assets/bjt_inverter` fixtures used for integration-style coverage.
- No new dependencies. Uses spicelib's existing `SpiceEditor.set_component_value`; no changes to the vendored spicelib fork.
- Out of scope: overriding `.model` card parameters (e.g. a BJT's forward beta, `BF`). spicelib currently exposes no API to edit `.model` statements, and ngspice rejects appending unknown parameters like `BF=` to a BJT instance line (verified). Supporting model-parameter overrides would require first extending the spicelib fork and is deferred to a future change.
