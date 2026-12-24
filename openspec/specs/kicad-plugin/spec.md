# kicad-plugin Specification

## Purpose
A KiCad plugin (IPC API, KiCad 9 and later) with a PCB editor toolbar button, and optionally on KiCad 11 a schematic editor button, that opens the spiceanalyst web UI for the open project, so users can start spiceanalyst from KiCad without a terminal.
## Requirements
### Requirement: Plugin package
The repository SHALL contain a `kicad_plugin/` folder that KiCad can load as an IPC API plugin when copied into KiCad's plugins folder. It SHALL hold:
- **`plugin.json`:** valid against KiCad's plugin schema v1. It SHALL declare:
  - a `python` runtime;
  - exactly one action, scoped to the PCB editor (`["pcb"]`), shown as a toolbar button, with light and dark PNG icons.
- **`requirements.txt`:** listing kicad-python and no other package.
- **The entry point script.**

The plugin SHALL NOT import spiceanalyst. On KiCad 11, adding the schematic editor scope (`["pcb", "schematic"]`) SHALL be the only change needed to offer the button in the schematic editor too; the same entry point script SHALL work from either editor. The schematic scope SHALL NOT be the default, because KiCad 9 and 10 show the button in the schematic editor without being able to report its project, and after it has been used there KiCad 9 stops running the plugin from the PCB editor until KiCad is restarted.

#### Scenario: Plugin metadata is complete
- **WHEN** `kicad_plugin/plugin.json` is read
- **THEN** it has an identifier, name, description and `python` runtime, and one action with `scopes` `["pcb"]`, `show-button` true, an entry point that exists in the folder, and light and dark icons that exist in the folder

#### Scenario: Only kicad-python is installed
- **WHEN** `kicad_plugin/requirements.txt` is read
- **THEN** its only requirement is kicad-python

### Requirement: Open the board's project
When the action runs, the plugin SHALL ask the running KiCad, through the IPC API, for the project of the open board or, when no board is open or the board's project can't be read, of the open schematic, and SHALL run the user's installed `spiceanalyst ui <project path>`. A KiCad version whose API can't report open schematics SHALL be treated as having none. A board whose project has no folder or name (as KiCad 9 reports when the PCB editor has no board loaded) SHALL count as no board. When no project is found, the plugin SHALL report that no board or schematic is open; on a KiCad older than 11 (or when the version can't be read) the message SHALL say to open the project's board in the PCB editor, because KiCad 9 and 10 report the project only through the board.

The plugin SHALL NOT wait for the spiceanalyst server. It SHALL wait only for the launcher to exit, which happens once the browser has been opened.

The plugin SHALL derive the project path from the API, as the folder joined with `<project name>.kicad_pro`. When the API gives no project folder, it SHALL fall back as recorded in the design's path-check results.

#### Scenario: Open from the PCB editor
- **WHEN** a user clicks the spiceanalyst button in the PCB editor with `amp.kicad_pcb` open in project `amp`
- **THEN** the plugin runs `spiceanalyst ui <project folder>/amp.kicad_pro`, and the browser opens the spiceanalyst UI on `amp.kicad_sch`

#### Scenario: Open from the schematic editor
- **WHEN** a user of KiCad 11 who has added the `schematic` scope clicks the spiceanalyst button in the schematic editor with `amp.kicad_sch` of project `amp` open and no board open
- **THEN** the plugin runs `spiceanalyst ui <project folder>/amp.kicad_pro`

#### Scenario: Nothing open
- **WHEN** the action runs while KiCad has neither a board nor a schematic open
- **THEN** the plugin reports that no board or schematic is open and runs nothing

#### Scenario: Board without a project folder
- **WHEN** the action runs on KiCad 9 and KiCad reports a board whose project has no folder, and no schematic can be listed
- **THEN** the plugin reports that no board or schematic is open, says to open the project's board in the PCB editor, and runs nothing

### Requirement: Find the spiceanalyst executable
The plugin SHALL look for the spiceanalyst executable in this order:
1. the path in the `SPICEANALYST_EXE` environment variable, when it is set;
2. `spiceanalyst` on `PATH`;
3. the usual locations of user-level Python tool installs on Linux and Windows.

#### Scenario: Environment variable wins
- **WHEN** `SPICEANALYST_EXE` names an existing executable and another `spiceanalyst` is on `PATH`
- **THEN** the plugin runs the one named by `SPICEANALYST_EXE`

#### Scenario: Found on PATH
- **WHEN** `SPICEANALYST_EXE` is unset and `spiceanalyst` is on `PATH`
- **THEN** the plugin runs that executable

### Requirement: Report failures to the user
When the plugin cannot open the UI, it SHALL show the user an error dialog saying what went wrong and how to fix it, pointing to the plugin section of the user guide. Every run, successful or not, SHALL add an entry to a log file in the system temp folder: the time, the KiCad version when known, the kicad-cli path KiCad reported (or that it is unknown), whether the project came from the board or the schematic, the project path, and the outcome with the launcher's output. The log SHALL be kept short (older entries dropped once it passes a size limit). The error dialog SHALL name the log file. The plugin SHALL also write failures to standard error. The plugin SHALL NOT write any other file, such as a page for a browser. The cases are:
- **spiceanalyst not found:** the message SHALL say how to install spiceanalyst or set `SPICEANALYST_EXE`.
- **The KiCad API not reachable:** the message SHALL say how to enable the API server in KiCad's preferences.
- **No board or schematic open,** as described in "Open the board's project".
- **The launcher exits with a nonzero status:** the message SHALL include the launcher's error output.
- **The launcher succeeds but reports that it could not open a browser:** the message SHALL include the launcher's output, which names the URL to open.

#### Scenario: spiceanalyst not installed
- **WHEN** the action runs and no spiceanalyst executable is found
- **THEN** an error dialog explains how to install spiceanalyst or set `SPICEANALYST_EXE`, and no launcher is run

#### Scenario: Launcher fails
- **WHEN** `spiceanalyst ui` exits with a nonzero status
- **THEN** an error dialog shows the launcher's error output

#### Scenario: No dialog available
- **WHEN** the plugin fails and no way of showing a dialog works
- **THEN** the message is written to standard error and the log file, and no other file is written

#### Scenario: Browser not opened
- **WHEN** `spiceanalyst ui` exits with status 0 but says it could not open a browser
- **THEN** an error dialog shows the launcher's output with the URL, and the log records the run

#### Scenario: Successful run is logged
- **WHEN** the plugin opens the UI successfully
- **THEN** no dialog is shown and the log gains an entry with the KiCad version, the kicad-cli path KiCad reported, the project's source (board or schematic), the project path and the launcher's output

### Requirement: Launcher output is read as UTF-8
The plugin SHALL decode the standard output and standard error of `spiceanalyst ui` as UTF-8, replacing any bytes that are not valid UTF-8 rather than failing.

#### Scenario: Launcher error naming a non-ANSI path
- **WHEN** `spiceanalyst ui` exits with a nonzero status and its error output names a folder `10μ`
- **THEN** the error dialog shows the folder name as `10μ`

### Requirement: Pass KiCad's kicad-cli to spiceanalyst
Before it runs the launcher, the plugin SHALL ask the running KiCad, through the IPC API, for the path of its own kicad-cli (kipy `get_kicad_binary_path("kicad-cli")`). When KiCad gives a path, the plugin SHALL pass it to `spiceanalyst ui` in the `SPICEANALYST_KICAD_CLI` environment variable, replacing any value inherited from KiCad's environment, and SHALL NOT set `KICAD_CLI`, so the path is a preference that spiceanalyst's per-schematic choice of kicad-cli can pass over for a project saved by a newer KiCad. When the query fails or gives no path (for example on a KiCad or kicad-python without it), the plugin SHALL run the launcher as before, without that variable from the query. A spiceanalyst server already running for the project's root keeps the environment it started with.

#### Scenario: KiCad reports its kicad-cli
- **WHEN** the plugin runs in KiCad 10.0 and KiCad reports its kicad-cli at `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`
- **THEN** `spiceanalyst ui` runs with `SPICEANALYST_KICAD_CLI` set to that path and `KICAD_CLI` as inherited

#### Scenario: KiCad can't report its kicad-cli
- **WHEN** asking KiCad for its kicad-cli raises an error
- **THEN** the plugin still runs `spiceanalyst ui` for the project, and the log records the kicad-cli as unknown

