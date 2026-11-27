## MODIFIED Requirements

### Requirement: Workspace tiles
The workspace SHALL hold zero or more tiles stacked vertically, each spanning the workspace width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Tiles SHALL NOT depend on which study is selected: selecting a study in the list SHALL NOT add, remove, reorder or change any tile. The workspace SHALL offer an action to add a tile for a chosen study that has none; its choices SHALL name each study by its name and type, not its id. An empty workspace SHALL show a hint that running a study adds its results here.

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
- **WHEN** the workspace shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** study `a` has run, its tile was closed, and the user adds a tile for `a`
- **THEN** the add-tile choice names `a` by its name and type, and a tile for `a` is shown with its last result

### Requirement: Waveform tile
A waveform tile SHALL show one probe of one `tran` study, a voltage or a current. Its plot label SHALL show the study's name and type, and the probe: the net name for a voltage, `I(<entry>)` for a current. It SHALL NOT show the study's id. Its body SHALL plot the probe against time, with a time axis in seconds and a value axis in volts for a voltage or amperes for a current, both with SI-prefixed tick labels. Readouts and measurements in the tile SHALL use the same unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run did not record the tile's probe, that the probe is not in the latest run. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range or its size changes. When a `tran` study runs and the workspace has no waveform tile for that study, the UI SHALL add one waveform tile per probe at the bottom of the workspace, all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the workspace already has a waveform tile for the study, running it SHALL update its tiles in place, keeping their positions and heights, and SHALL NOT add tiles. The workspace's add-tile action SHALL also offer each probe of each `tran` study that has no waveform tile for that probe, named by the study's name and type and the probe; a tile added this way SHALL start in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and the workspace has no tile for `tr`
- **THEN** waveform tiles for `/in` then `/out` are added at the bottom of the workspace, in one x-group, and each plots its probe once the run succeeds

#### Scenario: Header without the id
- **WHEN** a waveform tile shows probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** its plot label shows `Step`, `tran` and `/out`, and not `k7q2m9xd`

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and the workspace has no tile for `tr`
- **THEN** a tile for `/out` and then a tile labelled `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

#### Scenario: Re-run updates in place
- **WHEN** the workspace has waveform tiles for `tr` and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same positions and heights, plot the new run, and no tile is added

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

### Requirement: X-groups
Every waveform tile SHALL belong to exactly one x-group. All tiles in an x-group SHALL show the same time range: zooming, panning or fitting the time axis in one tile SHALL apply to every tile in its group, and SHALL NOT change tiles in other groups. Each tile's voltage axis SHALL remain its own. Each tile's side bar SHALL show which x-group it belongs to, and SHALL let the user move the tile into another existing x-group or into a new x-group of its own; a tile that joins a group SHALL take on that group's time range. A group whose time range has not been set SHALL show the full time range of the first run it plots. Running a study SHALL NOT change its group's time range once set; fitting SHALL show the full time range of the group's runs.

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

#### Scenario: Re-run keeps the zoom
- **WHEN** a group is zoomed to 0.2 ms–0.3 ms and its study runs again
- **THEN** the group still shows 0.2 ms–0.3 ms, now plotting the new run

### Requirement: Plot navigation
In a waveform tile, turning the mouse wheel over the plot SHALL zoom the time axis in or out around the time under the pointer, and Shift+wheel SHALL zoom the voltage axis around the voltage under the pointer. Dragging in the plot SHALL pan the time axis, and SHALL also pan the voltage axis once the user has zoomed it. Dragging with Ctrl (Cmd on macOS) held SHALL zoom both axes to the dragged box. Pressing on a shown cursor's line or its label (see "X cursors" and "Y cursors") and dragging SHALL move that cursor and SHALL NOT pan or zoom; pressing anywhere else in the plot SHALL pan as described above. Double-clicking the plot, or the tile's Fit button, SHALL show the full time range of the group's runs and fit the voltage axis to the data. Until the user zooms or pans the voltage axis, it SHALL fit the data in the visible time range.

#### Scenario: Wheel zooms around the pointer
- **WHEN** the pointer is at 0.4 ms on a plot showing 0–1 ms and the user turns the wheel to zoom in
- **THEN** the plot shows a shorter time range that still has 0.4 ms at the same horizontal position

#### Scenario: Shift+wheel zooms voltage
- **WHEN** the user turns the wheel with Shift held over a plot
- **THEN** only the voltage axis zooms, and the time axis of the plot and its group is unchanged

#### Scenario: Drag pans time
- **WHEN** the user drags left across a plot whose voltage axis has not been zoomed
- **THEN** the plot and its group show a later time range of the same length, and the voltage axis fits the newly visible data

#### Scenario: Box zoom
- **WHEN** the user Ctrl-drags a box from 0.2 ms to 0.3 ms and from 1 V to 2 V
- **THEN** the group shows 0.2 ms–0.3 ms and that tile's voltage axis shows 1 V–2 V

#### Scenario: Fit
- **WHEN** a zoomed plot is double-clicked
- **THEN** its group shows the whole run and its voltage axis fits the data

#### Scenario: Dragging a handle moves the cursor
- **WHEN** X1 is shown and the user presses on X1's line halfway up the plot and drags to the right
- **THEN** X1 moves to the time under the pointer, and the time range of the plot and its group is unchanged

#### Scenario: Dragging away from a cursor pans
- **WHEN** X1 is shown and the user presses well away from any cursor line or label and drags
- **THEN** the plot and its group pan, and X1 keeps its time

### Requirement: Hover crosshair
While the pointer is over the plot of a waveform tile that is plotting a run, every tile in that tile's x-group SHALL show a crosshair: a vertical dashed line at the time under the pointer and a horizontal dashed line, in the same style, at its own probe's value at that time, interpolated from the data it is plotting, so that the two lines cross on its waveform. Each of those tiles SHALL also show that time and value in its plot label, after the probe, formatted as `<time>, <value>` with their units (for example `400µs, 1.25V`); the value SHALL NOT carry an approximation mark (such as `≈`), even where the plotted data is decimated, and SHALL be shown as `—` when unavailable. A tile SHALL NOT draw the horizontal line when its value at that time is unavailable or lies outside its visible value range; the vertical line is drawn regardless. While the pointer is over a cursor's line or label, no tile in the group SHALL draw the crosshair lines, and the time and value SHALL still be shown. The lines and the time and value SHALL disappear when the pointer leaves the plot, leaving the probe in the label. A tile with no run to plot SHALL show none of them.

#### Scenario: Crosshair synced across the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the pointer rests over `/in` at 0.4 ms
- **THEN** `/in` and `/out` each show a vertical line at 0.4 ms and a horizontal line at their own value at 0.4 ms, and `/clk` shows neither line

#### Scenario: Label shows time and value
- **WHEN** the pointer rests over a tile at 400 µs whose probe's plotted value there is 1.25 V, whether or not the plotted data is decimated
- **THEN** the tile's plot label shows `400µs, 1.25V` after the probe

#### Scenario: Value unavailable
- **WHEN** the hovered time is outside the time range of a tile's run
- **THEN** that tile shows the vertical line, no horizontal line, and a plot label whose hover value is `—`

#### Scenario: Value outside the visible range
- **WHEN** a tile's value at the hovered time lies above or below its visible value range
- **THEN** that tile shows the vertical line and the label with the value, but no horizontal line

#### Scenario: Crosshair leaves with the pointer
- **WHEN** the pointer leaves the plot
- **THEN** no tile in the group shows the crosshair lines, and each plot label shows only the study and probe

#### Scenario: No crosshair over a cursor
- **WHEN** X1 is shown and the pointer rests on X1's line at 0.4 ms
- **THEN** no tile in the group draws the crosshair lines, and each plot label still shows the time 0.4 ms and its value

### Requirement: X cursors
Each x-group SHALL have two time cursors, X1 and X2, which the user SHALL be able to show and hide from the side bar of any waveform tile in the group. Showing them SHALL show them in every tile of the group. When shown for the first time in a group, X1 and X2 SHALL be placed at one third and two thirds of the group's visible time range. Hiding and showing them again SHALL keep their previous times. Each X cursor SHALL be drawn as a vertical line in every tile of the group, with its name as a text label beside the line near the bottom of the plotting area, on the line's right, or on its left where the label would not fit on the right. Pressing on the line anywhere along its height, or on its label, and dragging in any tile SHALL move it in all of them (see "Cursor lines"). A cursor SHALL keep its time when the group is zoomed or panned, and is not drawn while its time is outside the visible range. While X1 and X2 are shown, each tile in the group SHALL show a readout with the times of X1 and X2, ΔX (X2 − X1), 1/ΔX in hertz (shown as unavailable when ΔX is zero), and its probe's value at X1 and at X2. X1 and X2 SHALL each be shown as `<time>, <value>` (for example `X1 12.5ms, 1.2V`), the value prefixed with `≈` while it is interpolated from the plotted data and shown as `—` when unavailable. While a cursor is being dragged, those values SHALL be interpolated from the data the tile is plotting. Once the cursor is released, they SHALL be replaced with the values from the server's full-resolution data (see "Gate measurements"). A cursor time outside the run's time range SHALL show its value as unavailable. A tile that moves into another x-group SHALL show that group's X cursors, if they are shown, and no longer those of its old group. Running a study SHALL NOT move its group's X cursors.

#### Scenario: Show X cursors for a group
- **WHEN** tiles for `/in` and `/out` share an x-group showing 0–1 ms and the user shows X cursors from the `/in` tile
- **THEN** both tiles show X1 at about 0.333 ms and X2 at about 0.667 ms, and each shows its readout

#### Scenario: Drag X1 in one tile
- **WHEN** the user drags X1's line in the `/out` tile from 0.333 ms to 0.2 ms
- **THEN** X1 is at 0.2 ms in both `/in` and `/out`, and both readouts show the new X1 time, ΔX and 1/ΔX

#### Scenario: Values refined on release
- **WHEN** the user releases X2 at a time where the plotted data is decimated
- **THEN** the readout's value at X2 is replaced with the value linearly interpolated between the run's two full-resolution samples around that time

#### Scenario: Cursor kept through zoom and re-run
- **WHEN** X1 is at 0.2 ms, the user zooms the group to 0.5–0.6 ms, and then runs the study again
- **THEN** X1 is not drawn but stays at 0.2 ms, and it is drawn again at 0.2 ms once the group shows that time

#### Scenario: Hide X cursors
- **WHEN** the user hides the X cursors from any tile in the group
- **THEN** no tile in the group shows X1, X2 or their readout

#### Scenario: X label beside the line
- **WHEN** X1 is shown at a time in the middle of the visible range
- **THEN** the label `X1` is drawn just right of X1's line, near the bottom of the plotting area, and no handle tab is drawn on the top edge

#### Scenario: X label flips at the right edge
- **WHEN** X2 is shown so close to the right edge of the plotting area that its label would not fit on its right
- **THEN** the label `X2` is drawn on the left of X2's line

#### Scenario: X1 entry format
- **WHEN** X1 is released at 12.5 ms where the probe's full-resolution value is 1.2 V
- **THEN** the readout's X1 entry reads `12.5ms, 1.2V`

### Requirement: Y cursors
Each waveform tile SHALL have two voltage cursors, Y1 and Y2, that the user SHALL be able to show and hide from that tile's side bar, independently of every other tile. When shown for the first time in a tile, Y1 and Y2 SHALL be placed at one third and two thirds of the tile's visible voltage range. Each Y cursor SHALL be drawn as a horizontal line, with its name as a text label beside the line near the right end of the plotting area, above the line, or below it where the label would not fit above. Pressing on the line anywhere along its width, or on its label, and dragging SHALL move it (see "Cursor lines"). A Y cursor SHALL keep its voltage when the voltage axis is zoomed, panned or fitted. While Y1 and Y2 are shown, the tile's readout SHALL show Y1, Y2 and ΔY (Y2 − Y1).

#### Scenario: Show Y cursors on one tile
- **WHEN** tiles for `/in` and `/out` share an x-group and the user shows Y cursors on `/in`
- **THEN** `/in` shows Y1, Y2 and ΔY, and `/out` shows no Y cursors

#### Scenario: Drag Y2
- **WHEN** the user drags Y2's line to 3.3 V
- **THEN** Y2 shows 3.3 V and ΔY shows 3.3 V minus Y1

#### Scenario: Y label beside the line
- **WHEN** Y1 is shown at a value in the middle of the visible range
- **THEN** the label `Y1` is drawn just above Y1's line, near the right end of the plotting area, and no handle tab is drawn on the right edge

#### Scenario: Y label flips at the top edge
- **WHEN** Y2 is shown so close to the top of the plotting area that its label would not fit above it
- **THEN** the label `Y2` is drawn below Y2's line

### Requirement: Waveform export
Each waveform tile that is plotting a run SHALL offer an export menu, opened from its side bar, with **PNG**, **CSV (visible range)**, **CSV (whole run)** and, while its group shows X1 and X2, **CSV (X1–X2)**. A tile with no run to plot SHALL NOT offer export.

Exported files SHALL be named `<kebab-name>_<type>_<sanitized-probe>.<ext>`, using the study's current name and type and the same `<kebab-name>` and `<sanitized-probe>` rules (including the fallback to the id for a name with no letters or digits) as the CLI's CSV files, but never with an id suffix.

**PNG** SHALL save an image of the tile's plot as currently shown (time range, value range, the shown cursors and the study name, study type and probe as a title, without the study id), always drawn in the light theme's colours whatever theme the UI uses, and without the hover crosshair. Cursors in the PNG SHALL be drawn in their dimmed style with their labels, none highlighted.

**CSV** SHALL save a file of the probe's full-resolution samples over the chosen time range, produced by the server, with the header row `time,<probe>`, where `<probe>` is the net name for a voltage and `I(<entry>)` for a current, and one row per sample in time order, values at full precision.

The server SHALL provide `GET /api/runs/<run_id>/csv` with query parameters `probe` (required), `kind` (`voltage` or `current`, default `voltage`), `t0` and `t1` (each defaulting to the run's first or last time). It SHALL return the run's samples with `t0 <= time <= t1` as `text/csv`, marked as a download with a file name built by the same rule from the study's name and type as they were when it ran. A window that holds no samples SHALL return only the header row. An unknown or discarded run id, or a probe the run did not record as that `kind`, SHALL be answered "not found". `t0` not less than `t1` SHALL be rejected with an error. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the visible range
- **WHEN** the group of a tile for probe `/out` of the `tran` study named `Step response` shows 0.2–0.3 ms and the user chooses CSV (visible range)
- **THEN** the browser saves `step-response_tran__out.csv` with header `time,/out` and every sample of the run from 0.2 ms to 0.3 ms, even where the plot was decimated

#### Scenario: Export a current
- **WHEN** the user chooses CSV (whole run) on the tile for current probe `Q1:c` of the `tran` study named `Step response`
- **THEN** the browser saves `step-response_tran_I_Q1_c_.csv` with header `time,I(Q1:c)`

#### Scenario: Server download name
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/out` for a run of the `tran` study named `Step response`
- **THEN** the response is marked as a download named `step-response_tran__out.csv`

#### Scenario: Export the whole run
- **WHEN** the user chooses CSV (whole run) on a zoomed tile
- **THEN** the saved file has every sample of the run from its first time to its last

#### Scenario: Export the gate
- **WHEN** the group shows X1 at 0.6 ms and X2 at 0.4 ms and the user chooses CSV (X1–X2)
- **THEN** the saved file has every sample from 0.4 ms to 0.6 ms

#### Scenario: Gate export needs X cursors
- **WHEN** the tile's group does not show X1 and X2
- **THEN** the export menu does not offer CSV (X1–X2)

#### Scenario: PNG in light colours
- **WHEN** the UI is in dark mode and the user chooses PNG on a tile for probe `/out` of the `tran` study named `Step response` showing X cursors
- **THEN** the browser saves `step-response_tran__out.png` showing the plot as zoomed, with its X cursors and a title naming `Step response`, `tran` and `/out` but not the study id, on a light background

#### Scenario: Nothing written by export
- **WHEN** the user exports a PNG and each kind of CSV
- **THEN** no file is created or changed on the server or under the root

#### Scenario: Invalid CSV window
- **WHEN** a CSV request has `t0` equal to `t1`, or names a probe the run did not record
- **THEN** the server rejects it, or answers "not found", and returns no data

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

### Requirement: Tile side bar and layout
No tile SHALL have a header row. Every tile SHALL have a narrow side bar along its left edge, holding the study's run status at the top and then the tile's controls. A waveform tile's side bar SHALL hold, top to bottom: the tile's x-group badge; Fit; the X-cursor and Y-cursor toggles; the export menu button; and move up, move down and close. A values tile's side bar SHALL hold move up, move down and close, and the tile SHALL show the study's name and type as a title above its table. The x-group badge SHALL show the group's label and, when activated, SHALL open a menu to move the tile into another existing x-group or into a new one. Every side bar control SHALL be reachable by keyboard.

When a tile is too short for all of its side bar controls, the controls that do not fit SHALL be hidden from the bottom of the bar upward, and an overflow button SHALL take the last place in the bar. The overflow button SHALL open a menu that lists every hidden control in the bar's order, each doing what its button does: a toggle shows whether it is on, a control that is unavailable is shown disabled, and the x-group and export choices are listed directly. As the tile grows, hidden controls SHALL return to the bar, and the overflow button SHALL disappear once every control fits. The status SHALL always stay in the bar.

A waveform tile's plot SHALL fill the tile apart from the side bar and, while it has entries, the readout along the tile's bottom edge. Each plot SHALL keep its own time axis tick labels.

Each plot's value axis SHALL be wide enough to show its longest tick label in full, and SHALL grow or shrink as its labels change (for example when the value axis is zoomed into a small range). All waveform tiles in the workspace column SHALL draw their value axes at the same width, the widest that any of them needs, so that their plotting areas line up.

The plot label SHALL be drawn over the top-left corner of the plotting area, on a translucent background so the trace stays visible beneath it. It SHALL show the study's name and type and the probe, followed while the pointer is over the group by the hover time and value (see "Hover crosshair"). It SHALL NOT capture pointer input: pressing, dragging or turning the wheel over it SHALL act on the plot beneath.

The readout (see "X cursors", "Y cursors" and "Gate measurements") SHALL be a single line along the tile's bottom edge, below the time axis, in a smaller type than the body text, and SHALL scroll sideways when its entries do not fit the tile's width. Each time and each value in it SHALL take a fixed width, wide enough for any value it can show, so that entries do not shift sideways as the values change, including while a cursor is dragged. It SHALL be shown only while it has entries. A notice such as an export error SHALL be shown on its own line just above the readout position, and dismissing it SHALL return the space to the plot.

#### Scenario: No header row
- **WHEN** a waveform tile for `/out` of the `tran` study named `Step` is shown
- **THEN** the tile has no header row, its side bar is on its left edge, and `Step`, `tran` and `/out` appear in the label over the plot

#### Scenario: Side bar controls
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows its status, its x-group badge, Fit, the X and Y cursor toggles, the export menu button, and move up, move down and close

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
- **THEN** every tick label is shown in full inside the tile, and every other waveform tile's plotting area starts at the same horizontal position

#### Scenario: Axis shrinks back
- **WHEN** that tile's value axis is fitted again, so its labels are short
- **THEN** the value axes of all waveform tiles narrow to the widest width any of them still needs

#### Scenario: Readout does not shift
- **WHEN** X cursors are shown and the user drags X1 so that its time changes from `9.5ns` to `666.7ns`
- **THEN** every readout entry after X1 stays at the same horizontal position

#### Scenario: Readout scrolls when narrow
- **WHEN** X and Y cursors are shown on a tile too narrow for all readout entries
- **THEN** the readout stays one line and can be scrolled sideways to reach every entry

#### Scenario: Values tile side bar
- **WHEN** a values tile for the `op` study named `DC analysis` is shown
- **THEN** it has no header row, its side bar holds its status, move up, move down and close, and `DC analysis` and `op` are shown as a title above its table

#### Scenario: Controls fold into the overflow menu
- **WHEN** a waveform tile is made so short that only its status, x-group badge and Fit fit in its side bar
- **THEN** the bar shows the status, the x-group badge, Fit and the overflow button, and the overflow menu lists X cursors, Y cursors, each export choice, Move up, Move down and Close

#### Scenario: Overflow toggle shows its state
- **WHEN** the X cursors toggle is folded into the overflow menu and the X cursors are shown
- **THEN** the menu shows X cursors as on, and choosing it hides the X cursors

#### Scenario: Controls return as the tile grows
- **WHEN** a tile with folded controls is made tall enough for all of them
- **THEN** every control is back in the side bar and the overflow button is gone

### Requirement: Cursor lines
A shown cursor (X1, X2, Y1 or Y2) SHALL be grabbed by pressing within a few pixels of its line, anywhere along it within the plotting area, or on its label. While the pointer rests within that distance of a cursor's line or on its label, that cursor SHALL be drawn highlighted (brighter and thicker) and the pointer SHALL show a resize cursor along the cursor's axis; every other shown cursor SHALL be drawn dimmed. The highlight SHALL stay on the dragged cursor until it is released. When the pointer is within reach of more than one cursor, the nearest line SHALL be grabbed; where an X cursor and a Y cursor are equally near, the X cursor SHALL be grabbed; where X1 and X2 (or Y1 and Y2) coincide, the one moved most recently SHALL be grabbed. Labels SHALL be drawn in the cursor's colour.

#### Scenario: Highlight on hover
- **WHEN** X1 and X2 are shown and the pointer rests on X1's line
- **THEN** X1 is drawn highlighted, X2 dimmed, and the pointer shows a horizontal resize cursor

#### Scenario: Dimmed when not hovered
- **WHEN** X1, X2, Y1 and Y2 are shown and the pointer is away from every cursor
- **THEN** all four are drawn dimmed

#### Scenario: Grab by label
- **WHEN** the user presses on the `Y1` label and drags down
- **THEN** Y1 moves to the value under the pointer and the plot does not pan

#### Scenario: Coinciding cursors
- **WHEN** the user drags X1 onto X2's time, releases it, and presses on the shared line again
- **THEN** X1 is grabbed
