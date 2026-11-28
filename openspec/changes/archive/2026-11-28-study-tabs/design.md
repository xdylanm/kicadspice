## Context

See proposal.md for why.

**Layout model.** `workspace.js` holds `layout = { version: 2, root }`, one split tree of areas holding every study's tiles, with plain functions for editing it (`normalise`, the drop candidates and the cap check from 2a, `addWaveformTiles`, `bottomRight`, …). x-group views (`views[group]`: time range, X cursors, hover) and Y cursors are kept in the Workspace component, keyed by group id and tile id; each `WaveformPlot` keeps its own value-axis zoom.

**App.** `app.js` owns the config, `selectedId`, run statuses and results, and runs studies in order. The Workspace receives the config, statuses and results as props, and the layout is saved to browser storage under the project root and path.

## Goals / Non-Goals

**Goals:**
- Reuse the 2a split tree, drop candidates and cap unchanged, applied to one tab's tree at a time.
- A layout format that phase 3b (panes) only extends.

**Non-Goals:**
- Panes, tab drags between panes, closing tabs (see proposal).

## Decisions

### D1. Layout version 3

```
layout = { version: 3,
           panes: { type: "pane", id, tabs: [studyId, ...], active: studyId | null },
           trees: { [studyId]: node | null } }
node   = (as in version 2: split | area)
```

- `panes` is a single pane in 3a. In 3b it becomes a split tree whose leaves are panes, so the tab order and active tab are already stored per pane.
- `trees` holds each study's split tree, keyed by study id, apart from where its tab sits, so moving a tab between panes in 3b does not touch its tiles.
- The active study is the pane's `active`.

The existing tree functions take a tree root instead of a layout; the Workspace applies them to `trees[activeTab]`. Tile ids stay unique across the whole layout.

*Alternative:* nest each tab's tree inside its tab entry. Rejected because 3b moves tabs between panes, and keeping trees in a separate map makes that a change to two `tabs` lists only.

### D2. Reconciling tabs with the config

One function, `syncTabs(layout, studies)`, runs on load and whenever the config's list of study ids changes:
- a study with no tab is appended to the pane's `tabs`, with `trees[id] = null`;
- a tab whose study is gone is removed from `tabs` and its tree deleted;
- a stale `active` falls back to the tab at the same index, else the last.

This gives the spec's behaviours from one place: adding a study, deleting it (the confirmation already happens before the config changes), reloading or overwriting the config, and studies added outside the UI. Since every tile is in its own study's tab, the old "study not in the config" state of a tile goes away.

### D3. Migrating version 2

For each study in config order, take the version 2 tree, keep only that study's tiles, and `normalise` it: empty areas disappear and single-child splits collapse, so the study keeps the arrangement it had. x-groups that span studies are split: the first study keeps the group id, and each other study's tiles in it get a new id. The tab order is the config order, and the active tab is the selected study (the app selects the first study on open). Version 1 layouts become version 2 first, as now.

### D4. Tab strip and active tab

The tab strip replaces the workspace header. On its right it holds **+ Add tile…**, whose choices come from the active tab's study only. Each tab is a button showing the name, type and `STATUS_ICON[status]`. The strip is `overflow-x: auto`, and activating a tab calls `scrollIntoView({ inline: "nearest" })`.

**Linking both ways:**
- The Workspace takes a `selected` prop (app's `selectedId`) and emits `activate(studyId)`.
- A change of `selected` sets the pane's `active`; activating a tab emits `activate`, and the app sets `selectedId`.
- One source of truth is enough, since the app already treats `selectedId` as the selection: the pane's `active` follows `selectedId` and is saved with the layout. On open, the app selects the saved active study when it is still in the config, else the first study.

**Run focus.** `runStudies(list)` sets `selectedId` to `list[0].id` before the first request and does not touch it afterwards. That covers single runs, Run selected and Run all, through the same link.

### D5. Keeping inactive tabs alive

All tabs' tiles stay mounted, and inactive tabs are hidden with `display: none` (`v-show`). Every piece of per-tab state survives without being lifted out of the components:
- a `WaveformPlot`'s value-axis zoom and its fetched data;
- the x-group views and Y cursors, which live in the Workspace already.

A hidden plot has zero size:
- its `ResizeObserver` already ignores zero sizes;
- `schedule()` and `load()` skip while the tile's tab is hidden, so hidden tabs don't fetch;
- on showing a tab, its plots get a resize and a fetch if their range or run changed while hidden. A `pending` flag on each plot records that.

*Alternative:* unmount inactive tabs and lift value-axis zoom into the Workspace. Rejected because it needs more state plumbing for no benefit at this scale. The cost is that runs update hidden tiles' props, which is cheap since hidden plots don't fetch.

### D6. x-groups per study

Group ids stay globally unique, and a group's tiles all belong to one study (D3 and the add paths guarantee it). Group labels (`X1`, `X2`, …) are numbered within each tab from that tab's tiles. The badge menu lists only the groups in the tile's tab.

### D7. Tile drags stay in the tab

The 2a drag code computes candidates from the active tab's tree and that tab's DOM rectangles only. The tab strip is outside the tab body, so no candidate covers it, and releasing there cancels as any untargeted release does. Trace drags (2b) already target only tiles of the same study, which now means tiles in the same tab.

### D8. Reordering tabs

Tab reordering uses the same pointer pattern as tile and trace drags:
- a pending drag on `pointerdown`, real after 4 px, with pointer capture and Escape to cancel;
- a press released without moving activates the tab;
- while dragging, an insertion bar between tabs follows the pointer's x against the tabs' midpoints, taken at drag start;
- releasing over the strip moves the study id within `tabs`, and releasing elsewhere cancels.

The strip scrolls when the pointer nears its ends during a drag.

### D9. Empty and unrunnable tabs

A tab whose tree is `null` shows a centred message. For an `op` or `tran` study it adds a **Run** button that emits `run(studyId)`, which the app handles as a single run. For another type it says the study cannot be run from the UI.

## Risks / Trade-offs

- **Many mounted hidden plots.** Projects with many `tran` studies keep every uPlot alive. → Hidden plots don't fetch or draw. Unmounting can come later if memory becomes a problem.
- **Linking selection to tabs changes the config panel when the user just wants to look at another study's charts.** → This is the behaviour asked for. Unsaved edits are kept, since they live in the config, not in the panel.
- **Deleting a study discards its tab layout immediately,** although deletion is an unsaved edit: reverting the config brings the study back with an empty tab. → Accepted. The delete confirmation is the point to reconsider, as agreed.

## Migration Plan

Version 2 and version 1 layouts migrate on load (D3) and are saved back as version 3. An older app that reads a version 3 layout doesn't recognise it and starts with an empty workspace, which is acceptable for browser-only state.
