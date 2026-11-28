## 1. Layout model (workspace.js)

- [ ] 1.1 Add layout version 4 (design D1):
  ```
  { version: 4, panes: pnode, activePane, trees }
  ```
  Here `pnode` is a split tree of `{ type: "pane", id, tabs, active }` leaves. Make `across`, `down`, `withinCap` and `normalise` treat any non-split node as a leaf (D2). Add `normalisePanes`, which removes empty panes unless that leaves none. Add pane lookups: `allPanes`, `paneOf(layout, studyId)` and `findPane`. Update the header comment. Verify in the browser console that a two-pane layout round-trips through `parseLayout` and save.
- [ ] 1.2 Migrate version 3 to version 4 (the single pane becomes the root leaf and `activePane` its id), keeping the version 2 and 1 paths through version 3. Verify in the console with a stored version 3 layout, matching the scenario "Single-pane layout migrated".
- [ ] 1.3 Extend `syncTabs` over every pane (D3):
  - new studies go to the active pane;
  - gone studies are removed from their pane, and emptied panes are removed;
  - `activePane` and each pane's `active` are repaired.

  Verify in the console:
  - a new study with the right pane active;
  - removing a pane's only study;
  - a stale `activePane`;
  - no studies.

  Check the result against the scenario "Removed study empties a pane".
- [ ] 1.4 Add `tabDropCandidates(layout, tabId)` and `applyTabDrop(layout, tabId, place)` (D6), with:
  - the place kinds `strip`, `body`, `split` and `edge`;
  - no-op filtering, the 3 × 3 cap, and duplicate filtering in the order strips, workspace edges, pane edges, bodies;
  - equal shares for new panes;
  - the source pane's `active` fallback.

  Verify in the console against every scenario of "Moving tabs between panes" that is about the resulting panes.

## 2. Rendering panes (workspace.js, app.css)

- [ ] 2.1 Add a recursive `PaneView` for the pane tree (D5). Panes are separated by `.split-divider`s that resize with `startResize`, with the minimums `MIN_PANE_ACROSS_PX` and `MIN_PANE_DOWN_PX`. Each pane leaf renders its strip and an empty body target. Verify the scenarios "Two panes side by side" and "Resize panes", in both themes.
- [ ] 2.2 Render each tab body once and `Teleport` it (with `defer`) into its pane's body target. `WaveformPlot`'s `shown` is true when the tab is its pane's active tab. Verify the scenario "Moved tab keeps its state", including Y cursors, value-axis zoom and moving a pane's only tab (the pane disappears in the same update). If Teleport proves unreliable, apply D5's fallback (lift value-axis zoom into Workspace state) and record it in design.md.
- [ ] 2.3 Make every strip behaviour per pane (D8):
  - tabs with name · type and status;
  - sideways scrolling, and revealing each pane's active tab (a `ResizeObserver` on every strip);
  - **+ Add tile…** from that pane's active tab (`addable(studyId)`);
  - empty tabs with **Run**.

  Verify the scenarios "One tab per study", "Status on the tab", "Add tile per pane" and "Empty tab".

## 3. Active pane and selection (workspace.js, app.css)

- [ ] 3.1 Add `activePane` handling (D4):
  - `follow()` activates the selected study's tab in its pane and makes that pane active;
  - pressing a tab sets the pane and the tab directly, then emits `activate`;
  - a capture-phase `pointerdown` on an inactive pane activates it and emits `activate` for its active tab, without stopping the press;
  - the active pane's strip shows the accent line.

  Verify the scenarios "Press activates the pane", "List activates the tab in its pane", "Run activates the tab in its pane", "List selects the tab", "Tab selects the study" and "Batch activates the first tab only".
- [ ] 3.2 Put new studies' tabs at the end of the active pane's strip. Verify the scenarios "New study goes to the active pane" and "New study adds a tab", and that deleting a study removes its tab and an emptied pane.

## 4. Dragging tabs between panes (workspace.js, app.css)

- [ ] 4.1 Extend the tab drag (D6):
  - at drag start, take the rectangles of every strip's tabs, every pane body and the workspace body;
  - hit-test strips, then workspace edge bands, then pane edge bands (a third of the pane, at most `PANE_BAND_PX`), then pane bodies, keeping only offered places;
  - show the insertion bar in the strip under the pointer, or the overlay over the pane, half-pane or workspace band;
  - edge-scroll the strip under the pointer.

  Verify every scenario of "Moving tabs between panes", plus "Reorder by dragging", "Press without moving activates" and "Cancel a tab drag".
- [ ] 4.2 On drop, apply the place and the D4 activation: the moved tab becomes active in its pane, and that pane becomes active. Check that the config is not marked dirty. Verify the scenarios "Drop on another strip" and "Last tab moved out", and that the drop is saved.
- [ ] 4.3 Keep tile drags to the dragged tile's tab and body: no pane places, and no places in other panes. Check that trace drags still work. Verify the scenarios "No drop in another pane", "No drop outside the tab" and "Tab drag offers no area places", and that every "Dragging a tile" scenario still passes inside a pane.

## 5. Split menu (workspace.js, icons.js)

- [ ] 5.1 Vendor the `splitscreen_right` icon (D7): its path in `icons.js`, its name in `vendor/VERSION.txt` and in `SPEC_ICONS` in `tests/test_web.py`. Verify that `tests/test_web.py`'s icon tests pass.
- [ ] 5.2 Add the split menu at the end of each strip. It has **Split right** and **Split down**, each disabled as D7 describes (the `Menu` component gains disabled items if it lacks them), and is disabled while both items are. Verify the scenarios "Split right from the menu", "Split down from the menu", "Single tab cannot split", "Split at the cap" and "Split menu icon", and that the menu works by keyboard.

## 6. Docs and regression

- [ ] 6.1 Update `docs/usage.md`'s workspace section:
  - panes and their dividers;
  - the active pane and its link with the study list;
  - dragging tabs to strips, bodies, pane edges and the workspace edge;
  - the split menu;
  - a pane disappearing when emptied;
  - saved panes.

  Verify by reading it against the "Workspace panes", "Moving tabs between panes" and "Splitting a pane from its strip" requirements.
- [ ] 6.2 Run the full pytest suite and `openspec validate study-panes --strict`, and verify that both pass. The pytest command is:
  ```
  NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice .venv/bin/pytest -q --no-header --tb=short -rfE --disable-warnings
  ```
- [ ] 6.3 In the browser, in light and dark themes, check every UI scenario in the change's `specs/web-ui/spec.md`, including migrating a stored version 3 layout. Record any that fail before archiving.
- [ ] 6.4 The user checks the change by hand in their browser, and confirms it is ready to archive.
