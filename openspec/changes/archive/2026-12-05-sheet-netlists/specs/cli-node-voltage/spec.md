## ADDED Requirements

### Requirement: Study hierarchical path
A study MAY carry a `sheet`: the hierarchical path of the sheet it simulates, as defined by the `netlist-export` capability (e.g. `"/dut/"`). A study without `sheet`, or whose `sheet` is `""` or `"/"`, SHALL simulate the whole design. A `sheet` that is not a string SHALL be a config-level validation failure that names the study. Probes, parameter entries and test harness sources SHALL be checked against, and applied to, the study's own netlist, so net names are relative to the sheet (`/DUT_OUT` for a net labelled `DUT_OUT` in the sheet).

#### Scenario: Study on a sheet
- **WHEN** a config's `project` is `slew.kicad_sch` and a study has `"sheet": "/dut/"` and probes `/DUT_OUT`
- **THEN** the study runs on `slew.dut.cir` and reports `/DUT_OUT`

#### Scenario: Study without a sheet
- **WHEN** a study has no `sheet`
- **THEN** it runs on the whole design's netlist, as before

#### Scenario: Non-string sheet
- **WHEN** a study has `"sheet": 3`
- **THEN** the command fails before running any study with a message naming the study and the `sheet` field

## MODIFIED Requirements

### Requirement: Netlist resolution from project convention
The command SHALL resolve each study's netlist from the configuration's `project` schematic path and the study's hierarchical path. For a study on the whole design, the netlist SHALL be the `.cir` file with the same base name in the same directory as the schematic. For a study on a sheet, the netlist SHALL be the file given by the `netlist-export` capability's sheet netlist naming rule. Resolving the name SHALL NOT require reading the schematic. Before running any study, the command SHALL check that every netlist the selected studies use exists. When any is missing, it SHALL fail without running any study and name each missing netlist on standard error. When two selected studies have different hierarchical paths that resolve to the same netlist name, the command SHALL fail before running any study and name both hierarchical paths.

#### Scenario: Resolve a sibling netlist
- **WHEN** a configuration's `project` is `basic_R_divider.kicad_sch` and `basic_R_divider.cir` exists alongside it
- **THEN** the command uses `basic_R_divider.cir` as the netlist for every study without a hierarchical path

#### Scenario: Resolve a sheet netlist
- **WHEN** a configuration's `project` is `hier.kicad_sch` and a study has `"sheet": "/amp/bias/"`
- **THEN** the command uses `hier.amp.bias.cir` beside `hier.kicad_sch` as that study's netlist

#### Scenario: Missing sibling netlist
- **WHEN** a configuration's `project` has no corresponding `.cir` file in its directory
- **THEN** the command fails before running any study and identifies the missing netlist on standard error

#### Scenario: Missing sheet netlist
- **WHEN** a selected study has `"sheet": "/amp/"` and `hier.amp.cir` does not exist
- **THEN** the command fails before running any study and names `hier.amp.cir` on standard error

#### Scenario: Only selected studies' netlists are required
- **WHEN** `--study-id` selects a study on the whole design, and another study in the config is on a sheet whose netlist does not exist
- **THEN** the selected study runs

#### Scenario: Two paths with the same netlist name
- **WHEN** two selected studies have hierarchical paths `/a b/` and `/a_b/`
- **THEN** the command fails before running any study and names both hierarchical paths
