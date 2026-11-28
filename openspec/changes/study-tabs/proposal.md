## Why

The workspace mixes every study's tiles in one split layout, so a project with several studies fills up with charts that have nothing to do with each other, and finding one study's results means scanning the whole workspace. Since a chart only holds traces of its own study and x-groups won't span studies, each study can have a space of its own. This is phase 3a of the waveform workspace refinement, after split areas (2a) and charts with several traces (2b). Phase 3b adds panes, so tabs can be viewed side by side.

## What Changes

- **A tab per study.** The workspace gets a tab strip with one tab for every study in the loaded config. A tab shows its study's name and type and its run status (running, ok, error). Tabs are never closed: a study that hasn't run has an empty tab. Adding a study adds its tab at the end of the strip; renaming a study renames its tab.
- **Each tab has its own layout.** A tab holds its study's tiles in a split tree of areas, capped at 3 × 3, with dividers, tile dragging and a bottom-right area, all as the workspace has today. Tiles and traces are dragged only within their tab.
- **Adding tiles.** The tab strip holds a **+ Add tile…** for the active tab, listing only that study's values tile (for an `op` study) or the probes no tile shows (for a `tran` study). It replaces the workspace-wide one. An empty tab says the study hasn't run and offers a button to run it.
- **Linked with the study list.** Selecting a study in the list activates its tab, and activating a tab selects its study in the list.
- **Running brings the tab forward.** Running one study activates its tab. Running several (Run selected, Run all) activates the first study's tab when the batch starts; tabs don't switch again during the batch. A run adds its tiles to its study's tab.
- **Reordering tabs.** The user can drag a tab along the strip to reorder tabs, independently of the study list's order.
- **Deleting a study removes its tab**, with its tiles. **BREAKING** (UI behaviour): tiles no longer stay behind marked "not in the config"; the existing delete confirmation is the chance to reconsider.
- **X-groups belong to one study.** A tile can join only x-groups of its own study.
- **Switching tabs keeps state.** Each tab keeps its time ranges, value-axis zoom, cursors and plots while another tab is shown.
- **Saved layouts.** The layout saves the tab order, the active tab and each tab's split tree. A layout saved with one shared split tree (version 2) loads as one tab per study, each study's tiles keeping their arrangement.

### Out of scope

- Panes (phase 3b): splitting the workspace into up to 3 × 3 panes, each with its own tab strip, and dragging tabs between panes and onto pane edges. The saved layout format is designed so that 3b only adds to it.
- Closing or hiding tabs.
- Keyboard shortcuts for switching or reordering tabs.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: the workspace is organised in study tabs, each with its own split areas; tiles, the add-tile action, x-groups, tile dragging, the tile lifecycle and saved layouts change to work per tab, and the study list and runs activate tabs.

## Impact

- **Browser:**
  - `src/kicadspice/web/static/workspace.js`: the layout model (version 3, one tree per study, tab order and active tab), migration from version 2, the tab strip, tab dragging, per-tab add-tile, x-groups per study, and keeping inactive tabs' state;
  - `src/kicadspice/web/static/app.js`: linking the selected study and the active tab, activating a tab on run, and removing a deleted study's tab;
  - `src/kicadspice/web/static/app.css`: the tab strip.
- **Server:** none.
- **Docs:** `docs/usage.md` (the workspace section).
