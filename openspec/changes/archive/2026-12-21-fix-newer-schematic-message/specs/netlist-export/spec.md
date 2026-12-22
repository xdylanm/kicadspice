## ADDED Requirements

### Requirement: Export of a schematic saved by a newer KiCad
When an export fails, and the schematic files it exports were saved by a newer KiCad version than the kicad-cli that ran it, the error SHALL say that the schematic was saved by a newer KiCad, name the KiCad version that saved it and the kicad-cli version (both as major.minor), and say to use kicad-cli from that KiCad version or later, for example by setting `KICAD_CLI`. The error SHALL still include kicad-cli's exit status and output. The KiCad version that saved a file SHALL be read from the file's `generator_version`; when several schematic files are involved, the newest SHALL be used. The kicad-cli version SHALL be read from `kicad-cli version`. When either version can't be read, or the schematic is not newer, the error SHALL be the export's usual error. A successful export SHALL NOT run any version check. This SHALL apply to every way a netlist is exported, for a whole design and for a sheet.

#### Scenario: Newer project, older kicad-cli
- **WHEN** a project saved by KiCad 11.0 is exported with kicad-cli 10.0, and the export fails
- **THEN** the error says the schematic was saved by KiCad 11.0 and kicad-cli is 10.0, says to use kicad-cli 11.0 or later (for example with `KICAD_CLI`), and still includes kicad-cli's exit status and output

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
- **WHEN** a schematic whose `generator_version` is newer than kicad-cli's version exports successfully
- **THEN** the netlist is written as usual and no error is reported
