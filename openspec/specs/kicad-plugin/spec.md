# kicad-plugin Specification

## Purpose
A KiCad PCB editor plugin (IPC API, KiCad 9 and later) that opens the kicadspice web UI for the board's project, so users can start kicadspice from KiCad without a terminal.

## Requirements

### Requirement: Plugin package
The repository SHALL contain a `kicad_plugin/` folder that KiCad can load as an IPC API plugin when copied into KiCad's plugins folder. It SHALL hold:
- **`plugin.json`:** valid against KiCad's plugin schema v1. It SHALL declare:
  - a `python` runtime;
  - exactly one action, scoped to the PCB editor, shown as a toolbar button, with light and dark PNG icons.
- **`requirements.txt`:** listing kicad-python and no other package.
- **The entry point script.**

The plugin SHALL NOT import kicadspice. Adding the schematic editor scope SHALL be the only change `plugin.json` needs to offer the action there too.

#### Scenario: Plugin metadata is complete
- **WHEN** `kicad_plugin/plugin.json` is read
- **THEN** it has an identifier, name, description and `python` runtime, and one action with `scopes` `["pcb"]`, `show-button` true, an entry point that exists in the folder, and light and dark icons that exist in the folder

#### Scenario: Only kicad-python is installed
- **WHEN** `kicad_plugin/requirements.txt` is read
- **THEN** its only requirement is kicad-python

### Requirement: Open the board's project
When the action runs, the plugin SHALL ask the running KiCad, through the IPC API, for the open board's project, and SHALL run the user's installed `kicadspice ui <project path>`.

The plugin SHALL NOT wait for the kicadspice server. It SHALL wait only for the launcher to exit, which happens once the browser has been opened.

The plugin SHALL derive the project path from the API, as the folder joined with `<project name>.kicad_pro`. When the API gives no project folder, it SHALL fall back as recorded in the design's path-check results.

#### Scenario: Open from the PCB editor
- **WHEN** a user clicks the kicadspice button in the PCB editor with `amp.kicad_pcb` open in project `amp`
- **THEN** the plugin runs `kicadspice ui <project folder>/amp.kicad_pro`, and the browser opens the kicadspice UI on `amp.kicad_sch`

### Requirement: Find the kicadspice executable
The plugin SHALL look for the kicadspice executable in this order:
1. the path in the `KICADSPICE_EXE` environment variable, when it is set;
2. `kicadspice` on `PATH`;
3. the usual locations of user-level Python tool installs on Linux and Windows.

#### Scenario: Environment variable wins
- **WHEN** `KICADSPICE_EXE` names an existing executable and another `kicadspice` is on `PATH`
- **THEN** the plugin runs the one named by `KICADSPICE_EXE`

#### Scenario: Found on PATH
- **WHEN** `KICADSPICE_EXE` is unset and `kicadspice` is on `PATH`
- **THEN** the plugin runs that executable

### Requirement: Report failures to the user
When the plugin cannot open the UI, it SHALL show the user an error dialog saying what went wrong and how to fix it, pointing to the plugin section of the user guide. It SHALL write the full message to a log file in the system temp folder, and the dialog SHALL name that file. It SHALL also write the message to standard error. The plugin SHALL NOT write any other file, such as a page for a browser. The cases are:
- **kicadspice not found:** the message SHALL say how to install kicadspice or set `KICADSPICE_EXE`.
- **The KiCad API not reachable:** the message SHALL say how to enable the API server in KiCad's preferences.
- **No board or project open.**
- **The launcher exits with a nonzero status:** the message SHALL include the launcher's error output.

#### Scenario: kicadspice not installed
- **WHEN** the action runs and no kicadspice executable is found
- **THEN** an error dialog explains how to install kicadspice or set `KICADSPICE_EXE`, and no launcher is run

#### Scenario: Launcher fails
- **WHEN** `kicadspice ui` exits with a nonzero status
- **THEN** an error dialog shows the launcher's error output

#### Scenario: No dialog available
- **WHEN** the plugin fails and no way of showing a dialog works
- **THEN** the message is written to standard error and the log file, and no other file is written
