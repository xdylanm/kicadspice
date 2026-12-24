# text-files Specification

## Purpose
TBD - created by archiving change fix-text-file-encoding. Update Purpose after archive.
## Requirements
### Requirement: Text files are read as UTF-8
spiceanalyst SHALL decode the text files it reads as UTF-8 on every platform, whatever the system's code page: study configs (see "Configuration file encoding" in the `cli-node-voltage` capability) and ngspice ASCII raw files. Text that kicad-cli writes to standard output and standard error and that spiceanalyst captures SHALL also be decoded as UTF-8. ngspice logs and captured ngspice output SHALL be decoded line by line: a line that is valid UTF-8 SHALL be read as UTF-8, and any other line in the system's locale encoding, because ngspice on Windows echoes paths from its command line in the ANSI code page while it writes text from files in UTF-8. A byte that cannot be decoded SHALL be replaced with U+FFFD and SHALL NOT stop the run.

#### Scenario: Library path with non-ASCII characters in an ngspice error
- **WHEN** a netlist includes `C:/models/modèles μ/jellybean.lib`, the file does not exist, and ngspice writes the path to its log as UTF-8
- **THEN** the study's error names `C:/models/modèles μ/jellybean.lib` exactly

#### Scenario: Log mixing UTF-8 and code-page lines
- **WHEN** on Windows with code page 1252 an ngspice log holds a line naming `C:/models/modèles μ/jellybean.lib` in UTF-8 and a line naming `C:\Users\Jürgen\n.cir` in cp1252
- **THEN** the study's error shows both paths exactly

#### Scenario: Invalid UTF-8 in a log
- **WHEN** an ngspice log contains a byte that is neither valid UTF-8 nor defined in the locale encoding
- **THEN** the study's error is reported with that byte replaced, and no decoding error is raised

### Requirement: Text files are written as UTF-8 with LF line endings
Text files spiceanalyst writes SHALL be encoded as UTF-8 without a BOM and SHALL use LF (`\n`) line endings on every platform. This SHALL apply at least to the test harness netlist, the `.spiceinit` written beside a simulated netlist, the stimulus-preview netlist, the sweep sidecar `<stem>.sweep.json`, configs saved by the web UI, the UI launcher's server registry and the temporary schematic copies made for exporting a sub-sheet. CSV files SHALL be encoded as UTF-8 and SHALL keep CSV's `\r\n` row endings on every platform. Netlists loaded, edited and saved through netlistmod SHALL keep the encoding netlistmod detects.

#### Scenario: Harness in a temporary directory with a non-cp1252 name
- **WHEN** a study with `sources` runs and the temporary directory's path contains `μ`
- **THEN** the harness netlist is written without error, as UTF-8, and its `.include` line holds the temporary netlist's path with `μ` encoded as UTF-8

#### Scenario: Sweep sidecar line endings
- **WHEN** a sweep runs on Windows
- **THEN** `<stem>.sweep.json` contains no `\r\n` and decodes as UTF-8

#### Scenario: CSV row endings unchanged
- **WHEN** a `tran` study writes a waveform CSV whose probe name contains `µ`
- **THEN** the file decodes as UTF-8, contains `µ`, and its rows end with `\r\n` on every platform

### Requirement: Simulator command-line file names are ASCII
Every file that spiceanalyst names on the simulator's command line (the netlist simulated, the raw file and the log) SHALL have a name made only of ASCII characters, whatever characters the project's schematic, project or netlist file names hold. This SHALL apply to every op, tran and ac study and to every point of a sweep, whether run by `spiceanalyst run`, the web UI or the MCP server, with or without test harness `sources`, and to the stimulus preview. The private working copy of the netlist and the harness netlist SHALL be named this way; the project's netlist `_spice/<name>.cir` and the study's output files SHALL keep their names. Relative `.include` and `.lib` paths SHALL still resolve against the project's netlist folder (see the `cli-node-voltage` capability). The folders of these paths are not covered: a temporary directory whose path holds characters outside the system's code page is a separate limitation.

#### Scenario: Schematic named outside the Windows code page
- **WHEN** on Windows with code page 1252 a project's schematic is `opa μ 放大器.kicad_sch` and its op, tran and ac studies are run
- **THEN** every study succeeds with the same results as for the project under an ASCII name

#### Scenario: Command line for a non-ASCII netlist name
- **WHEN** a study with `sources`, or one without, runs on the netlist `_spice/opa μ 放大器.cir`
- **THEN** every path on the simulator's command line has an ASCII file name, and `_spice/opa μ 放大器.cir` is unchanged

