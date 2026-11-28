## MODIFIED Requirements

### Requirement: Workspace tiles
Each study tab (see "Study tabs") SHALL hold zero or more tiles of its study, arranged in areas (see "Split areas"). Within an area, tiles SHALL be stacked vertically, each spanning the area's width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down within its area, to move it elsewhere by dragging (see "Dragging a tile"), and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Selecting a study in the list SHALL activate its tab and SHALL NOT add, remove, reorder or change any tile. The tab strip SHALL offer **+ Add tile…** for the active tab, listing only tiles of that tab's study that it does not show: for an `op` study its values tile, for a `tran` study each probe that no waveform tile shows as a trace (see "Waveform tile"), named by the probe. While nothing is left to add, the action SHALL be disabled. A tile added this way SHALL be placed at the end of the tab's bottom-right area. A tab with no tiles SHALL say that running the study adds its results here, and, for a study the UI can run, SHALL offer a button that runs it.

#### Scenario: Selection does not change tiles
- **WHEN** the tabs of studies `a` and `b` hold tiles and the user selects study `c`
- **THEN** the config panel shows `c`, `c`'s tab is active, and the tiles in `a`'s and `b`'s tabs are unchanged

#### Scenario: Tile header shows name and type
- **WHEN** the tab of the `op` study with id `dc1` and name `Bias` holds its values tile
- **THEN** the tile's title shows `Bias` and `op`, and not `dc1`

#### Scenario: Waveform tile label shows name and type
- **WHEN** the tab of the `tran` study with id `k7q2m9xd` and name `Step` holds a waveform tile for probe `/out`
- **THEN** the tile's plot label shows `Step`, `tran` and `/out`, and not `k7q2m9xd`, and the tile has no header row

#### Scenario: Close a tile
- **WHEN** the user closes the tile for study `a`
- **THEN** the tile is removed from `a`'s tab, the tab stays, and study `a` and its last result are unchanged

#### Scenario: Reorder tiles
- **WHEN** an area shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`, in the same area

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles in an area
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** `op` study `a` has run, its values tile was closed, `a`'s tab is active, and the user adds a tile
- **THEN** the add-tile choices offer `a`'s values tile, and choosing it shows the tile at the end of the tab's bottom-right area with its last result

#### Scenario: Add tile lists only the active study
- **WHEN** `tran` studies `a` and `b` have run, `a`'s tab is active and no tile shows `a`'s probe `/out`
- **THEN** **+ Add tile…** offers `/out` and no probe of `b`

#### Scenario: Empty tab
- **WHEN** the user activates the tab of an `op` study that has not run
- **THEN** the tab says that running the study adds its results here and offers a button that runs it

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error) and, for a successful `op` study, a table of its probed voltages in volts and probed currents in amperes, under **Voltage** and **Current** sub-headings as described in "Results display"; for a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so. When an `op` study runs and its tab has no tile, the UI SHALL add a values tile for that study at the end of its tab's bottom-right area (see "Split areas"). When the tab already has the tile, running it SHALL update that tile in place, keeping its area, position and height.

#### Scenario: Run adds a tile
- **WHEN** the user runs study `op` and its tab has no tile
- **THEN** a values tile for `op` is added at the end of the tab's bottom-right area, showing its status and, on success, its probed values

#### Scenario: Currents shown with units
- **WHEN** study `op` probes voltage `/Vout` and current `R1` and succeeds with 2.5 V and 250 µA
- **THEN** its values tile shows `/Vout` with 2.5 V under **Voltage** and `I(R1)` with 250 µA under **Current**

#### Scenario: Re-run updates in place
- **WHEN** `op`'s values tile is second in its area of `op`'s tab and the user runs `op` again
- **THEN** the same tile shows the new values and is still second in that area, with the same height

#### Scenario: Run all adds tiles in order
- **WHEN** the user runs all studies, the config has `op` studies `a` and `b`, and neither tab has a tile
- **THEN** a values tile is added to `a`'s tab and one to `b`'s tab, and `a`'s tab is active

### Requirement: Tile lifecycle follows the study
A tile SHALL belong to its study's tab and SHALL keep referring to that study; renaming a study or editing its description SHALL update its tab's label and its tiles' headers and SHALL NOT change which study they show. Deleting a study SHALL remove its tab together with its tiles, and the layout of that tab SHALL be discarded. Studies not in the loaded config SHALL have no tab: when the config is reloaded or overwritten, tabs SHALL be added for studies that are new and removed for studies that are gone, and the remaining tabs SHALL keep their tiles. Saving the config SHALL NOT remove tiles or tabs.

#### Scenario: Study renamed
- **WHEN** the tab of the study named `Bias` holds its values tile and the user renames that study to `Bias 2`
- **THEN** the tab's label and the tile's header show `Bias 2`, and the tile keeps showing that study's last result

#### Scenario: Study deleted
- **WHEN** study `a`'s tab holds tiles and the user deletes study `a` and confirms
- **THEN** `a`'s tab and its tiles are removed, and the other tabs are unchanged

#### Scenario: Deletion cancelled
- **WHEN** the user deletes study `a` and declines the confirmation
- **THEN** `a`'s tab and its tiles are unchanged

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (the order of the study tabs, which tab is active, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile (each trace's probe, its kind (voltage or current) and whether it is hidden), its selected trace and its x-group, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A study that the saved layout does not mention SHALL get an empty tab at the end of the strip, and saved tabs of studies not in the loaded config SHALL be dropped. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

#### Scenario: Layout restored after reload
- **WHEN** study `s`'s tab has tiles `a` then `b`, the tabs are in the order `t`, `s`, `s` is active, and the user reloads the page and reopens the project
- **THEN** the tabs are in the order `t`, `s`, `s` is active, and its tab shows `a` then `b` with their previous heights, each saying its study has not run yet

#### Scenario: Layout per project
- **WHEN** project `x`'s tab for study `op` holds a tile and the user opens project `y`
- **THEN** the workspace shows `y`'s tabs and saved layout, and reopening `x` shows its tile again

#### Scenario: Config not touched
- **WHEN** the user rearranges tiles or reorders tabs
- **THEN** the project config is not marked as having unsaved changes and no file under the root is written

#### Scenario: Waveform tiles restored
- **WHEN** `tr`'s tab has waveform tiles for probes `/in` and `/out` in one x-group, and the user reloads the page and reopens the project
- **THEN** both tiles are shown in the same order and heights, still in one x-group, each saying its study has not run yet

#### Scenario: Cursors not restored
- **WHEN** an x-group has X1 and X2 shown and a tile has Y1 and Y2 shown, and the user reloads the page and reopens the project
- **THEN** the tiles are restored with no cursors shown

#### Scenario: Split layout restored
- **WHEN** a tab has two areas side by side, the left holding tiles `a` then `b` and the right holding `c`, the user has widened the left area, and the user reloads the page and reopens the project
- **THEN** that tab shows the same two areas at the same widths, holding the same tiles in the same order and heights

#### Scenario: Single-column layout migrated
- **WHEN** the browser holds a layout for the project saved before split areas existed, with tiles `a` then `b` of study `s`
- **THEN** opening the project shows `s`'s tab with one area holding `a` then `b`, with their saved heights

#### Scenario: Shared layout split into tabs
- **WHEN** the browser holds a layout saved before study tabs existed, with two areas side by side: the left holding waveform tiles of `tr` then the values tile of `op`, the right holding another waveform tile of `tr`
- **THEN** opening the project shows `tr`'s tab with the two areas side by side holding its waveform tiles, `op`'s tab with one area holding its values tile, and an empty tab for each other study

#### Scenario: Study added outside the UI
- **WHEN** the saved layout has tabs for `a` and `b` and the config, edited outside the UI, now has studies `a`, `b` and `c`
- **THEN** opening the project shows tabs `a`, `b` and then an empty tab for `c`

#### Scenario: Traces restored
- **WHEN** a waveform tile in `tr`'s tab has traces `/in`, `/out` and `I(L1)`, with `/out` hidden and `I(L1)` selected, and the user reloads the page and reopens the project
- **THEN** the tile has the same three traces in the same order, `/out` still hidden and `I(L1)` still selected

#### Scenario: Single-probe tiles migrated
- **WHEN** the browser holds a layout for the project saved before waveform tiles held several traces, with a waveform tile for `tr` probe `/out`
- **THEN** opening the project shows that tile with `/out` as its only trace, shown and selected

### Requirement: Waveform tile
A waveform tile SHALL show one or more traces of one `tran` study (see "Chart traces"), each a probe of that study: a voltage or a current. Its plot label SHALL show the study's name and type and a chip for each trace naming its probe: the net name for a voltage, `I(<entry>)` for a current. It SHALL NOT show the study's id. Its body SHALL plot each visible trace against time, with a time axis in seconds and SI-prefixed tick labels. Voltage traces SHALL be plotted against a value axis in volts and current traces against a value axis in amperes. The axis for the first trace's unit SHALL be on the left; while the tile also has a trace of the other unit, that unit's axis SHALL be on the right. The plot's horizontal grid lines SHALL follow the left axis's ticks, or the right axis's while every trace on the left axis is hidden. Readouts and measurements of a trace SHALL use its unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run recorded none of its traces' probes, that its probes are not in the latest run. A trace whose probe the latest run did not record SHALL draw no line, and its chip SHALL say that it is not in the latest run, while the tile's other traces are plotted. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range, its size or its traces change. When a `tran` study runs and its tab has no waveform tile, the UI SHALL add one waveform tile per probe, each with that probe as its only trace, at the end of the tab's bottom-right area (see "Split areas"), all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the tab already has a waveform tile, running the study SHALL update its tiles in place, keeping their areas, positions, heights and traces, and SHALL NOT add tiles. The tab's add-tile action (see "Workspace tiles") SHALL offer each probe of the study that no waveform tile in its tab shows as a trace, named by the probe; a tile added this way SHALL start with that probe as its only trace, in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and `tr`'s tab has no tile
- **THEN** waveform tiles for `/in` then `/out` are added at the end of `tr`'s tab's bottom-right area, in one x-group, each with its probe as its only trace, and each plots its probe once the run succeeds

#### Scenario: Header without the id
- **WHEN** a waveform tile shows probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** its plot label shows `Step`, `tran` and a chip for `/out`, and not `k7q2m9xd`

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and `tr`'s tab has no tile
- **THEN** a tile for `/out` and then a tile whose chip reads `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

#### Scenario: Second value axis
- **WHEN** a waveform tile has traces `/out` and then `I(L1)`
- **THEN** `/out` is plotted against a volt axis on the left and `I(L1)` against an ampere axis on the right

#### Scenario: Re-run updates in place
- **WHEN** `tr`'s tab has waveform tiles and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same areas, positions and heights and with the same traces, plot the new run, and no tile is added

#### Scenario: Probe no longer recorded
- **WHEN** `tr`'s tab has a waveform tile whose only trace is probe `/mid`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** that tile says `/mid` is not in the latest run, and the other tiles plot the new run

#### Scenario: One trace no longer recorded
- **WHEN** a waveform tile has traces `/mid` and `/out`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** the tile plots `/out`, draws no line for `/mid`, and the `/mid` chip says it is not in the latest run

#### Scenario: Error shown in waveform tiles
- **WHEN** a `tran` study with waveform tiles fails to run
- **THEN** each of its tiles shows the error status and message in place of the plot

#### Scenario: Add a waveform tile manually
- **WHEN** `tr` has run, no tile shows its probe `/out`, and the user adds a tile for `tr` `/out`
- **THEN** a waveform tile with `/out` as its only trace is shown, plotting the latest run, in an x-group of its own

#### Scenario: Theme followed
- **WHEN** the operating system switches between light and dark mode while waveform tiles are shown
- **THEN** the plots and their traces redraw in the new theme's colours

### Requirement: X-groups
Every waveform tile SHALL belong to exactly one x-group, and every x-group SHALL hold tiles of one study only. All tiles in an x-group SHALL show the same time range: zooming, panning or fitting the time axis in one tile SHALL apply to every tile in its group, and SHALL NOT change tiles in other groups. Each tile's voltage axis SHALL remain its own. Each tile's side bar SHALL show which x-group it belongs to, and SHALL let the user move the tile into another existing x-group of its study or into a new x-group of its own; x-groups of other studies SHALL NOT be offered, and group labels SHALL be numbered within each study's tab; a tile that joins a group SHALL take on that group's time range. A group whose time range has not been set SHALL show the full time range of the first run it plots. Running a study SHALL NOT change its group's time range once set; fitting SHALL show the full time range of the group's runs.

#### Scenario: Zoom applies to the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the user zooms the time axis of `/in`
- **THEN** `/out` shows the same time range as `/in`, and `/clk` is unchanged

#### Scenario: Voltage axes stay separate
- **WHEN** the user zooms the voltage axis of `/in`
- **THEN** the voltage axis of `/out` in the same group is unchanged

#### Scenario: Move a tile to another group
- **WHEN** the user moves the `/clk` tile into the group of `/in` and `/out`
- **THEN** `/clk` shows the same time range as `/in`, and later zooming any of the three applies to all three

#### Scenario: Move a tile to a new group
- **WHEN** the user moves `/out` into a new x-group
- **THEN** zooming `/out` no longer changes `/in`, and zooming `/in` no longer changes `/out`

#### Scenario: Groups of other studies not offered
- **WHEN** `tr`'s tab has tiles in groups `X1` and `X2` and `tr2`'s tab has a tile in its own group, and the user opens the group badge of a `tr` tile
- **THEN** the menu offers `X1`, `X2` and a new group, and no group of `tr2`

#### Scenario: Re-run keeps the zoom
- **WHEN** a group is zoomed to 0.2 ms–0.3 ms and its study runs again
- **THEN** the group still shows 0.2 ms–0.3 ms, now plotting the new run

### Requirement: Split areas
Each study tab SHALL be divided into one or more **areas** by splits, independently of every other tab. A split SHALL arrange its parts either side by side or stacked, and each part SHALL be an area or another split. An area SHALL hold one or more tiles stacked vertically, and SHALL NOT arrange tiles side by side. A tab with no splits SHALL be a single area spanning the whole tab.

Between neighbouring parts of a split there SHALL be a divider that the user can drag to change their sizes: the part on one side grows by the amount the other shrinks. Sizes SHALL be kept as proportions, so resizing the window keeps each part's share.

A tab SHALL NOT exceed 3 × 3: no horizontal line across the tab SHALL cross more than 3 areas, and no vertical line SHALL cross more than 3 areas.

When an area's last tile is moved out of it or closed, the area SHALL be removed and the neighbouring parts of its split SHALL take its space. A split left with one part SHALL be replaced by that part.

A tab's **bottom-right area** is the area at its bottom-right corner. New tiles that do not come from a drag SHALL be placed at the end of the bottom-right area of their study's tab. When the tab has no tiles, a new tile SHALL start a single area.

#### Scenario: One area to start
- **WHEN** the user opens a project with no saved layout and runs a study
- **THEN** its tiles are shown in its tab, in a single area spanning the tab

#### Scenario: Resize a split
- **WHEN** two areas are side by side and the user drags the divider between them to the right
- **THEN** the left area widens and the right area narrows by the same amount, and each keeps its tiles

#### Scenario: Proportions kept on window resize
- **WHEN** two areas are side by side with the left at a third of the width, and the browser window is made wider
- **THEN** the left area still takes a third of the tab's width

#### Scenario: Empty area removed
- **WHEN** three areas are side by side and the user closes the only tile in the middle area
- **THEN** the middle area is removed and the left and right areas share the tab's width

#### Scenario: Split collapses to its remaining part
- **WHEN** a tab has a top row split into areas `L` and `R` above a spanning bottom area `B`, and the last tile in `R` is moved into `B`
- **THEN** the workspace shows `L` above `B`, each spanning the full width

#### Scenario: New tiles go to the bottom-right area
- **WHEN** study `s`'s tab has a top row split into areas `L` and `R` above a spanning bottom area `B`, and the user adds a tile to `s`'s tab
- **THEN** the tile is added at the end of `B`'s stack

#### Scenario: Bottom-right of columns
- **WHEN** a tab has two areas side by side, the right one split into a top and a bottom area, and the user adds a tile to that tab
- **THEN** the tile is added at the end of the right column's bottom area

### Requirement: Dragging a tile
The user SHALL be able to move a tile by dragging it, starting on the drag grip at the top of its side bar or on any part of the side bar that is not a control. Pressing a side bar control SHALL activate that control and SHALL NOT start a drag.

A tile SHALL be dragged only within its tab: the places offered SHALL all be in that tab, and the tab strip and other tabs SHALL NOT accept it. While a tile is dragged, the tab SHALL highlight the place where it would be dropped under the pointer, and the tile being dragged SHALL be shown as moving. The places offered SHALL be:

- **the left or right edge of the tab:** the tile goes into a new area along that edge, spanning the tab's full height;
- **the top or bottom edge of the tab:** the tile goes into a new area along that edge, spanning the tab's full width. This SHALL be offered only while the tab has areas side by side, so that the new area spans more than one of them;
- **the left or right edge of an area:** that area is split in two side by side, and the tile goes into a new area on that side of it;
- **inside an area:** the area's tiles make room at the insertion point, above its first tile, between two tiles, or below its last tile, and the tile goes there.

The top and bottom edges of an area SHALL NOT be offered: a new area directly above or below an area of the same width would do the same as inserting into that area's stack. A place SHALL NOT be offered when dropping there would exceed 3 × 3 (see "Split areas") or would leave the layout as it was. When two places would give the same layout, only one of them SHALL be offered.

Dropping SHALL move the tile to the highlighted place. A new area made by a drop SHALL take an equal share of the split it joins. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the layout unchanged. A moved tile SHALL keep its study, probe, x-group, cursors, time range and result. The layout SHALL be saved after a drop, as for any other layout change.

#### Scenario: Drag from the grip
- **WHEN** the user presses the grip of a tile and moves the pointer over its tab
- **THEN** the tile is shown as moving and the place under the pointer is highlighted

#### Scenario: Drag from blank side bar space
- **WHEN** the user presses an empty part of a tile's side bar, below its controls, and moves the pointer
- **THEN** a drag starts as it would from the grip

#### Scenario: Control press is not a drag
- **WHEN** the user presses the Fit button in a tile's side bar and releases it
- **THEN** the tile is fitted and no drag starts

#### Scenario: Split a single area
- **WHEN** a tab is a single area holding tiles `a`, `b` and `c`, and the user drags `c` to the right edge of the tab
- **THEN** the tab has two areas side by side, the left holding `a` and `b` and the right holding `c`

#### Scenario: Add a third column
- **WHEN** two areas are side by side, holding `a` and `b` on the left and `c` on the right, and the user drags `b` to the right edge of the tab
- **THEN** the tab has three areas side by side, holding `a`, `c` and `b`

#### Scenario: Spanning bottom row
- **WHEN** two areas are side by side, holding `a` and `b` on the left and `c` on the right, and the user drags `b` to the bottom edge of the tab
- **THEN** the tab has `a` and `c` side by side in a top row, and `b` in an area spanning the full width below them

#### Scenario: Split one area
- **WHEN** a tab has `a` and `c` side by side in a top row and an area spanning the full width below them holding `b` and `d`, and the user drags `d` to the right edge of the bottom area
- **THEN** the bottom row is split into an area holding `b` and an area holding `d`, side by side, below `a` and `c`

#### Scenario: Area top and bottom edges not offered
- **WHEN** two areas are side by side and the user drags a tile over the top or bottom edge of either area, away from the tab's own edges
- **THEN** no new area is offered there, and the place highlighted is an insertion point in that area's stack

#### Scenario: Insert between tiles
- **WHEN** an area holds tiles `a` and `b`, another area holds `c`, and the user drags `c` over the boundary between `a` and `b`
- **THEN** `a` and `b` make room between them, and dropping places `c` between `a` and `b`

#### Scenario: Insert above the first tile
- **WHEN** the user drags a tile over the top of an area's first tile
- **THEN** the area makes room above that tile, and dropping places the dragged tile first in the area

#### Scenario: Cap not exceeded
- **WHEN** three areas are side by side, each holding two tiles, and the user drags a tile
- **THEN** no place is offered on the left or right edge of the tab or of any area

#### Scenario: Reorder columns at the cap
- **WHEN** three areas are side by side holding `a`, `b` and `c`, each the only tile in its area, and the user drags `b` to the right edge of the tab
- **THEN** the place is offered, since the layout stays 3 × 3, and dropping gives three areas holding `a`, `c` and `b`

#### Scenario: No-op places not offered
- **WHEN** a tab is a single area and the user drags one of its tiles
- **THEN** the top and bottom edges of the tab and of the area are not offered, and the left and right edges are

#### Scenario: Cancel a drag
- **WHEN** the user is dragging a tile and presses Escape
- **THEN** the drag ends, no place is highlighted, and the layout is unchanged

#### Scenario: No drop outside the tab
- **WHEN** the user drags a tile over the tab strip
- **THEN** no place is highlighted there, and releasing the pointer leaves the layout unchanged

#### Scenario: Moved tile keeps its state
- **WHEN** a waveform tile in x-group `X1`, zoomed to 0.2 ms–0.3 ms with X cursors shown, is dragged into another area
- **THEN** it is still in `X1`, still shows 0.2 ms–0.3 ms with its X cursors, and still plots its latest run

## ADDED Requirements

### Requirement: Study tabs
The workspace SHALL show a tab strip along its top, with one tab for every study in the loaded config, and below it the active tab's tiles. Exactly one tab SHALL be active while the config has studies. A tab SHALL show its study's name and type, and not its id, and its study's run status: a `progress_activity` icon, spinning, while it runs, `check_circle` after a successful run and `error` after a failed one, and no icon before the study has run since the page loaded. Tabs SHALL NOT be closable. A study added in the UI SHALL get a tab at the end of the strip. A study whose type the UI cannot run SHALL have a tab that says the study cannot be run from the UI. When the tabs do not fit the strip's width, the strip SHALL scroll sideways, and activating a tab SHALL scroll it into view.

Selecting a study in the study list SHALL activate its tab, and activating a tab SHALL select its study in the list, showing it in the config panel. Activating a tab SHALL NOT discard unsaved edits.

Running a single study SHALL activate its tab when the run starts. Running several studies (Run selected or Run all) SHALL activate the tab of the first study run when the batch starts, and SHALL NOT activate other tabs while the batch runs; the user MAY activate tabs during the batch.

Switching tabs SHALL keep each tab's tiles, x-groups, time ranges, value-axis zoom, shown cursors and their positions, and selected traces, so that returning to a tab shows it as it was left. A tab that is not active SHALL NOT draw or fetch its plots until it is shown.

#### Scenario: One tab per study
- **WHEN** the user opens a project whose config has studies `Bias` (`op`), `Step` (`tran`) and `Sweep` (`ac`)
- **THEN** the tab strip shows `Bias · op`, `Step · tran` and `Sweep · ac`, the `Sweep` tab says it cannot be run from the UI, and no tab can be closed

#### Scenario: Status on the tab
- **WHEN** study `Step` is running while `Bias`'s tab is active
- **THEN** `Step`'s tab shows a spinning `progress_activity` icon, and `check_circle` once the run succeeds

#### Scenario: List selects the tab
- **WHEN** `Bias`'s tab is active and the user selects `Step` in the study list
- **THEN** `Step`'s tab becomes active and the config panel shows `Step`

#### Scenario: Tab selects the study
- **WHEN** `Bias` is selected in the list and the user activates `Step`'s tab
- **THEN** `Step` is selected in the list and the config panel shows it

#### Scenario: Run brings the tab forward
- **WHEN** `Bias`'s tab is active and the user runs `Step` from the study list
- **THEN** `Step`'s tab becomes active as the run starts, and its tiles show the run

#### Scenario: Batch activates the first tab only
- **WHEN** the user runs all studies, `Bias` first and then `Step`
- **THEN** `Bias`'s tab becomes active when the batch starts, and the active tab does not change when `Step` starts running

#### Scenario: New study adds a tab
- **WHEN** the user adds a `tran` study named `Load`
- **THEN** a tab `Load · tran` is added at the end of the strip, empty

#### Scenario: State kept across tabs
- **WHEN** `Step`'s tab has a group zoomed to 0.2 ms–0.3 ms with X cursors shown and a value axis zoomed, and the user activates `Bias`'s tab and then `Step`'s again
- **THEN** `Step`'s tab shows 0.2 ms–0.3 ms with the X cursors where they were and the value axis still zoomed

### Requirement: Reordering tabs
The user SHALL be able to reorder tabs by dragging a tab along the strip. A drag SHALL start once the pointer has moved a few pixels with the button held on a tab; a press released without moving SHALL activate the tab. While a tab is dragged, the strip SHALL show where it would be inserted, and releasing SHALL move it there. Pressing Escape, or releasing the pointer away from the strip, SHALL cancel the drag and leave the order unchanged. The tab order SHALL be independent of the study list: reordering tabs SHALL NOT reorder the study list or the config, and reordering studies SHALL NOT reorder tabs. The tab order SHALL be saved with the layout and SHALL NOT mark the config as having unsaved changes.

#### Scenario: Reorder by dragging
- **WHEN** the tabs are `a`, `b`, `c` and the user drags `c` to between `a` and `b`
- **THEN** the tabs are `a`, `c`, `b`, and the study list and the config keep their order

#### Scenario: Press without moving activates
- **WHEN** the user presses tab `b` and releases without moving
- **THEN** `b` becomes active and the order is unchanged

#### Scenario: Cancel a tab drag
- **WHEN** the user is dragging a tab and presses Escape
- **THEN** the drag ends and the tab order is unchanged
