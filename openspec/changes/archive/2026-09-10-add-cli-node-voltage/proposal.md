## Why

The CLI currently only reports its version, so users cannot obtain a basic simulation result from a KiCad-exported SPICE netlist. A small operating-point probe provides a useful, scriptable first simulation workflow using the project's declared spicelib and ngspice stack.

## What Changes

- Add an `op` CLI subcommand that accepts a `.cir` netlist path and a node name.
- Load the input with spicelib, add an operating-point (`.op`) analysis, and run it with ngspice.
- Report the requested node's scalar DC voltage.
- Return clear command failures when the netlist cannot be used, simulation fails, or the requested node is unavailable.
- Add automated coverage using the existing resistor-divider netlist fixture.

## Capabilities

### New Capabilities
- `cli-node-voltage`: Run a SPICE operating-point analysis from the command line and report a named node voltage.

### Modified Capabilities

- None.

## Impact

- Affects `src/kicadspice/cli.py` and the `kicadspice` console-script interface.
- Uses the existing `spicelib` dependency and locally available ngspice executable.
- Adds CLI behavior tests for KiCad net names and may extend the README with command usage and ngspice prerequisite information.