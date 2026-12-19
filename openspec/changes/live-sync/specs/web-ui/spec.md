## ADDED Requirements

### Requirement: Live update stream
The server SHALL offer a server-sent events stream, `GET /api/events?page=<page id>`, to which each open page subscribes. A page id SHALL be 8 to 64 characters from `0-9`, `a-z`, `A-Z`, `-` and `_`; a request without a valid page id SHALL be rejected with status 400. The stream SHALL be served on the loopback interface only, like the rest of the API, and SHALL use the `text/event-stream` media type.

The stream SHALL carry these events, each with a JSON object as its data:
- `hello`, sent first once the stream is open: `{"page_id"}`;
- `config`, when the config of the project the page shows has changed: `{"project", "version", "origin"}`;
- `result`, when a study of the project the page shows has a new latest result: `{"project", "study", "run_id", "origin"}`.

`project` SHALL be the project's root-relative schematic path, in the form the project listing gives it. `version` SHALL be the config's new modification-state identifier, as a load would return it, or `null` when the config file no longer exists. `study` SHALL be the study id, and `run_id` the identifier of the new result in the latest results (see "Latest results resource"). `origin` SHALL be the page id of the page whose save or run caused the event, or `null` when the change did not come from a page (the MCP server, another process).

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

### Requirement: Page state reporting
Each page SHALL report its state to the server with `PUT /api/pages/<page id>` and a body `{"project", "version", "unsaved"}`: the root-relative schematic path of the project it shows (`null` when none), the config version it holds (`null` when it has no config loaded), and whether it has unsaved edits. A page SHALL report when its stream opens and whenever any of the three values changes. The server SHALL reject a project path that resolves outside the root, as for other requests.

The server SHALL keep a record for each page: its page id, project, version, unsaved flag, and whether its stream is open. A record SHALL be removed when the page reports that it closes (`DELETE /api/pages/<page id>`, also accepted as `POST /api/pages/<page id>/close` so a closing page can send it as a beacon), or when the page has had no open stream and sent no report for 5 minutes. `GET /api/pages` SHALL list the records as `[{"page_id", "project", "version", "unsaved", "connected"}]`. These records SHALL be the server's single source for which open pages show a project.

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

### Requirement: Detecting config changes
The server SHALL send a `config` event to every page whose record shows a project and holds a version that differs from that project's config file's current version, and SHALL then record that version for the page, so each change is sent to a page once. The saving page itself SHALL be recorded with the saved version and no unsaved edits, and SHALL NOT be sent an event for its own save.

- A save through `PUT /api/projects/config` SHALL send the events before its response returns.
- A change to the config file made any other way (an editor, `git checkout`, a script, or another process writing it) SHALL be detected and sent within 2 seconds, for every project shown by at least one page.
- A config file that is removed SHALL be sent as a `config` event with `version` `null`.
- When a page reports a version that already differs from the file's, it SHALL be sent a `config` event at once.

The server SHALL check only the configs of projects that open pages show, and SHALL NOT need any watcher beyond reading those files' modification state.

#### Scenario: Save by another client
- **WHEN** pages `p1` and `p2` show project `a.kicad_sch`, and `p1` saves its config
- **THEN** `p2` receives a `config` event with the new version and origin `p1`, and `p1` receives none

#### Scenario: Save through the API without a page
- **WHEN** page `p1` shows `a.kicad_sch` and a client with no page id (such as the MCP server) saves its config
- **THEN** `p1` receives a `config` event with the new version and origin `null`

#### Scenario: Outside edit
- **WHEN** page `p1` shows `a.kicad_sch` and another program rewrites `a.json`
- **THEN** within 2 seconds `p1` receives a `config` event with the file's new version and origin `null`, and receives only one such event for that change

#### Scenario: Config removed
- **WHEN** page `p1` shows `a.kicad_sch` and `a.json` is deleted
- **THEN** `p1` receives a `config` event with `version` `null`

### Requirement: Result events
When a run through the server keeps a new latest result for a study (see "Latest results resource"), including the start of a sweep, the server SHALL send a `result` event naming the project, the study and the result's `run_id` to every page whose record shows that project, except the page that started the run. A run request SHALL name the page that sent it with the `X-Kicadspice-Page` header; a run without it (such as one from the MCP server) SHALL be sent to every page showing the project. A result that is not kept, because a newer run of the study has replaced it, SHALL NOT be sent.

#### Scenario: Result from the MCP server
- **WHEN** page `p1` shows `a.kicad_sch` and a client with no page id runs its study `s`
- **THEN** `p1` receives a `result` event for `a.kicad_sch`, study `s`, with the `run_id` that the latest results then give for `s`

#### Scenario: Own run not echoed
- **WHEN** pages `p1` and `p2` show `a.kicad_sch` and `p1` runs study `s`
- **THEN** `p2` receives a `result` event for `s` and `p1` receives none

### Requirement: Following config changes in the page
When the page receives a `config` event for the project it shows whose origin is not itself and whose version differs from the version it holds:
- **No unsaved edits:** the page SHALL reload the config without asking and without showing a banner. It SHALL keep the selected study while that study is still in the config (else select as loading does), the tabs, panes and tiles (removing the tabs of studies no longer in the config), and the results, run statuses, checked state and followed sweeps of studies still in the config with the same type. A run or batch in progress SHALL continue. The undo history SHALL be cleared, as when the config is loaded. The page SHALL show the brief status note "Config reloaded: changed on disk" where undo messages appear.
- **Unsaved edits:** the page SHALL keep its edits and SHALL show the "changed on disk" banner, with Reload and Overwrite, at once. Its Save SHALL still be refused as a conflict until the user chooses one of them.
- **Config removed** (`version` `null`): the page SHALL keep what it shows and report in the message area that the config no longer exists on disk.

The page's own saves SHALL NOT cause a reload or a banner on that page, whatever order the event and the save's response arrive in.

#### Scenario: Agent edit shown live
- **WHEN** the page shows `a.kicad_sch` with study `s` selected and no unsaved edits, and the MCP server changes study `t`'s `tstop`
- **THEN** within 2 seconds the page shows the new `tstop` for `t` without a banner, `s` is still selected, the tabs and tiles are unchanged, and the page shows no unsaved edits

#### Scenario: Unsaved edits get the banner at once
- **WHEN** the user has renamed a study without saving, and the config is changed in another tab
- **THEN** the page keeps the new name and shows "The config changed on disk since it was loaded." with Reload and Overwrite, before the user presses Save

#### Scenario: Results kept across a quiet reload
- **WHEN** `tran` study `tr` has run, its tiles plot `/out`, and the config is changed outside the page while it has no unsaved edits
- **THEN** after the reload the tiles still plot `/out` from that run and `tr` still shows `ok`

#### Scenario: Own save
- **WHEN** the user saves in the page
- **THEN** the page shows no banner and does not reload

#### Scenario: Undo after a quiet reload
- **WHEN** the user made and saved edits, then the config was changed outside the page and reloaded quietly
- **THEN** Ctrl+Z does nothing until the user makes a new change

### Requirement: Following results in the page
When the page receives a `result` event for a study of the project it shows, it SHALL request the project's latest results and show the entry for that study as "Restoring results on open" does, replacing the result the page showed for the study, when the entry's `run_id` is the event's and differs from the result the page shows. Tiles SHALL be added only where a run adds them, and a running sweep SHALL be followed. The page SHALL ignore the event when the study is not in its config, when the entry's study type differs from the config's, or when the page is itself running that study.

#### Scenario: Run from the agent appears
- **WHEN** the page shows `a.kicad_sch` and the MCP server runs `ac` study `f`, whose tab has no tiles
- **THEN** the page shows `f` as `ok`, adds its waveform tiles, and plots the new run

#### Scenario: Sweep from another tab followed
- **WHEN** another tab starts study `s`'s sweep
- **THEN** this page shows `s` running, its progress updates, and its Cancel action works

### Requirement: Reconnecting the live update stream
When a page's stream breaks (for example the server restarts), the page SHALL reconnect, retrying at least every 5 seconds, without user action and without reloading the browser page. When its stream opens again, the page SHALL report its state and SHALL re-check the project's config version and latest results, reacting to a changed version as to a `config` event and to a result newer than the one it shows as to a `result` event.

When the browser tab has been hidden for 30 seconds, the page SHALL close its stream, so that many open tabs do not exhaust the browser's connections to the server; it SHALL then keep its server record by reporting its state at least every 60 seconds, and SHALL reopen the stream and re-check as above when the tab is shown again.

#### Scenario: Server restarted
- **WHEN** the page shows a project with no unsaved edits, the server stops, the config file is edited, and the server is started again on the same port
- **THEN** within 10 seconds of the restart the page has reloaded the edited config without a banner

#### Scenario: Back from a hidden tab
- **WHEN** the page's tab is hidden, another client saves the project's config and runs a study, and the user shows the tab again
- **THEN** the page reloads the config (or shows the banner if it has unsaved edits) and shows the new result

## MODIFIED Requirements

### Requirement: Local web server
The CLI SHALL provide a `serve` subcommand taking a required `--root <dir>` and an optional `--port <n>`. It SHALL start a web server that serves the browser UI and its API, listening on the loopback interface (`127.0.0.1`) only. There SHALL be no option to bind another interface. The command SHALL fail with a diagnostic on standard error and a nonzero exit status when `--root` is not an existing directory.

The server SHALL record itself in the server registry while it runs (see the `ui-launcher` capability). It SHALL accept `POST /api/shutdown` only when the request carries its stop token. With the token, the server SHALL shut down normally, removing its scratch directory and its registry record. Without the token, or with a wrong one, the server SHALL reject the request and keep running. The stop token SHALL NOT be sent to the browser.

A shutdown, by the stop token or by Ctrl+C, SHALL complete within 5 seconds even while pages hold open live update streams: the server SHALL end those streams rather than wait for the pages to close them.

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

#### Scenario: Shutdown with open pages
- **WHEN** two browser pages are open on the server and the user runs `kicadspice ui --stop`
- **THEN** the server process exits within 5 seconds and its registry record is gone

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with an identifier of the file's modification state. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis`, `sources` and `sweep`). When the loaded config has a study whose `probes` is in the older list form, the server SHALL return that study's `probes` as `{"voltage": <the list>, "current": []}`. The UI SHALL NOT mark that as an unsaved edit, and the file SHALL NOT be rewritten until the user next saves, which then writes every study's `probes` in the object form. A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's modification state differs from the identifier supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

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

### Requirement: Latest results resource
The server SHALL keep each study's latest run result, identified by project path and study id, in server memory only, whatever the study's type and whether the run succeeded or failed. A result SHALL be replaced when the study runs again and SHALL be lost when the server stops.

A request for a project's latest results SHALL return one entry per study that has a kept result, keyed by study id. Each entry SHALL hold:
- `result`: the response the run request returned when the study ran:
  - an `op` study's probed values;
  - a `tran` or `ac` study's run summary;
  - for a sweep, the start response with `status` `running`, its `sweep_id` and `total`;
  - for a failed run, `status` `error` with the error message;
- `study`: the study as it was when the run started;
- `run_id`: an identifier of this result, different for every kept result: the `run_id` of a `tran` or `ac` run, the `sweep_id` of a sweep, and an identifier the server assigns for any other result.

A run request that keeps its result SHALL return, with the response described above, a `result_id` equal to that entry's `run_id`, and the entry's `result` SHALL include it, so the page that ran the study can recognise its own result among later ones.

For a sweep, the entry SHALL also give the sweep's current `state` (`running`, `done`, `cancelled` or `error`). Its points SHALL be read through the sweep's progress request.

The results SHALL hold only studies of the requested project. A project with no kept results SHALL return an empty set. A `tran` or `ac` result's `run_id`, and a sweep's `sweep_id`, SHALL work with the run and sweep requests as they did when the run returned them.

#### Scenario: Results after runs
- **WHEN** `op` study `a` and `tran` study `b` of a project have run, and `a` failed
- **THEN** the project's latest results hold `a` with status `error` and its message, and `b` with its run summary, whose `run_id` still returns waveforms

#### Scenario: Running sweep listed
- **WHEN** study `s`'s sweep is running and the project's latest results are requested
- **THEN** the entry for `s` has status `running`, its `sweep_id` and `total`, state `running`, and the study as it ran

#### Scenario: Replaced result
- **WHEN** study `a` runs, its study is edited and saved, and it runs again
- **THEN** the latest results hold only the second run, with the edited study

#### Scenario: Other projects left out
- **WHEN** studies of projects `p` and `q` have run, and `p`'s latest results are requested
- **THEN** only `p`'s studies are listed

#### Scenario: Run response names its result
- **WHEN** `op` study `a` runs and the latest results are then requested
- **THEN** the run response's `result_id` equals the `run_id` of `a`'s entry

#### Scenario: Result identifiers
- **WHEN** `op` study `a` runs twice and `tran` study `b` runs once
- **THEN** `a`'s entry has a `run_id` different from the one it had after the first run, and `b`'s entry's `run_id` equals its run summary's `run_id`
