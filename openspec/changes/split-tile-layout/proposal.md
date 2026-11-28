## Why

The workspace is a single column of full-width tiles. A study with several probes, or several studies side by side, leaves wide plots stacked into short strips. Splitting the workspace into areas, as VS Code does with its editor groups, lets the user lay out results in columns and rows that suit the comparison at hand. This is phase 2a of the waveform workspace refinement. Phase 2b adds charts with several traces. Phase 3 adds a tab per study, with panes that split the same way.

## What Changes

- **Split areas.** The workspace becomes a tree of splits. Each split arranges its children side by side or stacked, and each leaf is an **area**. An area holds a vertical stack of tiles (charts or values tables) and never arranges them sideways; placing tiles side by side always takes a new area.
- **3 × 3 cap.** No straight line across the workspace may cross more than 3 areas, either across or down.
- **Dragging a tile.** Each tile's side bar gets a grip (`drag_indicator`) at its top. A drag can start on the grip or on any blank part of the bar. While dragging, the workspace highlights where the tile can go:
  - **edge of the workspace:** a new column or row spanning the whole height or width;
  - **edge of an area:** split that area into two;
  - **inside an area:** the stack opens a gap between tiles, above the first, or below the last;
  - drops that would break the cap, or would do nothing (such as the bottom edge of the only area), are not offered.
- **Dividers.** Every split has dividers between its children that the user can drag to resize them, as the divider between tiles does now.
- **Empty areas.** When an area's last tile is moved out or closed, the area disappears and its neighbours take its space.
- **Where new tiles go.** A tile added by the add-tile action, or by running a study that has no tiles, goes at the end of the bottom-right area.
- **Value-axis alignment** applies within each area's stack, not across the whole workspace.
- **Move up and move down** still reorder tiles within their area. There is no keyboard way to move a tile between areas in this change.
- **Layout format.** The saved layout moves to version 2, which stores the split tree. A version 1 layout still loads, as a single area holding its tiles in order, with their heights.

### Out of scope

- Charts with several traces, dragging a trace between charts, and adding a trace from a menu (phase 2b).
- Tabs per study, and panes that split them (phase 3).
- A keyboard alternative for moving tiles between areas.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: the workspace becomes a tree of split areas with drag-and-drop placement, resizable splits and a 3 × 3 cap. Tiles gain a drag grip. New tiles go to the bottom-right area. Value axes line up within an area. The saved layout format moves to version 2, migrating version 1.

## Impact

- `src/kicadspice/web/static/workspace.js`:
  - the layout model and its helpers (`addTile`, `closeTile`, `moveTile`, resizing, loading and saving);
  - the workspace template, which renders the split tree recursively;
  - dragging tiles and drawing drop zones;
  - value-axis alignment for each area.
- `src/kicadspice/web/static/app.css`: split, area, divider, grip and drop-zone styles.
- `src/kicadspice/web/static/icons.js` and `vendor/VERSION.txt`: the `drag_indicator` icon; `tests/test_web.py` adds it to the expected icons.
- `docs/usage.md`: the workspace section.
- No server or API changes.
