## MODIFIED Requirements

### Requirement: Chart traces
A waveform tile SHALL hold one or more traces in order, all probes of its study, each probe and kind at most once. Each trace SHALL be drawn in its own colour, taken in trace order from a palette for the UI's theme whose colours are distinct from one another and from the plot's background, grid and cursors.

The tile's plot label SHALL show a chip for each trace, in trace order, stacked one per row and right-aligned over the top-right corner of the plot, holding the trace's probe in its colour, a show/hide toggle and a remove button, with a thin, dim separator between the probe and the buttons. Exactly one trace SHALL be **selected**, shown by its chip's selected style; a tile starts with its first trace selected. Clicking a chip outside its buttons SHALL select that trace. The selected trace SHALL set which value axis the Y cursors, Shift+wheel zoom and the crosshair's horizontal line use (see "Y cursors", "Plot navigation" and "Hover crosshair").

The show/hide toggle SHALL hide or show its trace. A hidden trace SHALL draw no line, SHALL be left out of fitting, the readout and export, and its chip SHALL be shown dimmed. A value axis whose traces are all hidden SHALL be hidden. A hidden trace SHALL stay selectable, and hiding the selected trace SHALL keep it selected.

The remove button SHALL remove its trace from the tile. When the selected trace is removed, the next trace SHALL be selected, or the previous one when it was last. Removing a tile's last trace SHALL close the tile.

The side bar's **Traces** button SHALL open the tile's traces menu: a checklist of the study's probes that the tile can hold. At its top, a filter field SHALL take focus when the menu opens; typing SHALL narrow the list to probes whose names, as their chips would show them, contain the typed text, ignoring case. The down arrow SHALL move from the filter field into the list, and Enter in the filter field SHALL toggle the first entry listed. The list SHALL show the tile's traces first, checked, in trace order; then a separator; then the study's other probes, unchecked, voltage probes first and then current probes, each kind in the study's order. Entries SHALL be named as their chips would be. In an AC tile the list SHALL hold only probes of the kind its traces already have (see "AC waveform tiles").

Checking an entry SHALL add its probe as a shown trace at the end of the tile's traces, without changing the selection. Unchecking an entry SHALL remove that trace as its chip's remove button does, except that the entry of a tile's only trace SHALL be shown checked and disabled, so the menu never empties the tile. The menu SHALL stay open after an entry is toggled, and SHALL keep each entry where it was until the menu is reopened or the filter changes, so that toggling an entry does not move the list under the pointer. Escape or a press outside the menu SHALL close it. The traces menu SHALL only change which traces the tile holds: showing and hiding a trace SHALL stay on its chip. While the study is not in the config, Traces SHALL be disabled.

The menu's header SHALL hold, after the filter field, an expand button that turns the menu into the tile's **traces panel**: the same filter field and checklist, docked inside the tile between the side bar and the plot, at a fixed width. While the panel is open the plot SHALL narrow to make room for it; when the tile is too narrow for both the panel and the plot's smallest width, the panel SHALL be drawn over the plot's left part instead. The panel SHALL have a close button in its header, which SHALL close the panel; it SHALL NOT return to a floating menu. While the panel is open, the Traces button SHALL show as on, and activating it SHALL close the panel. Every control in the menu and in the panel SHALL be reachable by keyboard.

#### Scenario: Traces in their own colours
- **WHEN** a tile has traces `/in` and `/out`
- **THEN** `/in` and `/out` are drawn in different colours, and each chip shows its probe in its trace's colour

#### Scenario: First trace selected
- **WHEN** a tile is added for `/in` and the user checks `/out` in its traces menu
- **THEN** `/in` stays selected and `/out` is added after it

#### Scenario: Select a trace
- **WHEN** a tile has traces `/in` and `/out` with `/in` selected and the user clicks the `/out` chip
- **THEN** `/out` is selected and `/in` is not

#### Scenario: Hide a trace
- **WHEN** the user hides `/out` in a tile with traces `/in` and `/out`
- **THEN** `/out` draws no line, its chip is dimmed and shows `visibility_off`, the value axis fits `/in` alone, and the readout has no entries for `/out`

#### Scenario: Axis hidden with its traces
- **WHEN** a tile has traces `/out` and `I(L1)` and the user hides `I(L1)`
- **THEN** the ampere axis is hidden and `/out` is plotted against the volt axis alone

#### Scenario: Remove the selected trace
- **WHEN** a tile has traces `/in`, `/out` and `I(L1)` with `/out` selected and the user removes `/out`
- **THEN** the tile has `/in` and `I(L1)`, and `I(L1)` is selected

#### Scenario: Remove the last trace
- **WHEN** a tile has only the trace `/in` and the user removes it
- **THEN** the tile is closed

#### Scenario: Traces menu lists the tile's traces first
- **WHEN** study `tr` probes `/in`, `/out` and current `L1`, a tile shows `/out`, and the user opens Traces
- **THEN** the menu lists `/out`, checked, then a separator, then `/in` and `I(L1)`, unchecked

#### Scenario: Add a trace from the menu
- **WHEN** the user checks `I(L1)` in that menu
- **THEN** `I(L1)` is added at the end of the tile's traces, plotted against an ampere axis on the right, `/out` stays selected, the menu stays open, and `I(L1)` stays where it was in the list, now checked

#### Scenario: Remove a trace from the menu
- **WHEN** a tile has traces `/in`, `/out` and `I(L1)` with `/out` selected, and the user unchecks `/out` in its traces menu
- **THEN** the tile has `/in` and `I(L1)`, `I(L1)` is selected, and the menu stays open

#### Scenario: Last trace cannot be unchecked
- **WHEN** a tile has only the trace `/in` and the user opens Traces
- **THEN** `/in` is shown checked and disabled, and the tile cannot be emptied from the menu

#### Scenario: Filter the list
- **WHEN** study `tr` probes `/in`, `/out` and `/out2`, and the user opens Traces and types `OUT`
- **THEN** the list shows only `/out` and `/out2`, and pressing Enter toggles `/out`

#### Scenario: Hiding stays on the chip
- **WHEN** a tile has traces `/in` and `/out`, `/out` hidden, and the user opens Traces
- **THEN** both are listed checked, and `/out` stays hidden

#### Scenario: Expand to the traces panel
- **WHEN** the user opens Traces and activates its expand button
- **THEN** the menu closes, the traces panel opens between the side bar and the plot with the same filter and list, and the plot narrows

#### Scenario: Close the traces panel
- **WHEN** the traces panel is open and the user activates its close button
- **THEN** the panel closes, no menu opens, and the plot takes the tile's full width again

#### Scenario: Panel over a narrow plot
- **WHEN** the traces panel is open on a tile too narrow for both the panel and the plot
- **THEN** the panel is drawn over the left part of the plot and the plot keeps its width

#### Scenario: Nothing left to add
- **WHEN** a tile shows every probe of its study and the user opens Traces
- **THEN** every entry is checked and no separator or unchecked entry is shown

### Requirement: Tile side bar and layout
No tile SHALL have a header row. Every tile SHALL have a narrow side bar along its left edge, holding a drag grip at the top (see "Dragging a tile"), then the study's run status, then the tile's controls. A waveform tile's side bar SHALL hold, top to bottom: the tile's x-group badge; Fit; the X-cursor and Y-cursor toggles; the export menu button; Traces (see "Chart traces"); tile settings (see "Plot grid" and "AC tile settings"); and move up, move down and close. A values tile's side bar SHALL hold move up, move down and close, and the tile SHALL show the study's name and type as a title above its table. The x-group badge SHALL show the group's label and, when activated, SHALL open a menu to move the tile into another existing x-group or into a new one. Every side bar control SHALL be reachable by keyboard.

When a tile is too short for all of its side bar controls, the controls that do not fit SHALL be hidden from the bottom of the bar upward, and an overflow button SHALL take the last place in the bar. The overflow button SHALL open a menu that lists every hidden control in the bar's order, each doing what its button does: a toggle shows whether it is on, a control that is unavailable is shown disabled, and the x-group and export choices are listed directly; tile settings opens the same settings as its button, and Traces is listed as a single entry, **Traces…**, which opens the tile's traces panel (see "Chart traces"). As the tile grows, hidden controls SHALL return to the bar, and the overflow button SHALL disappear once every control fits. The grip and the status SHALL always stay in the bar.

A waveform tile's plot SHALL fill the tile apart from the side bar, the traces panel while it is open (see "Chart traces"), and, while it has entries, the readout along the tile's bottom edge. Each plot SHALL keep its own time axis tick labels.

Each of a plot's value axes SHALL be wide enough to show its longest tick label in full, and SHALL grow or shrink as its labels change (for example when the value axis is zoomed into a small range). All waveform tiles in the same area SHALL draw their left value axes at the same width, the widest that any of them needs, and likewise their right value axes, so that their plotting areas line up on both sides; while any tile in the area has a right axis, a tile without one SHALL leave that width empty on its right. Tiles in other areas SHALL NOT change those widths. A tile whose traces panel is open SHALL use the same axis widths, and its plotting area SHALL start further right by the panel's width.

The plot label SHALL be drawn in two parts, each on a translucent background so the trace stays visible beneath it. The plot SHALL keep a band above its plotting area for the first part, which SHALL be aligned with the plotting area's left edge and SHALL show the study's name and type, then the position field: a `trip_origin` ring in the selected trace's colour, then the hover time and the selected trace's value (see "Hover crosshair"), each in a fixed width so the label does not shift as the pointer moves. The second part SHALL start at the plotting area's top-right corner and SHALL show a chip for each of the tile's traces (see "Chart traces") as a legend: one chip per row, in trace order from the top, each right-aligned to the plotting area's right edge, whether or not the chips would fit side by side. The first part SHALL stay on one line, and when the plot is narrow it SHALL be drawn over the legend rather than wrap; the position field SHALL NOT wrap, and only the study's name SHALL be shortened when the first part is wider than the tile. The legend SHALL NOT capture pointer input outside its chips: pressing, dragging or turning the wheel over it there SHALL act on the plot beneath. The band above the plotting area SHALL NOT pan or zoom the plot.

The readout (see "X cursors", "Y cursors" and "Gate measurements") SHALL run along the tile's bottom edge, below the time axis, in a smaller type than the body text, and SHALL scroll sideways when its entries do not fit the tile's width. It SHALL show the selected trace only, in at most two lines: a first line with the X cursor times, ΔX, 1/ΔX and the Y cursors, and, while the X cursors are shown and the selected trace is drawn, a second line starting with the trace's probe in its colour and holding its values at X1 and X2 and its gate measurements. Each label and each value SHALL have its own column, shared by both lines, with labels and values right-aligned, so that the two lines line up. Each time and each value SHALL take a fixed width, wide enough for any value it can show, so that entries do not shift sideways as the values change, including while a cursor is dragged. It SHALL be shown only while it has entries. A notice such as an export error SHALL be shown on its own line just above the readout position, and dismissing it SHALL return the space to the plot.

#### Scenario: No header row
- **WHEN** a waveform tile for `/out` of the `tran` study named `Step` is shown
- **THEN** the tile has no header row, its side bar is on its left edge, and `Step`, `tran` and `/out` appear in the label over the plot

#### Scenario: Side bar controls
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows the grip, its status, its x-group badge, Fit, the X and Y cursor toggles, the export menu button, Traces, tile settings, and move up, move down and close

#### Scenario: Group badge moves the tile
- **WHEN** a tile is in x-group `X2` and the user opens its badge and chooses `X1`
- **THEN** the tile joins `X1` and its badge shows `X1`

#### Scenario: Label does not block the plot
- **WHEN** the user starts a drag on the legend, outside its chips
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
- **THEN** the bar shows the grip, the status, the x-group badge, Fit and the overflow button, and the overflow menu lists X cursors, Y cursors, each export choice, Traces…, Tile settings, Move up, Move down and Close

#### Scenario: Overflow toggle shows its state
- **WHEN** the X cursors toggle is folded into the overflow menu and the X cursors are shown
- **THEN** the menu shows X cursors as on, and choosing it hides the X cursors

#### Scenario: Controls return as the tile grows
- **WHEN** a tile with folded controls is made tall enough for all of them
- **THEN** every control is back in the side bar and the overflow button is gone

#### Scenario: Readout lines up
- **WHEN** X and Y cursors are shown in a tile whose selected trace is `/out`
- **THEN** its readout shows two lines, the cursor times, ΔX, 1/ΔX and the Y cursors, then `/out` with its values at X1 and X2 and its gate measurements, with each label and value right-aligned in a column shared by both lines

#### Scenario: Right axes line up
- **WHEN** an area holds a tile with traces `/out` and `I(L1)` and a tile with only `/in`
- **THEN** both tiles' plotting areas start and end at the same horizontal positions, the second leaving the right axis's width empty

#### Scenario: Traces from the overflow menu
- **WHEN** Traces is folded into a tile's overflow menu and the user chooses Traces…
- **THEN** the tile's traces panel opens

### Requirement: Material Symbols icons for icon-only controls
Every icon-only control in the web UI SHALL show a Material Symbols (Outlined) icon and no Unicode glyph or text, as listed below. Each icon SHALL take the color of its control's text and be sized to the control's text line. Each icon-only button SHALL have a tooltip and an accessible name that say what it does, and the icon itself SHALL be hidden from assistive technology. Icons SHALL be served with the UI and SHALL NOT need network access.

| Control | Icon |
|---|---|
| Studies or Config panel: collapse button in the panel header | `left_panel_close` |
| Studies or Config panel: collapsed rail (expand) | `left_panel_open` |
| Simulator settings entry | `settings`, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open |
| Source row: stimulus editor toggle | `expand_content` while the editor is collapsed, `collapse_content` while it is expanded |
| Config panel section title bar: expand/collapse toggle | `expand_circle_down` while the section is collapsed, `expand_circle_up` while it is expanded |
| Config panel section title bar: copy from another study | `content_copy` |
| Every control that deletes or removes an item: study delete, simulator option, parameter entry (any kind), PWL point, source | `delete` |
| Voltage or current probe table row: remove | `close` |
| Voltage or current probe table: insert a row (the bubble on the insertion bar) | `add_circle` |
| Parameter grid setting line (one setting of a part or model entry): remove | `remove` |
| Parameter grid entry or source table row: drag handle | `drag_indicator` |
| Study list entry: run | `play_circle` |
| Study list entry: run the study's sweep | `playlist_play` |
| Study list entry: cancel a running sweep | `stop_circle` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Waveform tile side bar: Fit | `fit_screen` |
| Waveform tile side bar: X cursors toggle / Y cursors toggle | `width` / `height` |
| Waveform tile side bar: export menu | `download` |
| Values tile side bar: sweep data download menu | `download` |
| Tile side bar: overflow menu of folded controls | `more_horiz` |
| Tile side bar: drag grip | `drag_indicator` |
| Waveform tile side bar: Traces | `vital_signs` |
| Traces menu: expand to the traces panel | `left_panel_open` |
| Traces panel: close | `close` |
| Waveform tile side bar: tile settings | `tune` |
| Trace chip: show or hide the trace | `visibility` while shown, `visibility_off` while hidden |
| Trace chip: remove the trace | `close` |
| Plot label: position field, in the selected trace's colour | `trip_origin` |
| Workspace pane strip: split menu | `splitscreen_right` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |

Text-labelled buttons (for example **Save**, **Run selected**, **Export netlist**) SHALL keep their text. The X-group badge in a waveform tile's side bar is text-labelled and SHALL show its group's label as text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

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
- **THEN** each probe row's remove button shows `close`, not `delete`, with the accessible names "Remove voltage probe out" and "Remove current probe R1"

#### Scenario: Insertion bubble icon
- **WHEN** the mouse is over the boundary between two rows of a probe table
- **THEN** the insertion bubble shows `add_circle`, with a tooltip and an accessible name such as "Insert voltage probe above out"

#### Scenario: Parameter rows use minus
- **WHEN** a component entry for `XRV1` has param `POS`
- **THEN** the `POS` line's remove button shows `remove` with the accessible name "Remove setting POS", the entry's own remove button shows `delete` with the accessible name "Remove entry XRV1", and its drag handle shows `drag_indicator`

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
- **THEN** the `/in` chip's toggle shows `visibility`, the `/out` chip's toggle shows `visibility_off`, each chip's remove button shows `close`, and the side bar's Traces button shows `vital_signs`, each with a tooltip and an accessible name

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

#### Scenario: Section title bar icons
- **WHEN** the Probes section is expanded and another study has probes
- **THEN** its title bar starts with a toggle showing `expand_circle_up` and ends with a button showing `content_copy`, each with a tooltip and an accessible name, and collapsing the section changes the toggle to `expand_circle_down`

#### Scenario: Tile settings icon
- **WHEN** a waveform tile is shown
- **THEN** its side bar's tile settings button shows `tune`, with a tooltip and an accessible name saying it opens the tile's settings

#### Scenario: Cancel icon on a running sweep
- **WHEN** study `a`'s sweep is running
- **THEN** its study list entry shows a `stop_circle` button named "Cancel a" in place of the `playlist_play` Run sweep button, and its Run button is disabled

#### Scenario: Traces menu and panel icons
- **WHEN** the user opens a tile's Traces menu and expands it to the traces panel
- **THEN** the menu's expand button showed `left_panel_open`, and the panel's close button shows `close`, each with a tooltip and an accessible name

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into panes and the sizes of those splits, which pane is active, each pane's tabs in their order and its active tab, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile and sweep plot tile (each trace's probe, its kind (voltage or current) and whether it is hidden, and for an AC tile whether its magnitude and its phase are shown), its selected trace, its x-group, whether its traces panel is open (see "Chart traces"), whether it shows its grid, for an AC tile its settings (see "AC tile settings"), and for a tile of a swept study its sweep view (its family axis, its slice values, its subset and its curve colour scheme, and for a sweep plot tile its x axis and x scale; see "Sweep role bar", "Family view", "Family colours and legend", "Op sweep plot roles" and "Op sweep plot x scale"), their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before tiles had a grid setting or AC settings SHALL load with the grid shown and, for an AC tile, the default settings. A layout saved before tiles had a traces panel SHALL load with every panel closed. A layout saved before tiles had a sweep view, or whose sweep view names axes the sweep does not have, SHALL load with the default roles (see "Sweep role bar"), and a sweep plot tile whose saved x axis or x scale the sweep does not have SHALL load with the default x axis or x scale (see "Op sweep plot roles" and "Op sweep plot x scale"). A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A layout saved before panes existed SHALL load as a single pane holding its tabs in their saved order, with its active tab. A study that the saved layout does not mention SHALL get an empty tab at the end of the active pane's strip, and saved tabs of studies not in the loaded config SHALL be dropped, along with any pane left with no tabs. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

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

#### Scenario: Traces panel restored
- **WHEN** a waveform tile's traces panel is open and the user reloads the page and reopens the project
- **THEN** the tile is restored with its traces panel open, and a tile whose panel was closed is restored with it closed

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

#### Scenario: AC tile settings restored
- **WHEN** an AC tile shows magnitude in dBm at 600 Ω, phase in radians, a linear frequency axis and no grid, and its trace `/out` shows only its magnitude, and the user reloads the page and reopens the project
- **THEN** the tile has the same settings, and `/out` still shows only its magnitude

#### Scenario: Layout without tile settings
- **WHEN** the browser holds a layout saved before tiles had grid or AC settings, with a waveform tile of `ac` study `bode`
- **THEN** opening the project shows that tile with its grid shown and the default AC settings

#### Scenario: Sweep view restored
- **WHEN** a waveform tile of a `tran` sweep study over `R1` and `C1` has family `C1`, slice `R1` at `2k`, subset every 2nd and gradient colours, and the user reloads the page and reopens the project
- **THEN** once the study's results are restored, the tile shows family `C1`, slice `R1` at `2k`, the every-2nd subset and gradient colours

#### Scenario: Sweep plot tile restored
- **WHEN** a sweep plot tile of an `op` sweep over `R1` and `C1` has x `C1` on a log scale and family `R1`, and the user reloads the page and reopens the project
- **THEN** the tile is restored with its traces, and once the study's results are restored it shows x `C1` on a log scale and family `R1`

### Requirement: Sweep role bar
A waveform tile of a `tran` or `ac` study whose latest result is a sweep with at least one finished point SHALL show a role bar above its plot.

**Axes.** The bar SHALL offer the sweep's enabled axes as it ran.
- Each axis SHALL be named by its target's column name. A zipped axis is one axis, named by its columns joined with `, `.
- An axis's values SHALL be those that appear in the sweep's finished points, in point order.
- A zipped axis's values are tuples, shown joined with `, `. Values SHALL be shown as in the points table.

**Short values.** In the role bar, the head label, the legend and the readout, a value that is a plain decimal number with more than 3 decimal places SHALL be shown rounded to 3 decimal places, or to 3 significant digits when its magnitude is below 0.1 (`0.56234132519` as `0.562`, `0.000123456` as `0.000123`). Other values, such as `10`, `2k` or `1e-9`, SHALL be shown as they are. The full value SHALL be in the element's tooltip. Exports (CSV headers, the PNG, file names) SHALL use full values.

**Menus.** The bar's menus (probe, family, subset and slice axis) SHALL be drop-down lists styled like the UI's other drop-down lists.

**Probe.** While the family is an axis, the bar SHALL begin with the probe the family plots: the tile's selected trace, named and coloured as its chip. When the tile has more than one trace, it SHALL be a menu of the tile's traces, and choosing one SHALL make it the selected trace. Traces SHALL be added and removed through the tile's traces menu or panel (see "Chart traces" and "Family view"), not through this menu. With one trace left, the probe SHALL be shown as its name, not a menu. In an AC tile it SHALL be followed by the trace's magnitude and phase toggles (see "AC waveform tiles").

**Roles.** Every axis SHALL have one role:
- **Family:** at most one axis. The bar's `family` menu SHALL offer `none` and each axis.
- **Slice:** every axis that is not the family. Each slice SHALL be shown, in sweep order, as a menu naming its axis followed by a stepper: a previous button, its current value, and a next button.
  - The steppers SHALL NOT wrap: the previous button is disabled at the first value, and the next button at the last.
  - Their accessible names SHALL be "Previous <axis> value" and "Next <axis> value".
  - The current value SHALL be shown in a field of fixed width, so the stepper does not move as the value changes.

**Changing roles.** Choosing an axis that already has another role SHALL swap the two roles.
- An axis that leaves the family becomes a slice at the selected curve's value (see "Family highlight and readout").
- An axis that leaves a slice for the family makes its slice value the selected curve.
- Choosing `none` turns the family axis into a slice in the same way.

**Defaults.** Until the user changes them, a tile's family SHALL be the sweep's first enabled axis, and each slice SHALL be at its first value. These defaults also apply when the tile's saved roles name an axis the sweep does not have, or a slice value it does not have.

**Family `none`.** When the family is `none`, the tile SHALL plot the single point at its slice values as a single run of the study, including its traces, readout and exports.
- Its head label SHALL name the point, e.g. `point 4: R1=2k, C1=10n`.
- When that point failed, the tile SHALL show the point's error. When it has not finished, the tile SHALL say so.

**Head label.** With a family axis, the tile's head label SHALL name the slice values, e.g. `C1=10n`.

**x-groups.** Changing a slice value SHALL set the same value on every other tile in the tile's x-group that has the same axis as a slice. A tile that joins an x-group SHALL take that group's slice values for the axes they share. Family and subset SHALL NOT be shared.

**Other behaviour.**
- Changing roles or slice values SHALL keep the tile's x range, cursors and selected trace.
- A tile of a study whose latest result is not a sweep SHALL show no role bar.

#### Scenario: Default roles
- **WHEN** a `tran` sweep of `R1` over `1k`, `2k`, `3k` and `C1` over `1n`, `10n` has finished, and the study's tile has no saved roles
- **THEN** the tile's bar shows `family: R1` and `slice: C1` at `1n`, and the tile plots three curves, one per `R1` value, at `C1` = `1n`

#### Scenario: Step a slice
- **WHEN** the user activates "Next C1 value" on that tile
- **THEN** the slice shows `10n`, the curves are those of the points with `C1` = `10n`, and the next button is disabled

#### Scenario: Swap family and slice
- **WHEN** the selected curve is `R1` = `2k` and the user chooses `C1` in the family menu
- **THEN** the family is `C1`, `R1` becomes a slice at `2k`, and the tile plots two curves, one per `C1` value, at `R1` = `2k`

#### Scenario: Family none plots one point
- **WHEN** the user chooses `none` in the family menu while the selected curve is `R1` = `3k` and `C1` is at `10n`
- **THEN** the tile plots the single point with `R1` = `3k` and `C1` = `10n`, with its traces, and its head label names that point

#### Scenario: Slices shared by the x-group
- **WHEN** two tiles of the study, for `/in` and `/out`, are in one x-group with `C1` as a slice, and the user steps `C1` to `10n` on `/in`
- **THEN** the `/out` tile's `C1` slice also shows `10n`

#### Scenario: Zipped axis
- **WHEN** a sweep zips `R1` and `C1` over `(1k, 1n)` and `(2k, 2n)` and also sweeps `V1`, and the tile's family is `V1`
- **THEN** the bar has one slice named `R1, C1` whose stepper walks `1k, 1n` then `2k, 2n`

#### Scenario: Remove a trace from the probe menu
- **WHEN** a family tile has traces `/in`, `/out` and `I(R1)`, with `/out` selected, and the user opens the bar's probe menu
- **THEN** the menu lists `/in`, `/out` and `I(R1)` with no `Remove` entries, choosing `I(R1)` makes it the plotted probe, and traces are removed from the tile's traces menu instead

### Requirement: Family view
While a tile's family is an axis, the tile SHALL plot one curve for each family value in its subset, at its slice values. Each curve SHALL be the tile's selected trace's probe and kind at the point whose values match. The data SHALL come from the sweep curves resource, for the tile's x range and plot width.

**Traces.** The tile's other traces SHALL be kept but not drawn. Its trace chips SHALL be replaced by the family legend (see "Family colours and legend"). Choosing family `none` SHALL show the tile's traces again. The traces menu and panel SHALL stay available, as in "Chart traces". Checking a probe SHALL first set the family to `none` (as choosing `none` in the family menu does), then add the trace. Unchecking a trace SHALL remove it without changing the family; when it was the selected trace, the next trace SHALL become the plotted probe, as in "Chart traces".

**AC.** In an AC tile, each curve SHALL show magnitude and phase in the tile's units. The selected trace's magnitude and phase toggles SHALL apply to every curve.

**Missing points.**
- A family value whose point failed SHALL draw no line, and its legend entry SHALL be marked as failed, with the error in its tooltip.
- A family value whose point has not finished SHALL draw no line until it finishes. Its legend entry SHALL be marked as pending.
- While the sweep runs, the tile SHALL add curves as their points finish.
- When no point at the slice values has finished `ok`, the plot SHALL say so.

**Subset.** The bar SHALL offer a subset menu after the family menu, with these choices:
- **All:** every family value.
- **Every nth:** every nth value, for a whole number n of at least 2, always including the first and last values.
- **Range:** the values from a chosen first value to a chosen last value.
- **Pick:** a chosen list of values.

**Thinning.**
- When All would show more than 20 curves, the tile SHALL show every nth value instead, with the smallest n that gives at most 20 curves.
- When any other subset would show more than 200 curves, it SHALL be thinned the same way to at most 200.
- When thinned, the bar SHALL show "showing <n> of <N>".

**Fitting.** Fitting the tile SHALL show the full x span of its drawn curves.

#### Scenario: Family plotted
- **WHEN** a finished `tran` sweep of `R1` over `1k`, `2k`, `3k` has a tile for `/out` with family `R1`
- **THEN** the tile draws three `/out` curves, and its legend names `1k`, `2k` and `3k`

#### Scenario: Other traces kept
- **WHEN** a tile with traces `/in` and `/out`, `/out` selected, shows a family
- **THEN** only `/out` curves are drawn

#### Scenario: Add trace off
- **WHEN** a tile with trace `/out` shows family `R1` with slice `C1=1n`, and the user checks `/in` in its traces menu
- **THEN** the family view is turned off: the tile's family is `none`, `R1` becomes a slice at the selected curve's value, and the tile draws `/out` and `/in` at that point

#### Scenario: Remove a trace in a family view
- **WHEN** a tile with traces `/in`, `/out` and `I(R1)`, `/out` selected, shows family `R1`, and the user unchecks `/out` in its traces panel
- **THEN** the family is still `R1`, and the tile plots `I(R1)` curves with `I(R1)` as the bar's probe

#### Scenario: Failed point leaves a gap
- **WHEN** the point with `R1` = `2k` failed
- **THEN** the tile draws the `1k` and `3k` curves, and the `2k` legend entry is marked as failed

#### Scenario: Curves appear while running
- **WHEN** a sweep is running and the point for `R1` = `3k` finishes
- **THEN** the tile adds the `3k` curve without the user doing anything

#### Scenario: Large family thinned
- **WHEN** the family axis has 101 values and the subset is All
- **THEN** the tile draws every 6th value plus the last, 18 curves including the first and last values, and the bar shows "showing 18 of 101"

#### Scenario: Every nth keeps the ends
- **WHEN** the family axis has 10 values and the subset is every 4th
- **THEN** the tile draws the 1st, 5th, 9th and 10th values

### Requirement: Op sweep plot tiles
A sweep plot tile SHALL plot probe values of an `op` study's latest sweep against one of its swept axes. It SHALL behave as a waveform tile, as described in "Waveform tile", "Chart traces", "Dragging a trace", "X-groups", "Plot navigation", "Hover crosshair", "X cursors", "Y cursors", "Cursor lines", "Plot grid", "Tile side bar and layout" and "Waveform export", with the x axis (see "Op sweep plot roles") in place of time, except as stated here and in "Op sweep plot roles", "Op sweep plot x scale", "Op sweep plot cursors and readout" and "Op sweep plot export". Where they differ, those requirements govern sweep plot tiles.

**Adding.** A sweep plot tile SHALL be added only from the tab's **+ Add tile…** (see "Workspace tiles"), starting with the chosen probe as its only trace, in a new x-group of its own, at the end of the tab's bottom-right area. Running an `op` study SHALL NOT add sweep plot tiles, and SHALL update the tab's sweep plot tiles in place.

**Traces.** A sweep plot tile's traces SHALL be probes of its study, voltages in volts and currents in amperes, on value axes as in "Waveform tile". The traces menu and panel (see "Chart traces") SHALL list the study's probes, voltages and currents together.

**Data.** The tile SHALL take each curve's values from the probe values of the sweep's finished points, with no further request to the server. While the sweep runs, the tile SHALL add each point's value as the point finishes.

**Drawing.** Each curve SHALL be drawn as straight lines joining its points in x order, with a marker at each point that finished `ok`.
- A point that failed or has not finished SHALL have no marker, and the line SHALL break there: it SHALL NOT join the points on either side of it.
- On an ordinal x scale, x order is the axis's value order (see "Op sweep plot x scale").

**Status.** In place of the plot, the tile SHALL show:
- while the study has not run since the page loaded, that it has not run yet;
- while its latest run is a sweep with no finished point, the sweep's progress;
- when its latest run was a single `op` run, that sweep plots need a sweep run;
- when its latest run failed before any point ran, the error;
- when no point at the tile's slice values finished `ok`, that there is nothing to plot at those values.

**Fitting.** Fit SHALL show the axis's full x span (on an ordinal scale, every value) and the value range of the drawn curves. While the user has not zoomed or panned since the tile's x range was last fitted, the x range SHALL be fitted again whenever points finish, including those of a new run of the sweep, so it covers every finished point.

#### Scenario: Add a sweep plot
- **WHEN** a finished `op` sweep of `R1` over `1k`, `2k`, `3k` probes `/out`, and the user chooses `/out` under **+ Add tile…**
- **THEN** a sweep plot tile for `/out` is added, plotting `/out` in volts against `R1`, with a marker at each of the three points joined by lines

#### Scenario: Run does not add sweep plots
- **WHEN** an `op` sweep study's tab has only its values tile and the user runs the study
- **THEN** the values tile shows the new points table and no sweep plot tile is added

#### Scenario: Failed point breaks the line
- **WHEN** the point with `R1` = `2k` failed
- **THEN** the tile draws markers at `1k` and `3k`, with no marker and no line between them

#### Scenario: Points appear while running
- **WHEN** a sweep plot tile is shown while its sweep runs and the point for `R1` = `3k` finishes
- **THEN** the tile adds the marker for `3k` and the line to it without the user doing anything

#### Scenario: Single run
- **WHEN** a sweep plot tile's study is run with its sweep disabled
- **THEN** the tile says that sweep plots need a sweep run, in place of the plot
