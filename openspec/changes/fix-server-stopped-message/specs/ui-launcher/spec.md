## ADDED Requirements

### Requirement: Browser output stays out of the terminal
On Linux, when `kicadspice ui` (or the MCP server's `ui_action`) opens the browser with a display available and no `BROWSER` set, it SHALL open the URL with the desktop's URL opener (`xdg-open`), with its standard input, output and error not connected to the process's own, so that the browser's messages (such as GTK warnings) do not appear in the user's terminal or on the MCP server's streams. It SHALL count the browser as opened as in "Open the browser without the desktop session's variables". When `xdg-open` is not installed, the browser SHALL be opened as before this requirement. When `BROWSER` is set, and on other platforms, the browser SHALL be opened as before.

#### Scenario: No browser messages in the terminal
- **WHEN** a user runs `kicadspice ui amp.kicad_pro` from a terminal on a Linux desktop with `DISPLAY` set and no `BROWSER`
- **THEN** the browser opens at the project's URL through `xdg-open`, and nothing the browser prints appears in the terminal

#### Scenario: BROWSER set
- **WHEN** `BROWSER` is set and the user runs `kicadspice ui amp.kicad_pro`
- **THEN** the browser command from `BROWSER` is used, as before
