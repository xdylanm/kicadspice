## MODIFIED Requirements

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL reference the schematic by its file name as `project` and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, written as `"probes": {"voltage": [], "current": []}`, so the file passes the same validation as the CLI. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written with `project` `b.kicad_sch` and a single `op` study, and `kicadspice run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with an identifier of the file's modification state. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis` and `sources`). When the loaded config has a study whose `probes` is in the older list form, the server SHALL return that study's `probes` as `{"voltage": <the list>, "current": []}`. The UI SHALL NOT mark that as an unsaved edit, and the file SHALL NOT be rewritten until the user next saves, which then writes every study's `probes` in the object form. A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's modification state differs from the identifier supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Old probes list migrated on save
- **WHEN** a config whose studies have `"probes": ["/Vout"]` is loaded, the file is not changed by loading, and the user renames a study and saves
- **THEN** the written file has `"probes": {"voltage": ["/Vout"], "current": []}` for each such study, and `kicadspice run` accepts it

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout`, the components `R1`, `R2` and `V1`, and the current probe entries `R1`, `R2` and `V1`

#### Scenario: Transistor terminals listed
- **WHEN** the UI requests the netlist information for a netlist containing bipolar transistor `Q1` and subcircuit instance `XU1`
- **THEN** the current probe entries include `Q1:c`, `Q1:b` and `Q1:e`, and no entry for `XU1`

#### Scenario: Netlist missing
- **WHEN** the project's `.cir` does not exist
- **THEN** the response reports the netlist as unavailable and the UI falls back to free-text entry with a notice

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op` or `tran`, setting each study's `id`, `name`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC"). When adding a study the user SHALL choose its type, `op` or `tran`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable. The probes editor SHALL show two sub-headings, **Voltage** and **Current**, each with its own list of probes and its own picker. Voltage probes SHALL be chosen from the netlist's nets when available. Current probes SHALL be chosen from the netlist's current probe entries and the study's harness sources (as `V<name>`) when available. Both pickers SHALL also accept any text. A probe added under a sub-heading SHALL be saved in that kind's list of `probes`. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values. Studies of type `op` and `tran` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**, and a `tran` study's list entry SHALL also show its type badge. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op` with id `dc2`, a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op`

#### Scenario: Add a current probe
- **WHEN** the user adds `R1` under the **Current** sub-heading of study `op`, whose probes are `{"voltage": ["/Vout"]}`, and saves
- **THEN** the config on disk has `"probes": {"voltage": ["/Vout"], "current": ["R1"]}` for `op`, and `kicadspice run` accepts the config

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

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with a **Voltage** sub-heading, followed by one row per probed net and its recorded value in volts, and then a **Current** sub-heading, followed by one row per probed current, labelled `I(<entry>)`, and its value in amperes. A sub-heading is omitted when the study has no probes of that kind; for a successful `tran` study, each probe's waveform (see "Waveform tile"); for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies, and are not persisted across page reloads.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table

#### Scenario: Waveforms shown
- **WHEN** study `tr` with probes `/in` and `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting each of `/in` and `/out` against time

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error) and, for a successful `op` study, a table of its probed voltages in volts and probed currents in amperes, under **Voltage** and **Current** sub-headings as described in "Results display"; for a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so. When an `op` study runs and the workspace has no tile for it, the UI SHALL add a values tile for that study at the bottom of the workspace. When the workspace already has a tile for the study, running it SHALL update that tile in place, keeping its position and height.

#### Scenario: Run adds a tile
- **WHEN** the user runs study `op` and the workspace has no tile for it
- **THEN** a values tile for `op` is added at the bottom of the workspace, showing its status and, on success, its probed values

#### Scenario: Currents shown with units
- **WHEN** study `op` probes voltage `/Vout` and current `R1` and succeeds with 2.5 V and 250 µA
- **THEN** its values tile shows `/Vout` with 2.5 V under **Voltage** and `I(R1)` with 250 µA under **Current**

#### Scenario: Re-run updates in place
- **WHEN** the workspace has a values tile for `op` in the second position and the user runs `op` again
- **THEN** the same tile shows the new values and is still second, with the same height

#### Scenario: Run all adds tiles in order
- **WHEN** the user runs all studies, the config has `op` studies `a` and `b`, and the workspace has no tiles
- **THEN** values tiles for `a` and `b` are added in that order

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (which tiles exist, which study each refers to, the probe, its kind (voltage or current) and the x-group of each waveform tile, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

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

### Requirement: Tran run resource
When the UI runs a `tran` study, the server SHALL keep the run's data and give it a new run id, unique for the life of the server process. The run request SHALL return `{"id", "name", "status": "ok", "type": "tran", "run_id", "t0", "t1", "points", "probes"}`, where `t0` and `t1` are the first and last simulated times in seconds, `points` is the number of time samples, and `probes` is `{"voltage": {...}, "current": {...}}`. `voltage` maps each probed net to `{"min", "max"}`, its smallest and largest value in volts. `current` maps each current probe entry, as the config spells it, to its smallest and largest value in amperes. A failed `tran` run SHALL return `{"id", "name", "status": "error", "error"}` and keep no data. The server SHALL keep only the latest run of each study, identified by project path and study id: a new run of that study, whether it succeeds or fails, SHALL discard the previous one. A UI run SHALL write no CSV files. Runs SHALL be kept in server memory only and are lost when the server stops.

#### Scenario: Tran run returns a summary
- **WHEN** the UI runs a `tran` study with probe `/out` and `tstop` `1m`
- **THEN** the response has status `ok`, a `run_id`, `t1` equal to 0.001, a positive `points`, and `min` and `max` for `/out` under `probes.voltage`

#### Scenario: No CSV files from the UI
- **WHEN** the UI runs a `tran` study
- **THEN** no `.csv` file is written beside the config or anywhere else under the root

#### Scenario: Re-run discards the previous run
- **WHEN** a `tran` study has run with id `A` and runs again, getting id `B`
- **THEN** waveform requests for `B` succeed and requests for `A` are answered "not found"

#### Scenario: Failed run discards the previous run
- **WHEN** a `tran` study has run with id `A`, its probe is renamed to a net that does not exist, and it runs again
- **THEN** the run returns status `error` with the message, and requests for `A` are answered "not found"

### Requirement: Windowed waveform data
The server SHALL provide `GET /api/runs/<run_id>/waveform` with query parameters `probe` (required: a probed net of that run, or for a current a current probe entry of that run), `kind` (`voltage` or `current`, default `voltage`), `t0` and `t1` (the time window in seconds; each defaults to the run's first or last time) and `width` (the plot width in pixels, an integer from 1 to 10000, required). It SHALL return `{"run_id", "probe", "kind", "t0", "t1", "decimated", "points", "time", "values"}`, where `points` is the number of samples of the run inside the window, and `time` and `values` are equal-length arrays in increasing time order. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside the window, with `decimated` false. Otherwise the server SHALL divide the window into `width` equal columns and, for each column that holds samples, return the column's smallest and largest sample in the order they occur (one sample when they are the same), with `decimated` true. In both cases the response SHALL also include the last sample before `t0` and the first sample after `t1`, when they exist, so that a line drawn through the samples reaches the window edges. Values SHALL be returned at full precision. An unknown or discarded run id, or a `probe` that the run did not record as that `kind`, SHALL be answered with a "not found" error. A `kind` other than `voltage` or `current` SHALL be rejected with an error. A missing or out-of-range `width`, or `t0` not less than `t1`, SHALL be rejected with an error.

#### Scenario: Short window at full resolution
- **WHEN** a run has 300 samples between `t0` and `t1` and the request has `width` 500
- **THEN** the response has `decimated` false and all 300 samples, plus the nearest sample outside each edge

#### Scenario: Long window keeps the extremes
- **WHEN** a run has 100000 samples in the window, including a one-sample spike, and the request has `width` 500
- **THEN** the response has `decimated` true, at most 1002 samples, and includes the spike sample and the window's smallest and largest values

#### Scenario: Unknown probe
- **WHEN** a request names a probe the run did not record
- **THEN** the server answers "not found" and names the probe

#### Scenario: Current waveform
- **WHEN** a run probed current `R1` and a request has `probe` `R1` and `kind` `current`
- **THEN** the response has `kind` `current` and `R1`'s current samples in amperes

#### Scenario: Invalid window
- **WHEN** a request has `t0` equal to `t1`, or `width` 0
- **THEN** the server rejects it with an error and returns no data

### Requirement: Waveform tile
A waveform tile SHALL show one probe of one `tran` study, a voltage or a current. Its header SHALL show the study's name, the study id and the probe: the net name for a voltage, `I(<entry>)` for a current. Its body SHALL plot the probe against time, with a time axis in seconds and a value axis in volts for a voltage or amperes for a current, both with SI-prefixed tick labels. Readouts and measurements in the tile SHALL use the same unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run did not record the tile's probe, that the probe is not in the latest run. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range or its size changes. When a `tran` study runs and the workspace has no waveform tile for that study, the UI SHALL add one waveform tile per probe at the bottom of the workspace, all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the workspace already has a waveform tile for the study, running it SHALL update its tiles in place, keeping their positions and heights, and SHALL NOT add tiles. The workspace's add-tile action SHALL also offer each probe of each `tran` study that has no waveform tile for that probe; a tile added this way SHALL start in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and the workspace has no tile for `tr`
- **THEN** waveform tiles for `/in` then `/out` are added at the bottom of the workspace, in one x-group, and each plots its probe once the run succeeds

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and the workspace has no tile for `tr`
- **THEN** a tile for `/out` and then a tile headed `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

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

### Requirement: Gate measurements
While an x-group shows X1 and X2, the interval between them SHALL be the group's measurement gate, from the smaller of the two times to the larger. Each tile in the group SHALL show its probe's min, max, peak-to-peak (max − min), mean and RMS over the gate, computed by the server from the run's full-resolution samples, and SHALL update them when a cursor is released or the study runs again. The waveform SHALL be taken as the straight lines between consecutive samples. Values at the gate edges SHALL be interpolated, min and max SHALL include those edge values, and mean and RMS SHALL be the time-weighted average and root-mean-square of that line over the gate. When the gate has zero width or does not overlap the run's time range, the tile SHALL show the measurements as unavailable. A gate that only partly overlaps the run SHALL be measured over the overlapping part.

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

### Requirement: Waveform export
Each waveform tile that is plotting a run SHALL offer an export menu in its header with **PNG**, **CSV (visible range)**, **CSV (whole run)** and, while its group shows X1 and X2, **CSV (X1–X2)**. A tile with no run to plot SHALL NOT offer export.

**PNG** SHALL save an image of the tile's plot as currently shown (time range, value range, the shown cursors and the study name, study id and probe as a title), always drawn in the light theme's colours whatever theme the UI uses, and without the hover crosshair. It SHALL be named `<study id>.<probe>.png`, using the same probe name sanitizing as the CLI's CSV files.

**CSV** SHALL save a file of the probe's full-resolution samples over the chosen time range, produced by the server, with the header row `time,<probe>`, where `<probe>` is the net name for a voltage and `I(<entry>)` for a current, and one row per sample in time order, values at full precision. The file SHALL be named `<study id>.<probe>.csv`, as `kicadspice run` names its CSV files.

The server SHALL provide `GET /api/runs/<run_id>/csv` with query parameters `probe` (required), `kind` (`voltage` or `current`, default `voltage`), `t0` and `t1` (each defaulting to the run's first or last time). It SHALL return the run's samples with `t0 <= time <= t1` as `text/csv`, marked as a download with that file name. A window that holds no samples SHALL return only the header row. An unknown or discarded run id, or a probe the run did not record as that `kind`, SHALL be answered "not found". `t0` not less than `t1` SHALL be rejected with an error. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the visible range
- **WHEN** the group of a tile for `tr` probe `/out` shows 0.2–0.3 ms and the user chooses CSV (visible range)
- **THEN** the browser saves `tr._out.csv` with header `time,/out` and every sample of the run from 0.2 ms to 0.3 ms, even where the plot was decimated

#### Scenario: Export a current
- **WHEN** the user chooses CSV (whole run) on the tile for `tr` current probe `Q1:c`
- **THEN** the browser saves `tr.I_Q1_c_.csv` with header `time,I(Q1:c)`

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
