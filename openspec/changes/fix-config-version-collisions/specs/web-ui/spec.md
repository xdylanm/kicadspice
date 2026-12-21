## MODIFIED Requirements

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with its version: an opaque identifier of the file's content. Two different contents SHALL get different versions, however close together they were written; writing the same bytes again (a save that changes nothing, a touch, or an outside edit that restores the content) SHALL keep the version. A load's version SHALL never be newer than the config it returns, and a save's response SHALL give the version of the content that save wrote. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis`, `sources` and `sweep`). When the loaded config has a study whose `probes` is in the older list form, the server SHALL return that study's `probes` as `{"voltage": <the list>, "current": []}`. The UI SHALL NOT mark that as an unsaved edit, and the file SHALL NOT be rewritten until the user next saves, which then writes every study's `probes` in the object form. A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's current version differs from the version supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

A save request MAY name the page that sends it with the `X-Kicadspice-Page` header. A successful save's response SHALL be `{"version", "unsaved_pages"}`, where `unsaved_pages` is the number of open pages, other than the saving page, that show the saved project, had unsaved edits, and were sent a `config` event for this save (see "Detecting config changes"); it SHALL be `0` when there are none. Those pages keep their edits and show the "changed on disk" banner (see "Following config changes in the page").

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Round-trip preserves a sweep
- **WHEN** a config whose study has a `sweep` is loaded, that study's parameters are edited in the UI, and the config is saved
- **THEN** the written file has the study's `sweep` exactly as it was

#### Scenario: Invalid sweep is not written
- **WHEN** a save supplies a study whose `sweep` axis has `"step": 0`
- **THEN** the save is rejected with the sweep validation message and the file on disk is unchanged

#### Scenario: Old probes list migrated on save
- **WHEN** a config whose studies have `"probes": ["/Vout"]` is loaded, the file is not changed by loading, and the user renames a study and saves
- **THEN** the written file has `"probes": {"voltage": ["/Vout"], "current": []}` for each such study, and `kicadspice run` accepts it

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Stale save within one file-time step
- **WHEN** a page loads the config, the file is then rewritten with different content, and the file's modification time is the same as at the load (both writes fell within one step of the file clock), and the page saves with the version it loaded
- **THEN** the save is refused as a conflict and the file keeps the rewritten content, and a save with Overwrite replaces it

#### Scenario: Two saves within one file-time step
- **WHEN** a config is saved twice with different content and both writes leave the file with the same modification time
- **THEN** the two saves return different versions, and each returned version is accepted by the next save

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

#### Scenario: Unsaved pages counted
- **WHEN** pages `p1` and `p2` show `a.kicad_sch`, `p1` has unsaved edits and `p2` has none, and a client with no page id saves `a.kicad_sch`'s config
- **THEN** the response's `unsaved_pages` is 1, `p1` shows the "changed on disk" banner and keeps its edits, and `p2` reloads quietly

#### Scenario: No pages open
- **WHEN** no page shows `a.kicad_sch` and its config is saved
- **THEN** the response's `unsaved_pages` is 0

#### Scenario: Saving page not counted
- **WHEN** page `p1`, the only page showing `a.kicad_sch`, saves with its page id in `X-Kicadspice-Page`
- **THEN** the response's `unsaved_pages` is 0

### Requirement: Live update stream
The server SHALL offer a server-sent events stream, `GET /api/events?page=<page id>`, to which each open page subscribes. A page id SHALL be 8 to 64 characters from `0-9`, `a-z`, `A-Z`, `-` and `_`; a request without a valid page id SHALL be rejected with status 400. The stream SHALL be served on the loopback interface only, like the rest of the API, and SHALL use the `text/event-stream` media type.

The stream SHALL carry these events, each with a JSON object as its data:
- `hello`, sent first once the stream is open: `{"page_id"}`;
- `config`, when the config of the project the page shows has changed: `{"project", "version", "origin"}`;
- `result`, when a study of the project the page shows has a new latest result: `{"project", "study", "run_id", "origin"}`;
- `action`, a UI action for the page to carry out (see the `ui-actions` capability): `{"id", "project", "action", "study", "tile", "params"}`;
- `state`, a request for the page to report what it shows (see the `ui-actions` capability): `{"id"}`.

`project` SHALL be the project's root-relative schematic path, in the form the project listing gives it. `version` SHALL be the config's new version (the identifier of its content), as a load would return it, or `null` when the config file no longer exists. `study` SHALL be the study id, and `run_id` the identifier of the new result in the latest results (see "Latest results resource"). `origin` SHALL be the page id of the page whose save or run caused the event, or `null` when the change did not come from a page (the MCP server, another process). An `action` or `state` event's `id` SHALL be the request id the page replies to; in an `action` event `study` and `tile` SHALL be `null` when the action does not address one, and `params` SHALL be an object.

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

### Requirement: Detecting config changes
The server SHALL send a `config` event to every page whose record shows a project and holds a version that differs from that project's config file's current version, and SHALL then record that version for the page, so each change is sent to a page once. The saving page itself SHALL be recorded with the saved version and no unsaved edits, and SHALL NOT be sent an event for its own save.

- A save through `PUT /api/projects/config` SHALL send the events before its response returns.
- A change to the config file made any other way (an editor, `git checkout`, a script, or another process writing it) SHALL be detected and sent within 2 seconds, for every project shown by at least one page.
- A config file that is removed SHALL be sent as a `config` event with `version` `null`.
- When a page reports a version that already differs from the file's, it SHALL be sent a `config` event at once.

The server SHALL check only the configs of projects that open pages show, and SHALL NOT need any watcher beyond reading those files. A change SHALL be detected by the file's content, so a rewrite that leaves the modification time unchanged SHALL still be sent, and a write that leaves the content unchanged (such as a touch) SHALL NOT be.

#### Scenario: Save by another client
- **WHEN** pages `p1` and `p2` show project `a.kicad_sch`, and `p1` saves its config
- **THEN** `p2` receives a `config` event with the new version and origin `p1`, and `p1` receives none

#### Scenario: Save through the API without a page
- **WHEN** page `p1` shows `a.kicad_sch` and a client with no page id (such as the MCP server) saves its config
- **THEN** `p1` receives a `config` event with the new version and origin `null`

#### Scenario: Outside edit
- **WHEN** page `p1` shows `a.kicad_sch` and another program rewrites `a.json`
- **THEN** within 2 seconds `p1` receives a `config` event with the file's new version and origin `null`, and receives only one such event for that change

#### Scenario: Two saves within one file-time step get different versions and both are announced
- **WHEN** pages `p1` and `p2` show `a.kicad_sch`, `p1` saves a change, and then a client with no page id saves another change whose write leaves `a.json` with the same modification time as `p1`'s
- **THEN** `p2` receives a `config` event for each save, with origin `p1` and then `null`, the second with a version different from the first, and `p1` receives the second

#### Scenario: Outside rewrite with an unchanged modification time
- **WHEN** page `p1` shows `a.kicad_sch` and another program rewrites `a.json` with different content and restores its previous modification time
- **THEN** within 2 seconds `p1` receives a `config` event with the file's new version and origin `null`

#### Scenario: Unchanged content is not announced
- **WHEN** page `p1` shows `a.kicad_sch` and another program touches `a.json`, changing its modification time but not its content
- **THEN** `p1` receives no `config` event

#### Scenario: Config removed
- **WHEN** page `p1` shows `a.kicad_sch` and `a.json` is deleted
- **THEN** `p1` receives a `config` event with `version` `null`
