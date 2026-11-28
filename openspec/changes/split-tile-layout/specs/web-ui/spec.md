## MODIFIED Requirements

### Requirement: Workspace tiles
The workspace SHALL hold zero or more tiles, arranged in areas (see "Split areas"). Within an area, tiles SHALL be stacked vertically, each spanning the area's width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down within its area, to move it elsewhere by dragging (see "Dragging a tile"), and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Tiles SHALL NOT depend on which study is selected: selecting a study in the list SHALL NOT add, remove, reorder or change any tile. The workspace SHALL offer an action to add a tile for a chosen study that has none; its choices SHALL name each study by its name and type, not its id, and a tile added this way SHALL be placed at the end of the bottom-right area. An empty workspace SHALL show a hint that running a study adds its results here.

#### Scenario: Selection does not change tiles
- **WHEN** the workspace shows tiles for studies `a` and `b` and the user selects study `c`
- **THEN** the config panel shows `c` and the workspace still shows the tiles for `a` and `b`, unchanged

#### Scenario: Tile header shows name and type
- **WHEN** the workspace has a tile for the `op` study with id `dc1` and name `Bias`
- **THEN** the tile's title shows `Bias` and `op`, and not `dc1`

#### Scenario: Waveform tile label shows name and type
- **WHEN** the workspace has a waveform tile for probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** the tile's plot label shows `Step`, `tran` and `/out`, and not `k7q2m9xd`, and the tile has no header row

#### Scenario: Close a tile
- **WHEN** the user closes the tile for study `a`
- **THEN** the tile is removed from the workspace, and study `a` and its last result are unchanged

#### Scenario: Reorder tiles
- **WHEN** an area shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`, in the same area

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles in an area
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** study `a` has run, its tile was closed, and the user adds a tile for `a`
- **THEN** the add-tile choice names `a` by its name and type, and a tile for `a` is shown at the end of the bottom-right area with its last result

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error) and, for a successful `op` study, a table of its probed voltages in volts and probed currents in amperes, under **Voltage** and **Current** sub-headings as described in "Results display"; for a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so. When an `op` study runs and the workspace has no tile for it, the UI SHALL add a values tile for that study at the end of the bottom-right area (see "Split areas"). When the workspace already has a tile for the study, running it SHALL update that tile in place, keeping its area, position and height.

#### Scenario: Run adds a tile
- **WHEN** the user runs study `op` and the workspace has no tile for it
- **THEN** a values tile for `op` is added at the end of the bottom-right area, showing its status and, on success, its probed values

#### Scenario: Currents shown with units
- **WHEN** study `op` probes voltage `/Vout` and current `R1` and succeeds with 2.5 V and 250 µA
- **THEN** its values tile shows `/Vout` with 2.5 V under **Voltage** and `I(R1)` with 250 µA under **Current**

#### Scenario: Re-run updates in place
- **WHEN** the workspace has a values tile for `op` second in its area and the user runs `op` again
- **THEN** the same tile shows the new values and is still second in that area, with the same height

#### Scenario: Run all adds tiles in order
- **WHEN** the user runs all studies, the config has `op` studies `a` and `b`, and the workspace has no tiles
- **THEN** values tiles for `a` and `b` are added in that order, at the end of the bottom-right area

### Requirement: Waveform tile
A waveform tile SHALL show one probe of one `tran` study, a voltage or a current. Its plot label SHALL show the study's name and type, and the probe: the net name for a voltage, `I(<entry>)` for a current. It SHALL NOT show the study's id. Its body SHALL plot the probe against time, with a time axis in seconds and a value axis in volts for a voltage or amperes for a current, both with SI-prefixed tick labels. Readouts and measurements in the tile SHALL use the same unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run did not record the tile's probe, that the probe is not in the latest run. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range or its size changes. When a `tran` study runs and the workspace has no waveform tile for that study, the UI SHALL add one waveform tile per probe at the end of the bottom-right area (see "Split areas"), all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the workspace already has a waveform tile for the study, running it SHALL update its tiles in place, keeping their areas, positions and heights, and SHALL NOT add tiles. The workspace's add-tile action SHALL also offer each probe of each `tran` study that has no waveform tile for that probe, named by the study's name and type and the probe; a tile added this way SHALL start in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and the workspace has no tile for `tr`
- **THEN** waveform tiles for `/in` then `/out` are added at the end of the bottom-right area, in one x-group, and each plots its probe once the run succeeds

#### Scenario: Header without the id
- **WHEN** a waveform tile shows probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** its plot label shows `Step`, `tran` and `/out`, and not `k7q2m9xd`

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and the workspace has no tile for `tr`
- **THEN** a tile for `/out` and then a tile labelled `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

#### Scenario: Re-run updates in place
- **WHEN** the workspace has waveform tiles for `tr` and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same areas, positions and heights, plot the new run, and no tile is added

#### Scenario: Probe no longer recorded
- **WHEN** the workspace has a waveform tile for `tr` probe `/mid`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** that tile says `/mid` is not in the latest run, and the other tiles plot the new run

#### Scenario: Error shown in waveform tiles
- **WHEN** a `tran` study with waveform tiles fails to run
- **THEN** each of its tiles shows the error status and message in place of the plot

#### Scenario: Add a waveform tile manually
- **WHEN** `tr` has run, the tile for its probe `/out` was closed, and the user adds a tile for `tr` `/out`
- **THEN** a waveform tile for `/out` is shown, plotting the latest run, in an x-group of its own

#### Scenario: Theme followed
- **WHEN** the operating system switches between light and dark mode while waveform tiles are shown
- **THEN** the plots redraw in the new theme's colours

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into areas and the sizes of those splits, which tiles each area holds, which study each refers to, the probe, its kind (voltage or current) and the x-group of each waveform tile, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

#### Scenario: Layout restored after reload
- **WHEN** the workspace has tiles for `a` then `b` and the user reloads the page and reopens the project
- **THEN** tiles for `a` then `b` are shown with their previous heights, each saying its study has not run yet

#### Scenario: Layout per project
- **WHEN** project `x` has a tile for study `op` and the user opens project `y`
- **THEN** the workspace shows `y`'s saved layout (or is empty), and reopening `x` shows its tile again

#### Scenario: Config not touched
- **WHEN** the user rearranges tiles
- **THEN** the project config is not marked as having unsaved changes and no file under the root is written

#### Scenario: Waveform tiles restored
- **WHEN** the workspace has waveform tiles for `tr` probes `/in` and `/out` in one x-group, and the user reloads the page and reopens the project
- **THEN** both tiles are shown in the same order and heights, still in one x-group, each saying its study has not run yet

#### Scenario: Cursors not restored
- **WHEN** an x-group has X1 and X2 shown and a tile has Y1 and Y2 shown, and the user reloads the page and reopens the project
- **THEN** the tiles are restored with no cursors shown

#### Scenario: Split layout restored
- **WHEN** the workspace has two areas side by side, the left holding tiles for `a` then `b` and the right holding `c`, the user has widened the left area, and the user reloads the page and reopens the project
- **THEN** the same two areas are shown at the same widths, holding the same tiles in the same order and heights

#### Scenario: Single-column layout migrated
- **WHEN** the browser holds a layout for the project saved before split areas existed, with tiles for `a` then `b`
- **THEN** opening the project shows one area holding tiles for `a` then `b`, with their saved heights

### Requirement: Tile side bar and layout
No tile SHALL have a header row. Every tile SHALL have a narrow side bar along its left edge, holding a drag grip at the top (see "Dragging a tile"), then the study's run status, then the tile's controls. A waveform tile's side bar SHALL hold, top to bottom: the tile's x-group badge; Fit; the X-cursor and Y-cursor toggles; the export menu button; and move up, move down and close. A values tile's side bar SHALL hold move up, move down and close, and the tile SHALL show the study's name and type as a title above its table. The x-group badge SHALL show the group's label and, when activated, SHALL open a menu to move the tile into another existing x-group or into a new one. Every side bar control SHALL be reachable by keyboard.

When a tile is too short for all of its side bar controls, the controls that do not fit SHALL be hidden from the bottom of the bar upward, and an overflow button SHALL take the last place in the bar. The overflow button SHALL open a menu that lists every hidden control in the bar's order, each doing what its button does: a toggle shows whether it is on, a control that is unavailable is shown disabled, and the x-group and export choices are listed directly. As the tile grows, hidden controls SHALL return to the bar, and the overflow button SHALL disappear once every control fits. The grip and the status SHALL always stay in the bar.

A waveform tile's plot SHALL fill the tile apart from the side bar and, while it has entries, the readout along the tile's bottom edge. Each plot SHALL keep its own time axis tick labels.

Each plot's value axis SHALL be wide enough to show its longest tick label in full, and SHALL grow or shrink as its labels change (for example when the value axis is zoomed into a small range). All waveform tiles in the same area SHALL draw their value axes at the same width, the widest that any of them needs, so that their plotting areas line up. Tiles in other areas SHALL NOT change that width.

The plot label SHALL be drawn over the top-left corner of the plotting area, on a translucent background so the trace stays visible beneath it. It SHALL show the study's name and type and the probe, followed while the pointer is over the group by the hover time and value (see "Hover crosshair"). It SHALL NOT capture pointer input: pressing, dragging or turning the wheel over it SHALL act on the plot beneath.

The readout (see "X cursors", "Y cursors" and "Gate measurements") SHALL be a single line along the tile's bottom edge, below the time axis, in a smaller type than the body text, and SHALL scroll sideways when its entries do not fit the tile's width. Each time and each value in it SHALL take a fixed width, wide enough for any value it can show, so that entries do not shift sideways as the values change, including while a cursor is dragged. It SHALL be shown only while it has entries. A notice such as an export error SHALL be shown on its own line just above the readout position, and dismissing it SHALL return the space to the plot.

#### Scenario: No header row
- **WHEN** a waveform tile for `/out` of the `tran` study named `Step` is shown
- **THEN** the tile has no header row, its side bar is on its left edge, and `Step`, `tran` and `/out` appear in the label over the plot

#### Scenario: Side bar controls
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows the grip, its status, its x-group badge, Fit, the X and Y cursor toggles, the export menu button, and move up, move down and close

#### Scenario: Group badge moves the tile
- **WHEN** a tile is in x-group `X2` and the user opens its badge and chooses `X1`
- **THEN** the tile joins `X1` and its badge shows `X1`

#### Scenario: Label does not block the plot
- **WHEN** the user starts a drag on the plot label
- **THEN** the plot pans as if the drag had started on the plot

#### Scenario: Readout only with entries
- **WHEN** a tile shows no X or Y cursors
- **THEN** it shows no readout line and the plot fills that space

#### Scenario: Long value labels fit
- **WHEN** a tile's value axis shows a small range, with tick labels such as `9.42864mV`
- **THEN** every tick label is shown in full inside the tile, and every other waveform tile in the same area has its plotting area start at the same horizontal position

#### Scenario: Axis shrinks back
- **WHEN** that tile's value axis is fitted again, so its labels are short
- **THEN** the value axes of all waveform tiles in that area narrow to the widest width any of them still needs

#### Scenario: Areas align separately
- **WHEN** two areas are side by side, each holding waveform tiles, and one tile in the left area shows tick labels such as `9.42864mV`
- **THEN** the left area's tiles widen their value axes to match, and the right area's value axes keep their own width

#### Scenario: Readout does not shift
- **WHEN** X cursors are shown and the user drags X1 so that its time changes from `9.5ns` to `666.7ns`
- **THEN** every readout entry after X1 stays at the same horizontal position

#### Scenario: Readout scrolls when narrow
- **WHEN** X and Y cursors are shown on a tile too narrow for all readout entries
- **THEN** the readout stays one line and can be scrolled sideways to reach every entry

#### Scenario: Values tile side bar
- **WHEN** a values tile for the `op` study named `DC analysis` is shown
- **THEN** it has no header row, its side bar holds the grip, its status, move up, move down and close, and `DC analysis` and `op` are shown as a title above its table

#### Scenario: Controls fold into the overflow menu
- **WHEN** a waveform tile is made so short that only its status, x-group badge and Fit fit in its side bar
- **THEN** the bar shows the grip, the status, the x-group badge, Fit and the overflow button, and the overflow menu lists X cursors, Y cursors, each export choice, Move up, Move down and Close

#### Scenario: Overflow toggle shows its state
- **WHEN** the X cursors toggle is folded into the overflow menu and the X cursors are shown
- **THEN** the menu shows X cursors as on, and choosing it hides the X cursors

#### Scenario: Controls return as the tile grows
- **WHEN** a tile with folded controls is made tall enough for all of them
- **THEN** every control is back in the side bar and the overflow button is gone

### Requirement: Material Symbols icons for icon-only controls
Every icon-only control in the web UI SHALL show a Material Symbols (Outlined) icon and no Unicode glyph or text, as listed below. Each icon SHALL take the color of its control's text and be sized to the control's text line. Each icon-only button SHALL have a tooltip and an accessible name that say what it does, and the icon itself SHALL be hidden from assistive technology. Icons SHALL be served with the UI and SHALL NOT need network access.

| Control | Icon |
|---|---|
| Studies or Config panel: collapse button in the panel header | `left_panel_close` |
| Studies or Config panel: collapsed rail (expand) | `left_panel_open` |
| Simulator settings entry | `settings`, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open |
| Source row: stimulus editor toggle | `expand_content` while the editor is collapsed, `collapse_content` while it is expanded |
| Every control that deletes or removes an item: study delete, simulator option, component or model parameter entry, PWL point, source | `delete` |
| Voltage or current probe chip: remove | `close` |
| Parameter row (one named param inside a component or model entry): remove | `remove` |
| Study list entry: run | `play_circle` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Waveform tile side bar: Fit | `fit_screen` |
| Waveform tile side bar: X cursors toggle / Y cursors toggle | `width` / `height` |
| Waveform tile side bar: export menu | `download` |
| Tile side bar: overflow menu of folded controls | `more_horiz` |
| Tile side bar: drag grip | `drag_indicator` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |

Text-labelled buttons (for example **Save**, **Run selected**, **+ Add parameter**) SHALL keep their text. The X-group badge in a waveform tile's side bar is text-labelled and SHALL show its group's label as text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

While a study is running, its `progress_activity` status icon, in the study list and in any tile's side bar, SHALL rotate continuously. It SHALL stop when the run ends. When the user's system asks for reduced motion, the icon SHALL be shown without rotating.

The panel collapse control in the Studies and Config panel headers SHALL show only its icon, without a button border or background. Its icon SHALL be muted and SHALL change color on hover. The collapsed rail SHALL likewise show its icon and label with no button border or background around the icon. Both SHALL stay clickable and reachable by keyboard, and SHALL show the visible focus outline when focused.

#### Scenario: Panel collapse and expand icons
- **WHEN** the user collapses the studies panel
- **THEN** the header button they clicked showed `left_panel_close` with the tooltip "Hide studies", and the rail now shows `left_panel_open` with the label "Studies" and the tooltip "Show studies"

#### Scenario: Settings entry reflects open state
- **WHEN** the Simulator settings editor is closed and the user selects the entry
- **THEN** the entry shows the `settings` icon before and after, and its state icon changes from `bottom_panel_open` to `bottom_panel_close`

#### Scenario: Stimulus toggle icon
- **WHEN** a source row with a stimulus is collapsed and the user expands its editor
- **THEN** the toggle changes from `expand_content` to `collapse_content`, and its accessible name changes from "Edit stimulus of <name>" to "Collapse <name>"

#### Scenario: Removal uses the trash can
- **WHEN** a study with an option, a component entry, a source and a PWL stimulus is shown
- **THEN** the study's delete button in the list and the remove controls of the option, the entry, the source and each PWL point show the `delete` icon with no `×` or "Remove" text, and each has an accessible name

#### Scenario: Probe chips use close
- **WHEN** a study has voltage probe `out` and current probe `R1`
- **THEN** each chip's remove button shows `close`, not `delete`, and keeps its accessible name ("Remove out", "Remove current probe R1")

#### Scenario: Parameter rows use minus
- **WHEN** a component entry for `XRV1` has param `POS`
- **THEN** the `POS` row's remove button shows `remove` with the accessible name "Remove param POS", and the entry's own remove button shows `delete`

#### Scenario: Close is not delete
- **WHEN** a workspace tile is shown
- **THEN** its close button shows `close` and not `delete`, and its move buttons show `arrow_upward` and `arrow_downward`

#### Scenario: Waveform side bar icons
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows Fit as `fit_screen`, the X and Y cursor toggles as `width` and `height`, and the export menu button as `download`, each with a tooltip and an accessible name and no text

#### Scenario: Drag grip icon
- **WHEN** any tile is shown
- **THEN** the top of its side bar shows `drag_indicator`, with a tooltip and an accessible name that say it moves the tile

#### Scenario: Run status icons
- **WHEN** a study is running, then finishes successfully
- **THEN** its list entry status shows a rotating `progress_activity` while running and a still `check_circle` afterwards, and a failed run shows `error`

#### Scenario: Reduced motion
- **WHEN** the system asks for reduced motion and a study is running
- **THEN** its status shows `progress_activity` without rotating

#### Scenario: Borderless panel toggles
- **WHEN** the studies panel is expanded
- **THEN** its header shows the `left_panel_close` icon with no button border or background, clicking it or pressing Enter or Space on it collapses the panel, and keyboard focus on it shows the focus outline

#### Scenario: Works offline
- **WHEN** the UI is loaded with no internet access
- **THEN** every icon listed above still renders

## ADDED Requirements

### Requirement: Split areas
The workspace SHALL be divided into one or more **areas** by splits. A split SHALL arrange its parts either side by side or stacked, and each part SHALL be an area or another split. An area SHALL hold one or more tiles stacked vertically, and SHALL NOT arrange tiles side by side. A workspace with no splits SHALL be a single area spanning the whole workspace.

Between neighbouring parts of a split there SHALL be a divider that the user can drag to change their sizes: the part on one side grows by the amount the other shrinks. Sizes SHALL be kept as proportions, so resizing the window keeps each part's share.

The workspace SHALL NOT exceed 3 × 3: no horizontal line across the workspace SHALL cross more than 3 areas, and no vertical line SHALL cross more than 3 areas.

When an area's last tile is moved out of it or closed, the area SHALL be removed and the neighbouring parts of its split SHALL take its space. A split left with one part SHALL be replaced by that part.

The **bottom-right area** is the area at the workspace's bottom-right corner. New tiles that do not come from a drag SHALL be placed at the end of this area's stack. When the workspace has no tiles, a new tile SHALL start a single area.

#### Scenario: One area to start
- **WHEN** the user opens a project with no saved layout and runs a study
- **THEN** its tiles are shown in a single area spanning the workspace

#### Scenario: Resize a split
- **WHEN** two areas are side by side and the user drags the divider between them to the right
- **THEN** the left area widens and the right area narrows by the same amount, and each keeps its tiles

#### Scenario: Proportions kept on window resize
- **WHEN** two areas are side by side with the left at a third of the width, and the browser window is made wider
- **THEN** the left area still takes a third of the workspace width

#### Scenario: Empty area removed
- **WHEN** three areas are side by side and the user closes the only tile in the middle area
- **THEN** the middle area is removed and the left and right areas share the workspace width

#### Scenario: Split collapses to its remaining part
- **WHEN** the workspace has a top row split into areas `L` and `R` above a spanning bottom area `B`, and the last tile in `R` is moved into `B`
- **THEN** the workspace shows `L` above `B`, each spanning the full width

#### Scenario: New tiles go to the bottom-right area
- **WHEN** the workspace has a top row split into areas `L` and `R` above a spanning bottom area `B`, and the user runs a study that has no tiles
- **THEN** its tiles are added at the end of `B`'s stack

#### Scenario: Bottom-right of columns
- **WHEN** the workspace has two areas side by side, the right one split into a top and a bottom area, and the user adds a tile
- **THEN** the tile is added at the end of the right column's bottom area

### Requirement: Dragging a tile
The user SHALL be able to move a tile by dragging it, starting on the drag grip at the top of its side bar or on any part of the side bar that is not a control. Pressing a side bar control SHALL activate that control and SHALL NOT start a drag.

While a tile is dragged, the workspace SHALL highlight the place where it would be dropped under the pointer, and the tile being dragged SHALL be shown as moving. The places offered SHALL be:

- **the left or right edge of the workspace:** the tile goes into a new area along that edge, spanning the workspace's full height;
- **the top or bottom edge of the workspace:** the tile goes into a new area along that edge, spanning the workspace's full width. This SHALL be offered only while the workspace has areas side by side, so that the new area spans more than one of them;
- **the left or right edge of an area:** that area is split in two side by side, and the tile goes into a new area on that side of it;
- **inside an area:** the area's tiles make room at the insertion point, above its first tile, between two tiles, or below its last tile, and the tile goes there.

The top and bottom edges of an area SHALL NOT be offered: a new area directly above or below an area of the same width would do the same as inserting into that area's stack. A place SHALL NOT be offered when dropping there would exceed 3 × 3 (see "Split areas") or would leave the layout as it was. When two places would give the same layout, only one of them SHALL be offered.

Dropping SHALL move the tile to the highlighted place. A new area made by a drop SHALL take an equal share of the split it joins. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the layout unchanged. A moved tile SHALL keep its study, probe, x-group, cursors, time range and result. The layout SHALL be saved after a drop, as for any other layout change.

#### Scenario: Drag from the grip
- **WHEN** the user presses the grip of a tile and moves the pointer over the workspace
- **THEN** the tile is shown as moving and the place under the pointer is highlighted

#### Scenario: Drag from blank side bar space
- **WHEN** the user presses an empty part of a tile's side bar, below its controls, and moves the pointer
- **THEN** a drag starts as it would from the grip

#### Scenario: Control press is not a drag
- **WHEN** the user presses the Fit button in a tile's side bar and releases it
- **THEN** the tile is fitted and no drag starts

#### Scenario: Split a single area
- **WHEN** the workspace is a single area holding tiles `a`, `b` and `c`, and the user drags `c` to the right edge of the workspace
- **THEN** the workspace has two areas side by side, the left holding `a` and `b` and the right holding `c`

#### Scenario: Add a third column
- **WHEN** two areas are side by side, holding `a` and `b` on the left and `c` on the right, and the user drags `b` to the right edge of the workspace
- **THEN** the workspace has three areas side by side, holding `a`, `c` and `b`

#### Scenario: Spanning bottom row
- **WHEN** two areas are side by side, holding `a` and `b` on the left and `c` on the right, and the user drags `b` to the bottom edge of the workspace
- **THEN** the workspace has `a` and `c` side by side in a top row, and `b` in an area spanning the full width below them

#### Scenario: Split one area
- **WHEN** the workspace has `a` and `c` side by side in a top row and an area spanning the full width below them holding `b` and `d`, and the user drags `d` to the right edge of the bottom area
- **THEN** the bottom row is split into an area holding `b` and an area holding `d`, side by side, below `a` and `c`

#### Scenario: Area top and bottom edges not offered
- **WHEN** two areas are side by side and the user drags a tile over the top or bottom edge of either area, away from the workspace's own edges
- **THEN** no new area is offered there, and the place highlighted is an insertion point in that area's stack

#### Scenario: Insert between tiles
- **WHEN** an area holds tiles `a` and `b`, another area holds `c`, and the user drags `c` over the boundary between `a` and `b`
- **THEN** `a` and `b` make room between them, and dropping places `c` between `a` and `b`

#### Scenario: Insert above the first tile
- **WHEN** the user drags a tile over the top of an area's first tile
- **THEN** the area makes room above that tile, and dropping places the dragged tile first in the area

#### Scenario: Cap not exceeded
- **WHEN** three areas are side by side, each holding two tiles, and the user drags a tile
- **THEN** no place is offered on the left or right edge of the workspace or of any area

#### Scenario: Reorder columns at the cap
- **WHEN** three areas are side by side holding `a`, `b` and `c`, each the only tile in its area, and the user drags `b` to the right edge of the workspace
- **THEN** the place is offered, since the layout stays 3 × 3, and dropping gives three areas holding `a`, `c` and `b`

#### Scenario: No-op places not offered
- **WHEN** the workspace is a single area and the user drags one of its tiles
- **THEN** the top and bottom edges of the workspace and of the area are not offered, and the left and right edges are

#### Scenario: Cancel a drag
- **WHEN** the user is dragging a tile and presses Escape
- **THEN** the drag ends, no place is highlighted, and the layout is unchanged

#### Scenario: Moved tile keeps its state
- **WHEN** a waveform tile in x-group `X1`, zoomed to 0.2 ms–0.3 ms with X cursors shown, is dragged into another area
- **THEN** it is still in `X1`, still shows 0.2 ms–0.3 ms with its X cursors, and still plots its latest run
