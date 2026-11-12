## 1. Server

- [ ] 1.1 Add `GET /api/info` returning `{"root": "<resolved root>"}` in `web/server.py`, and add a `tests/test_web.py` test asserting it returns the resolved `--root`; verify with `pytest tests/test_web.py`

## 2. Module split

- [ ] 2.1 Split `static/app.js` into ES modules (`app.js`, `editors.js`, `workspace.js`, `storage.js`) with no behaviour change; verify the existing UI loads with no console errors and an `op` study can still be edited, saved and run
- [ ] 2.2 Implement `storage.js` with guarded `localStorage` get and set (try/catch, JSON parse failures return defaults); verify by hand in a private window, and with storage blocked, that the UI loads with defaults

## 3. Three-panel shell

- [ ] 3.1 Replace `.layout` with the study list, config and workspace panels, moving the Results section out of the config panel; verify three panels show left to right and the config panel shows no results
- [ ] 3.2 Generalise the splitter to resize the study list and config panels (minimums of 160 and 280 px), and persist widths in `kicadspice:panels`; verify widths survive a page reload
- [ ] 3.3 Add collapse-to-rail and expand for both side panels, persisting the collapsed state; verify collapsing with unsaved edits keeps the unsaved-changes indicator and the selection, and that the state survives a reload
- [ ] 3.4 Reflow the parameter and source editors into two-line cards for the narrow panel (design D-A6); verify at 280 px that every field can be edited without horizontal scrolling

## 4. Workspace

- [ ] 4.1 Implement the layout model (design D-A3) as plain functions in `workspace.js`: add a tile, close, move up/down, resize two neighbours, rename the study id, and parse with fallback to empty; verify by checking each function's result by hand in the browser console
- [ ] 4.2 Render the root column of tiles with headers (study name and id, move up/down, close), draggable dividers, and the empty-workspace hint; verify the reorder, close and resize scenarios
- [ ] 4.3 Implement the values tile, reading `statuses` and `results` (status, values table, error text, "not run yet", "not in the config"); verify the probed-values and error scenarios
- [ ] 4.4 Make `runStudies` add a tile for each study without one before running it, update existing tiles in place, and add tiles in run order; verify the run-adds-tile, re-run-in-place and run-all scenarios
- [ ] 4.5 Add the "Add tile" menu listing studies that have no tile; verify by closing a tile and adding it back with its last result
- [ ] 4.6 Hook `renameStudy` and `deleteStudy` so tiles follow renames and show "not in the config" after a delete; verify the renamed and deleted scenarios, and that save, reload and overwrite keep the tiles
- [ ] 4.7 Persist the layout under `kicadspice:workspace:<root>:<project>` on every change and restore it when a project opens; verify restore after a reload, separate layouts per project, and that rearranging tiles neither marks the config as unsaved nor writes any file

## 5. Verification and docs

- [ ] 5.1 Re-check by hand every existing web-ui editing, sources, copy-sources and run scenario in the new layout (light and dark mode); verify all pass
- [ ] 5.2 Update the UI section of `docs/usage.md` for the three panels, collapsing, the workspace and tiles; verify the doc matches the behaviour
- [ ] 5.3 Run the full `pytest` suite and `openspec validate ui-workspace-layout --strict`; verify both pass
