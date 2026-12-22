## ADDED Requirements

### Requirement: Text files are read as UTF-8
kicadspice SHALL decode the text files it reads as UTF-8 on every platform, whatever the system's code page: study configs (see "Configuration file encoding" in the `cli-node-voltage` capability), ngspice logs and ngspice ASCII raw files. Text that ngspice and kicad-cli write to standard output and standard error and that kicadspice captures SHALL also be decoded as UTF-8. When reading an ngspice log, a raw file or captured tool output, a byte sequence that is not valid UTF-8 SHALL be replaced with U+FFFD and SHALL NOT stop the run.

#### Scenario: Library path with non-ASCII characters in an ngspice error
- **WHEN** a netlist includes `C:/models/modèles μ/jellybean.lib`, the file does not exist, and ngspice writes the path to its log as UTF-8
- **THEN** the study's error names `C:/models/modèles μ/jellybean.lib` exactly

#### Scenario: Invalid UTF-8 in a log
- **WHEN** an ngspice log contains a byte that is not valid UTF-8
- **THEN** the study's error is reported with that byte replaced, and no decoding error is raised

### Requirement: Text files are written as UTF-8 with LF line endings
Text files kicadspice writes SHALL be encoded as UTF-8 without a BOM and SHALL use LF (`\n`) line endings on every platform. This SHALL apply at least to the test harness netlist, the `.spiceinit` written beside a simulated netlist, the stimulus-preview netlist, the sweep sidecar `<stem>.sweep.json`, configs saved by the web UI, the UI launcher's server registry and the temporary schematic copies made for exporting a sub-sheet. CSV files SHALL be encoded as UTF-8 and SHALL keep CSV's `\r\n` row endings on every platform. Netlists loaded, edited and saved through netlistmod SHALL keep the encoding netlistmod detects.

#### Scenario: Harness in a temporary directory with a non-cp1252 name
- **WHEN** a study with `sources` runs and the temporary directory's path contains `μ`
- **THEN** the harness netlist is written without error, as UTF-8, and its `.include` line holds the temporary netlist's path with `μ` encoded as UTF-8

#### Scenario: Sweep sidecar line endings
- **WHEN** a sweep runs on Windows
- **THEN** `<stem>.sweep.json` contains no `\r\n` and decodes as UTF-8

#### Scenario: CSV row endings unchanged
- **WHEN** a `tran` study writes a waveform CSV whose probe name contains `µ`
- **THEN** the file decodes as UTF-8, contains `µ`, and its rows end with `\r\n` on every platform
