## 1. Layout model (workspace.js)

- [x] 1.1 Define the version 2 tree (design D1):
  - split nodes `{type: "split", dir, children, sizes}` and area nodes `{type: "area", id, tiles, sizes}`;
  - `normalise(root)`, which removes empty areas, replaces a split that has one child with that child, and merges a split into a parent with the same `dir` (scaling weights);
  - `allTiles(root)`, `areaOf(root, tileId)` and `bottomRight(root)`.

  Verify in the browser console, by importing the module, that normalising a hand-built tree with an empty area, a single-child split and a nested split in the same direction gives the expected flat tree.
- [x] 1.2 Add `across(node)` and `down(node)` (D2) and `withinCap(root)`. Verify in the console that a 3-across row passes, a 4-across row fails, and `row[area, column[area, row[area, area]]]` counts 3 across.
- [x] 1.3 Change `loadLayout` to accept version 2 (validating every node) and to convert version 1 into a single area (Migration Plan). Unreadable data still gives an empty layout. Verify in the console that a stored version 1 layout with two tiles loads as one area with those tiles and sizes, and that a malformed version 2 tree loads as empty.
- [x] 1.4 Rework `addTile`, `addWaveformTiles`, `findTile`, `hasWaveformTiles`, `findWaveformTile`, `moveTile`, `closeTile` and resizing to work on the tree:
  - new tiles go to `bottomRight`, or a new single area when the workspace is empty;
  - move up and move down stay within an area;
  - close normalises, so an emptied area collapses.

  Verify in the browser that running studies still adds tiles, re-running updates them in place, and closing the last tile of an area removes it.

## 2. Rendering and resizing

- [x] 2.1 Add a recursive `SplitView` component (D6). It renders split nodes as flex rows or columns with dividers, and areas as tile stacks, with the tile markup supplied by `Workspace` through a scoped slot. Add the split, area and divider styles to `app.css`. Verify in the browser that a single-area layout looks exactly as before, and that a hand-made two-column layout loaded from storage renders side by side.
- [x] 2.2 Generalise the divider drag to any weights array, either a split's children or an area's tiles, clamped to 120 px across and 80 px down (D5). Verify in the browser that dragging a column divider resizes both columns, that resizing the window keeps their proportions, and that tile dividers within an area still work.
- [x] 2.3 Make value-axis alignment per area (D7). Verify in the browser, with two columns of waveform tiles, that zooming one tile's value axis into a small range widens only that area's axes.

## 3. Dragging tiles

- [x] 3.1 Add `drag_indicator` (Material Symbols Outlined 24px, weight 400) to `ICONS` in `icons.js`, `vendor/VERSION.txt` and `SPEC_ICONS` in `tests/test_web.py`. Put the grip at the top of every tile's side bar, with a tooltip and an accessible name ("Move <tile>"). Keep it out of the overflow fold, like the status (update `BAR_*` sizing). Verify in the browser that the grip shows on waveform and values tiles and stays when the tile is short.
- [x] 3.2 Build the candidate list (D3): insertion points, the left and right edges of each area, the left and right workspace edges, and the top and bottom workspace edges while the root is a `row`. Simulate each on a clone, normalise, and keep those that are within the cap, change the layout, and aren't duplicates. Verify in the console:
  - a single area with three tiles offers only insertions and the left and right edges;
  - three columns offer no side edges;
  - two columns offer the bottom workspace edge.
- [x] 3.3 Handle the pointer (D4):
  - a pending drag starts on the grip or on a blank part of the bar, but not on buttons or menus, and becomes real after 4 px;
  - capture the pointer, and set `touch-action: none` on the grip and bar;
  - hit-test the rectangles taken at drag start;
  - Escape, `pointercancel`, or a release with nothing highlighted cancels;
  - a release on a highlighted place applies its tree and saves.

  Verify in the browser that clicking Fit doesn't start a drag, a drag from blank bar space does, and Escape leaves the layout unchanged.
- [x] 3.4 Draw the feedback (D4):
  - an overlay showing where a new area would go;
  - a 40 px placeholder in the stack for insertion points, animated unless the system asks for reduced motion;
  - a `moving` class on the dragged tile;
  - a ghost label that follows the pointer.

  Verify in the browser:
  - dragging over an area boundary between two tiles opens a gap there;
  - dragging to the right edge of a single area shows the right half highlighted;
  - with three columns, side edges highlight nothing.
- [x] 3.5 Verify in the browser the "Dragging a tile" scenarios that change the layout: Split a single area, Add a third column, Spanning bottom row, Split one area, Insert between tiles, Insert above the first tile, and Moved tile keeps its state (same x-group, zoom and X cursors after the move). Then reload and confirm that each resulting layout is restored (Split layout restored).

## 4. Docs and regression

- [x] 4.1 Update the workspace section of `docs/usage.md`: areas and splits, dragging by the grip or blank bar space, the drop places, the 3 × 3 cap, where new tiles go, and resizing splits. Verify by reading the section against the spec's "Split areas" and "Dragging a tile" requirements.
- [x] 4.2 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice .venv/bin/pytest -q --no-header --tb=short -rfE --disable-warnings`) and `openspec validate split-tile-layout --strict`, and verify both pass.
- [x] 4.3 In the browser, in light and dark themes, check every scenario in the change's `specs/web-ui/spec.md`, including the single-column migration from a stored version 1 layout. Record any that fail before archiving.
