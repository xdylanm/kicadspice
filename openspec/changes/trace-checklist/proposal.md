## Why

A waveform tile can add traces from its side bar, but removing one takes either the × on its legend chip or, in a family view where the chips are replaced by the family legend, a `Remove` section inside the role bar's probe menu. Neither shows at a glance which of the study's probes the tile holds, and the family-view route is hidden in a menu whose job is choosing the plotted probe. One place to see and change a tile's traces, usable in every view, would replace both.

This change follows `sweep-xy-plots` and assumes its requirements are in the main spec.

## What Changes

- The side bar's **Add trace** button becomes **Traces**: a checklist menu of the study's probes.
  - A filter field at the top narrows the list as the user types.
  - The tile's traces come first, checked, in trace order; then a separator; then the study's other probes, unchecked, voltages then currents in the study's order.
  - Clicking an entry adds or removes that trace, and the menu stays open. The last trace's entry is disabled.
  - The checklist sets which traces the tile holds; showing and hiding a trace stays on its legend chip.
  - An AC tile lists only probes of its traces' kind, as Add trace does now.
- An **expand** button in the menu's header turns the menu into a **traces panel** docked inside the tile, between the side bar and the plot, with the same filter and list. The plot narrows to make room; on a tile too narrow for that, the panel is drawn over the plot. The panel's close button closes it; it does not go back to a floating menu. Whether the panel is open is saved with the tile's layout.
- **Family view:** checking a trace while the family is an axis sets the family to `none` first, as Add trace does now. Unchecking never changes the family; removing the selected trace selects the next one, as the chip's × does.
- The role bar's probe menu loses its `Remove` section and only chooses which trace the family plots.
- When Traces is folded into the side bar's overflow menu, its entry is **Traces…** and opens the traces panel.
- The legend chip's × is unchanged, including closing the tile when it removes the last trace.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "Chart traces" (Add trace becomes the Traces checklist and panel), "Tile side bar and layout" (Traces control, overflow entry, panel in the tile's layout), "Material Symbols icons for icon-only controls" (Traces and panel icons), "Workspace layout persistence" (panel open state), "Sweep role bar" (probe menu without `Remove`), "Family view" (checking and unchecking traces in a family view), and "Op sweep plot tiles" (wording of how traces are added).

## Impact

- `src/kicadspice/web/static/workspace.js`: a checklist menu (filter, stay-open toggling) built from the existing `Menu`, the traces panel in the waveform tile body, the side bar and overflow wiring, the `SweepRoleBar` probe menu, and reading/writing the panel flag in the stored tile.
- `src/kicadspice/web/static/app.css`: menu filter and header, panel layout and its narrow-tile overlay.
- `src/kicadspice/web/static/icons.js`: reuses `vital_signs`, `left_panel_open` and `close`, which are already bundled; no new icon paths.
- `tests/`: web UI tests for the choice list, toggling rules and stored layout.
- `docs/usage.md`: the side bar and family-view sections.
- No server or API change.
