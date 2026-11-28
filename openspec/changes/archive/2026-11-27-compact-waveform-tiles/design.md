## Context

A waveform tile ([workspace.js](../../../src/kicadspice/web/static/workspace.js)) is currently a column of four parts:

- `header.tile-head`: status, label, X-group `<select>`, Fit, X1|2, Y1|2, Export `<select>`, move up, move down, close.
- The uPlot plot: time axis `size: 36` below it, value axis `size: 64` to its left.
- `.readout`: a strip with 3px padding and 12px monospace text.
- An optional `.notice`.

The hover tag is already an absolutely positioned `div` over the plot. [plot.js](../../../src/kicadspice/web/static/plot.js) draws the crosshair and cursors on the uPlot canvas in a `draw` hook (`drawOverlay`). X handles are 22x14px tabs on the top edge of the plotting area, and Y handles sit on its right edge. `handleAt` hit-tests only those tabs. PNG export (`renderPng`) re-runs `plotOptions` off-screen with the same `drawOverlay`, so anything drawn there is exported as well.

The motivation is in proposal.md, and the requirements are in `specs/web-ui/spec.md`.

## Goals / Non-Goals

**Goals:**
- A tile layout that the later changes for columns, multi-trace charts and tabs can keep. The plot label becomes the place for a legend, and the side bar for per-chart controls.
- Cursor hit-testing and drawing that can grow to more cursors or series without being rewritten.

**Non-Goals:**
- A shared time axis across stacked tiles. Each plot keeps its own tick labels.
- A readout overlaid on the plot, or a readout the user can move. That may come later, once there are multi-trace charts.
- Any change to values tiles, the saved layout format, or server APIs.

## Decisions

### D1: The side bar is a DOM flex column; the plot label is a DOM overlay

The tile becomes `article.tile.wave` with two children:

- `nav.tile-bar`: a fixed ~26px column.
- `.tile-body.wave`: a flex column of the plot, an optional notice and the readout.

The plot label replaces `.hover-tag` as one positioned `div`. Its left offset comes from uPlot's `bbox.left` (the value-axis width), so it sits inside the plotting area rather than over the tick labels. It has `pointer-events: none`, so pan, zoom and cursor drag pass through to `u.over`.

*Alternative:* draw the label on the canvas. That would put it in the PNG for free, but the PNG already has its own title line, so a canvas label would show the study and probe twice. Text in the DOM is also selectable and inherits the theme's typography.

### D2: The X-group badge and the export menu are one small popover component

Both `<select>`s become a button that opens a list anchored to the side bar. The two menus share one `Menu` component: a button with `aria-haspopup` and `aria-expanded`, a list with `role="menu"`, arrow keys to move, and Escape or a click outside to close. It is placed with `position: absolute` and flips upward when it would overflow the bottom of the workspace.

*Alternative:* keep native `<select>`s styled as narrow badges. That's less code, but a `<select>` can't show an icon-only trigger for export, and its width follows its options.

### D3: Cursors are drawn as lines with labels, and hit-tested by distance to the line

`drawOverlay` takes one extra field in the overlay, `hot` (`"x1" | "x2" | "y1" | "y2" | null`):

- Every cursor is drawn at about 55% alpha and 1 device px wide.
- The `hot` cursor is drawn at full alpha and 2 px wide.
- Each label is drawn in the cursor's colour on a small tinted background beside its line:
  - X labels sit a few px above the bottom of the plotting area, to the right of the line, flipping left when `p + labelWidth > right`.
  - Y labels sit near the right end of the plotting area, above the line, flipping below when `p - labelHeight < top`.

`handleAt` becomes `cursorAt(p)`:

- It measures the distance to each shown cursor's line. The reach is `GRAB_PX` (4 CSS px), or 8 px when `matchMedia("(pointer: coarse)")` matches.
- The label's rectangle counts as distance 0.
- The nearest cursor wins. On a tie, X beats Y. Between two cursors of the same axis, the one dragged most recently wins.

The label rectangles from the last draw are kept in the plot closure, so hit-testing matches what is on screen. `pointermove` sets `hot`, and with it the resize mouse pointer. `pointerleave` clears it. While a drag is in progress, `hot` stays pinned to the dragged cursor.

*Alternative:* DOM elements per cursor line. They'd give hover states through CSS, but they would duplicate the canvas positions on every redraw, and they wouldn't appear in the PNG.

### D4: The crosshair is suppressed while a cursor is hot

The overlay's `hover` line drawing is skipped when `hot` is set. The plot reports `hot` to its owner through a new `onHot(name | null)` handler. The workspace stores it in the X-group's view, so every tile in the group hides its crosshair. The hover time and value still reach the label, as the spec requires.

### D5: The PNG draws cursors dimmed

`toPng` passes `{ ...overlay, hover: null, hot: null }`. The PNG then shows cursors dimmed and labelled, matching the spec.

### D6: Readout compaction is CSS only

The readout keeps the same `readout` computed items:

- `font-size: 11px`, `padding: 1px 6px`, `gap: 10px`.
- A single line with `overflow-x: auto`.
- Label colours from the cursor tokens, as now.

The readout still renders only when `readout.length > 0`, so it already takes no space without cursors. No logic for choosing readout fields is added. Multi-trace charts will need it, and that belongs to their change.

### D7: The new icons are vendored as paths, the same way as before

`fit_screen`, `width`, `height` and `download` are added to `ICONS` in [icons.js](../../../src/kicadspice/web/static/icons.js), and their names are appended to `vendor/VERSION.txt`.

## Risks / Trade-offs

- **[Risk] A line-grab zone near the trace makes panning harder in a crowded plot.** → The reach is only 4px. Ctrl-drag box zoom and the wheel are unaffected. If it still gets in the way, the next step is to grab only on the label, which is one hit-test change.
- **[Risk] The probe label hides the top-left of the trace.** → Its background is translucent, its text 11–12px, and it holds at most two short fields. Once tabs exist, it shrinks further when the study name moves to the tab.
- **[Risk] The side bar takes ~26px of width from every tile.** → It trades the ~26px header row's height for about the same width, and width is the more plentiful dimension for stacked tiles. Later column layouts will need a narrow mode, for example one where the bar collapses into an overflow menu.
- **[Trade-off] Moving controls out of the header changes their tab order.** → The side bar order (status, group, Fit, X, Y, export, move, close) keeps the old left-to-right order.

## Migration Plan

Front end only, with no change to the saved layout. A rollback is a revert of the static files.
