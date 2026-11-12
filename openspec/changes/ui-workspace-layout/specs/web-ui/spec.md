## ADDED Requirements

### Requirement: Three-panel layout
When a project config is open, the UI SHALL show three panels side by side, left to right: the **study list**, the **config** panel for the selected study, and the **workspace**. The config panel SHALL hold the study's editors only and SHALL NOT show run results. Every editor in the config panel SHALL be usable without horizontal scrolling at the panel's minimum width of 280 px; editors MAY wrap or stack their fields to fit. The workspace SHALL take the remaining width.

#### Scenario: Three panels shown
- **WHEN** the user opens a project that has a config
- **THEN** the study list, the config panel and the workspace are shown left to right

#### Scenario: No results in the config panel
- **WHEN** an `op` study has run and is selected
- **THEN** the config panel shows its editors but no results table, and its values appear in the workspace

#### Scenario: Narrow config panel
- **WHEN** the config panel is at its minimum width and the selected study has parameters and sources
- **THEN** every parameter and source field can be read and edited without scrolling the panel horizontally

### Requirement: Collapsible and resizable side panels
The study list and the config panel SHALL each be resizable by dragging the divider on their right edge, and SHALL each be collapsible to a narrow rail and expandable again from that rail. Collapsing a panel SHALL give its width to the workspace and SHALL NOT discard unsaved edits or change the selected study. Each panel's width and collapsed state SHALL be remembered in browser storage and restored on the next page load; when browser storage is unavailable the UI SHALL still work, using default widths with both panels expanded.

#### Scenario: Collapse the config panel
- **WHEN** the user collapses the config panel while it has unsaved edits
- **THEN** the panel shrinks to a rail, the workspace widens, and the unsaved-changes indicator is still shown

#### Scenario: Expand from the rail
- **WHEN** the user activates a collapsed panel's rail
- **THEN** the panel is restored to its previous width with its content unchanged

#### Scenario: Panel state restored
- **WHEN** the user collapses the study list, resizes the config panel and reloads the page
- **THEN** the study list is still collapsed and the config panel has the width it was given

### Requirement: Workspace tiles
The workspace SHALL hold zero or more tiles stacked vertically, each spanning the workspace width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and id in its header. Tiles SHALL NOT depend on which study is selected: selecting a study in the list SHALL NOT add, remove, reorder or change any tile. The workspace SHALL offer an action to add a tile for a chosen study that has none. An empty workspace SHALL show a hint that running a study adds its results here.

#### Scenario: Selection does not change tiles
- **WHEN** the workspace shows tiles for studies `a` and `b` and the user selects study `c`
- **THEN** the config panel shows `c` and the workspace still shows the tiles for `a` and `b`, unchanged

#### Scenario: Close a tile
- **WHEN** the user closes the tile for study `a`
- **THEN** the tile is removed from the workspace, and study `a` and its last result are unchanged

#### Scenario: Reorder tiles
- **WHEN** the workspace shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** study `a` has run, its tile was closed, and the user adds a tile for `a`
- **THEN** a tile for `a` is shown with its last result

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error) and, for a successful `op` study, a table with one row per probed net and its value in volts; for a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so. When an `op` study runs and the workspace has no tile for it, the UI SHALL add a values tile for that study at the bottom of the workspace. When the workspace already has a tile for the study, running it SHALL update that tile in place, keeping its position and height.

#### Scenario: Run adds a tile
- **WHEN** the user runs study `op` and the workspace has no tile for it
- **THEN** a values tile for `op` is added at the bottom of the workspace, showing its status and, on success, its probed values

#### Scenario: Re-run updates in place
- **WHEN** the workspace has a values tile for `op` in the second position and the user runs `op` again
- **THEN** the same tile shows the new values and is still second, with the same height

#### Scenario: Run all adds tiles in order
- **WHEN** the user runs all studies, the config has `op` studies `a` and `b`, and the workspace has no tiles
- **THEN** values tiles for `a` and `b` are added in that order

### Requirement: Tile lifecycle follows the study
When a study's id is changed in the editor, every tile referring to the old id SHALL refer to the new id and keep showing that study's last result. When a study is deleted, or a tile refers to an id that is not in the loaded config, the tile SHALL remain in place and SHALL say that the study is not in the config, until the user closes it. Saving, reloading or overwriting the config SHALL NOT remove tiles.

#### Scenario: Study renamed
- **WHEN** the workspace has a tile for study `dc1` and the user changes that study's id to `dc2`
- **THEN** the tile now shows `dc2` with the result previously shown for `dc1`

#### Scenario: Study deleted
- **WHEN** the workspace has a tile for study `a` and the user deletes study `a`
- **THEN** the tile stays where it was and states that study `a` is not in the config

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (which tiles exist, which study each refers to, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values SHALL NOT be saved: a restored tile SHALL show that its study has not run yet. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

#### Scenario: Layout restored after reload
- **WHEN** the workspace has tiles for `a` then `b` and the user reloads the page and reopens the project
- **THEN** tiles for `a` then `b` are shown with their previous heights, each saying its study has not run yet

#### Scenario: Layout per project
- **WHEN** project `x` has a tile for study `op` and the user opens project `y`
- **THEN** the workspace shows `y`'s saved layout (or is empty), and reopening `x` shows its tile again

#### Scenario: Config not touched
- **WHEN** the user rearranges tiles
- **THEN** the project config is not marked as having unsaved changes and no file under the root is written

## MODIFIED Requirements

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with one row per probed net and its recorded value in volts; for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies, and are not persisted across page reloads.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table
