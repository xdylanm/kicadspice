## Why

The simulation tests (`needs_sim`) depend on the `openjellybean` SPICE model library, which today is only found at a hardcoded `~/Source/openjellybean/jellybean.lib` on one developer's machine. They are therefore skipped in CI, so the tests that actually exercise ngspice on the `clk_pulse` asset never run on a clean runner. `openjellybean` is now published on PyPI (>= 0.6.0) with a `library_path()` helper, and the models require ngspice 47 or later, which is newer than the version Ubuntu packages.

## What Changes

- Declare `openjellybean>=0.6.0` in the `dev` extra so `pip install -e ".[dev]"` provides the library on any machine.
- Replace the hardcoded `~/Source/openjellybean` lookup in the test support code with a resolver: `OPENJELLYBEAN_LIB` env var override, otherwise `openjellybean.library_path()`.
- Stop depending on the machine-specific `.include` line in the checked-in `clk_pulse.cir`: simulation tests run against a per-test copy of the `clk_pulse` netlist whose library include points at the resolved library. The checked-in asset and the `kicadspice` command's include handling are unchanged.
- Skip simulation tests (with a clear reason) when ngspice is missing or older than 47, rather than failing on VDMOS model errors.
- Change CI to install ngspice 47 (built from source and cached, following the openjellybean workflow) instead of `apt-get install ngspice`, so simulation tests run in CI instead of skipping.
- Update README (and docs where relevant) for the new dependency, the ngspice 47 requirement and local setup.

## Capabilities

### New Capabilities
<!-- None -->

### Modified Capabilities
- `ci-merge-gate`: the CI environment requirement changes: the model library comes from the declared `openjellybean` dependency, ngspice 47 or later is provided, and simulation tests run in CI instead of being skipped.

## Impact

- `pyproject.toml` (dev extra), `.github/workflows/ci.yml`, `tests/support.py`, `tests/test_cli.py`, `tests/test_harness.py`, `README.md`.
- No change to runtime behavior of the `kicadspice` command or to `study-test-harness` requirements (library includes are still resolved in place as written in the DUT netlist).
- CI time on a cold cache increases (ngspice source build); mitigated by caching.
- Non-goal: changing how users reference libraries in their own schematics or netlists; branch protection (still deferred).
