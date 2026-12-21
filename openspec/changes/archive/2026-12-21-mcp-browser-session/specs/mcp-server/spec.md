## MODIFIED Requirements

### Requirement: Open a browser for a UI action
When `ui_action` finds no page record that shows the project, the MCP server SHALL open the project's deep link (`http://127.0.0.1:<port>/?project=<root-relative .kicad_sch>`) in a new browser tab on the machine it runs on, and SHALL then post the action with a wait of 20 seconds for the page to connect (see "Delivering an action to pages" in `ui-actions`). The browser SHALL be opened as "Open the browser without the desktop session's variables" in `ui-launcher` describes, so a server started by an app without the desktop session's variables still opens it. A page showing another project SHALL never be switched to this one. The summary SHALL begin "opened a browser". When no page connects in time, the summary SHALL say that a browser was opened but no page connected within 20 seconds; when the browser cannot be opened, it SHALL answer at once, without waiting, giving the URL for the user to open and, when it is known, why the browser could not be opened. Within 60 seconds of opening a tab for a project, a further `ui_action` for that project SHALL wait for that tab instead of opening another. `ui_state` and `ui_actions` SHALL never open a browser. A page record in a background tab counts as a page showing the project: the action is queued for it, and no browser is opened.

#### Scenario: Browser opened
- **WHEN** no page shows `a.kicad_sch` and the agent calls `ui_action` `select_study` for it, and the opened page connects 4 seconds later
- **THEN** one browser tab is opened on `?project=a.kicad_sch`, the page selects the study, and the summary is "opened a browser; shown in 1 page"

#### Scenario: Other project not switched
- **WHEN** the only open page shows `b.kicad_sch` and the agent calls `ui_action` for `a.kicad_sch`
- **THEN** the `b.kicad_sch` page is unchanged and a new browser tab is opened for `a.kicad_sch`

#### Scenario: Background tab, no browser
- **WHEN** the only page showing `a.kicad_sch` is a background tab and the agent calls `ui_action` `fit`
- **THEN** no browser is opened and the summary is "queued for 1 page in a background tab"

#### Scenario: No page connects
- **WHEN** a browser tab is opened but no page connects within 20 seconds
- **THEN** the summary says a browser was opened and no page connected within 20 seconds

#### Scenario: Started by the desktop app without session variables
- **WHEN** the MCP server was started on a Linux desktop by an app that passed no `DISPLAY`, `WAYLAND_DISPLAY` or `DBUS_SESSION_BUS_ADDRESS`, and no page shows the project
- **THEN** `ui_action` opens a browser tab on the project's deep link using the desktop session's variables, and the summary begins "opened a browser"

#### Scenario: Browser cannot be opened
- **WHEN** no page shows the project, no desktop session can be found and no other browser can be opened
- **THEN** `ui_action` answers at once with a summary that says it could not open a browser because no desktop session was found, and gives the URL to open
