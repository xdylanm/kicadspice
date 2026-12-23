## MODIFIED Requirements

### Requirement: Export a project's netlist with kicad-cli
kicadspice SHALL export a project's SPICE netlist by running KiCad's command-line tool as `kicad-cli sch export netlist --format spice` on the project's schematic. It SHALL write the result to the netlist path that `kicadspice run` resolves for that schematic, namely `<name>.cir` in the `_spice` sub-folder of the schematic's directory, replacing any existing file. When the `_spice` folder does not exist, the export SHALL create it. The new netlist SHALL first be written to a temporary file in the `_spice` folder and then renamed over the target, so the target is either the complete previous netlist or the complete new one. When the export fails, the previous netlist SHALL be left unchanged, no temporary file SHALL remain (except as said below), and the error SHALL include kicad-cli's exit status and output. The schematic SHALL NOT be modified. An export SHALL be stopped after 60 seconds, together with the programs it started, also when kicad-cli is run through a wrapper script, and SHALL then promptly be reported as failed with an error that says it timed out. On Windows a stopped program can hold its files for a moment longer; the export SHALL wait up to 5 seconds for them before it removes its temporary files. A temporary file that a program still holds locked when it is to be removed SHALL be left in place, and SHALL NOT change the export's result or error. kicadspice SHALL NOT create any other file or folder in `_spice` (in particular no `.gitignore` and no `lib` folder), and SHALL NOT create a `.gitignore` anywhere in the project.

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

### Requirement: Export a sheet's netlist
kicadspice SHALL export the netlist of the sheet at a hierarchical path of a project as if that sheet were the root schematic, as KiCad's "current sheet as root" export is meant to do. The exported netlist SHALL contain exactly the components placed in that sheet and in the sheets below it. Each component SHALL have the reference it has in the whole design at that placement. Two pins SHALL be on the same net in the sheet's netlist if and only if they are on the same net in the whole design's netlist, once connections made outside the sheet are left out. No net SHALL be named `_NO_NET_`. A pin that is connected inside the sheet SHALL NOT be reported as unconnected. A net named by a label in the sheet SHALL keep that label's name, now relative to the sheet (`/DUT_OUT`, not `/dut/DUT_OUT`). A hierarchical label on the exported sheet SHALL also name its net this way. Global labels and power nets SHALL keep their names.

The export SHALL be produced by `kicad-cli sch export netlist --format spice` from temporary copies of the schematic files. kicadspice SHALL NOT edit the netlist that KiCad writes. The user's schematic and project files SHALL NOT be modified. Every temporary file SHALL be removed when the export ends, whether it succeeds or fails. The one exception is a temporary file that a program still holds locked, as "Export a project's netlist with kicad-cli" says. The netlist SHALL be written by the same rules as a whole-design export: a complete replacement, the previous netlist left in place on failure, and the error including kicad-cli's exit status and output. The export SHALL use the project settings of the project's `.kicad_pro` when one exists, and SHALL resolve paths that are relative to the project, such as `${KIPRJMOD}` in `Sim.Library`, the same as an export of the whole design.

A sheet SHALL be exported this way at any depth, including sheets that place further sheets. Each placement of a sheet file SHALL export with that placement's references.

Exporting the root (no hierarchical path) SHALL be the whole-design export, unchanged.

#### Scenario: Unlabelled nets stay connected
- **WHEN** the sheet `/amp/` of `hier.kicad_sch` is exported, and `amp` has unlabelled nets between its components
- **THEN** each of those nets connects the same pins as in the whole design's netlist, and no net is named `_NO_NET_`

#### Scenario: Labelled net renamed relative to the sheet
- **WHEN** `/amp/` is exported and `amp` labels a net `OUT`
- **THEN** that net is named `/OUT` in the sheet's netlist

#### Scenario: Nested sheets are included
- **WHEN** `/amp/` is exported and `amp` places sheet `bias`
- **THEN** the netlist contains the components of `bias` with their whole-design references, connected to `amp`'s components as in the whole design

#### Scenario: Deeper sheet exported
- **WHEN** `/amp/bias/` is exported
- **THEN** the netlist contains only `bias`'s components, with their whole-design references and connections

#### Scenario: Each placement keeps its own references
- **WHEN** `/ch1/` and then `/ch2/` are exported, and the placement `ch1` of `channel.kicad_sch` annotates its resistors `R11` and `R21` while `ch2` annotates them `R12` and `R22`
- **THEN** the `/ch1/` netlist contains `R11` and `R21` and neither `R12` nor `R22`, and the `/ch2/` netlist contains `R12` and `R22` and neither `R11` nor `R21`

#### Scenario: Schematic files untouched
- **WHEN** a sheet is exported, whether it succeeds or fails
- **THEN** every `.kicad_sch` and `.kicad_pro` file of the project is byte-for-byte unchanged, and no temporary file is left in any of the project's directories

#### Scenario: Unknown hierarchical path
- **WHEN** an export is requested for a hierarchical path that does not resolve
- **THEN** the export fails with the resolution message, kicad-cli is not run, and no file is written
