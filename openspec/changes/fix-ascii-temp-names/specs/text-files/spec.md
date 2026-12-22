## ADDED Requirements

### Requirement: Simulator command-line file names are ASCII
Every file that kicadspice names on the simulator's command line (the netlist simulated, the raw file and the log) SHALL have a name made only of ASCII characters, whatever characters the project's schematic, project or netlist file names hold. This SHALL apply to every op, tran and ac study and to every point of a sweep, whether run by `kicadspice run`, the web UI or the MCP server, with or without test harness `sources`, and to the stimulus preview. The private working copy of the netlist and the harness netlist SHALL be named this way; the project's netlist `_spice/<name>.cir` and the study's output files SHALL keep their names. Relative `.include` and `.lib` paths SHALL still resolve against the project's netlist folder (see the `cli-node-voltage` capability). The folders of these paths are not covered: a temporary directory whose path holds characters outside the system's code page is a separate limitation.

#### Scenario: Schematic named outside the Windows code page
- **WHEN** on Windows with code page 1252 a project's schematic is `opa μ 放大器.kicad_sch` and its op, tran and ac studies are run
- **THEN** every study succeeds with the same results as for the project under an ASCII name

#### Scenario: Command line for a non-ASCII netlist name
- **WHEN** a study with `sources`, or one without, runs on the netlist `_spice/opa μ 放大器.cir`
- **THEN** every path on the simulator's command line has an ASCII file name, and `_spice/opa μ 放大器.cir` is unchanged
