## Why

The controller currently depends on spicelib for loading and editing netlists, running ngspice, and reading raw results. netlistmod is a purpose-built, source-preserving netlist editor that is now advanced enough (ngspice dialect, R/C/L/K/V/I/D/X and, since M13, Q/M/J/Z elements) to replace spicelib's editing role, and using it here validates its functionality against a real consumer. Replacing spicelib also removes the need for a patched/forked spicelib to handle KiCad's slash-prefixed net names.

## What Changes

- Replace spicelib's `SpiceEditor` with netlistmod (`Netlist.load` with the ngspice dialect, `set_value` for `parameters` overrides, `directives.add` for the analysis directive, `save` to the private working copy).
- Replace spicelib's `SimRunner`/`NGspiceSimulator` with a small project-owned `subprocess` runner that invokes `ngspice` in batch mode and reports failures using the process exit status and the simulator log.
- Replace spicelib's `RawRead` with a project-owned reader for ngspice ASCII raw files, covering the single-point operating-point and multi-point transient results the CLI consumes.
- Map failures to the existing per-study isolation: netlistmod errors (`SpiceNetlistError` and subclasses), simulator failures, and raw-file read failures each become that study's error outcome. A netlist that netlistmod rejects (for example an unsupported construct) now fails the affected studies rather than being silently accepted.
- Remove the `spicelib` dependency; raise `requires-python` to `>=3.13` (netlistmod's requirement). The explicit versioned netlistmod dependency is added later, once netlistmod has a release.
- Update the README principle bullet and `openspec/config.yaml` so netlistmod is the only boundary for editing netlists.
- No change to the configuration format, command-line flags, result shapes, or CSV output.

## Capabilities

### New Capabilities
(none)

### Modified Capabilities
- `cli-node-voltage`: per-study failure isolation is broadened to cover a netlist that cannot be loaded or edited (rather than only simulation, probe and `ref` failures). All other observable behavior is unchanged.

## Impact

- Affected code: `src/kicadspice/cli.py` (`run_operating_point`, `run_transient`, `run_study`, imports); new project modules for the ngspice runner and raw-file reader.
- Affected tests: `tests/test_cli.py` (drops the spicelib `SpiceReadException` import; failure-injection tests use the new exception types); new unit tests for the raw reader and runner.
- Dependencies: remove `spicelib`; add netlistmod (installed from the local sibling checkout into `.venv` for now); `requires-python >=3.13`, classifiers updated, `.venv` rebuilt on Python 3.13.
- Documentation: `README.md` spicelib bullet, `openspec/config.yaml` context. `docs/usage.md` is intentionally not changed.
- Deferred: behavior when a netlist already contains an analysis directive; `.model` parameter overrides (which netlistmod may later enable).
