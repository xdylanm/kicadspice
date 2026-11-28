## 1. Layout model (workspace.js)

- [ ] 1.1 Add layout version 3 (design D1): `{ version: 3, panes: { type: "pane", id, tabs, active }, trees }`. Make the tree functions (`normalise`, the drop candidates, the cap check, `bottomRight`, `addWaveformTiles`, the tile lookups) take a tree root, and update the header comment. Verify in the browser console that a version 3 layout round-trips through `parseLayout` and save.
- [ ] 1.2 Add `syncTabs(layout, studies)` (D2): append missing studies with an empty tree, drop tabs and trees of studies that are gone, and repair `active`. Verify in the console: adding a study, removing one, a stale `active`, and an empty layout.
- [ ] 1.3 Migrate version 2 (D3): filter the tree per study and `normalise` it, split x-groups that span studies, take the tab order from the config, and give studies with no tiles empty tabs. Keep the version 1 path through version 2. Verify in the console with a stored version 2 layout that mixes a `tran` study's tiles and an `op` values tile across two areas, matching the scenario "Shared layout split into tabs".
- [ ] 1.4 Make x-groups per study (D6): number group labels within each tab, list only the tab's groups in the badge menu, and keep new groups (from runs and from add-tile) inside their study. Verify the scenario "Groups of other studies not offered" in the browser.

## 2. Tab strip and tabs (workspace.js, app.css)

- [ ] 2.1 Render the tab strip in place of the workspace header (D4): name · type and the status icon on each tab, the active tab marked, sideways scrolling, and scrolling the activated tab into view. Render every tab's tree, hiding the inactive ones (D5). Verify the scenarios "One tab per study" and "Status on the tab", in both themes.
- [ ] 2.2 Move **+ Add tile…** into the tab strip, listing only the active study's values tile or the probes no tile shows, disabled when nothing is left, and adding at the end of the tab's bottom-right area. Verify the scenarios "Add a tile manually" and "Add tile lists only the active study".
- [ ] 2.3 Add the empty-tab message with a **Run** button for `op` and `tran` studies, and the "cannot be run from the UI" message for other types (D9). Verify the scenario "Empty tab", and that the button runs the study.
- [ ] 2.4 Route runs' new tiles to their study's tab: values tiles and waveform tiles go to that tab's bottom-right area, and re-runs update in place. Verify the scenarios "Run adds a tile", "Run adds one tile per probe" and "Run all adds tiles in order".

## 3. Linking with the app (app.js, workspace.js)

- [ ] 3.1 Link `selectedId` and the active tab in both directions (D4): a `selected` prop and an `activate` event. On open, select the saved active study when it is still in the config. Verify the scenarios "List selects the tab", "Tab selects the study" and "Selection does not change tiles", and that unsaved edits survive switching tabs.
- [ ] 3.2 Activate the first study's tab when a run or batch starts, and never during it (D4). Verify the scenarios "Run brings the tab forward" and "Batch activates the first tab only".
- [ ] 3.3 Call `syncTabs` when the config's study ids change: add, delete (after the confirmation), reload and overwrite. Verify the scenarios "New study adds a tab", "Study deleted", "Deletion cancelled", "Study renamed" and "Study added outside the UI".

## 4. Keeping tab state (workspace.js)

- [ ] 4.1 Skip fetching in hidden tabs, and resize and refetch on show when needed (D5). Verify the scenario "State kept across tabs", including value-axis zoom and Y cursors, and that a run of a hidden study plots correctly when its tab is shown.
- [ ] 4.2 Keep tile drags inside the active tab (D7). Verify the scenario "No drop outside the tab", and that every 2a "Dragging a tile" scenario still passes inside a tab. Check that trace drags still work.

## 5. Reordering tabs (workspace.js, app.css)

- [ ] 5.1 Add tab dragging (D8): a pending drag past 4 px, pointer capture, an insertion bar, Escape and releasing off the strip to cancel, and edge scrolling. A press without movement activates the tab. Verify the scenarios "Reorder by dragging", "Press without moving activates" and "Cancel a tab drag", and that the study list's order is unchanged and the config is not marked dirty.

## 6. Docs and regression

- [ ] 6.1 Update `docs/usage.md`'s workspace section: tabs per study, the status on each tab, **+ Add tile…** in the strip, the link with the study list, runs bringing their tab forward, reordering tabs, tile drags inside a tab, deleting a study removing its tab, and the migration of saved layouts. Verify by reading it against the "Study tabs" and "Reordering tabs" requirements.
- [ ] 6.2 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice .venv/bin/pytest -q --no-header --tb=short -rfE --disable-warnings`) and `openspec validate study-tabs --strict`, and verify that both pass.
- [ ] 6.3 In the browser, in light and dark themes, check every UI scenario in the change's `specs/web-ui/spec.md`, including migrating a stored version 2 layout. Record any that fail before archiving.
