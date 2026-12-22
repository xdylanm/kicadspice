## MODIFIED Requirements

### Requirement: Plugin package
The repository SHALL contain a `kicad_plugin/` folder that KiCad can load as an IPC API plugin when copied into KiCad's plugins folder. It SHALL hold:
- **`plugin.json`:** valid against KiCad's plugin schema v1. It SHALL declare:
  - a `python` runtime;
  - exactly one action, scoped to the PCB editor and the schematic editor (`["pcb", "schematic"]`), shown as a toolbar button, with light and dark PNG icons. KiCad versions that offer plugin buttons only in the PCB editor (9 and 10) SHALL still load the plugin and show its button there.
- **`requirements.txt`:** listing kicad-python and no other package.
- **The entry point script.**

The plugin SHALL NOT import kicadspice.

#### Scenario: Plugin metadata is complete
- **WHEN** `kicad_plugin/plugin.json` is read
- **THEN** it has an identifier, name, description and `python` runtime, and one action with `scopes` `["pcb", "schematic"]`, `show-button` true, an entry point that exists in the folder, and light and dark icons that exist in the folder

#### Scenario: Only kicad-python is installed
- **WHEN** `kicad_plugin/requirements.txt` is read
- **THEN** its only requirement is kicad-python

### Requirement: Open the board's project
When the action runs, the plugin SHALL ask the running KiCad, through the IPC API, for the project of the open board or, when no board is open or the board's project can't be read, of the open schematic, and SHALL run the user's installed `kicadspice ui <project path>`. A KiCad version whose API can't report open schematics SHALL be treated as having none. When neither a board nor a schematic is open, the plugin SHALL report that no board or schematic is open.

The plugin SHALL NOT wait for the kicadspice server. It SHALL wait only for the launcher to exit, which happens once the browser has been opened.

The plugin SHALL derive the project path from the API, as the folder joined with `<project name>.kicad_pro`. When the API gives no project folder, it SHALL fall back as recorded in the design's path-check results.

#### Scenario: Open from the PCB editor
- **WHEN** a user clicks the kicadspice button in the PCB editor with `amp.kicad_pcb` open in project `amp`
- **THEN** the plugin runs `kicadspice ui <project folder>/amp.kicad_pro`, and the browser opens the kicadspice UI on `amp.kicad_sch`

#### Scenario: Open from the schematic editor
- **WHEN** a user of KiCad 11 clicks the kicadspice button in the schematic editor with `amp.kicad_sch` of project `amp` open and no board open
- **THEN** the plugin runs `kicadspice ui <project folder>/amp.kicad_pro`

#### Scenario: Nothing open
- **WHEN** the action runs while KiCad has neither a board nor a schematic open
- **THEN** the plugin reports that no board or schematic is open and runs nothing
