## MODIFIED Requirements

### Requirement: Live update stream
The server SHALL offer a server-sent events stream, `GET /api/events?page=<page id>`, to which each open page subscribes. A page id SHALL be 8 to 64 characters from `0-9`, `a-z`, `A-Z`, `-` and `_`; a request without a valid page id SHALL be rejected with status 400. The stream SHALL be served on the loopback interface only, like the rest of the API, and SHALL use the `text/event-stream` media type.

The stream SHALL carry these events, each with a JSON object as its data:
- `hello`, sent first once the stream is open: `{"page_id"}`;
- `config`, when the config of the project the page shows has changed: `{"project", "version", "origin"}`;
- `result`, when a study of the project the page shows has a new latest result: `{"project", "study", "run_id", "origin"}`;
- `action`, a UI action for the page to carry out (see the `ui-actions` capability): `{"id", "project", "action", "study", "tile", "params"}`;
- `state`, a request for the page to report what it shows (see the `ui-actions` capability): `{"id"}`.
- `stopped`, sent last when the server is shutting down normally (stopped with Ctrl+C, a terminate signal, `kicadspice ui --stop` or the KiCad plugin): `{}`.

`project` SHALL be the project's root-relative schematic path, in the form the project listing gives it. `version` SHALL be the config's new version (the identifier of its content), as a load would return it, or `null` when the config file no longer exists. `study` SHALL be the study id, and `run_id` the identifier of the new result in the latest results (see "Latest results resource"). `origin` SHALL be the page id of the page whose save or run caused the event, or `null` when the change did not come from a page (the MCP server, another process). An `action` or `state` event's `id` SHALL be the request id the page replies to; in an `action` event `study` and `tile` SHALL be `null` when the action does not address one, and `params` SHALL be an object.

Actions queued for a page while it had no open stream SHALL be sent right after `hello` when its stream opens.

The server SHALL send a comment line at least every 15 seconds while the stream is open, so that a broken connection is noticed. The stream SHALL end when the server shuts down, and when it shuts down normally the server SHALL send `stopped` on every open stream before ending it.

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

#### Scenario: Stopped event on shutdown
- **WHEN** a page's stream is open and the server is stopped with `kicadspice ui --stop`
- **THEN** the page receives a `stopped` event and then the stream ends

## ADDED Requirements

### Requirement: Server stopped and connection lost notices
When the page receives a `stopped` event, it SHALL stop reconnecting and SHALL show a banner saying that the kicadspice server has stopped and the tab can be closed. The banner SHALL say that saved study configs are kept in the project, and that run results shown in the page are not kept by the server, so studies run again after a restart. When the page has unsaved edits, the banner SHALL instead say that they could not be saved and will be lost when the tab is closed. The banner SHALL say how to start the UI again (`kicadspice ui <project>` or the KiCad plugin button).

When the page's stream breaks without a `stopped` event and has not reopened within 5 seconds, or a request to the server fails because the server can't be reached, the page SHALL show a banner saying that the connection to the kicadspice server was lost, that the page keeps trying to reconnect, and that if the server is no longer running it can be started again with `kicadspice ui <project>` or the KiCad plugin button. The browser's own network error text (such as "NetworkError when attempting to fetch resource" or "Failed to fetch") SHALL NOT be shown in its place. While the server can't be reached, actions that need it (save, run, export) SHALL show the same explanation when they fail. When the stream opens again on the same server root, the banner SHALL be removed and the page SHALL re-check as described in "Reconnecting the live update stream".

When the stream reopens but the server now serves a different root (another kicadspice server started on the same port), the page SHALL NOT report the project as missing from disk. It SHALL stop reconnecting and show a banner saying that this address now serves a different folder, naming it, and that the page should be reloaded to use that server.

#### Scenario: Server stopped intentionally
- **WHEN** the page shows a project with no unsaved edits and the user stops the server with `kicadspice ui --stop`
- **THEN** the page shows that the server has stopped and the tab can be closed, that saved configs are kept and run results are not, and it stops trying to reconnect

#### Scenario: Stopped with unsaved edits
- **WHEN** the page has unsaved edits and the server is stopped with Ctrl+C
- **THEN** the page's banner says the edits could not be saved and will be lost when the tab is closed

#### Scenario: Connection lost
- **WHEN** the server process ends without a normal shutdown (for example it is killed) while a page is open
- **THEN** within 10 seconds the page shows that the connection was lost, that it keeps trying to reconnect, and how to start the server again, and no browser network error text is shown

#### Scenario: Save while the server is unreachable
- **WHEN** the connection is lost and the user clicks Save
- **THEN** the page shows the connection lost explanation, not the browser's network error text, and keeps the unsaved edits

#### Scenario: Server back
- **WHEN** the connection was lost and a server for the same root starts on the same port
- **THEN** the page removes the banner and re-checks the config and results

#### Scenario: Another server on the same port
- **WHEN** the page's server stops and a server for a different root starts on the same port
- **THEN** the page says that the address now serves a different folder and to reload, and does not say the project's config no longer exists on disk
