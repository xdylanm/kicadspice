## MODIFIED Requirements

### Requirement: Plot navigation
In a waveform tile, turning the mouse wheel over the plot SHALL zoom the time axis in or out around the time under the pointer, and Shift+wheel SHALL zoom the voltage axis around the voltage under the pointer. Dragging in the plot SHALL pan the time axis, and SHALL also pan the voltage axis once the user has zoomed it. Dragging with Ctrl (Cmd on macOS) held SHALL zoom both axes to the dragged box. Dragging a cursor's handle (see "X cursors" and "Y cursors") SHALL move that cursor and SHALL NOT pan or zoom. Double-clicking the plot, or the tile's Fit button, SHALL show the full time range of the group's runs and fit the voltage axis to the data. Until the user zooms or pans the voltage axis, it SHALL fit the data in the visible time range.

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
- **WHEN** X1 is shown and the user drags its handle to the right
- **THEN** X1 moves to the time under the pointer, and the time range of the plot and its group is unchanged

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (which tiles exist, which study each refers to, the probe and x-group of each waveform tile, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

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

## ADDED Requirements

### Requirement: Hover crosshair
While the pointer is over the plot of a waveform tile that is plotting a run, every tile in that tile's x-group SHALL show a vertical line at the time under the pointer, and each of those tiles SHALL show that time and its own probe's value at that time, interpolated from the data it is plotting. The line and values SHALL disappear when the pointer leaves the plot. A tile with no run to plot SHALL show neither.

#### Scenario: Crosshair synced across the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the pointer rests over `/in` at 0.4 ms
- **THEN** `/in` and `/out` each show a vertical line at 0.4 ms with their own value at 0.4 ms, and `/clk` shows no line

#### Scenario: Crosshair leaves with the pointer
- **WHEN** the pointer leaves the plot
- **THEN** no tile in the group shows the crosshair line or its values

### Requirement: X cursors
Each x-group SHALL have two time cursors, X1 and X2, which the user SHALL be able to show and hide from the header of any waveform tile in the group. Showing them SHALL show them in every tile of the group. When shown for the first time in a group, X1 and X2 SHALL be placed at one third and two thirds of the group's visible time range. Hiding and showing them again SHALL keep their previous times. Each X cursor SHALL be drawn as a vertical line with a handle, labelled with its name, in every tile of the group, and dragging its handle in any tile SHALL move it in all of them. A cursor SHALL keep its time when the group is zoomed or panned, and is not drawn while its time is outside the visible range. While X1 and X2 are shown, each tile in the group SHALL show a readout with the times of X1 and X2, ΔX (X2 − X1), 1/ΔX in hertz (shown as unavailable when ΔX is zero), and its probe's value at X1 and at X2. While a cursor is being dragged, those values SHALL be interpolated from the data the tile is plotting. Once the cursor is released, they SHALL be replaced with the values from the server's full-resolution data (see "Gate measurements"). A cursor time outside the run's time range SHALL show its value as unavailable. A tile that moves into another x-group SHALL show that group's X cursors, if they are shown, and no longer those of its old group. Running a study SHALL NOT move its group's X cursors.

#### Scenario: Show X cursors for a group
- **WHEN** tiles for `/in` and `/out` share an x-group showing 0–1 ms and the user shows X cursors from the `/in` tile
- **THEN** both tiles show X1 at about 0.333 ms and X2 at about 0.667 ms, and each shows its readout

#### Scenario: Drag X1 in one tile
- **WHEN** the user drags X1's handle in the `/out` tile from 0.333 ms to 0.2 ms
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

### Requirement: Y cursors
Each waveform tile SHALL have two voltage cursors, Y1 and Y2, that the user SHALL be able to show and hide from that tile's header, independently of every other tile. When shown for the first time in a tile, Y1 and Y2 SHALL be placed at one third and two thirds of the tile's visible voltage range. Each Y cursor SHALL be drawn as a horizontal line with a handle, labelled with its name, and dragging its handle SHALL move it. A Y cursor SHALL keep its voltage when the voltage axis is zoomed, panned or fitted. While Y1 and Y2 are shown, the tile's readout SHALL show Y1, Y2 and ΔY (Y2 − Y1).

#### Scenario: Show Y cursors on one tile
- **WHEN** tiles for `/in` and `/out` share an x-group and the user shows Y cursors on `/in`
- **THEN** `/in` shows Y1, Y2 and ΔY, and `/out` shows no Y cursors

#### Scenario: Drag Y2
- **WHEN** the user drags Y2's handle to 3.3 V
- **THEN** Y2 shows 3.3 V and ΔY shows 3.3 V minus Y1

### Requirement: Gate measurements
While an x-group shows X1 and X2, the interval between them SHALL be the group's measurement gate, from the smaller of the two times to the larger. Each tile in the group SHALL show its probe's min, max, peak-to-peak (max − min), mean and RMS over the gate, computed by the server from the run's full-resolution samples, and SHALL update them when a cursor is released or the study runs again. The waveform SHALL be taken as the straight lines between consecutive samples. Values at the gate edges SHALL be interpolated, min and max SHALL include those edge values, and mean and RMS SHALL be the time-weighted average and root-mean-square of that line over the gate. When the gate has zero width or does not overlap the run's time range, the tile SHALL show the measurements as unavailable. A gate that only partly overlaps the run SHALL be measured over the overlapping part.

The server SHALL provide `POST /api/runs/<run_id>/measure` with a JSON body `{"probe", "times", "gate", "options"}`:
- `probe` is a probed net of that run.
- `times` is a list of times in seconds (it may be empty).
- `gate` is `{"t0", "t1"}` or null.
- `options` is an object.

It SHALL return `{"run_id", "probe", "values", "gate", "markers"}`:
- `values` lists, for each requested time in order, `{"t", "value"}`, where `value` is the probe's interpolated value at `t`, or null when `t` is outside the run's time range.
- `gate` is null when no gate was requested. Otherwise it is `{"t0", "t1", "min", "max", "pp", "mean", "rms"}` over the part of the requested gate that overlaps the run. Its statistics are null when that overlap has zero width.
- `markers` is a list of time points that measurements mark on the plot. It SHALL be empty while no measurement defines any.

An unknown or discarded run id, or a `probe` the run did not record, SHALL be answered "not found". A gate whose `t0` is not less than its `t1`, or an `options` key the server does not support, SHALL be rejected with an error that names it. A request SHALL write no file.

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

### Requirement: Waveform export
Each waveform tile that is plotting a run SHALL offer an export menu in its header with **PNG**, **CSV (visible range)**, **CSV (whole run)** and, while its group shows X1 and X2, **CSV (X1–X2)**. A tile with no run to plot SHALL NOT offer export.

**PNG** SHALL save an image of the tile's plot as currently shown (time range, voltage range, the shown cursors and the study name, study id and probe as a title), always drawn in the light theme's colours whatever theme the UI uses, and without the hover crosshair. It SHALL be named `<study id>.<probe>.png`, using the same probe name sanitizing as the CLI's CSV files.

**CSV** SHALL save a file of the probe's full-resolution samples over the chosen time range, produced by the server, with the header row `time,<probe>` and one row per sample in time order, values at full precision. The file SHALL be named `<study id>.<probe>.csv`, as `kicadspice run` names its CSV files.

The server SHALL provide `GET /api/runs/<run_id>/csv` with query parameters `probe` (required), `t0` and `t1` (each defaulting to the run's first or last time). It SHALL return the run's samples with `t0 <= time <= t1` as `text/csv`, marked as a download with that file name. A window that holds no samples SHALL return only the header row. An unknown or discarded run id, or a probe the run did not record, SHALL be answered "not found". `t0` not less than `t1` SHALL be rejected with an error. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the visible range
- **WHEN** the group of a tile for `tr` probe `/out` shows 0.2–0.3 ms and the user chooses CSV (visible range)
- **THEN** the browser saves `tr._out.csv` with header `time,/out` and every sample of the run from 0.2 ms to 0.3 ms, even where the plot was decimated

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
- **WHEN** the UI is in dark mode and the user chooses PNG on a tile showing X cursors
- **THEN** the browser saves `tr._out.png` showing the plot as zoomed, with its X cursors and title, on a light background

#### Scenario: Nothing written by export
- **WHEN** the user exports a PNG and each kind of CSV
- **THEN** no file is created or changed on the server or under the root

#### Scenario: Invalid CSV window
- **WHEN** a CSV request has `t0` equal to `t1`, or names a probe the run did not record
- **THEN** the server rejects it, or answers "not found", and returns no data
