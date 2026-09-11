## Context

See proposal.md for motivation and specs/cli-node-voltage/spec.md for the behavioral contract. The package currently exposes a version-only argparse CLI. Its existing `basic_R_divider.cir` fixture is a valid DC divider but contains no analysis directive, while `spicelib` is already a runtime dependency and ngspice is the selected simulator.

## Goals / Non-Goals

**Goals:**
- Add one scriptable operating-point query that returns a named node's scalar DC voltage.
- Keep the supplied netlist immutable and dispose of generated simulation files.
- Make expected user, simulator, and result-lookup failures clear at the CLI boundary.
- Exercise the real ngspice path with the existing divider fixture.

**Non-Goals:**
- Supporting transient, AC, DC sweep, or multi-value result queries.
- Editing circuit parameters, persisting simulation output, or visualizing waveforms.
- Introducing a simulation-project configuration format or KiCad schematic parsing.

## Decisions

### Add an `op` argparse subcommand

The existing `main(argv)` parser will gain `op` with positional netlist and node arguments, while retaining `--version`. A subcommand provides room for future analysis types without changing this invocation. Adding top-level flags for this first operation would make later growth ambiguous.

### Use spicelib for a temporary operating-point run

The command will validate the supplied file, write it to an isolated temporary location, load it through spicelib, add `.op`, and execute it through spicelib's ngspice runner. It will read the produced result using spicelib's raw-result facilities and select the trace corresponding to the requested node. The temporary working copy prevents the injected directive and ngspice outputs from changing the original netlist.

Directly invoking ngspice and parsing its console text was considered, but would duplicate result-format handling and contradict the project's choice of spicelib as the controller basis. Requiring callers to add `.op` themselves was rejected because the command's defined purpose is a reliable operating-point probe. The parser now supports KiCad slash-prefixed node names directly, so no lossy normalization pass is needed.

### Print a single stable result and translate expected failures

Successful output will identify the requested node and give its voltage in volts. The command will convert unreadable input, simulator execution, raw-result parsing, and absent-trace errors into concise standard-error diagnostics with nonzero return codes. Argument-parser validation remains argparse's responsibility.

This keeps ordinary command use quiet and machine-friendly while preserving enough context to distinguish a circuit/simulator issue from a misspelled node.

### Test at the CLI boundary with the resistor-divider fixture

Tests will call `main()` with explicit argument lists and assert return status plus captured output. The primary integration test will request `/Vout` from the bundled equal-resistance 5 V divider and verify a 2.5 V result. Focused tests will cover direct hierarchical-name queries, a nonexistent input, an unavailable node, and source-file immutability.

## Risks / Trade-offs

- [ngspice is unavailable or incompatible on a user's machine] -> Surface a simulator-specific diagnostic and document ngspice as a prerequisite.
- [spicelib or ngspice names a result trace differently than the input node] -> Use spicelib's supported trace API and cover KiCad-style `/Vout` and `/sub/Vin` names.
- [Netlists already include a conflicting analysis directive] -> The first command is explicitly an operating-point probe; it adds `.op` to its private run copy and does not attempt to interpret other analyses.
- [Real simulator tests depend on an external executable] -> Keep the integration tests narrow and isolate pure parser/error behavior where practical.

## Migration Plan

No migration is required. The command is additive; rollback consists of removing the `op` subcommand and its tests without affecting existing version behavior.