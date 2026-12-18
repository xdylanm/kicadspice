## MODIFIED Requirements

### Requirement: Local web server
The CLI SHALL provide a `serve` subcommand taking a required `--root <dir>` and an optional `--port <n>`. It SHALL start a web server that serves the browser UI and its API, listening on the loopback interface (`127.0.0.1`) only. There SHALL be no option to bind another interface. The command SHALL fail with a diagnostic on standard error and a nonzero exit status when `--root` is not an existing directory.

The server SHALL record itself in the server registry while it runs (see the `ui-launcher` capability). It SHALL accept `POST /api/shutdown` only when the request carries its stop token. With the token, the server SHALL shut down normally, removing its scratch directory and its registry record. Without the token, or with a wrong one, the server SHALL reject the request and keep running. The stop token SHALL NOT be sent to the browser.

#### Scenario: Server starts on loopback
- **WHEN** a user runs `kicadspice serve --root <dir>` with an existing directory
- **THEN** the UI is reachable at `http://127.0.0.1:<port>/` and the command reports that URL

#### Scenario: Missing root
- **WHEN** a user runs `kicadspice serve --root <dir>` and `<dir>` does not exist
- **THEN** the command exits with a nonzero status and names the directory on standard error

#### Scenario: Shutdown with the token
- **WHEN** a client posts to `/api/shutdown` with the server's stop token
- **THEN** the server exits, its scratch directory is removed, and its registry record is gone

#### Scenario: Shutdown without the token
- **WHEN** a client posts to `/api/shutdown` with no token or a wrong one
- **THEN** the server rejects the request and keeps serving

## ADDED Requirements

### Requirement: Deep link to a project
When the page's address has a `project` query parameter, the UI SHALL open the project whose root-relative schematic path equals that value, once the project list has loaded, just as if the user had selected it. It SHALL then remove the parameter from the address without reloading, so a later reload does not override the user's choice of project.

When no listed project matches, the UI SHALL show a message naming the path and SHALL leave no project selected. A project without a config SHALL open as when selected by hand, offering to create the config.

#### Scenario: Open the linked project
- **WHEN** the page is opened at `/?project=amp.kicad_sch` and `amp.kicad_sch` is listed with a config
- **THEN** the project selector shows `amp.kicad_sch`, its config is loaded, and the address no longer has the `project` parameter

#### Scenario: Linked project has no config
- **WHEN** the page is opened at `/?project=amp.kicad_sch` and `amp.kicad_sch` is listed without a config
- **THEN** `amp.kicad_sch` is selected and the UI offers to create its config

#### Scenario: Unknown project
- **WHEN** the page is opened at `/?project=missing.kicad_sch`
- **THEN** the UI shows a message naming `missing.kicad_sch` and no project is selected
