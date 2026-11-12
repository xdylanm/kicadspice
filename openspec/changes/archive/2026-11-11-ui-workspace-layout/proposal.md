## Why

Transient results need room to plot. Today a study's results render as a table at the bottom of the config panel, competing with the editors for space. Before transient waveforms can be shown, the UI needs a layout where results have their own area, and where results from several studies can sit side by side to be compared. This change builds that layout using the `op` results that already exist, so later waveform work only has to add a new tile type.

This is the first of four planned changes: `ui-workspace-layout` → `tran-study-editing` → `tran-waveform-plots` → `waveform-cursors-measurements`. The decisions behind the whole sequence are recorded in this change's `design.md`.

## What Changes

- Replace the two-pane layout (study list | selected study with results) with three panels, left to right: **study list**, **config**, **workspace**.
- The study list and config panels can each be collapsed to a narrow rail and expanded again, and both can be resized. Their widths and collapsed states are remembered per browser.
- The config panel becomes a narrow vertical column. The existing study, parameter and source editors are laid out to fit it without horizontal scrolling. Their behaviour does not change.
- **BREAKING (UI only):** the config panel no longer shows a Results section. `op` results are shown in the workspace as a **values tile** instead.
- The workspace holds tiles, stacked vertically, with resizable dividers between them. Tiles can be reordered and closed. Each tile refers to a study by id, not to the selection, so it stays visible while the user selects other studies.
- Running an `op` study that has no tile in the workspace adds a values tile for it. Re-running refreshes the existing tile in place. If a study is renamed, its tiles follow the new id; if it is deleted, its tiles show that the study was removed.
- The workspace layout is saved in browser storage, keyed by project root and project, and restored when the project is opened again. Result values are still not persisted, so restored tiles show "not run yet" until the study runs again.

Out of scope: running or plotting `tran` studies, editing `tran` studies, and any change to running studies or to their results. Those come in the three changes that follow this one.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`:
  - Adds requirements for the three-panel layout, collapsible panels, the tile workspace, values tiles, tile lifecycle and layout persistence.
  - Modifies "Results display": results move from the config panel into values tiles.

## Impact

- **Code:** `src/kicadspice/web/static/app.js` (new layout shell, workspace and tile components, values tile, layout persistence), `src/kicadspice/web/static/app.css` (three-panel layout, collapsed rails, narrow editors, tiles).
- **Server and API:** one read-only endpoint, `GET /api/info`, returning the resolved root, so browser-storage keys can include it. `POST /api/projects/run` is unchanged and keeps returning `op` results inline.
- **Dependencies:** none added. The workspace is plain Vue, with no docking library and no build step.
- **Tests:** `tests/test_web.py` gains a test for `GET /api/info`. The UI behaviour is verified manually, as for earlier UI changes.
- **Docs:** `docs/usage.md` UI section, to describe the new layout.
