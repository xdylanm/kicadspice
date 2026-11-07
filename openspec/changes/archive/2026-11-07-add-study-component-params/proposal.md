## Why

A study can override a component's value (`R23` → `2.2k`), but many elements have no single value slot and are defined by named parameters instead — e.g. the potentiometer `XRV1` in `clk_pulse.cir` is a subcircuit call defined by `R` and `POS`. Studies currently cannot vary those, so sweeping a pot position or a device parameter is impossible.

## What Changes

- A study's `parameters` entry accepts a new optional `params` key: an object mapping parameter names to settings (e.g. `{"ref": "XRV1", "params": {"POS": "0.3"}}`).
- `ref` remains required. Each entry must carry `value`, `params`, or both. Which combinations an element actually supports (value only, value and params, params only) is decided by netlistmod, not by kicadspice.
- When an entry has both, `value` is applied first, then each `params` item in listed order.
- Failures to apply a setting (reported by netlistmod while editing) or to simulate it (reported by ngspice) are reported back to the user as that study's error, naming the `ref` and parameter and including the underlying reason.
- kicadspice adds no element-type or parameter-name rules of its own; config validation stays structural.
- **BREAKING (minor)**: the config-level error for a `parameters` entry lacking `value` changes — an entry is now rejected only when it has neither `value` nor `params`.

## Capabilities

### New Capabilities

### Modified Capabilities
- `cli-node-voltage`: the "Per-study component value overrides" requirement and the study `parameters` config-validation rule are extended to cover `params`, and error reporting for failed settings.

## Impact

- `src/kicadspice/cli.py`: `_prepare_netlist` (apply `params`), config validation of `parameters` entries, error wrapping with context.
- `tests/test_cli.py`: new and updated tests, using `tests/assets/clk_pulse` (`XRV1`) and existing divider assets.
- `docs/usage.md`: "Parameter Overrides" section.
- No new dependencies; uses existing netlistmod editing API.
