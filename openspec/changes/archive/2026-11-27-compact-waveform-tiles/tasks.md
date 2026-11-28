## 1. Icons

- [x] 1.1 Add `fit_screen`, `width`, `height` and `download` (Material Symbols Outlined 24px, weight 400) paths to `ICONS` in `src/kicadspice/web/static/icons.js`, and append their names to the Material Symbols line in `vendor/VERSION.txt`. Verify each renders in the browser at the control's text size.

## 2. Cursor drawing and hit-testing (plot.js)

- [x] 2.1 In `drawOverlay`:
  - Replace the X and Y handle tabs with text labels beside each line, in the cursor's colour on a small tinted background.
  - Put X labels near the bottom of the plotting area, right of the line, flipping left near the right edge.
  - Put Y labels near the right end, above the line, flipping below near the top.
  - Keep each label's rectangle (CSS px) in the plot closure.

  Verify in the browser that no tabs are drawn on the top or right edges and that each label flips at its edge.
- [x] 2.2 Add `hot` to the overlay (and `NO_OVERLAY`). Draw every cursor dimmed (about 55% alpha, 1 device px) and the `hot` one at full alpha, 2 px. Skip the crosshair lines while `hot` is set. Verify in the browser that only the hovered cursor is bright and that the crosshair disappears over a cursor.
- [x] 2.3 Replace `handleAt` with `cursorAt(p)`:
  - It finds the nearest shown cursor within `GRAB_PX` of its line along the full plotting area, or 8 px when `(pointer: coarse)` matches.
  - A press on a label's rectangle counts as distance 0.
  - On a tie, X beats Y, and between two cursors on the same axis the one dragged most recently wins.

  Verify in the browser:
  - Grabbing halfway up the X1 line moves it.
  - Grabbing the `Y1` label moves Y1.
  - Pressing well away from any cursor pans.
  - After dragging X1 onto X2, the shared line grabs X1.
- [x] 2.4 Add an `onHot(name | null)` handler, fired from pointermove and pointerleave. Keep `hot` pinned to the dragged cursor until release, and set the resize mouse pointer from it. In `toPng`, pass `hot: null` and `hover: null`. Verify that an exported PNG shows the cursors dimmed and labelled, with no highlight.

## 3. Tile layout (workspace.js, app.css)

- [x] 3.1 Add a small `Menu` popover component:
  - a trigger button with `aria-haspopup` and `aria-expanded`, and a `role="menu"` list
  - arrow-key movement, and Escape or an outside click to close
  - opens upward when it would overflow the workspace

  Verify by keyboard alone that a menu opens, moves, picks an item and closes.
- [x] 3.2 Replace the waveform tile's `header.tile-head` with a left `nav.tile-bar` holding, in order:
  - status
  - X-group badge (a `Menu`: existing groups plus **New group**)
  - Fit (`fit_screen`)
  - X-cursor toggle (`width`) and Y-cursor toggle (`height`), both with `aria-pressed`
  - export (a `Menu` triggered by `download`, with the same choices as now)
  - move up, move down, close

  Every icon button needs a tooltip and an accessible name. Keep the values tile header unchanged. Verify in the browser that every control works as it did from the header, and that the values tile looks unchanged.
- [x] 3.3 Replace `.hover-tag` with a plot label over the top-left of the plotting area:
  - It's offset by the value-axis width from uPlot's `bbox`.
  - It has a translucent background and `pointer-events: none`.
  - It shows the study's name and type and the probe, then `<time>, <value>` while the group has a hover time.

  Verify in the browser:
  - The label shows `Step · tran · /out`, and `400µs, 1.25V` appears while hovering.
  - A drag started on the label pans the plot.
- [x] 3.4 Store the hovered cursor in the X-group's view from `onHot`, and pass it to each tile's overlay. Then no tile in the group draws crosshair lines while a cursor is hovered, and labels keep the time and value. Verify with two tiles in one group that hovering X1 in one hides the crosshair in both.
- [x] 3.5 Restyle `.readout`: 11px, `padding: 1px 6px`, `gap: 10px`, one line with `overflow-x: auto`. Keep the notice on its own line above it. Verify in the browser:
  - With no cursors, the plot fills the space.
  - With X and Y cursors on a narrow tile, the readout stays one line and scrolls sideways.
  - Dismissing an export notice gives the space back.

## 5. Hands-on review fixes

- [x] 5.1 Give each readout time and value a fixed width (monospace `ch`), so entries do not shift as values change. Verify in the browser that the readout fields keep the same widths while X1 is dragged.
- [x] 5.2 Size each plot's value axis to its longest tick label, with a 40px minimum, and draw every waveform tile's axis at the widest width any tile needs. Keep the plot label aligned with the plotting area, and refetch data when the plotting width changes. Verify in the browser that zooming one tile's value axis into a small range (`5.19692V` labels) widens both tiles' axes to match, and that Fit narrows them back.
- [x] 5.3 Fold side bar controls that do not fit into a `more_horiz` overflow menu (vendored like the other icons), listing them in bar order with check states, disabled states and the group and export choices inline. Verify in the browser that shrinking a tile folds controls from the bottom, the menu's X cursors item toggles the cursors and shows its state, and growing the tile brings them back.
- [x] 5.4 Replace the values tile's header row with the same side bar (status, move up, move down, close) and a title above its table. Verify in the browser that an `op` tile shows the bar and the title `DC analysis op`.

## 4. Docs and regression

- [x] 4.1 Update `docs/usage.md` items 8–9 and the "Cursors and measurements" and export paragraphs:
  - tile controls are in the left side bar
  - the probe and hover value are in the plot label
  - cursors are dragged by their line or label
  - the navigation table row for dragging a cursor

  Verify by grepping `docs/usage.md` for "header" and "handle" that no outdated waveform-tile wording remains.
- [x] 4.2 Run the full pytest suite (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`) and verify it passes.
- [x] 4.3 In the browser, in light and dark themes, check every scenario in the change's `specs/web-ui/spec.md` that concerns waveform tiles, the values tile and PNG export. Record any that fail before archiving.
