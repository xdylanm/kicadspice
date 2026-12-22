## ADDED Requirements

### Requirement: Pass KiCad's kicad-cli to kicadspice
Before it runs the launcher, the plugin SHALL ask the running KiCad, through the IPC API, for the path of its own kicad-cli (kipy `get_kicad_binary_path("kicad-cli")`). When KiCad gives a path, the plugin SHALL pass it to `kicadspice ui` in the `KICADSPICE_KICAD_CLI` environment variable, replacing any value inherited from KiCad's environment, and SHALL NOT set `KICAD_CLI`, so the path is a preference that kicadspice's per-schematic choice of kicad-cli can pass over for a project saved by a newer KiCad. When the query fails or gives no path (for example on a KiCad or kicad-python without it), the plugin SHALL run the launcher as before, without that variable from the query. A kicadspice server already running for the project's root keeps the environment it started with.

#### Scenario: KiCad reports its kicad-cli
- **WHEN** the plugin runs in KiCad 10.0 and KiCad reports its kicad-cli at `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`
- **THEN** `kicadspice ui` runs with `KICADSPICE_KICAD_CLI` set to that path and `KICAD_CLI` as inherited

#### Scenario: KiCad can't report its kicad-cli
- **WHEN** asking KiCad for its kicad-cli raises an error
- **THEN** the plugin still runs `kicadspice ui` for the project, and the log records the kicad-cli as unknown

## MODIFIED Requirements

### Requirement: Report failures to the user
When the plugin cannot open the UI, it SHALL show the user an error dialog saying what went wrong and how to fix it, pointing to the plugin section of the user guide. Every run, successful or not, SHALL add an entry to a log file in the system temp folder: the time, the KiCad version when known, the kicad-cli path KiCad reported (or that it is unknown), whether the project came from the board or the schematic, the project path, and the outcome with the launcher's output. The log SHALL be kept short (older entries dropped once it passes a size limit). The error dialog SHALL name the log file. The plugin SHALL also write failures to standard error. The plugin SHALL NOT write any other file, such as a page for a browser. The cases are:
- **kicadspice not found:** the message SHALL say how to install kicadspice or set `KICADSPICE_EXE`.
- **The KiCad API not reachable:** the message SHALL say how to enable the API server in KiCad's preferences.
- **No board or schematic open,** as described in "Open the board's project".
- **The launcher exits with a nonzero status:** the message SHALL include the launcher's error output.
- **The launcher succeeds but reports that it could not open a browser:** the message SHALL include the launcher's output, which names the URL to open.

#### Scenario: kicadspice not installed
- **WHEN** the action runs and no kicadspice executable is found
- **THEN** an error dialog explains how to install kicadspice or set `KICADSPICE_EXE`, and no launcher is run

#### Scenario: Launcher fails
- **WHEN** `kicadspice ui` exits with a nonzero status
- **THEN** an error dialog shows the launcher's error output

#### Scenario: No dialog available
- **WHEN** the plugin fails and no way of showing a dialog works
- **THEN** the message is written to standard error and the log file, and no other file is written

#### Scenario: Browser not opened
- **WHEN** `kicadspice ui` exits with status 0 but says it could not open a browser
- **THEN** an error dialog shows the launcher's output with the URL, and the log records the run

#### Scenario: Successful run is logged
- **WHEN** the plugin opens the UI successfully
- **THEN** no dialog is shown and the log gains an entry with the KiCad version, the kicad-cli path KiCad reported, the project's source (board or schematic), the project path and the launcher's output
