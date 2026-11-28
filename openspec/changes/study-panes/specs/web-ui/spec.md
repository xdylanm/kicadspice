## ADDED Requirements

### Requirement: Workspace panes
The workspace SHALL be split into one or more panes, side by side or stacked, each holding a tab strip and, below it, its active tab's tiles. Every study's tab SHALL be in exactly one pane. A line across or down the workspace SHALL cross at most 3 panes (3 × 3). The user SHALL be able to drag the divider between neighbouring panes to resize them, and panes SHALL keep their proportions when the window is resized. A pane SHALL disappear when its last tab is moved out of it, unless it is the only pane, and the panes left SHALL take its space.

Exactly one pane SHALL be active: the pane last pressed, or the pane holding the tab last activated. The active pane's strip SHALL show an accent line; the other panes' strips SHALL NOT. The study selected in the study list SHALL be the active pane's active tab:
- activating a tab, or pressing anywhere in a pane, SHALL make that pane active and select its active tab's study in the list. A press that activates a pane SHALL still act on the control or chart it was on;
- selecting a study in the list, or running it, SHALL activate its tab in whichever pane holds it and make that pane active.

A study added in the UI SHALL get its tab at the end of the active pane's strip. A tab moved to another pane SHALL keep its tiles, x-groups, time ranges, value-axis zoom, shown cursors and their positions, and selected traces.

#### Scenario: Two panes side by side
- **WHEN** the workspace has panes holding `Bias` and `Step` side by side
- **THEN** both tabs' tiles are shown at once, each below its own strip

#### Scenario: Resize panes
- **WHEN** the user drags the divider between two panes
- **THEN** one pane grows and the other shrinks by the same amount, and their proportions are kept when the window is resized

#### Scenario: Press activates the pane
- **WHEN** the left pane's active tab is `Bias`, the right pane's is `Step`, the left pane is active, and the user presses a chart in the right pane
- **THEN** the right pane shows the accent line, `Step` is selected in the list, and the press acts on the chart as it would otherwise

#### Scenario: List activates the tab in its pane
- **WHEN** `Load`'s tab is in the right pane behind `Step`, the left pane is active, and the user selects `Load` in the study list
- **THEN** `Load`'s tab becomes active in the right pane, the right pane becomes active, and the left pane's tabs are unchanged

#### Scenario: Run activates the tab in its pane
- **WHEN** `Step`'s tab is in the right pane, the left pane is active, and the user runs `Step`
- **THEN** `Step`'s tab becomes active in the right pane as the run starts, and the right pane becomes active

#### Scenario: New study goes to the active pane
- **WHEN** the right pane is active and the user adds a `tran` study named `Load`
- **THEN** a tab `Load · tran` is added at the end of the right pane's strip, empty

#### Scenario: Last tab moved out
- **WHEN** a pane holds only `Bias`'s tab and the user moves that tab into another pane
- **THEN** the emptied pane disappears and the remaining panes take its space

#### Scenario: Moved tab keeps its state
- **WHEN** `Step`'s tab has a group zoomed to 0.2 ms–0.3 ms with X cursors shown and a value axis zoomed, and the user moves the tab to another pane
- **THEN** in its new pane `Step`'s tab shows 0.2 ms–0.3 ms with the X cursors where they were and the value axis still zoomed

### Requirement: Moving tabs between panes
The user SHALL be able to move a tab by dragging it, as for reordering tabs (see "Reordering tabs"). While a tab is dragged, the workspace SHALL highlight the place where it would be dropped under the pointer. The places offered SHALL be:

- **a pane's strip:** the strip shows where the tab would be inserted among its tabs, and the tab goes there;
- **a pane's body:** the whole pane is highlighted, and the tab goes to the end of its strip;
- **the left, right, top or bottom edge of a pane's body:** the half of the pane on that side is highlighted, and the pane is split in two, with the tab in a new pane on that side;
- **the left, right, top or bottom edge of the workspace:** the tab goes into a new pane along that whole edge.

A tab drag SHALL NOT offer places inside a tab's areas, and a tile drag SHALL NOT offer pane places (see "Dragging a tile"). A place SHALL NOT be offered when dropping there would exceed 3 × 3 panes or would leave the panes as they were; in particular, a pane's only tab SHALL NOT be offered its own pane's body or edges. When two places would give the same panes, only one of them SHALL be offered.

Dropping SHALL move the tab to the highlighted place, make it the active tab of its pane, and make that pane active. The pane it left SHALL activate a neighbouring tab, or disappear when it is left empty (see "Workspace panes"). A new pane made by a drop SHALL take an equal share of the split it joins. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the panes unchanged. Moving a tab SHALL be saved with the layout and SHALL NOT mark the config as having unsaved changes.

#### Scenario: Drop on another strip
- **WHEN** the left pane holds `a` and `b`, the right pane holds `c` and `d`, and the user drags `b` to between `c` and `d`
- **THEN** the left pane holds `a`, the right pane holds `c`, `b`, `d` with `b` active, and the right pane is active

#### Scenario: Drop on a pane body
- **WHEN** the user drags `b` from the left pane over the middle of the right pane's body
- **THEN** the whole right pane is highlighted, and dropping puts `b` at the end of the right pane's strip

#### Scenario: Split a pane by its edge
- **WHEN** one pane holds `a`, `b` and `c`, and the user drags `c` to the right edge of the pane's body
- **THEN** the right half of the pane is highlighted, and dropping gives two panes side by side, the left holding `a` and `b` and the right holding `c`

#### Scenario: Split below
- **WHEN** two panes are side by side, the left holding `a` and `b`, and the user drags `b` to the bottom edge of the left pane's body
- **THEN** dropping stacks `a`'s pane above `b`'s in the left column, and the right pane keeps the full height

#### Scenario: Workspace edge spans the panes
- **WHEN** two panes are side by side, each holding two tabs, and the user drags a tab to the bottom edge of the workspace
- **THEN** dropping puts the tab in a new pane spanning the full width below both panes

#### Scenario: Only tab not offered its own pane
- **WHEN** a pane holds only tab `a` and the user drags `a`
- **THEN** that pane's body and edges are not highlighted, and every other pane's strip, body and edges are offered

#### Scenario: Pane cap not exceeded
- **WHEN** three panes are side by side and the user drags a tab
- **THEN** no place is offered on the left or right edge of the workspace or of any pane

#### Scenario: Tab drag offers no area places
- **WHEN** the user drags a tab over a tab body with two areas
- **THEN** only the pane's whole body or its edges are highlighted, and no area edge or insertion point in a tile stack is offered

#### Scenario: Cancel a move
- **WHEN** the user is dragging a tab over another pane and presses Escape
- **THEN** the drag ends, nothing is highlighted, and the panes and their tabs are unchanged

### Requirement: Splitting a pane from its strip
Each pane's strip SHALL end with a split menu, an icon-only control with a tooltip and an accessible name, offering **Split right** and **Split down**. **Split right** SHALL move the pane's active tab into a new pane to the right of it, and **Split down** into a new pane below it; the moved tab SHALL be active in the new pane and the new pane SHALL become active, as for a drop (see "Moving tabs between panes"). An item SHALL be disabled while the pane holds fewer than two tabs, or when that split would exceed 3 × 3 panes, and the menu SHALL be disabled while both items are. The menu SHALL be reachable and usable by keyboard.

#### Scenario: Split right from the menu
- **WHEN** one pane holds `a` and `b` with `b` active, and the user chooses **Split right**
- **THEN** there are two panes side by side, the left holding `a` and the right holding `b`, and the right pane is active

#### Scenario: Split down from the menu
- **WHEN** a pane holds `a` and `b` with `a` active, and the user chooses **Split down**
- **THEN** `b`'s pane is above a new pane holding `a`, which is active

#### Scenario: Single tab cannot split
- **WHEN** a pane holds only one tab
- **THEN** its split menu is disabled

#### Scenario: Split at the cap
- **WHEN** three panes are side by side and one of them holds two tabs
- **THEN** that pane's **Split right** is disabled and its **Split down** is enabled

## MODIFIED Requirements

### Requirement: Study tabs
The workspace SHALL have one tab for every study in the loaded config, each in the tab strip of one pane (see "Workspace panes"), and each pane SHALL show its active tab's tiles below its strip. Each pane that holds tabs SHALL have exactly one active tab. A tab SHALL show its study's name and type, and not its id, and its study's run status: a `progress_activity` icon, spinning, while it runs, `check_circle` after a successful run and `error` after a failed one, and no icon before the study has run since the page loaded. Tabs SHALL NOT be closable. A study added in the UI SHALL get a tab at the end of the active pane's strip. A study whose type the UI cannot run SHALL have a tab that says the study cannot be run from the UI. When a pane's tabs do not fit its strip's width, the strip SHALL scroll sideways, and activating a tab SHALL scroll it into view in its strip.

Selecting a study in the study list SHALL activate its tab in whichever pane holds it, and activating a tab SHALL select its study in the list, showing it in the config panel. Activating a tab SHALL NOT discard unsaved edits.

Running a single study SHALL activate its tab when the run starts. Running several studies (Run selected or Run all) SHALL activate the tab of the first study run when the batch starts, and SHALL NOT activate other tabs while the batch runs; the user MAY activate tabs during the batch.

Switching tabs, in any pane, SHALL keep each tab's tiles, x-groups, time ranges, value-axis zoom, shown cursors and their positions, and selected traces, so that returning to a tab shows it as it was left. A tab that is not active in its pane SHALL NOT draw or fetch its plots until it is shown.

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
- **THEN** a tab `Load · tran` is added at the end of the active pane's strip, empty

#### Scenario: State kept across tabs
- **WHEN** `Step`'s tab has a group zoomed to 0.2 ms–0.3 ms with X cursors shown and a value axis zoomed, and the user activates `Bias`'s tab and then `Step`'s again
- **THEN** `Step`'s tab shows 0.2 ms–0.3 ms with the X cursors where they were and the value axis still zoomed

### Requirement: Reordering tabs
The user SHALL be able to reorder tabs by dragging a tab along its pane's strip, and to move it to another pane (see "Moving tabs between panes"). A drag SHALL start once the pointer has moved a few pixels with the button held on a tab; a press released without moving SHALL activate the tab. While a tab is dragged, the strip SHALL show where it would be inserted, and releasing SHALL move it there. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the order unchanged. The tab order SHALL be independent of the study list: reordering tabs SHALL NOT reorder the study list or the config, and reordering studies SHALL NOT reorder tabs. Each pane's tab order SHALL be saved with the layout and SHALL NOT mark the config as having unsaved changes.

#### Scenario: Reorder by dragging
- **WHEN** the tabs are `a`, `b`, `c` and the user drags `c` to between `a` and `b`
- **THEN** the tabs are `a`, `c`, `b`, and the study list and the config keep their order

#### Scenario: Press without moving activates
- **WHEN** the user presses tab `b` and releases without moving
- **THEN** `b` becomes active and the order is unchanged

#### Scenario: Cancel a tab drag
- **WHEN** the user is dragging a tab and presses Escape
- **THEN** the drag ends and the tab order is unchanged

### Requirement: Workspace tiles
Each study tab (see "Study tabs") SHALL hold zero or more tiles of its study, arranged in areas (see "Split areas"). Within an area, tiles SHALL be stacked vertically, each spanning the area's width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down within its area, to move it elsewhere by dragging (see "Dragging a tile"), and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Selecting a study in the list SHALL activate its tab, in whichever pane holds it, and SHALL NOT add, remove, reorder or change any tile. Each pane's strip SHALL offer **+ Add tile…** for that pane's active tab, listing only tiles of that tab's study that it does not show: for an `op` study its values tile, for a `tran` study each probe that no waveform tile shows as a trace (see "Waveform tile"), named by the probe. While nothing is left to add, the action SHALL be disabled. A tile added this way SHALL be placed at the end of the tab's bottom-right area. A tab with no tiles SHALL say that running the study adds its results here, and, for a study the UI can run, SHALL offer a button that runs it.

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

#### Scenario: Add tile per pane
- **WHEN** the left pane's active tab is `tran` study `a` and the right pane's is `tran` study `b`
- **THEN** the left strip's **+ Add tile…** offers only `a`'s probes and adds to `a`'s tab, and the right strip's offers only `b`'s

### Requirement: Dragging a tile
The user SHALL be able to move a tile by dragging it, starting on the drag grip at the top of its side bar or on any part of the side bar that is not a control. Pressing a side bar control SHALL activate that control and SHALL NOT start a drag.

A tile SHALL be dragged only within its tab: the places offered SHALL all be in that tab, and no tab strip, other tab or other pane SHALL accept it. A tile drag SHALL NOT offer the pane places of a tab drag (see "Moving tabs between panes"). While a tile is dragged, the tab SHALL highlight the place where it would be dropped under the pointer, and the tile being dragged SHALL be shown as moving. The places offered SHALL be:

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
- **WHEN** the user drags a tile over its pane's tab strip
- **THEN** no place is highlighted there, and releasing the pointer leaves the layout unchanged

#### Scenario: Moved tile keeps its state
- **WHEN** a waveform tile in x-group `X1`, zoomed to 0.2 ms–0.3 ms with X cursors shown, is dragged into another area
- **THEN** it is still in `X1`, still shows 0.2 ms–0.3 ms with its X cursors, and still plots its latest run

#### Scenario: No drop in another pane
- **WHEN** two panes are side by side and the user drags a tile from the left pane over the right pane
- **THEN** no place is highlighted in the right pane, and releasing the pointer there leaves the layout unchanged

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into panes and the sizes of those splits, which pane is active, each pane's tabs in their order and its active tab, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile (each trace's probe, its kind (voltage or current) and whether it is hidden), its selected trace and its x-group, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A layout saved before panes existed SHALL load as a single pane holding its tabs in their saved order, with its active tab. A study that the saved layout does not mention SHALL get an empty tab at the end of the active pane's strip, and saved tabs of studies not in the loaded config SHALL be dropped, along with any pane left with no tabs. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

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

#### Scenario: Panes restored
- **WHEN** the workspace has two panes side by side, the left holding `a` and `b` with `b` active and the right holding `c`, the user has widened the left pane, the right pane is active, and the user reloads the page and reopens the project
- **THEN** the same two panes are shown at the same widths with the same tabs in the same order, `b` and `c` active in their panes, and the right pane active

#### Scenario: Single-pane layout migrated
- **WHEN** the browser holds a layout saved before panes existed, with tabs `t` then `s` and `s` active
- **THEN** opening the project shows one pane with tabs `t` then `s`, `s` active, each tab with its saved tiles

#### Scenario: Removed study empties a pane
- **WHEN** the saved layout's right pane holds only `c`'s tab and the config, edited outside the UI, no longer has study `c`
- **THEN** opening the project shows only the other panes, and no empty pane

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
| Waveform tile side bar: Add trace | `vital_signs` |
| Trace chip: show or hide the trace | `visibility` while shown, `visibility_off` while hidden |
| Trace chip: remove the trace | `close` |
| Plot label: position field, in the selected trace's colour | `trip_origin` |
| Workspace pane strip: split menu | `splitscreen_right` |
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

#### Scenario: Trace chip icons
- **WHEN** a waveform tile has traces `/in`, shown, and `/out`, hidden
- **THEN** the `/in` chip's toggle shows `visibility`, the `/out` chip's toggle shows `visibility_off`, each chip's remove button shows `close`, and the side bar's Add trace button shows `vital_signs`, each with a tooltip and an accessible name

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

#### Scenario: Split menu icon
- **WHEN** the user looks at the end of a pane's tab strip
- **THEN** the split menu shows the `splitscreen_right` icon, with a tooltip and an accessible name saying it splits the pane
