## Context

See proposal.md for why. The workspace (`workspace.js`) stores its layout as `{version: 1, root: {type: "column", children: [tile, ...], sizes: [weight, ...]}}` in browser storage, keyed by project. `sizes` are flex weights. Helpers (`addTile`, `closeTile`, `moveTile`, `resizeTiles`) work on `root.children` directly, and the template renders one flex column of tiles with a divider before every tile but the first. Per-tile state that is not saved (x-group views, Y cursors, fits, notices, value-axis needs) lives in the `Workspace` component, keyed by tile id or x-group, not in the plot components.

The UI is Vue 3 with no build step, so any recursive rendering has to be a plain component that refers to itself by name.

## Goals / Non-Goals

**Goals:**
- One tree model that phase 3 (panes of study tabs) can reuse with a different leaf.
- Decide which drops to offer from the result of each drop, not from rules written for each case.

**Non-Goals:**
- Keeping a tile's plot instance alive across a move. A moved waveform tile may rebuild its plot and fetch its data again.
- HTML5 drag and drop.

## Decisions

### D1. Layout v2: a normalised split tree

```
layout = { version: 2, root: node }
node   = { type: "split", dir: "row" | "column", children: [node, ...], sizes: [weight, ...] }
       | { type: "area", id, tiles: [tile, ...], sizes: [weight, ...] }
```

`row` puts its children side by side and `column` stacks them. Every edit ends with `normalise(root)`, which:
- removes empty areas;
- replaces a split that has one child with that child;
- merges a split into its parent when both have the same `dir`, scaling the child's weights to fit its own slot.

So the tree always alternates direction, and has no empty areas and no splits with a single child. That keeps the cap and drop logic small, and makes two layouts that look the same serialise the same way. Area ids are generated like tile ids and serve as Vue keys.

*Alternative:* keep areas as columns in a fixed grid. Rejected in exploration: a tree is what drag-to-split produces, and it resizes and collapses more naturally.

### D2. Span counting for the 3 × 3 cap

```
across(area) = 1                      down(area) = 1
across(row)  = sum of children        down(row)  = max of children
across(col)  = max of children        down(col)  = sum of children
```

A layout is allowed when `across(root) <= 3` and `down(root) <= 3`. Because the tree is normalised, this is the same as the spec's rule about lines crossing areas.

### D3. Drops are simulated, then filtered

At the start of a drag, the workspace lists every candidate place. Each candidate is applied to a clone of the tree, which is normalised and checked. The candidates are:
- the four workspace edges;
- the left and right edges of each area;
- each insertion index in each area.

A candidate is kept only if:
1. its result is within the cap;
2. its result differs from the current layout (comparing the serialised trees);
3. no candidate already kept gives the same result.

Candidates are checked in this order: insertion points, area edges, workspace edges. So when an area edge and a workspace edge give the same layout (a single area's right edge is the workspace's right edge), the area edge wins. The workspace top and bottom edges are only listed while the root is a `row`, and area top and bottom edges are never listed, as the spec says.

This turns "would do nothing" and "would give the same layout" into one comparison, instead of a list of special cases. A workspace has at most 9 areas with a handful of tiles each, so simulating a few dozen candidates at the start of a drag costs nothing.

### D4. Drag interaction with pointer events

- `pointerdown` on the side bar starts a pending drag unless the target is inside a `button` or a `Menu`. The drag becomes real after the pointer moves 4 px, so a click on blank space does nothing. The bar and grip use `touch-action: none` and pointer capture, so touch works the same way.
- On each move, the pointer is hit-tested against rectangles taken at drag start (with `getBoundingClientRect`):
  - workspace edge bands, 24 px wide;
  - area left and right bands, a quarter of the area's width, at most 80 px;
  - the inside of each area.

  Inside an area, the insertion index is the tile boundary nearest the pointer's y. If the place under the pointer was filtered out (D3), nothing is highlighted.
- The highlight is an absolutely positioned overlay in the workspace, showing where the new area would appear (for example, the right third of the workspace for a new third column). For an insertion point, a placeholder element with a fixed height (40 px) is put into that area's stack, so the tiles visibly make room. Its appearance is animated unless the system asks for reduced motion.
- The dragged tile gets a `moving` class (dimmed), and a small ghost with the tile's label follows the pointer.
- Escape, `pointercancel`, or releasing where nothing is highlighted cancels the drag. Releasing on a highlighted place applies that place's simulated tree as the new layout, then saves it.

*Alternative:* HTML5 drag and drop. Rejected because it gives little control over the drag image, needs workarounds to show the placeholder, and doesn't support touch.

### D5. Sizes

Tiles within an area and children within a split both use flex weights, as now. When a drop adds a child to a split, the new child's weight is the mean of its siblings' weights, which gives it an equal share while the others keep their proportions. When a drop splits an area, the two parts start at 1:1. When a tile is inserted into an area, it gets the mean weight of that area's tiles, as `addTile` does now.

Dividers reuse the current resize logic, applied to whichever weights array the divider sits in. They clamp so that no part shrinks below 120 px across or 80 px down.

### D6. Rendering

The new `SplitView` component renders a node:
- for a split: a flex container in its direction, with a divider between its children and a recursive `SplitView` for each child;
- for an area: its stack of tiles and dividers, as the template does today.

The tile markup moves into a scoped slot provided by `Workspace`, so the tile code stays in one place and areas don't need to know about tile kinds.

### D7. Value-axis alignment per area

`axisNeeds` stays keyed by tile id. The single computed `axisWidth` becomes `axisWidthOf(areaId)`, the largest need among that area's waveform tiles.

### D8. Bottom-right area and adding tiles

`bottomRight(root)` follows the last child at every level. `addTile` and `addWaveformTiles` append to that area. On an empty workspace, the root becomes a single new area. Lookups such as `findTile`, `hasWaveformTiles` and `findWaveformTile` go through an `allTiles(root)` walk instead of `root.children`.

### D9. Move up, move down and close

These act on the tile's own area. `moveTile` takes the area and an index. `closeTile` removes the tile, then normalises, so an emptied area collapses (spec: "Empty area removed").

## Risks / Trade-offs

- **A moved waveform tile remounts.** Vue re-creates the plot when the tile changes parent. → Its view, cursors and Y cursors are kept by tile id and x-group, so it redraws the same view after one data fetch. The spec scenario "Moved tile keeps its state" checks this.
- **Small areas at 3 × 3.** → The minimum sizes from D5 apply, and side bar controls fold into the `…` menu as they already do.
- **Narrow edge bands are hard to hit.** → The bands have fixed minimums, and the highlight shows the outcome before release.
- **Saved layouts lost on a bug.** → `loadLayout` keeps its rule of falling back to an empty workspace when the stored data can't be read. The v1 migration is a pure function with a browser check.

## Migration Plan

`loadLayout` accepts version 1 and converts it to `{version: 2, root: {type: "area", id, tiles: children, sizes}}`. It's saved as version 2 at the next change, after which old versions of the app treat the layout as unreadable and start empty. That's acceptable, since the layout lives only in browser storage. There is no server change and nothing to roll back beyond the code.
