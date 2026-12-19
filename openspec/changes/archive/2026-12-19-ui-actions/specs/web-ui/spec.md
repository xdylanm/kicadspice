## MODIFIED Requirements

### Requirement: Live update stream
The server SHALL offer a server-sent events stream, `GET /api/events?page=<page id>`, to which each open page subscribes. A page id SHALL be 8 to 64 characters from `0-9`, `a-z`, `A-Z`, `-` and `_`; a request without a valid page id SHALL be rejected with status 400. The stream SHALL be served on the loopback interface only, like the rest of the API, and SHALL use the `text/event-stream` media type.

The stream SHALL carry these events, each with a JSON object as its data:
- `hello`, sent first once the stream is open: `{"page_id"}`;
- `config`, when the config of the project the page shows has changed: `{"project", "version", "origin"}`;
- `result`, when a study of the project the page shows has a new latest result: `{"project", "study", "run_id", "origin"}`;
- `action`, a UI action for the page to carry out (see the `ui-actions` capability): `{"id", "project", "action", "study", "tile", "params"}`;
- `state`, a request for the page to report what it shows (see the `ui-actions` capability): `{"id"}`.

`project` SHALL be the project's root-relative schematic path, in the form the project listing gives it. `version` SHALL be the config's new modification-state identifier, as a load would return it, or `null` when the config file no longer exists. `study` SHALL be the study id, and `run_id` the identifier of the new result in the latest results (see "Latest results resource"). `origin` SHALL be the page id of the page whose save or run caused the event, or `null` when the change did not come from a page (the MCP server, another process). An `action` or `state` event's `id` SHALL be the request id the page replies to; in an `action` event `study` and `tile` SHALL be `null` when the action does not address one, and `params` SHALL be an object.

Actions queued for a page while it had no open stream SHALL be sent right after `hello` when its stream opens.

The server SHALL send a comment line at least every 15 seconds while the stream is open, so that a broken connection is noticed. The stream SHALL end when the server shuts down.

#### Scenario: Stream opens with hello
- **WHEN** a client requests `GET /api/events?page=abc12345`
- **THEN** the response has media type `text/event-stream` and its first event is `hello` with data `{"page_id": "abc12345"}`

#### Scenario: Missing page id
- **WHEN** a client requests `GET /api/events` without a page id, or with `page=a/b`
- **THEN** the request is rejected with status 400

#### Scenario: Only the shown project's events
- **WHEN** page `p1` reports that it shows project `a.kicad_sch`, and page `p2` reports `b.kicad_sch`, and the config of `a.kicad_sch` is saved through the API
- **THEN** `p1`'s stream receives a `config` event for `a.kicad_sch` and `p2`'s stream receives none

#### Scenario: Action event
- **WHEN** page `p1` shows `a.kicad_sch` with an open stream and a client posts `fit` for tile `t1` of `a.kicad_sch`
- **THEN** `p1`'s stream receives an `action` event with that action's id, project `a.kicad_sch`, action `fit`, study `null`, tile `t1` and params `{}`

#### Scenario: Queued actions after hello
- **WHEN** an action was queued for page `p1` while its stream was closed, and `p1` opens its stream again
- **THEN** the stream's first event is `hello` and the next is that `action` event

### Requirement: Page state reporting
Each page SHALL report its state to the server with `PUT /api/pages/<page id>` and a body `{"project", "version", "unsaved"}`: the root-relative schematic path of the project it shows (`null` when none), the config version it holds (`null` when it has no config loaded), and whether it has unsaved edits. A page SHALL report when its stream opens and whenever any of the three values changes. The server SHALL reject a project path that resolves outside the root, as for other requests.

The server SHALL keep a record for each page: its page id, project, version, unsaved flag, and whether its stream is open. A record SHALL be removed when the page reports that it closes (`DELETE /api/pages/<page id>`, also accepted as `POST /api/pages/<page id>/close` so a closing page can send it as a beacon), or when the page has had no open stream and sent no report for 150 seconds. A page in a hidden tab SHALL keep reporting its state at least once a minute while its stream is closed, so that only a page that is gone stays silent that long. `GET /api/pages` SHALL list the records as `[{"page_id", "project", "version", "unsaved", "connected"}]`. These records SHALL be the server's single source for which open pages show a project.

A page SHALL count as having unsaved edits when its config differs from the one last loaded or saved, or a field's edit (such as an open description editor) has not yet been committed.

#### Scenario: State recorded
- **WHEN** page `p1` opens its stream and reports `{"project": "a.kicad_sch", "version": "17", "unsaved": false}`
- **THEN** `GET /api/pages` lists `p1` with that project, version, `unsaved` false and `connected` true

#### Scenario: Unsaved edits reported
- **WHEN** the user of page `p1` renames a study without saving
- **THEN** the server's record of `p1` has `unsaved` true, and after the user saves it has `unsaved` false and the new version

#### Scenario: Closed page forgotten
- **WHEN** the user closes the browser tab of page `p1`
- **THEN** `p1` is no longer listed by `GET /api/pages`

#### Scenario: Page gone without closing
- **WHEN** page `p1`'s tab ends without reporting that it closes (the browser crashed or was killed), and 150 seconds pass with no stream and no report from `p1`
- **THEN** `p1` is no longer listed by `GET /api/pages`, and a UI action for its project is neither queued for it nor counted as a page showing the project
