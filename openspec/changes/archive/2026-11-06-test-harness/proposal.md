## Why

A circuit module (the DUT) needs stimulus to be simulated meaningfully, but that stimulus (e.g. a sinusoid on `/IN`) is not part of the schematic. Today the only way to apply it is to hand-edit the exported netlist, which is lost on every re-export. netlistmod deliberately forbids topology changes, so a source line cannot be added to the DUT netlist; the stimulus must live in a separate harness that wraps the DUT.

## What Changes

- Add an optional per-study `sources` list to the study configuration (the sketch already present in `tests/assets/clk_pulse/clk_pulse.json`), declaring test-harness sources: `name`, `type` (`V`), `nets` (`[positive, negative]`), `DC`, and a `stimulus` (`type` + named `params`, e.g. `SIN` with `vo`, `va`, `f`).
- When a study declares `sources`, kicadspice generates a **harness netlist** in the study's temporary directory that `.include`s the DUT netlist (with any `parameters` overrides applied), instantiates the declared sources, and carries the analysis and run/output statements. ngspice runs the harness instead of the DUT directly.
- Studies without `sources` behave exactly as today.
- External model libraries referenced by the DUT (e.g. `openjellybean`) are referenced in place and never copied into this repository or the temporary run directories. Substituting `OPENJELLYBEAN_LIB` into include paths is the test runner's concern, not kicadspice's.
- Add `.env` to `.gitignore`; document `sources` in `docs/usage.md`.
- The `clk_pulse` assets are committed as the integration fixture (`clk_pulse.cir` already has its manual analysis, control block and `VIN` commented out; `example_harness.cir` illustrates the target and is deleted once generation is confirmed).

## Capabilities

### New Capabilities
- `study-test-harness`: declaring harness sources in a study and running the study through a generated harness netlist that includes the unmodified-topology DUT, without copying external libraries.

### Modified Capabilities
- `cli-node-voltage`: study validation gains `sources` checks (config-level failures) and per-study execution runs through the harness when `sources` are present.

## Impact

- Code: `src/kicadspice/cli.py` (validation, harness build in the study run path); possibly a new `harness.py` module. The DUT is edited only through netlistmod (no local netlist parsing, no netlistmod changes); the harness file is authored by kicadspice.
- Tests: new unit tests plus an integration test on `tests/assets/clk_pulse` (requires ngspice and the openjellybean library).
- Docs: `docs/usage.md`; `.gitignore`.
- Dependencies: none added.
