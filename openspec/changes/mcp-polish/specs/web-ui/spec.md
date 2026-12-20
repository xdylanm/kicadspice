## MODIFIED Requirements

### Requirement: Page state reporting
Each page SHALL report its state to the server with `PUT /api/pages/<page id>` and a body `{"project", "version", "unsaved"}`: the root-relative schematic path of the project it shows (`null` when none), the config version it holds (`null` when it has no config loaded), and whether it has unsaved edits. A page showing a project that has no config yet (offering to create one) SHALL report that project with version `null`, so it is sent a `config` event when the config is created. Such a page counts as a page showing the project; it SHALL reply `not_found` to a UI action, saying the project has no config yet. A page SHALL report when its stream opens and whenever any of the three values changes. The server SHALL reject a project path that resolves outside the root, as for other requests.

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

#### Scenario: Page without a config reports its project
- **WHEN** page `p1` shows `a.kicad_sch`, which has no config, and offers to create one
- **THEN** `GET /api/pages` lists `p1` with project `a.kicad_sch` and version `null`

### Requirement: Following config changes in the page
When the page receives a `config` event for the project it shows whose origin is not itself and whose version differs from the version it holds:
- **No unsaved edits:** the page SHALL reload the config without asking and without showing a banner. It SHALL keep the selected study while that study is still in the config (else select as loading does), the tabs, panes and tiles (removing the tabs of studies no longer in the config), and the results, run statuses, checked state and followed sweeps of studies still in the config with the same type. A run or batch in progress SHALL continue. The undo history SHALL be cleared, as when the config is loaded. The page SHALL show the brief status note "Config reloaded: changed on disk" where undo messages appear.
- **Unsaved edits:** the page SHALL keep its edits and SHALL show the "changed on disk" banner, with Reload and Overwrite, at once. Its Save SHALL still be refused as a conflict until the user chooses one of them.
- **Config removed** (`version` `null`): the page SHALL keep what it shows and report in the message area that the config no longer exists on disk.
- **Config created** (the page shows the project without a config, and the version is not `null`): the page SHALL refresh the project list and load the config as when the project is selected, so it no longer offers to create one.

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

#### Scenario: Config created by the agent
- **WHEN** the page shows `a.kicad_sch` without a config, offering to create one, and the MCP server creates its config
- **THEN** within 2 seconds the page loads the new config and shows its studies, and no longer offers to create it
