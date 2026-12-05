## MODIFIED Requirements

### Requirement: Project listing
The server SHALL list as a project each `.kicad_sch` file under the root that has a sibling `<name>.kicad_pro` (the root schematic of a KiCad project) or a sibling `<name>.json` config, giving its root-relative path and, for each, whether a sibling `<name>.json` config exists and whether a sibling `<name>.cir` netlist exists. A `.kicad_sch` with neither sibling, such as a sub-sheet file or a KiCad autosave copy, SHALL NOT be listed. A `.kicad_pro` without a sibling `<name>.kicad_sch` SHALL NOT be listed. kicadspice's own temporary schematic copies, made while a sheet is exported, SHALL NOT be listed. Leaving a schematic out of the listing SHALL NOT stop the other project operations from accepting its path.

#### Scenario: Schematic with config and netlist
- **WHEN** the root contains `basic_R_divider/basic_R_divider.kicad_sch`, `.kicad_pro`, `.json` and `.cir`
- **THEN** the listing includes that project marked as having a config and a netlist

#### Scenario: Schematic without config
- **WHEN** a schematic has a sibling `.kicad_pro` but no sibling `.json`
- **THEN** the listing includes it marked as having no config, so the UI can offer to create one

#### Scenario: Sub-sheet files not listed
- **WHEN** the root contains the `hier` project (`hier.kicad_pro`, `hier.kicad_sch`, and the sub-sheet files `amp.kicad_sch`, `bias.kicad_sch` and `channel.kicad_sch`) and none of them has a config
- **THEN** the listing includes `hier/hier.kicad_sch` and none of the sub-sheet files

#### Scenario: Sub-sheet with a config stays listed
- **WHEN** a sub-sheet file such as `hier/amp.kicad_sch` has a sibling `amp.json`
- **THEN** the listing includes `hier/amp.kicad_sch` marked as having a config

#### Scenario: Config without a KiCad project file
- **WHEN** a schematic has a sibling `.json` config but no sibling `.kicad_pro`
- **THEN** the listing includes it marked as having a config

#### Scenario: Autosave copies not listed
- **WHEN** a project's directory holds a KiCad autosave copy `_autosave-<name>.kicad_sch`
- **THEN** the listing does not include it

#### Scenario: Project file without a schematic
- **WHEN** a directory holds `x.kicad_pro` and no `x.kicad_sch`
- **THEN** the listing includes nothing for it

#### Scenario: Temporary copies not listed
- **WHEN** the projects are listed while a sheet export has temporary schematic copies in the project's directory
- **THEN** the listing does not include them

#### Scenario: Unlisted schematic still opens
- **WHEN** a client requests the config, netlist or status of a `.kicad_sch` under the root that the listing leaves out
- **THEN** the request is handled the same as for a listed project
