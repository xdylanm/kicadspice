## MODIFIED Requirements

### Requirement: Export a project's netlist with kicad-cli
kicadspice SHALL export a project's SPICE netlist by running KiCad's command-line tool as `kicad-cli sch export netlist --format spice` on the project's schematic. It SHALL write the result to the netlist path that `kicadspice run` resolves for that schematic, namely `<name>.cir` in the `_spice` sub-folder of the schematic's directory, replacing any existing file. When the `_spice` folder does not exist, the export SHALL create it. The new netlist SHALL first be written to a temporary file in the `_spice` folder and then renamed over the target, so the target is either the complete previous netlist or the complete new one. When the export fails, the previous netlist SHALL be left unchanged, no temporary file SHALL remain, and the error SHALL include kicad-cli's exit status and output. The schematic SHALL NOT be modified. An export SHALL be stopped after 60 seconds, together with the programs it started, also when kicad-cli is run through a wrapper script, and SHALL then promptly be reported as failed with an error that says it timed out. kicadspice SHALL NOT create any other file or folder in `_spice` (in particular no `.gitignore` and no `lib` folder), and SHALL NOT create a `.gitignore` anywhere in the project.

#### Scenario: Netlist exported
- **WHEN** the netlist of `basic_R_divider.kicad_sch` is exported
- **THEN** `_spice/basic_R_divider.cir` is written in the schematic's directory and contains the components `R1`, `R2` and `V1` on the nets KiCad assigns

#### Scenario: Export creates the _spice folder
- **WHEN** the netlist of a schematic whose directory has no `_spice` folder is exported
- **THEN** `_spice` is created and the netlist is written in it, and `_spice` contains no other file

#### Scenario: Old netlist beside the schematic is left alone
- **WHEN** `basic_R_divider.cir` exists beside `basic_R_divider.kicad_sch` and the netlist is exported
- **THEN** `_spice/basic_R_divider.cir` is written and the old `basic_R_divider.cir` beside the schematic is unchanged

#### Scenario: Failed export keeps the old netlist
- **WHEN** an export runs on a schematic file that KiCad cannot load, and a netlist already exists
- **THEN** the export reports kicad-cli's exit status and message, the existing netlist is byte-for-byte unchanged, and no temporary file is left in the directory

#### Scenario: Export runs too long behind a wrapper script
- **WHEN** `KICAD_CLI` names a script that starts a program which is still running after 60 seconds, and a netlist already exists
- **THEN** both are stopped, the export fails with an error saying that kicad-cli timed out after 60 s, the existing netlist is unchanged, and no temporary file is left in the directory
