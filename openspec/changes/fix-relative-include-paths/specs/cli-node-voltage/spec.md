## ADDED Requirements

### Requirement: Relative library paths resolve against the netlist directory
Every op and tran study run, from `kicadspice run` and from the web UI, SHALL resolve a relative path in the netlist's `.include` or `.lib` statements against the directory that contains the resolved netlist. This SHALL hold whether or not the study declares harness `sources`. Absolute paths SHALL resolve unchanged. The run's working files SHALL NOT be written into the netlist's directory.

When the simulator can't find an included or library file, the study SHALL fail with an error outcome that names each missing file and the directory relative paths were resolved against. The error SHALL say how to fix it: place the file in that directory, or reference it by an absolute path or KiCad project variable in the schematic and re-export the netlist. The simulator's own output SHALL also be included.

#### Scenario: Relative include beside the netlist
- **WHEN** the netlist contains `.include "jellybean.lib"` and `jellybean.lib` is in the same directory as the netlist
- **THEN** an op study and a tran study each run successfully and report their probes

#### Scenario: Relative include with harness sources
- **WHEN** the netlist contains a relative `.include` of a file beside it and the study declares `sources`
- **THEN** the study runs successfully and reports its probes

#### Scenario: Relative include in a subdirectory
- **WHEN** the netlist contains `.include "models/local.lib"` and `models/local.lib` exists under the netlist's directory
- **THEN** the study runs successfully

#### Scenario: No files written beside the netlist
- **WHEN** a study with a relative include runs successfully
- **THEN** no new file has been created in the netlist's directory

#### Scenario: Missing library reported by name
- **WHEN** the netlist contains `.include "missing.lib"` and no such file exists in the netlist's directory
- **THEN** the study reports an error outcome that names `missing.lib` and the netlist's directory, explains how to make the file available, and includes the simulator's output; other requested studies still run
