## ADDED Requirements

### Requirement: UI tools
The server SHALL provide three tools for what the web UI shows, built from the action catalogue (see the `ui-actions` capability), so that it knows every action whether or not a page is open:
- `ui_actions()` (read-only): the catalogue, one entry per action with its name, target, tile kind, study types, params schema and description.
- `ui_state(project?)` (read-only): what each open page shows, as `POST /api/ui/state` returns it. Without `project` it SHALL list every page, whatever project it shows; it SHALL NOT open a browser.
- `ui_action(action, project?, study?, tile?, params?)`: carry out a catalogue action in the pages showing the project. Its description SHALL be generated from the catalogue and list every action with its target, its parameters and its one-line description. `project` SHALL default as for the other tools. The arguments SHALL be checked against the catalogue before anything is sent to the web server, and a failed check SHALL be a tool error naming the problem.

`ui_action`'s answer SHALL hold the web server's per-page results (`page_id`, `status`, `message`, and `tile` for `add_tile`) and a one-line `summary` of what happened, such as "shown in 1 page", "shown in 2 pages", "opened a browser; shown in 1 page", "queued for 1 page in a background tab", "refused in 1 page: the page has unsaved edits" or "not found in 1 page: no tile t9". When every page replied `not_found`, `refused` or `error`, or no page received the action, the answer SHALL still be a result, not a tool error, and its summary SHALL say so.

These tools SHALL NOT change the config: config changes stay with `upsert_study`, `delete_study` and `set_simulator`. The study editor's actions SHALL NOT be offered. `ui_action`'s `run` and `run_sweep` start the run in a page, which shows it as the user's own run; `run_study` SHALL remain the way to run without a page and to wait for the result's summary. The server's instructions SHALL say when to use which.

#### Scenario: Catalogue listed without a page
- **WHEN** no page is open and the agent calls `ui_actions`
- **THEN** the result lists the catalogue's actions, and no browser is opened

#### Scenario: Description from the catalogue
- **WHEN** the agent lists the tools
- **THEN** `ui_action`'s description names every catalogue action with its target, parameters and description

#### Scenario: Invalid arguments
- **WHEN** the agent calls `ui_action` with action `set_x_scale`, a tile id and `params` `{"scale": "dB"}`
- **THEN** the call returns a tool error naming `scale` and its allowed values, and the web server receives no request

#### Scenario: Shown in the open page
- **WHEN** one page shows the project and the agent calls `ui_action` `select_study` for study `bode`
- **THEN** the page selects `bode` and the answer's summary is "shown in 1 page"

#### Scenario: Tile id for later actions
- **WHEN** the agent calls `ui_action` `add_tile` for study `bode` with trace `/out`, then `ui_state`
- **THEN** the first answer gives the new tile's id, and `ui_state` lists that tile with trace `/out`

### Requirement: Open a browser for a UI action
When `ui_action` finds no page record that shows the project, the MCP server SHALL open the project's deep link (`http://127.0.0.1:<port>/?project=<root-relative .kicad_sch>`) in a new browser tab on the machine it runs on, and SHALL then post the action with a wait of 20 seconds for the page to connect (see "Delivering an action to pages" in `ui-actions`). A page showing another project SHALL never be switched to this one. The summary SHALL begin "opened a browser". When no page connects in time, the summary SHALL say that a browser was opened but no page connected within 20 seconds; when the browser cannot be opened, it SHALL answer at once, without waiting, giving the URL for the user to open. Within 60 seconds of opening a tab for a project, a further `ui_action` for that project SHALL wait for that tab instead of opening another. `ui_state` and `ui_actions` SHALL never open a browser. A page record in a background tab counts as a page showing the project: the action is queued for it, and no browser is opened.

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
