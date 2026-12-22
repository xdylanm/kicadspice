## ADDED Requirements

### Requirement: Minimum KiCad version
A netlist export SHALL fail when the kicad-cli chosen for it is older than KiCad 9.0, including one named by `KICAD_CLI`. The error SHALL be one line naming the version found (as major.minor), the executable's path and the 9.0 minimum, and saying to install a newer KiCad or set `KICAD_CLI`. The export SHALL NOT be run, and no file or folder SHALL be written. The version SHALL be checked before the export, and remembered as "Locating kicad-cli" says. When the version can't be read (`kicad-cli version` fails, times out or prints no version), the export SHALL go ahead. This SHALL apply to every way a netlist is exported (the command line, the web UI and the MCP server), for a whole design and for a sheet.

#### Scenario: Too-old kicad-cli
- **WHEN** the only kicad-cli is KiCad 8.0's, on `PATH`, and a netlist is exported
- **THEN** the export fails with an error naming 8.0, the path of that kicad-cli and the 9.0 minimum, and any previous netlist is unchanged

#### Scenario: Too-old KICAD_CLI
- **WHEN** `KICAD_CLI` names KiCad 8.0's kicad-cli, KiCad 10.0 is in a standard install folder, and a netlist is exported
- **THEN** the export fails with the same error, naming the path in `KICAD_CLI`

#### Scenario: Run with a too-old kicad-cli
- **WHEN** the user runs `kicadspice run --export-netlist study.json` with a kicad-cli older than 9.0
- **THEN** stderr has the error, no study runs and the exit status is non-zero

#### Scenario: Version can't be read
- **WHEN** `kicad-cli version` fails, times out or prints something that is not a version, and the export itself works
- **THEN** the netlist is exported as usual

## MODIFIED Requirements

### Requirement: Locating kicad-cli
When the `KICAD_CLI` environment variable is set, kicad-cli SHALL be taken from it for every export, whatever its version (one that is too old fails the export, see "Minimum KiCad version"), and an export SHALL fail with a message naming `KICAD_CLI` when it is not an executable file.

Otherwise kicad-cli SHALL be chosen for each export from the schematic being exported. The candidates SHALL be, in this order, each once:
1. the executable named by the `KICADSPICE_KICAD_CLI` environment variable (set by the KiCad plugin), when it is an executable file; one that is not SHALL be ignored;
2. `kicad-cli` on `PATH`;
3. the kicad-cli of KiCad's standard install folders: on Windows `%ProgramFiles%\KiCad\<version>\bin\kicad-cli.exe` and `%LOCALAPPDATA%\Programs\KiCad\<version>\bin\kicad-cli.exe` for every `<version>` folder present; on macOS `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli` and the same file in any other `/Applications/KiCad*/KiCad.app`. Linux SHALL have no standard install folders beyond `PATH`.

The schematic's saved version SHALL be the newest `generator_version` of the files it exports, as in "Export of a schematic saved by a newer KiCad". When it is known, the export SHALL use the first of candidates 1 and 2 whose `kicad-cli version` is both that major.minor or later and 9.0 or later; else the first standard install that is new enough, taking them in order of their version folder from oldest to newest, so that the oldest new-enough install (the one of the saved major.minor when installed) is used and newer installs are not run; else the first candidate that is not known to be older than 9.0. When the saved version is unknown, the export SHALL use the first candidate that is not known to be older than 9.0, taking candidates 1 and 2 first and then the standard installs from the newest version folder to the oldest. A candidate whose version can't be read is not known to be older. When every candidate is older than 9.0, the first SHALL be chosen, and the export fails as "Minimum KiCad version" requires. A sheet export SHALL choose by the same rule from the files of the whole design. Two candidate paths that name the same file (including a Windows short 8.3 name and its long name) SHALL count as one. A `kicad-cli version` result SHALL be remembered per executable, by its resolved path, modification time and size, for as long as the kicadspice process runs; a version check that times out SHALL NOT be remembered.

When no candidate exists, an export SHALL fail with a message saying kicad-cli was not found on `PATH` or in KiCad's usual install folders and naming `KICAD_CLI`. kicadspice SHALL report whether kicad-cli is available and, when it is, its version as printed by `kicad-cli version`, for the kicad-cli chosen without a schematic; one older than 9.0 SHALL be reported as not available, with the reason an export would fail with. Simulation SHALL NOT require kicad-cli.

#### Scenario: kicad-cli missing
- **WHEN** `KICAD_CLI` and `KICADSPICE_KICAD_CLI` are unset, no `kicad-cli` is on `PATH`, no KiCad is in the standard install folders, and an export is requested
- **THEN** the export fails with a message saying kicad-cli was not found and that `KICAD_CLI` can point to it, and no file is written

#### Scenario: KICAD_CLI wins over PATH
- **WHEN** `KICAD_CLI` names an executable and a different `kicad-cli` is on `PATH`
- **THEN** the export runs the executable named by `KICAD_CLI`

#### Scenario: KICAD_CLI wins even when too old
- **WHEN** `KICAD_CLI` names kicad-cli 9.0, KiCad 10.0 is in a standard install folder, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs the executable named by `KICAD_CLI`

#### Scenario: Older kicad-cli on PATH, matching install found
- **WHEN** `KICAD_CLI` is unset, kicad-cli 9.0 is on `PATH`, KiCad 9.0, 10.0 and 11.0 are in `%LOCALAPPDATA%\Programs\KiCad`, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs KiCad 10.0's kicad-cli and succeeds

#### Scenario: Plugin's kicad-cli preferred
- **WHEN** `KICAD_CLI` is unset, `KICADSPICE_KICAD_CLI` names kicad-cli 10.0, kicad-cli 11.0 is on `PATH`, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs the executable named by `KICADSPICE_KICAD_CLI`

#### Scenario: Plugin's kicad-cli too old for another project
- **WHEN** `KICAD_CLI` is unset, `KICADSPICE_KICAD_CLI` names kicad-cli 10.0, KiCad 11.0 is in a standard install folder, and a schematic saved by KiCad 11.0 is exported
- **THEN** the export runs KiCad 11.0's kicad-cli

#### Scenario: Installed but not on PATH
- **WHEN** `KICAD_CLI` and `KICADSPICE_KICAD_CLI` are unset, no `kicad-cli` is on `PATH`, and KiCad 10.0 is in a standard install folder
- **THEN** kicad-cli is reported available and an export runs KiCad 10.0's kicad-cli

#### Scenario: Newer installs not run
- **WHEN** `KICAD_CLI` is unset, nothing new enough is given by the plugin or on `PATH`, KiCad 9.0, 10.0 and 11.0 are in standard install folders, and a schematic saved by KiCad 10.0 is exported
- **THEN** the export runs KiCad 10.0's kicad-cli, and KiCad 11.0's `kicad-cli version` is not run

#### Scenario: Versions are checked once
- **WHEN** `KICAD_CLI` is unset and the same schematic is exported twice in one process
- **THEN** `kicad-cli version` runs at most once for each candidate

#### Scenario: Too-old kicad-cli passed over
- **WHEN** `KICAD_CLI` is unset, kicad-cli 8.0 is on `PATH`, KiCad 9.0 is in a standard install folder, and a schematic saved by KiCad 8.0, or one that doesn't say which KiCad saved it, is exported
- **THEN** the export runs KiCad 9.0's kicad-cli

### Requirement: Export of a schematic saved by a newer KiCad
When an export fails, and the schematic files it exports were saved by a newer KiCad version than the kicad-cli that ran it, the error SHALL say that the schematic was saved by a newer KiCad, name the KiCad version that saved it and the kicad-cli version (both as major.minor), and say to use kicad-cli from that KiCad version or later, for example by setting `KICAD_CLI`. When `KICAD_CLI` is unset and other kicad-cli candidates (see "Locating kicad-cli") were checked, the error SHALL also list them as checked ("Also checked: …"), each with its version, or saying its version is unknown. The error SHALL still include kicad-cli's exit status and output. The KiCad version that saved a file SHALL be read from the file's `generator_version`; when several schematic files are involved, the newest SHALL be used. The kicad-cli version SHALL be read from `kicad-cli version`. When either version can't be read, or the schematic is not newer, the error SHALL be the export's usual error. This SHALL apply to every way a netlist is exported, for a whole design and for a sheet.

#### Scenario: Newer project, older kicad-cli
- **WHEN** a project saved by KiCad 11.0 is exported with kicad-cli 10.0, and the export fails
- **THEN** the error says the schematic was saved by KiCad 11.0 and kicad-cli is 10.0, says to use kicad-cli 11.0 or later (for example with `KICAD_CLI`), and still includes kicad-cli's exit status and output

#### Scenario: No install new enough
- **WHEN** `KICAD_CLI` is unset, kicad-cli 9.0 is on `PATH`, KiCad 9.0 is also in a standard install folder, and a project saved by KiCad 10.0 fails to export
- **THEN** the export ran the kicad-cli on `PATH`, and the error says the schematic was saved by KiCad 10.0 and kicad-cli is 9.0, and names the standard install with its version 9.0

#### Scenario: Newer sheet export
- **WHEN** a sheet of a project saved by KiCad 11.0 is exported with kicad-cli 10.0, and the export fails
- **THEN** the error says the schematic was saved by KiCad 11.0 and kicad-cli is 10.0

#### Scenario: Failure with matching versions
- **WHEN** a schematic saved by KiCad 10.0 fails to export with kicad-cli 10.0
- **THEN** the error is the usual export error, with no mention of a newer KiCad

#### Scenario: Version unknown
- **WHEN** an export fails and the schematic has no `generator_version`, or `kicad-cli version` fails
- **THEN** the error is the usual export error

#### Scenario: Newer file that still exports
- **WHEN** `KICAD_CLI` names kicad-cli 10.0 and a schematic whose `generator_version` is 11.0 exports successfully
- **THEN** the netlist is written as usual, and no error is reported
