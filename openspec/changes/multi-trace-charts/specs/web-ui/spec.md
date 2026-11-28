## MODIFIED Requirements

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into areas and the sizes of those splits, which tiles each area holds, which study each refers to, the traces of each waveform tile (each trace's probe, its kind (voltage or current) and whether it is hidden), its selected trace and its x-group, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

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

#### Scenario: Traces restored
- **WHEN** a waveform tile has traces `/in`, `/out` and `I(L1)`, with `/out` hidden and `I(L1)` selected, and the user reloads the page and reopens the project
- **THEN** the tile has the same three traces in the same order, `/out` still hidden and `I(L1)` still selected

#### Scenario: Single-probe tiles migrated
- **WHEN** the browser holds a layout for the project saved before waveform tiles held several traces, with a waveform tile for `tr` probe `/out`
- **THEN** opening the project shows that tile with `/out` as its only trace, shown and selected

### Requirement: Waveform tile
A waveform tile SHALL show one or more traces of one `tran` study (see "Chart traces"), each a probe of that study: a voltage or a current. Its plot label SHALL show the study's name and type and a chip for each trace naming its probe: the net name for a voltage, `I(<entry>)` for a current. It SHALL NOT show the study's id. Its body SHALL plot each visible trace against time, with a time axis in seconds and SI-prefixed tick labels. Voltage traces SHALL be plotted against a value axis in volts and current traces against a value axis in amperes. The axis for the first trace's unit SHALL be on the left; while the tile also has a trace of the other unit, that unit's axis SHALL be on the right. The plot's horizontal grid lines SHALL follow the left axis's ticks, or the right axis's while every trace on the left axis is hidden. Readouts and measurements of a trace SHALL use its unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run recorded none of its traces' probes, that its probes are not in the latest run. A trace whose probe the latest run did not record SHALL draw no line, and its chip SHALL say that it is not in the latest run, while the tile's other traces are plotted. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range, its size or its traces change. When a `tran` study runs and the workspace has no waveform tile for that study, the UI SHALL add one waveform tile per probe, each with that probe as its only trace, at the end of the bottom-right area (see "Split areas"), all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the workspace already has a waveform tile for the study, running it SHALL update its tiles in place, keeping their areas, positions, heights and traces, and SHALL NOT add tiles. The workspace's add-tile action SHALL also offer each probe of each `tran` study that no waveform tile shows as a trace, named by the study's name and type and the probe; a tile added this way SHALL start with that probe as its only trace, in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and the workspace has no tile for `tr`
- **THEN** waveform tiles for `/in` then `/out` are added at the end of the bottom-right area, in one x-group, each with its probe as its only trace, and each plots its probe once the run succeeds

#### Scenario: Header without the id
- **WHEN** a waveform tile shows probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** its plot label shows `Step`, `tran` and a chip for `/out`, and not `k7q2m9xd`

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and the workspace has no tile for `tr`
- **THEN** a tile for `/out` and then a tile whose chip reads `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

#### Scenario: Second value axis
- **WHEN** a waveform tile has traces `/out` and then `I(L1)`
- **THEN** `/out` is plotted against a volt axis on the left and `I(L1)` against an ampere axis on the right

#### Scenario: Re-run updates in place
- **WHEN** the workspace has waveform tiles for `tr` and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same areas, positions and heights and with the same traces, plot the new run, and no tile is added

#### Scenario: Probe no longer recorded
- **WHEN** the workspace has a waveform tile whose only trace is `tr` probe `/mid`, the user removes `/mid` from `tr`'s probes and runs `tr`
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

### Requirement: Plot navigation
In a waveform tile, turning the mouse wheel over the plot SHALL zoom the time axis in or out around the time under the pointer, and Shift+wheel SHALL zoom the value axis of the tile's selected trace (see "Chart traces") around the value under the pointer. Dragging in the plot SHALL pan the time axis, and SHALL also pan each value axis that the user has zoomed. Dragging with Ctrl (Cmd on macOS) held SHALL zoom the time axis and every shown value axis to the dragged box. Pressing on a shown cursor's line or its label (see "X cursors" and "Y cursors") and dragging SHALL move that cursor and SHALL NOT pan or zoom; pressing anywhere else in the plot SHALL pan as described above. Double-clicking the plot, or the tile's Fit button, SHALL show the full time range of the group's runs and fit each value axis to the visible traces on it. Until the user zooms or pans a value axis, it SHALL fit the visible traces on it over the visible time range.

#### Scenario: Wheel zooms around the pointer
- **WHEN** the pointer is at 0.4 ms on a plot showing 0–1 ms and the user turns the wheel to zoom in
- **THEN** the plot shows a shorter time range that still has 0.4 ms at the same horizontal position

#### Scenario: Shift+wheel zooms voltage
- **WHEN** the user turns the wheel with Shift held over a plot whose selected trace is a voltage
- **THEN** only the volt axis zooms, and the time axis of the plot and its group is unchanged

#### Scenario: Shift+wheel follows the selected trace
- **WHEN** a tile has traces `/out` and `I(L1)`, `I(L1)` is selected, and the user turns the wheel with Shift held
- **THEN** the ampere axis zooms and the volt axis is unchanged

#### Scenario: Drag pans time
- **WHEN** the user drags left across a plot whose value axes have not been zoomed
- **THEN** the plot and its group show a later time range of the same length, and each value axis fits the newly visible data

#### Scenario: Box zoom
- **WHEN** the user Ctrl-drags a box from 0.2 ms to 0.3 ms and from 1 V to 2 V on the volt axis
- **THEN** the group shows 0.2 ms–0.3 ms and that tile's volt axis shows 1 V–2 V

#### Scenario: Fit
- **WHEN** a zoomed plot is double-clicked
- **THEN** its group shows the whole run and each value axis fits its visible traces

#### Scenario: Dragging a handle moves the cursor
- **WHEN** X1 is shown and the user presses on X1's line halfway up the plot and drags to the right
- **THEN** X1 moves to the time under the pointer, and the time range of the plot and its group is unchanged

#### Scenario: Dragging away from a cursor pans
- **WHEN** X1 is shown and the user presses well away from any cursor line or label and drags
- **THEN** the plot and its group pan, and X1 keeps its time

### Requirement: Hover crosshair
While the pointer is over the plot of a waveform tile that is plotting a run, every tile in that tile's x-group SHALL show a crosshair: a vertical dashed line at the time under the pointer and a horizontal dashed line, in the same style, at its selected trace's value at that time (see "Chart traces"), interpolated from the data it is plotting, so that the two lines cross on that trace. Each of those tiles SHALL also show that time and its selected trace's value at that time in its plot label's position field (see "Tile side bar and layout"), with their units (for example `400µs, 1.25V`); the value SHALL NOT carry an approximation mark (such as `≈`), even where the plotted data is decimated, and SHALL be shown as `—` when unavailable or when the selected trace is hidden. The chips SHALL NOT show values. A tile SHALL NOT draw the horizontal line when its selected trace is hidden, or its value at that time is unavailable or lies outside its axis's visible range; the vertical line is drawn regardless. While the pointer is over a cursor's line or label, no tile in the group SHALL draw the crosshair lines, and the time and value SHALL still be shown. The lines, the time and the value SHALL disappear when the pointer leaves the plot, leaving a long dash (`—`) in place of each of the time and the value, at their fixed widths. A tile with no run to plot SHALL show none of them.

#### Scenario: Crosshair synced across the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the pointer rests over `/in` at 0.4 ms
- **THEN** `/in` and `/out` each show a vertical line at 0.4 ms and a horizontal line at their own value at 0.4 ms, and `/clk` shows neither line

#### Scenario: Label shows time and value
- **WHEN** the pointer rests over a tile at 400 µs whose only trace `/out` has the plotted value 1.25 V there, whether or not the plotted data is decimated
- **THEN** the tile's position field shows `400µs, 1.25V`, and the `/out` chip shows no value

#### Scenario: Value of the selected trace
- **WHEN** a tile has traces `/out` and `I(L1)` with `/out` selected, and the pointer rests at a time where they are 1.25 V and 2 mA
- **THEN** the position field shows the time and `1.25V` after a ring in `/out`'s colour, and the horizontal line crosses `/out`; after the user selects `I(L1)`, it shows `2mA` after a ring in `I(L1)`'s colour

#### Scenario: Value unavailable
- **WHEN** the hovered time is outside the time range of a tile's run
- **THEN** that tile shows the vertical line, no horizontal line, and `—` as the value in its position field

#### Scenario: Value outside the visible range
- **WHEN** a tile's selected trace's value at the hovered time lies above or below its axis's visible range
- **THEN** that tile shows the vertical line and the value in its position field, but no horizontal line

#### Scenario: Crosshair leaves with the pointer
- **WHEN** the pointer leaves the plot
- **THEN** no tile in the group shows the crosshair lines, and each position field shows `—, —` at its fixed width

#### Scenario: No crosshair over a cursor
- **WHEN** X1 is shown and the pointer rests on X1's line at 0.4 ms
- **THEN** no tile in the group draws the crosshair lines, and each position field still shows the time 0.4 ms and its selected trace's value

### Requirement: X cursors
Each x-group SHALL have two time cursors, X1 and X2, which the user SHALL be able to show and hide from the side bar of any waveform tile in the group. Showing them SHALL show them in every tile of the group. When shown for the first time in a group, X1 and X2 SHALL be placed at one third and two thirds of the group's visible time range. Hiding and showing them again SHALL keep their previous times. Each X cursor SHALL be drawn as a vertical line in every tile of the group, with its name as a text label beside the line near the bottom of the plotting area, on the line's right, or on its left where the label would not fit on the right. Pressing on the line anywhere along its height, or on its label, and dragging in any tile SHALL move it in all of them (see "Cursor lines"). A cursor SHALL keep its time when the group is zoomed or panned, and is not drawn while its time is outside the visible range. While X1 and X2 are shown, each tile in the group SHALL show a readout with the times of X1 and X2, ΔX (X2 − X1), 1/ΔX in hertz (shown as unavailable when ΔX is zero), and the selected trace's value at X1 and at X2 while that trace is drawn (see "Tile side bar and layout" for how the readout is arranged). The readout SHALL NOT show the values of the tile's other traces. A value SHALL be prefixed with `≈` while it is interpolated from the plotted data and shown as `—` when unavailable. While a cursor is being dragged, those values SHALL be interpolated from the data the tile is plotting. Once the cursor is released, they SHALL be replaced with the values from the server's full-resolution data (see "Gate measurements"). A cursor time outside the run's time range SHALL show its value as unavailable. A tile that moves into another x-group SHALL show that group's X cursors, if they are shown, and no longer those of its old group. Running a study SHALL NOT move its group's X cursors.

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
- **WHEN** X1 is released at 12.5 ms where the selected trace's full-resolution value is 1.2 V
- **THEN** the readout's first line shows X1 as `12.5ms`, and the trace's line shows X1 as `1.2V`

#### Scenario: Values of the selected trace
- **WHEN** X1 and X2 are shown in a group with a tile that has visible traces `/out` and `I(L1)`, with `I(L1)` selected
- **THEN** that tile's readout has one trace line, for `I(L1)`, with its values at X1 and X2 in amperes, and none for `/out`

### Requirement: Y cursors
Each waveform tile SHALL have two value cursors, Y1 and Y2, that the user SHALL be able to show and hide from that tile's side bar, independently of every other tile. They SHALL be measured on the value axis of the tile's selected trace (see "Chart traces"), and their readout SHALL use that axis's unit. When shown for the first time in a tile, Y1 and Y2 SHALL be placed at one third and two thirds of that axis's visible range. When the selected trace changes to a trace on the other value axis, Y1 and Y2 SHALL move to that axis and SHALL be placed at one third and two thirds of its visible range; when it changes to a trace on the same axis, they SHALL keep their values. Each Y cursor SHALL be drawn as a horizontal line, with its name as a text label beside the line near the left end of the plotting area, clear of the legend, above the line, or below it where the label would not fit above. Pressing on the line anywhere along its width, or on its label, and dragging SHALL move it (see "Cursor lines"). A Y cursor SHALL keep its value when its axis is zoomed, panned or fitted. While Y1 and Y2 are shown, the tile's readout SHALL show Y1, Y2 and ΔY (Y2 − Y1).

#### Scenario: Show Y cursors on one tile
- **WHEN** tiles for `/in` and `/out` share an x-group and the user shows Y cursors on `/in`
- **THEN** `/in` shows Y1, Y2 and ΔY, and `/out` shows no Y cursors

#### Scenario: Drag Y2
- **WHEN** the user drags Y2's line to 3.3 V
- **THEN** Y2 shows 3.3 V and ΔY shows 3.3 V minus Y1

#### Scenario: Y cursors follow the selected axis
- **WHEN** a tile has traces `/out` and `I(L1)`, `/out` is selected with Y cursors shown, and the user selects `I(L1)`
- **THEN** Y1 and Y2 move to the ampere axis at one third and two thirds of its visible range, and the readout shows them in amperes

#### Scenario: Y cursors keep their values on the same axis
- **WHEN** a tile has voltage traces `/in` and `/out`, `/in` is selected with Y1 at 1 V, and the user selects `/out`
- **THEN** Y1 stays at 1 V

#### Scenario: Y label beside the line
- **WHEN** Y1 is shown at a value in the middle of the visible range
- **THEN** the label `Y1` is drawn just above Y1's line, near the left end of the plotting area, and no handle tab is drawn on the right edge

#### Scenario: Y label flips at the top edge
- **WHEN** Y2 is shown so close to the top of the plotting area that its label would not fit above it
- **THEN** the label `Y2` is drawn below Y2's line

### Requirement: Gate measurements
While an x-group shows X1 and X2, the interval between them SHALL be the group's measurement gate, from the smaller of the two times to the larger. Each tile in the group SHALL show its selected trace's min, max, peak-to-peak (max − min), mean and RMS over the gate, while that trace is drawn, in the trace's unit, computed by the server from the run's full-resolution samples, and SHALL update them when a cursor is released or the study runs again. The waveform SHALL be taken as the straight lines between consecutive samples. Values at the gate edges SHALL be interpolated, min and max SHALL include those edge values, and mean and RMS SHALL be the time-weighted average and root-mean-square of that line over the gate. When the gate has zero width or does not overlap the run's time range, the tile SHALL show the measurements as unavailable. A gate that only partly overlaps the run SHALL be measured over the overlapping part.

The server SHALL provide `POST /api/runs/<run_id>/measure` with a JSON body `{"probe", "kind", "times", "gate", "options"}`:
- `probe` is a probed net, or a current probe entry, of that run.
- `kind` (`voltage` or `current`, default `voltage`) says which.
- `times` is a list of times in seconds (it may be empty).
- `gate` is `{"t0", "t1"}` or null.
- `options` is an object.

It SHALL return `{"run_id", "probe", "kind", "values", "gate", "markers"}`, with values in volts for a voltage and amperes for a current:
- `values` lists, for each requested time in order, `{"t", "value"}`, where `value` is the probe's interpolated value at `t`, or null when `t` is outside the run's time range.
- `gate` is null when no gate was requested. Otherwise it is `{"t0", "t1", "min", "max", "pp", "mean", "rms"}` over the part of the requested gate that overlaps the run. Its statistics are null when that overlap has zero width.
- `markers` is a list of time points that measurements mark on the plot. It SHALL be empty while no measurement defines any.

An unknown or discarded run id, or a `probe` the run did not record as that `kind`, SHALL be answered "not found". A `kind` other than `voltage` or `current` SHALL be rejected with an error. A gate whose `t0` is not less than its `t1`, or an `options` key the server does not support, SHALL be rejected with an error that names it. A request SHALL write no file.

#### Scenario: Gate statistics of a ramp
- **WHEN** a run's `/out` rises linearly from 0 V at 0 s to 1 V at 1 ms and the gate is 0–1 ms
- **THEN** the gate result has `min` 0, `max` 1, `pp` 1, `mean` 0.5 and `rms` about 0.5774

#### Scenario: Non-uniform timesteps are time-weighted
- **WHEN** a run's `/out` has 100 samples of 0 V evenly spaced from 0 to 0.099 ms, then samples of 1 V at 0.1 ms and at 1 ms, and the gate is 0–1 ms
- **THEN** the mean is about 0.9005 V (weighted by time), not the average of the 102 sample values (about 0.0196 V)

#### Scenario: Gate edges interpolated
- **WHEN** the gate starts between two samples of 0 V and 2 V, halfway between them
- **THEN** the gate's `min` includes the interpolated edge value of 1 V when no sample inside the gate is lower

#### Scenario: Values at cursor times
- **WHEN** the request has `times` `[0.0005, 5]` for a run from 0 to 1 ms
- **THEN** `values` has the interpolated value at 0.5 ms and null for 5 s

#### Scenario: Gate outside the run
- **WHEN** the gate is 2–3 ms for a run from 0 to 1 ms
- **THEN** the tile shows the measurements as unavailable

#### Scenario: Measurements follow the cursors
- **WHEN** the user releases X2 at a new time
- **THEN** every tile in the group shows measurements over the new gate

#### Scenario: Invalid measure request
- **WHEN** a request has a gate with `t0` equal to `t1`, or an `options` key `edges` that the server does not support
- **THEN** the server rejects it with an error that names the problem and returns no data

#### Scenario: Measurements of the selected trace
- **WHEN** X1 and X2 are shown in a group with a tile that has visible traces `/out` and `I(L1)`, with `/out` selected
- **THEN** that tile shows gate measurements for `/out` in volts, and none for `I(L1)`; after the user selects `I(L1)`, it shows them for `I(L1)` in amperes

#### Scenario: Selected trace hidden
- **WHEN** X1 and X2 are shown and the user hides a tile's selected trace
- **THEN** the tile's readout keeps its first line and shows no trace line

### Requirement: Waveform export
Each waveform tile that is plotting a run SHALL offer an export menu, opened from its side bar, with **PNG**, **CSV (visible range)**, **CSV (whole run)** and, while its group shows X1 and X2, **CSV (X1–X2)**. A tile with no run to plot SHALL NOT offer export.

Exported files SHALL be named `<kebab-name>_<type>_<sanitized-probe>.<ext>`, where a tile with several visible traces joins their sanitized probes, in trace order, with `_`, using the study's current name and type and the same `<kebab-name>` and `<sanitized-probe>` rules (including the fallback to the id for a name with no letters or digits) as the CLI's CSV files, but never with an id suffix.

**PNG** SHALL save an image of the tile's plot as currently shown (time range, value ranges, each visible trace in its colour, the shown cursors, and the study name, study type and the visible traces' probes as a title, without the study id), with a key naming each visible trace in its colour when there are several, always drawn in the light theme's colours whatever theme the UI uses, and without the hover crosshair. Cursors in the PNG SHALL be drawn in their dimmed style with their labels, none highlighted.

**CSV** SHALL save a file of the visible traces' full-resolution samples over the chosen time range, produced by the server, with the header row `time,<probe>,...`, one column per visible trace in trace order, where `<probe>` is the net name for a voltage and `I(<entry>)` for a current, and one row per sample in time order, values at full precision. Hidden traces SHALL NOT be exported.

The server SHALL provide `GET /api/runs/<run_id>/csv` with query parameters `probe` (required, and repeated once per column for several probes), `kind` (`voltage` or `current`, default `voltage`; given once to apply to every probe, or once per probe in the same order), `t0` and `t1` (each defaulting to the run's first or last time). It SHALL return the run's samples with `t0 <= time <= t1` as `text/csv`, marked as a download with a file name built by the same rule from the study's name and type as they were when it ran. A window that holds no samples SHALL return only the header row. An unknown or discarded run id, or a probe the run did not record as that `kind`, SHALL be answered "not found". `t0` not less than `t1`, or a number of `kind` values that is neither one nor the number of probes, SHALL be rejected with an error. With several probes, the file name SHALL join their sanitized probes with `_`. Exporting SHALL write no file on the server or under the root.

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

#### Scenario: Export several traces
- **WHEN** a tile for the `tran` study named `Step response` has visible traces `/in` and `I(L1)` and hidden trace `/out`, and the user chooses CSV (whole run)
- **THEN** the browser saves `step-response_tran__in_I_L1_.csv` with header `time,/in,I(L1)` and every sample of the run

#### Scenario: Server CSV of several probes
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/in&probe=L1&kind=voltage&kind=current`
- **THEN** the response has the header `time,/in,I(L1)` and one row per sample with both values

#### Scenario: PNG of several traces
- **WHEN** the user chooses PNG on a tile with visible traces `/in` and `/out`
- **THEN** the image draws both traces in their colours with a key naming `/in` and `/out`

### Requirement: Tile side bar and layout
No tile SHALL have a header row. Every tile SHALL have a narrow side bar along its left edge, holding a drag grip at the top (see "Dragging a tile"), then the study's run status, then the tile's controls. A waveform tile's side bar SHALL hold, top to bottom: the tile's x-group badge; Fit; the X-cursor and Y-cursor toggles; the export menu button; Add trace (see "Chart traces"); and move up, move down and close. A values tile's side bar SHALL hold move up, move down and close, and the tile SHALL show the study's name and type as a title above its table. The x-group badge SHALL show the group's label and, when activated, SHALL open a menu to move the tile into another existing x-group or into a new one. Every side bar control SHALL be reachable by keyboard.

When a tile is too short for all of its side bar controls, the controls that do not fit SHALL be hidden from the bottom of the bar upward, and an overflow button SHALL take the last place in the bar. The overflow button SHALL open a menu that lists every hidden control in the bar's order, each doing what its button does: a toggle shows whether it is on, a control that is unavailable is shown disabled, and the x-group, export and Add trace choices are listed directly. As the tile grows, hidden controls SHALL return to the bar, and the overflow button SHALL disappear once every control fits. The grip and the status SHALL always stay in the bar.

A waveform tile's plot SHALL fill the tile apart from the side bar and, while it has entries, the readout along the tile's bottom edge. Each plot SHALL keep its own time axis tick labels.

Each of a plot's value axes SHALL be wide enough to show its longest tick label in full, and SHALL grow or shrink as its labels change (for example when the value axis is zoomed into a small range). All waveform tiles in the same area SHALL draw their left value axes at the same width, the widest that any of them needs, and likewise their right value axes, so that their plotting areas line up on both sides; while any tile in the area has a right axis, a tile without one SHALL leave that width empty on its right. Tiles in other areas SHALL NOT change those widths.

The plot label SHALL be drawn in two parts, each on a translucent background so the trace stays visible beneath it. The plot SHALL keep a band above its plotting area for the first part, which SHALL be aligned with the plotting area's left edge and SHALL show the study's name and type, then the position field: a `trip_origin` ring in the selected trace's colour, then the hover time and the selected trace's value (see "Hover crosshair"), each in a fixed width so the label does not shift as the pointer moves. The second part SHALL start at the plotting area's top-right corner and SHALL show a chip for each of the tile's traces (see "Chart traces") as a legend: one chip per row, in trace order from the top, each right-aligned to the plotting area's right edge, whether or not the chips would fit side by side. The first part SHALL stay on one line, and when the plot is narrow it SHALL be drawn over the legend rather than wrap; the position field SHALL NOT wrap, and only the study's name SHALL be shortened when the first part is wider than the tile. The legend SHALL NOT capture pointer input outside its chips: pressing, dragging or turning the wheel over it there SHALL act on the plot beneath. The band above the plotting area SHALL NOT pan or zoom the plot.

The readout (see "X cursors", "Y cursors" and "Gate measurements") SHALL run along the tile's bottom edge, below the time axis, in a smaller type than the body text, and SHALL scroll sideways when its entries do not fit the tile's width. It SHALL show the selected trace only, in at most two lines: a first line with the X cursor times, ΔX, 1/ΔX and the Y cursors, and, while the X cursors are shown and the selected trace is drawn, a second line starting with the trace's probe in its colour and holding its values at X1 and X2 and its gate measurements. Each label and each value SHALL have its own column, shared by both lines, with labels and values right-aligned, so that the two lines line up. Each time and each value SHALL take a fixed width, wide enough for any value it can show, so that entries do not shift sideways as the values change, including while a cursor is dragged. It SHALL be shown only while it has entries. A notice such as an export error SHALL be shown on its own line just above the readout position, and dismissing it SHALL return the space to the plot.

#### Scenario: No header row
- **WHEN** a waveform tile for `/out` of the `tran` study named `Step` is shown
- **THEN** the tile has no header row, its side bar is on its left edge, and `Step`, `tran` and `/out` appear in the label over the plot

#### Scenario: Side bar controls
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows the grip, its status, its x-group badge, Fit, the X and Y cursor toggles, the export menu button, Add trace, and move up, move down and close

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
- **THEN** the bar shows the grip, the status, the x-group badge, Fit and the overflow button, and the overflow menu lists X cursors, Y cursors, each export choice, each Add trace choice, Move up, Move down and Close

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

## ADDED Requirements

### Requirement: Windowed waveform data for several probes
The server SHALL provide `POST /api/runs/<run_id>/waveforms` with a JSON body `{"traces", "t0", "t1", "width"}`:
- `traces` is a list of 1 to 16 objects `{"probe", "kind"}`, each naming a probed net of that run, or for a current a current probe entry of that run, with `kind` `voltage` or `current` (default `voltage`).
- `t0` and `t1` are the time window in seconds, each defaulting to the run's first or last time.
- `width` is the plot width in pixels, an integer from 1 to 10000, required.

It SHALL return `{"run_id", "t0", "t1", "decimated", "points", "time", "traces"}`, where `points` is the number of samples of the run inside the window, `time` is an array in increasing time order, and `traces` lists, for each requested trace in order, `{"probe", "kind", "values"}`, with `values` the same length as `time`: the trace's value at each of those times, in volts for a voltage and amperes for a current. Every returned time SHALL be a time at which the run recorded a sample, so every value is a recorded sample, at full precision. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside the window, with `decimated` false. Otherwise the server SHALL divide the window into `width` equal columns and, for each column that holds samples and for each trace, include the column's samples where that trace is smallest and largest, with `decimated` true; the response SHALL hold at most `2 × width` samples per trace inside the window. In both cases the response SHALL also include the last sample before `t0` and the first sample after `t1`, when they exist. An unknown or discarded run id, or a trace whose `probe` the run did not record as that `kind`, SHALL be answered with a "not found" error that names the probe. A `kind` other than `voltage` or `current`, an empty `traces` list or one with more than 16 entries, a missing or out-of-range `width`, or `t0` not less than `t1` SHALL be rejected with an error.

#### Scenario: Several probes share one time array
- **WHEN** a run probed `/in` and current `L1`, and a request asks for both with `width` 500 over a window holding 300 samples
- **THEN** the response has `decimated` false, one `time` array with all 300 samples plus the nearest sample outside each edge, and `/in` and `L1` values for each of those times

#### Scenario: Extremes of every trace kept
- **WHEN** a run has 100000 samples in the window, `/in` has a one-sample spike at one time and `/out` a one-sample dip at another, and a request asks for both with `width` 500
- **THEN** the response has `decimated` true, includes both the spike's and the dip's times with their values, and holds at most 2002 samples

#### Scenario: Unknown probe in the list
- **WHEN** a request asks for `/in` and a probe `/nope` that the run did not record
- **THEN** the server answers "not found", names `/nope`, and returns no data

#### Scenario: Invalid list
- **WHEN** a request has an empty `traces` list, or 17 traces
- **THEN** the server rejects it with an error and returns no data

### Requirement: Chart traces
A waveform tile SHALL hold one or more traces in order, all probes of its study, each probe and kind at most once. Each trace SHALL be drawn in its own colour, taken in trace order from a palette for the UI's theme whose colours are distinct from one another and from the plot's background, grid and cursors.

The tile's plot label SHALL show a chip for each trace, in trace order, stacked one per row and right-aligned over the top-right corner of the plot, holding the trace's probe in its colour, a show/hide toggle and a remove button. Exactly one trace SHALL be **selected**, shown by its chip's selected style; a tile starts with its first trace selected. Clicking a chip outside its buttons SHALL select that trace. The selected trace SHALL set which value axis the Y cursors, Shift+wheel zoom and the crosshair's horizontal line use (see "Y cursors", "Plot navigation" and "Hover crosshair").

The show/hide toggle SHALL hide or show its trace. A hidden trace SHALL draw no line, SHALL be left out of fitting, the readout and export, and its chip SHALL be shown dimmed. A value axis whose traces are all hidden SHALL be hidden. A hidden trace SHALL stay selectable, and hiding the selected trace SHALL keep it selected.

The remove button SHALL remove its trace from the tile. When the selected trace is removed, the next trace SHALL be selected, or the previous one when it was last. Removing a tile's last trace SHALL close the tile.

The side bar's Add trace button SHALL open a menu of the study's probes that the tile does not show, voltage probes first and then current probes, each kind in the study's order, named as their chips would be. Choosing one SHALL add it as a shown trace at the end of the tile's traces, without changing the selection. While the tile shows every probe of the study, or the study is not in the config, Add trace SHALL be disabled.

#### Scenario: Traces in their own colours
- **WHEN** a tile has traces `/in` and `/out`
- **THEN** `/in` and `/out` are drawn in different colours, and each chip shows its probe in its trace's colour

#### Scenario: First trace selected
- **WHEN** a tile is added for `/in` and the user adds trace `/out`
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

#### Scenario: Add a trace from the menu
- **WHEN** study `tr` probes `/in`, `/out` and current `L1`, a tile shows `/in`, and the user opens Add trace
- **THEN** the menu lists `/out` and `I(L1)`, and choosing `I(L1)` adds it at the end of the tile's traces, plotted against an ampere axis on the right

#### Scenario: Nothing left to add
- **WHEN** a tile shows every probe of its study
- **THEN** its Add trace button is disabled

### Requirement: Dragging a trace
The user SHALL be able to copy a trace into another waveform tile by dragging its chip, starting anywhere on the chip outside its buttons. A press on a chip that is released without moving SHALL select the trace and SHALL NOT start a drag.

While a trace is dragged, every other waveform tile of the same study that does not already show the trace's probe and kind SHALL be highlighted as a place it can be dropped, and the tile under the pointer, if it is one of them, SHALL be highlighted more strongly. Tiles of other studies, values tiles, and tiles that already show the trace SHALL NOT be highlighted and SHALL NOT accept the drop. Dropping on a highlighted tile SHALL add the trace, shown, at the end of that tile's traces, without changing that tile's selection. The tile the drag started from SHALL keep the trace unchanged. Pressing Escape, or releasing anywhere else, SHALL cancel the drag and change nothing. Traces SHALL NOT be dropped onto workspace edges, area edges or gaps between tiles.

#### Scenario: Copy a trace into another chart
- **WHEN** tiles for `tr` traces `/in` and `/out` are shown and the user drags the `/in` chip onto the `/out` tile
- **THEN** the `/out` tile has traces `/out` and `/in`, with `/out` still selected, and the `/in` tile still shows `/in`

#### Scenario: Only matching charts accept the trace
- **WHEN** the user drags the `/in` chip of `tr` while the workspace also has a tile of another study, a values tile, and a `tr` tile that already shows `/in`
- **THEN** none of those three tiles is highlighted, and releasing over any of them changes nothing

#### Scenario: Click selects without dragging
- **WHEN** the user presses the `/out` chip and releases it without moving
- **THEN** `/out` is selected and no trace is copied

#### Scenario: Cancel a trace drag
- **WHEN** the user is dragging a chip and presses Escape
- **THEN** no tile is highlighted and every tile keeps its traces
