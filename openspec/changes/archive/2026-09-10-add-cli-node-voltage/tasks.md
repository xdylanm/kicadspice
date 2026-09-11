## 1. Operating-Point Simulation

- [x] 1.1 Add a focused CLI-internal operation that validates a `.cir` input, writes an isolated spicelib simulation copy, injects `.op`, runs ngspice, and retrieves the requested node's scalar voltage without altering KiCad node names; verify it leaves the source fixture byte-for-byte unchanged.
- [x] 1.2 Translate unreadable-netlist, simulator, raw-result, and unknown-node failures into concise diagnostics and nonzero return codes; verify each expected failure is distinguishable at the command boundary.

## 2. Command Interface

- [x] 2.1 Add the `kicadspice op <netlist> <node>` argparse subcommand while preserving `--version`; verify argument parsing dispatches the requested netlist and node and retains version output.
- [x] 2.2 Format successful results as one stable stdout line containing the requested node and voltage in volts; verify the equal-resistance 5 V divider reports `/Vout` as 2.5 V.

## 3. Verification And Documentation

- [x] 3.1 Add CLI tests using `tests/assets/basic_R_divider/basic_R_divider.cir` for successful direct `/Vout` and `/sub/Vin` queries, missing input, unknown node, source immutability, and existing version behavior; verify `pytest` passes with ngspice available.
- [x] 3.2 Document the `op` command syntax, output intent, and ngspice prerequisite in the README; verify the documented command matches the console-script interface.
- [x] 3.3 Run the complete test suite and OpenSpec validation; verify `pytest` and `openspec validate add-cli-node-voltage --strict` both succeed.