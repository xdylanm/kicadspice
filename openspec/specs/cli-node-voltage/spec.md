# cli-node-voltage Specification

## Purpose

Allow command-line users to obtain a named node's DC operating-point voltage from a SPICE circuit netlist.

## Requirements

### Requirement: Operating-point voltage command
The CLI SHALL provide an `op` subcommand that accepts a circuit netlist path and a node name as positional arguments. The command SHALL accept `.cir` netlists and SHALL run an operating-point analysis even when the input does not contain an analysis directive. The command SHALL pass KiCad net names, including slash-prefixed hierarchical names, unchanged to the simulator and result lookup.

#### Scenario: Query a resistor-divider output
- **WHEN** a user runs `kicadspice op <divider.cir> /Vout` for a valid 5 V, equal-resistance divider
- **THEN** the command completes successfully and reports the voltage at `/Vout` as 2.5 V

#### Scenario: Query a hierarchical net name
- **WHEN** a circuit contains a net named `/sub/Vin` and a user requests `/sub/Vin`
- **THEN** the command queries and reports the voltage for `/sub/Vin`

#### Scenario: Preserve the input netlist
- **WHEN** a user runs the `op` subcommand for a valid circuit without an operating-point directive
- **THEN** the command performs the analysis without modifying the supplied netlist file

### Requirement: Scalar voltage result
On a successful operating-point analysis, the command SHALL write one unambiguous scalar voltage result for the requested node to standard output, including the node name and voltage unit.

#### Scenario: Successful named-node result
- **WHEN** a requested node is present in the operating-point results
- **THEN** standard output identifies that node and its computed voltage in volts

### Requirement: Actionable command failures
The command SHALL exit with a nonzero status and write an actionable diagnostic to standard error when the netlist cannot be read, the simulation cannot complete, or the requested node is absent from the operating-point results.

#### Scenario: Missing netlist
- **WHEN** a user provides a path that does not identify a readable netlist file
- **THEN** the command exits unsuccessfully and identifies the input-file problem on standard error

#### Scenario: Unknown node
- **WHEN** a simulation completes but the requested node is not present in its results
- **THEN** the command exits unsuccessfully and identifies the requested node on standard error