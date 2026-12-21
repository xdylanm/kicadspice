## MODIFIED Requirements

### Requirement: Page state reporting
Each page SHALL report its state to the server with `PUT /api/pages/<page id>` and a body `{"project", "version", "unsaved"}`: the root-relative schematic path of the project it shows (`null` when none), the config version it holds (`null` when it has no config loaded), and whether it has unsaved edits. A page showing a project that has no config yet (offering to create one) SHALL report that project with version `null`, so it is sent a `config` event when the config is created. Such a page counts as a page showing the project; it SHALL reply `not_found` to a UI action, saying the project has no config yet. While a page is loading the project it opened (before its config has loaded, or before the server has said the project has no config), it SHALL report project `null`, and SHALL report the project when the load ends; a page that receives a UI action or a state request while such a load is in progress SHALL finish the load before it answers. A page SHALL report when its stream opens and whenever any of the three values changes. The server SHALL reject a project path that resolves outside the root, as for other requests.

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

#### Scenario: Page opened for a waiting action
- **WHEN** a client posts `select_study` for `a.kicad_sch`, which has a config, with `wait_for_page` 20, and a new page opens `a.kicad_sch` from a `?project=` link
- **THEN** the page reports project `null` until its config has loaded, then reports `a.kicad_sch` with the config's version, and the action is delivered to it and answered `applied`
