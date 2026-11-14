## Purpose

Refresh a project's SPICE netlist from its KiCad schematic without opening the schematic editor, and report when the netlist is older than the schematic, so studies don't silently run on an outdated circuit.

## ADDED Requirements

### Requirement: Export a project's netlist with kicad-cli
kicadspice SHALL export a project's SPICE netlist by running KiCad's command-line tool as `kicad-cli sch export netlist --format spice` on the project's schematic. It SHALL write the result to the netlist path that `kicadspice run` resolves for that schematic, namely the same directory with the `.cir` extension, replacing any existing file. The new netlist SHALL first be written to a temporary file in the same directory and then renamed over the target, so the target is either the complete previous netlist or the complete new one. When the export fails, the previous netlist SHALL be left unchanged, no temporary file SHALL remain, and the error SHALL include kicad-cli's exit status and output. The schematic SHALL NOT be modified. An export SHALL be stopped and reported as failed after 60 seconds.

#### Scenario: Netlist exported
- **WHEN** the netlist of `basic_R_divider.kicad_sch` is exported
- **THEN** `basic_R_divider.cir` is written beside it and contains the components `R1`, `R2` and `V1` on the nets KiCad assigns

#### Scenario: Failed export keeps the old netlist
- **WHEN** an export runs on a schematic file that KiCad cannot load, and a netlist already exists
- **THEN** the export reports kicad-cli's exit status and message, the existing netlist is byte-for-byte unchanged, and no temporary file is left in the directory

### Requirement: Locating kicad-cli
kicad-cli SHALL be taken from the `KICAD_CLI` environment variable when it is set, and otherwise from `PATH`. When it cannot be found, an export SHALL fail with a message saying kicad-cli was not found and naming `KICAD_CLI`. kicadspice SHALL report whether kicad-cli is available and, when it is, its version as printed by `kicad-cli version`. Simulation SHALL NOT require kicad-cli.

#### Scenario: kicad-cli missing
- **WHEN** `KICAD_CLI` is unset and no `kicad-cli` is on `PATH`, and an export is requested
- **THEN** the export fails with a message saying kicad-cli was not found and that `KICAD_CLI` can point to it, and no file is written

#### Scenario: KICAD_CLI wins over PATH
- **WHEN** `KICAD_CLI` names an executable and a different `kicad-cli` is on `PATH`
- **THEN** the export runs the executable named by `KICAD_CLI`

### Requirement: Netlist out-of-date status
kicadspice SHALL report a project's netlist status as one of:
- `missing`, when the netlist file does not exist;
- `stale`, when the schematic, or any sub-sheet schematic file it references, was modified after the netlist;
- `current` otherwise.

Sub-sheets SHALL be found by following each sheet's file reference from the referencing file's directory, recursively. A referenced sheet file that does not exist SHALL be ignored, and each file SHALL be read at most once even if it is referenced more than once or in a loop.

#### Scenario: Saving the schematic makes the netlist stale
- **WHEN** a project's netlist is current and the schematic file is then saved
- **THEN** the status is `stale`

#### Scenario: Export makes the netlist current
- **WHEN** a stale netlist is exported
- **THEN** the status is `current`

#### Scenario: Saving a sub-sheet makes the netlist stale
- **WHEN** a schematic references a sub-sheet file and only the sub-sheet is saved after the netlist was written
- **THEN** the status is `stale`

#### Scenario: No netlist
- **WHEN** the project's `.cir` does not exist
- **THEN** the status is `missing`

### Requirement: Export from the command line
`kicadspice export-netlist <schematic>` SHALL export that schematic's netlist, print the path written, and exit with status 0. On failure it SHALL print the error to standard error and exit non-zero. `kicadspice run --export-netlist <config>` SHALL export the netlist of the config's `project` before running any study. When that export fails it SHALL print the error, run no study, and exit non-zero. Without the flag, `kicadspice run` SHALL behave as before.

#### Scenario: Export command
- **WHEN** the user runs `kicadspice export-netlist basic_R_divider.kicad_sch` with kicad-cli available
- **THEN** `basic_R_divider.cir` is written, its path is printed, and the exit status is 0

#### Scenario: Run refreshes the netlist first
- **WHEN** the schematic was edited after the netlist was exported, and the user runs `kicadspice run --export-netlist study.json`
- **THEN** the netlist is exported first and the studies run on the new netlist

#### Scenario: Run stops on a failed export
- **WHEN** `kicadspice run --export-netlist study.json` is used and kicad-cli is not found
- **THEN** the error is printed, no study runs, and the exit status is non-zero
