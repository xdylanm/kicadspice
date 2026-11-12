## MODIFIED Requirements

### Requirement: Root confinement
Every file the server reads or writes on behalf of the UI SHALL lie inside the `--root` directory, except the working files of runs, which SHALL lie in the server's private scratch directory (see "Run scratch storage"). The server SHALL reject a request naming a path that resolves outside the root (including via `..` segments or symbolic links) without reading or writing anything.

#### Scenario: Path escapes the root
- **WHEN** a request names a project path such as `../other/x.kicad_sch`
- **THEN** the server rejects the request with an error and no file outside the root is read or written

#### Scenario: Run files stay out of the root
- **WHEN** the user runs a `tran` study from the UI
- **THEN** no file is created or changed under the root

### Requirement: Run studies
The UI SHALL let the user run one selected study, all selected studies, or all runnable (`op` and `tran`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one request per study, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes. Each run SHALL use the same execution as `kicadspice run --study <id>`, except that a `tran` run SHALL write no CSV files and SHALL return a run summary instead (see "Tran run resource"), and SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running. The server SHALL reject a request to run a study whose type is neither `op` nor `tran`.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with an `op` study that fails and a `tran` study that succeeds
- **THEN** both are attempted, the failed study shows `error` with its message, and the `tran` study shows `ok` and its waveforms

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a study whose type is neither `op` nor `tran`
- **THEN** the server rejects it with an error that names the unsupported type

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with one row per probed net and its recorded value in volts; for a successful `tran` study, each probe's waveform (see "Waveform tile"); for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies, and are not persisted across page reloads.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table

#### Scenario: Waveforms shown
- **WHEN** study `tr` with probes `/in` and `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting each of `/in` and `/out` against time

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (which tiles exist, which study each refers to, the probe and x-group of each waveform tile, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges or zoom: a restored tile SHALL show that its study has not run yet. A layout saved before waveform tiles existed SHALL still load. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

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

## ADDED Requirements

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op` or `tran`, setting each study's `id`, `name`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC"). When adding a study the user SHALL choose its type, `op` or `tran`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable. Probes SHALL be chosen from the netlist's nets when available, and any text SHALL also be accepted. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values. Studies of type `op` and `tran` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**, and a `tran` study's list entry SHALL also show its type badge. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op` with id `dc2`, a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op`

#### Scenario: Add a tran study
- **WHEN** the user adds a study of type `tran`, adds probe `/Vout`, and saves
- **THEN** the config on disk contains that study with `type` `tran`, probe `/Vout` and `analysis` `{"tstep": "1u", "tstop": "1m"}`, and `kicadspice run` accepts the config

#### Scenario: Edit parameters
- **WHEN** the user adds a parameter with ref `R1` and value `47k` to a study and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "R1", "value": "47k"}`

#### Scenario: Set DC and AC on a source
- **WHEN** the user adds a parameter with ref `V1`, enters DC `5` and AC `1`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC and AC offered only for V and I refs
- **WHEN** a parameter entry's ref is `R1`
- **THEN** no DC or AC input is shown, and changing the ref to `I2` makes them appear

#### Scenario: No value input for V and I refs
- **WHEN** a parameter entry's ref is `V1` or `I2` and it has no stored `value`
- **THEN** no value input is shown (and a newly added row gains one only when its ref is changed to a non-source ref), while for `R1` it is shown

#### Scenario: Stored value on a source is highlighted
- **WHEN** a loaded config has `{"ref": "V1", "value": "5"}`
- **THEN** the value input is shown with `5`, highlighted as a warning, and is removed from the saved config when cleared

#### Scenario: Stored dc/ac on a non-source ref are highlighted
- **WHEN** a loaded config has `{"ref": "R1", "dc": "5"}`, or the user changes the ref of a source entry with DC `5` to `R1`
- **THEN** the DC input remains shown with `5`, highlighted as a warning, until cleared; the config is saved with that value if left alone, and the key is removed when the input is cleared

#### Scenario: Any key case loads
- **WHEN** a loaded config has `{"ref": "V1", "Dc": "5"}`
- **THEN** the DC input shows `5`, and editing it keeps the `Dc` key

#### Scenario: Tran study is editable and runnable
- **WHEN** the config contains a `tran` study and the user selects it
- **THEN** its id, name, probes, parameters, sources and analysis can be edited, its list entry shows a `tran` badge, a run control and an enabled checkbox, and **Run all** runs it

#### Scenario: Other study types are read-only
- **WHEN** a loaded config contains a study of a type other than `op` or `tran`
- **THEN** the study is listed with its type and cannot be edited or run in the UI

#### Scenario: Panel has no study actions
- **WHEN** a study is selected for editing
- **THEN** the configuration panel shows no "Study" group and no Run or Delete button

#### Scenario: Delete confirmed from the list
- **WHEN** the user clicks the delete button on a study's list entry and confirms
- **THEN** the study is removed from the list and the UI shows unsaved edits

#### Scenario: Delete declined
- **WHEN** the user clicks the delete button on a study's list entry and cancels the confirmation
- **THEN** the study remains in the list and nothing changes

#### Scenario: Delete does not select or run
- **WHEN** the user clicks the delete button or the run arrow on a list entry other than the selected one
- **THEN** the click performs only that action and does not change the selected study

### Requirement: Tran run resource
When the UI runs a `tran` study, the server SHALL keep the run's data and give it a new run id, unique for the life of the server process. The run request SHALL return `{"id", "name", "status": "ok", "type": "tran", "run_id", "t0", "t1", "points", "probes"}`, where `t0` and `t1` are the first and last simulated times in seconds, `points` is the number of time samples, and `probes` maps each probed net to `{"min", "max"}`, its smallest and largest value in volts. A failed `tran` run SHALL return `{"id", "name", "status": "error", "error"}` and keep no data. The server SHALL keep only the latest run of each study, identified by project path and study id: a new run of that study, whether it succeeds or fails, SHALL discard the previous one. A UI run SHALL write no CSV files. Runs SHALL be kept in server memory only and are lost when the server stops.

#### Scenario: Tran run returns a summary
- **WHEN** the UI runs a `tran` study with probe `/out` and `tstop` `1m`
- **THEN** the response has status `ok`, a `run_id`, `t1` equal to 0.001, a positive `points`, and `min` and `max` for `/out`

#### Scenario: No CSV files from the UI
- **WHEN** the UI runs a `tran` study
- **THEN** no `.csv` file is written beside the config or anywhere else under the root

#### Scenario: Re-run discards the previous run
- **WHEN** a `tran` study has run with id `A` and runs again, getting id `B`
- **THEN** waveform requests for `B` succeed and requests for `A` are answered "not found"

#### Scenario: Failed run discards the previous run
- **WHEN** a `tran` study has run with id `A`, its probe is renamed to a net that does not exist, and it runs again
- **THEN** the run returns status `error` with the message, and requests for `A` are answered "not found"

### Requirement: Run scratch storage
When it starts, the server SHALL create a private scratch directory that is not inside the `--root` directory. The working files of every UI run (the edited netlist, any harness netlist, the raw file and the simulator log) SHALL be written under that directory and nowhere else. A run's working files SHALL be removed once its data has been read. The scratch directory and everything in it SHALL be removed when the server stops.

#### Scenario: Scratch is outside the root
- **WHEN** the server is running with `--root <dir>`
- **THEN** its scratch directory is not `<dir>` or inside `<dir>`

#### Scenario: Scratch removed on shutdown
- **WHEN** the server stops normally after one or more runs
- **THEN** its scratch directory no longer exists

### Requirement: Windowed waveform data
The server SHALL provide `GET /api/runs/<run_id>/waveform` with query parameters `probe` (a probed net of that run, required), `t0` and `t1` (the time window in seconds; each defaults to the run's first or last time) and `width` (the plot width in pixels, an integer from 1 to 10000, required). It SHALL return `{"run_id", "probe", "t0", "t1", "decimated", "points", "time", "values"}`, where `points` is the number of samples of the run inside the window, and `time` and `values` are equal-length arrays in increasing time order. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside the window, with `decimated` false. Otherwise the server SHALL divide the window into `width` equal columns and, for each column that holds samples, return the column's smallest and largest sample in the order they occur (one sample when they are the same), with `decimated` true. In both cases the response SHALL also include the last sample before `t0` and the first sample after `t1`, when they exist, so that a line drawn through the samples reaches the window edges. Values SHALL be returned at full precision. An unknown or discarded run id, or a `probe` that the run did not record, SHALL be answered with a "not found" error. A missing or out-of-range `width`, or `t0` not less than `t1`, SHALL be rejected with an error.

#### Scenario: Short window at full resolution
- **WHEN** a run has 300 samples between `t0` and `t1` and the request has `width` 500
- **THEN** the response has `decimated` false and all 300 samples, plus the nearest sample outside each edge

#### Scenario: Long window keeps the extremes
- **WHEN** a run has 100000 samples in the window, including a one-sample spike, and the request has `width` 500
- **THEN** the response has `decimated` true, at most 1002 samples, and includes the spike sample and the window's smallest and largest values

#### Scenario: Unknown probe
- **WHEN** a request names a probe the run did not record
- **THEN** the server answers "not found" and names the probe

#### Scenario: Invalid window
- **WHEN** a request has `t0` equal to `t1`, or `width` 0
- **THEN** the server rejects it with an error and returns no data

### Requirement: Waveform tile
A waveform tile SHALL show one probe of one `tran` study: its header SHALL show the study's name, the study id and the probe, and its body SHALL plot the probe's voltage against time, with a time axis in seconds and a voltage axis in volts, both with SI-prefixed tick labels. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run did not record the tile's probe, that the probe is not in the latest run. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range or its size changes. When a `tran` study runs and the workspace has no waveform tile for that study, the UI SHALL add one waveform tile per probe at the bottom of the workspace, in the study's probe order, all in one new x-group. When the workspace already has a waveform tile for the study, running it SHALL update its tiles in place, keeping their positions and heights, and SHALL NOT add tiles. The workspace's add-tile action SHALL also offer each probe of each `tran` study that has no waveform tile for that probe; a tile added this way SHALL start in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and the workspace has no tile for `tr`
- **THEN** waveform tiles for `/in` then `/out` are added at the bottom of the workspace, in one x-group, and each plots its probe once the run succeeds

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
Every waveform tile SHALL belong to exactly one x-group. All tiles in an x-group SHALL show the same time range: zooming, panning or fitting the time axis in one tile SHALL apply to every tile in its group, and SHALL NOT change tiles in other groups. Each tile's voltage axis SHALL remain its own. Each tile's header SHALL show which x-group it belongs to, and SHALL let the user move the tile into another existing x-group or into a new x-group of its own; a tile that joins a group SHALL take on that group's time range. A group whose time range has not been set SHALL show the full time range of the first run it plots. Running a study SHALL NOT change its group's time range once set; fitting SHALL show the full time range of the group's runs.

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
In a waveform tile, turning the mouse wheel over the plot SHALL zoom the time axis in or out around the time under the pointer, and Shift+wheel SHALL zoom the voltage axis around the voltage under the pointer. Dragging in the plot SHALL pan the time axis, and SHALL also pan the voltage axis once the user has zoomed it. Dragging with Ctrl (Cmd on macOS) held SHALL zoom both axes to the dragged box. Double-clicking the plot, or the tile's Fit button, SHALL show the full time range of the group's runs and fit the voltage axis to the data. Until the user zooms or pans the voltage axis, it SHALL fit the data in the visible time range.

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

## REMOVED Requirements

### Requirement: Op and tran study editing
**Reason**: Tran studies become runnable, so the requirement's "only `op` studies are runnable" rule and its "Tran study is editable but not runnable" scenario no longer hold. A MODIFIED requirement cannot drop a scenario.
**Migration**: Replaced by "Editing and running op and tran studies", which keeps every other sentence and scenario unchanged and makes `tran` studies runnable.
