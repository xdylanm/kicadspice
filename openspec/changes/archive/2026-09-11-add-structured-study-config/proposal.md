## Why

The CLI can only probe one node from one netlist per invocation, via positional arguments (`kicadspice op <netlist> <node>`). The README already commits to a richer model — a simulation project configuration tying together a schematic, its global settings, and one or more independent studies (DC operating point, transient, sweeps, etc.) — but no such configuration format exists yet. A structured input format is needed so users can define a project and its studies once and run any or all of them in a single invocation.

## What Changes

- **BREAKING**: Remove the `op` subcommand and its positional `netlist node` argument contract entirely.
- Add a `run` subcommand that accepts a strict-JSON study configuration file: `kicadspice run [--study <id>] <config.json>`.
- The config declares a `project` (a `.kicad_sch` path) and a list of `studies`, each with an `id` (short, selectable), a `name` (display label), a `type` (only `"op"` supported for now), and a `probes` list of node names.
- Resolve `project` to its netlist by convention: the same directory, swapping the schematic file's extension for `.cir`.
- Without `--study`, run every study in the file; with `--study <id>`, run only the matching study.
- Each requested study runs and reports independently: one study's failure does not prevent others from running or reporting. The command exits nonzero if any requested study failed.
- Two failure classes:
  - **Config-level** (aborts before any study runs): malformed JSON, missing required fields, duplicate study `id`s, an unresolvable netlist file, an unknown `--study` id, or an unsupported study `type`.
  - **Per-study** (only that study fails): simulation failure, or a probed node absent from the operating-point results.
- Default output is human-readable text grouped by study; a `--json` flag switches to structured output with one entry per study (`status`, and either a `probes` node-to-voltage map or an `error` message).

## Capabilities

### New Capabilities
- None.

### Modified Capabilities
- `cli-node-voltage`: Replace the `op <netlist> <node>` command contract with the `run [--study <id>] <config.json>` structured-configuration contract, including multi-study execution, per-study failure isolation, and the `--json` output mode.

## Impact

- Affects `src/kicadspice/cli.py` (removes `op`, adds `run`, config parsing/validation, netlist resolution, multi-study execution, text/JSON reporting) and the `kicadspice` console-script interface.
- Removes the `op`-specific tests in `tests/test_cli.py` and adds coverage for `run` (config validation, `--study` selection, per-study failure isolation, `--json` output) using the existing `basic_R_divider` fixture.
- No new dependencies: config parsing uses the stdlib `json` module; simulation execution continues to use the existing `spicelib`/`ngspice` path.
- May update the README's operating-point usage section to document the `run` command and config format in place of `op`.
