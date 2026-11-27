## Why

A waveform tile spends about 85px of a typical 150px tile on chrome: a header row, the time axis and the readout strip. Stacked tiles run out of height long before width, so most of a tile's area goes to controls and labels instead of the trace. Moving the controls to a slim bar on the left edge and laying the labels over the plot gives the trace most of the tile. Cursors are hard to grab by their small tabs on the top and right edges. Making the whole line grabbable, with a label beside it, fixes that and frees the top edge for the probe label.

This is the first of three workspace refinements. Later changes add columns and charts with several traces, then tabs per study with split panes. This change only changes how a single waveform tile looks and works.

## What Changes

- **Header row removed from waveform tiles.** A slim vertical bar on the tile's left edge holds:
  - run status
  - X-group badge
  - Fit
  - X-cursor and Y-cursor toggles
  - export
  - move up, move down and close

  Fit, the cursor toggles and export become icon buttons. The X-group and export dropdowns become a badge and a menu opened from the bar. Values tiles get the same side bar (status, move up, move down, close), with the study's name and type as a title above the table. When a tile is too short for its controls, those that don't fit fold into a "…" overflow menu.
- **Probe label laid over the plot,** in its top-left corner. It shows the study name and type and the probe, then the hover time and value (`/out  400µs, 1.25V`). The separate hover tag goes away. The study name stays in the label until a later change moves it to a tab.
- **Cursors grabbed by the line.** X1, X2, Y1 and Y2 are each grabbed anywhere along the line or by their label. The label sits beside the line: X labels near the bottom of the plot, Y labels near its right end. The tabs on the top and right edges go away. Cursor lines are drawn dimmed, and the one under the pointer is highlighted. While the pointer is over a cursor, the crosshair lines are not drawn.
- **Compact readout.** It stays one line along the bottom of the tile, with less padding and smaller type. It scrolls sideways when it doesn't fit.
- **Time axis labels unchanged.** Every plot keeps its own time axis labels.
- **New icons vendored:** `fit_screen`, `width`, `height`, `download`, `more_horiz`.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `web-ui`:
  - "Workspace tiles" names the study in a values tile's title or a waveform tile's label instead of a header.
  - "Waveform tile" replaces the header with the side bar and plot label.
  - "X-groups" moves the group badge into the side bar.
  - "Plot navigation" adds grabbing a cursor by its line or label.
  - "Hover crosshair" moves the hover label into the probe label, and hides the crosshair lines over a cursor.
  - "X cursors" and "Y cursors" add line-grab handles, labels beside the line, and the dim and highlight states.
  - "Waveform export" moves the export menu into the side bar.
  - "Material Symbols icons for icon-only controls" adds the side bar icons, and Fit becomes an icon.
  - A new "Tile side bar and layout" requirement covers the side bar of both tile kinds, the overflow menu, the plot label, the value-axis width and the compact readout.
  - A new "Cursor lines" requirement covers grabbing a cursor by its line or label, the dim and highlight states, and which cursor wins when two are close.

## Impact

- `src/kicadspice/web/static/workspace.js`: the tile template and the plot label.
- `src/kicadspice/web/static/plot.js`: drawing the cursors and finding which one is under the pointer.
- `src/kicadspice/web/static/app.css`: tile layout and readout.
- `src/kicadspice/web/static/icons.js` and `vendor/VERSION.txt`: the new icons.
- Front end only; no server, API, CLI or saved-layout format changes.
- `docs/usage.md`: the description of the tile controls and the cursors.
