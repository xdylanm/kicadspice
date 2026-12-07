## ADDED Requirements

### Requirement: Sweep run resource
When the UI runs a study that has at least one enabled sweep axis, the server SHALL run the study's sweep in the background with the same execution as `kicadspice run --study <id> --sweep`: one point at a time, in point order, with a failing point not stopping later points. Each run SHALL use the saved config as it was when the run started; saving the config during the run SHALL NOT change it.

**Starting.**
- The run request SHALL return at once with `{"id", "name", "status": "running", "type", "sweep": {"sweep_id", "total"}}`. `sweep_id` is new and unique for the life of the server process, and `total` is the number of points.
- When the study's enabled axes have more than 100 points, the server SHALL refuse the run unless the request sets `force` to true. The refusal SHALL name the point count, and no point SHALL run.
- A study SHALL have at most one run in progress, identified by project path and study id. A request to run a study that is still running SHALL be refused with an error saying it is running.
- A sweep that fails before any point runs (for example, its netlist cannot be loaded) SHALL end with status `error` and the error message.

**Progress.** A progress request for a `sweep_id` SHALL return:
- `state`: `running`, `done`, `cancelled` or `error`;
- `total`;
- `done`: the number of points finished;
- `failed`: the number of failed points;
- `results`: the finished points, each `{"point", "values", "status", "error"?}` as in the CLI's JSON report.

The request MAY ask only for results after a given point count. For an `op` study, each finished `ok` point SHALL also carry `probes`: `{"voltage": {...}, "current": {...}}` with its probed values. For a `tran` or `ac` study, each finished `ok` point SHALL carry a `run_id` and the summary a single `tran` or `ac` run returns (see "Tran run resource" and "AC run resource"). The waveform, measure and CSV requests SHALL accept that `run_id` as they accept a single run's.

**Cancelling.** A cancel request SHALL stop the run after the point that is running; no later point SHALL start. The finished points SHALL be kept, and the run SHALL end in state `cancelled`. Cancelling a run that has ended SHALL change nothing.

**Ending.** When the run ends, its status SHALL be `ok` unless every point that ran failed, or the run failed before any point; then it is `error`.

**What is kept.** A study's sweep run, with its points' data, SHALL be kept as that study's latest run, in server memory only. Starting any new run of the study, swept or not, SHALL discard it and its point runs, and their ids SHALL then be reported as not found. Stopping the server SHALL cancel runs in progress.

#### Scenario: Start a sweep
- **WHEN** the UI runs a `tran` study whose sweep has one enabled axis with values `1k`, `2k` and `3k`
- **THEN** the response has status `running`, a `sweep_id` and `total` 3, and progress requests then report `done` rising to 3 and state `done`

#### Scenario: Points of a tran sweep can be plotted
- **WHEN** that sweep has finished and point 2 is `ok`
- **THEN** point 2's entry has a `run_id`, and a waveform request for that `run_id` returns its probes' samples

#### Scenario: Cancel keeps finished points
- **WHEN** a sweep of 9 points (numbered 0 to 8) is cancelled while point 3 runs
- **THEN** point 3 finishes, no further point runs, the state is `cancelled`, and points 0 to 3 are in the results

#### Scenario: Large sweep needs force
- **WHEN** the UI asks to run a study whose enabled axes have 11 × 11 points, without `force`
- **THEN** the server refuses with a message naming 121 points, and no point runs

#### Scenario: One run per study
- **WHEN** a request asks to run a study whose sweep is still running
- **THEN** the server refuses it, and the running sweep continues

#### Scenario: Edits during a run
- **WHEN** the user changes and saves an axis's values while that study's sweep runs
- **THEN** the run continues with the values it started with

#### Scenario: A new run replaces the sweep
- **WHEN** a study's sweep has finished and the study is run again
- **THEN** the earlier sweep's `sweep_id` and point `run_id`s are reported as not found

### Requirement: Sweep progress and cancel
While a study's sweep runs, its status SHALL be running, and its values tile SHALL show the progress as `Point <done> of <total>` with a progress bar and a Cancel button. The study list's and the tab's Run action for that study SHALL be replaced by a Cancel action with the accessible name "Cancel <study name>". The UI SHALL update the progress and the points table at least once a second while the run is in progress. Cancelling SHALL send a cancel request. A cancelled run SHALL show `Cancelled after <done> of <total> points` above its points table. A run's status SHALL be `ok` or `error` as the server ends it.

Running a single sweep study SHALL release the UI once the sweep has started. While it runs, the user MAY edit and save the config, view other studies' results, and run other studies. Switching to another project SHALL cancel the sweeps the page started.

#### Scenario: Progress shown
- **WHEN** a 9-point sweep has finished 3 points
- **THEN** its values tile shows `Point 3 of 9` with a progress bar, three rows in its points table, and a Cancel button

#### Scenario: Other studies run meanwhile
- **WHEN** study `a`'s sweep is running and the user runs `op` study `b`
- **THEN** `b` runs and shows its result while `a`'s sweep continues

#### Scenario: Cancel from the tab
- **WHEN** the user activates "Cancel a" on the running sweep of study `a`
- **THEN** the sweep stops after its current point and shows `Cancelled after <n> of 9 points` with the finished points

### Requirement: Sweep point limit confirmation
Before running a study whose enabled axes have more than 100 points, the UI SHALL ask for confirmation, naming the study and its point count. Confirming SHALL run it with `force`. Declining SHALL leave the study unrun: its previous result is kept, and a batch continues with its next study.

#### Scenario: Confirm a large sweep
- **WHEN** the user runs a study with 121 points and confirms
- **THEN** the sweep runs with all 121 points

#### Scenario: Decline a large sweep
- **WHEN** the user runs a study with 121 points and declines
- **THEN** nothing runs and the study keeps its previous result

### Requirement: Sweep points table
A swept study's values tile SHALL show a points table with one row per finished point, in point order:
- **Columns:** `point`, one column per swept target headed by its column name, and a status column showing `ok` or the point's error.
- **`op` study:** the table SHALL also have one column per probe, labelled as in "Results display" (`<net>` in volts, `I(<entry>)` in amperes), filled for each `ok` point.
- **`tran` or `ac` study:** the table SHALL have no probe columns, and each `ok` row SHALL be selectable (see "Plotting a sweep point").

A failed point's row SHALL be highlighted as an error, with the error message in its status cell. A run that ended in `error` before any point ran SHALL show its error in place of the table. When an `op`, `tran` or `ac` sweep study runs and its tab has no values tile, the UI SHALL add one, as it does for an `op` study (see "Values tile").

#### Scenario: op sweep table
- **WHEN** an `op` study probing `/out` sweeps `vin` over `1`, `2` and `3` and every point succeeds
- **THEN** its values tile shows rows for points 0, 1 and 2 with `vin` `1`, `2`, `3` and each point's `/out` voltage

#### Scenario: Failed point shown
- **WHEN** point 1 of that sweep fails with "ngspice exited with status 1"
- **THEN** its row is highlighted as an error with that message, and points 0 and 2 show their values

#### Scenario: tran sweep gets a values tile
- **WHEN** a `tran` sweep study runs and its tab has only waveform tiles
- **THEN** a values tile with the points table is added to the tab

### Requirement: Plotting a sweep point
A `tran` or `ac` sweep study's waveform tiles SHALL plot one point of its latest sweep at a time: its selected point. Selecting an `ok` row of the points table, by pointer or keyboard, SHALL select that point. When no point is selected, the first `ok` point SHALL be selected once it finishes. The waveform tiles SHALL then behave as for a single run of the study, plotting, measuring and exporting the selected point's data. Each waveform tile's header SHALL name the selected point, e.g. `point 2: R5=3k`, and the selected row SHALL be highlighted. Selecting a point SHALL keep the tiles' x ranges, cursors and selected traces. While no point has finished `ok`, the waveform tiles SHALL show the run's status, as for a single run.

#### Scenario: Select a point
- **WHEN** a `tran` sweep of `R5` over `1k`, `2k`, `3k` has finished and the user selects the row of point 2
- **THEN** the study's waveform tiles plot point 2's waveforms, their headers say `point 2: R5=3k`, and the row is highlighted

#### Scenario: First point shown by default
- **WHEN** the sweep's first `ok` point finishes and no point is selected
- **THEN** the waveform tiles plot that point

### Requirement: Sweep data downloads
A swept study's values tile SHALL offer a download menu once its run has ended with at least one finished point. The menu SHALL offer:
- **Parquet**: the sweep's table;
- **Sidecar**: the `.sweep.json` file;
- **CSV**: for an `op` study only.

Each file SHALL have the content and name `kicadspice run --sweep` gives it for that study (`<stem>.parquet`, `<stem>.sweep.json`, `<stem>.csv`). For a cancelled run, the files SHALL hold only the points that ran. The files SHALL be kept with the run and discarded with it.

#### Scenario: Download a sweep's Parquet file
- **WHEN** a finished `tran` sweep of study `Step` is downloaded as Parquet
- **THEN** the browser saves `step_tran.parquet` with the same columns and rows `kicadspice run --sweep` would write for that study

#### Scenario: Cancelled run's files
- **WHEN** a 9-point sweep cancelled after 4 points is downloaded as Sidecar
- **THEN** the sidecar lists points 0 to 3

### Requirement: Results from an earlier version
When a study's latest sweep ran with a version of the study that differs from the study as it now is in the editor (saved or not), its values tile SHALL show the note "These results are from an earlier version of this study." The note SHALL go away when the study matches that version again, and when the study is run again.

#### Scenario: Edited after the run
- **WHEN** a sweep has finished and the user changes one of its axis values
- **THEN** the study's values tile shows that its results are from an earlier version

## MODIFIED Requirements

### Requirement: Run studies
The UI SHALL let the user run one selected study, all selected studies, or all runnable (`op`, `tran` and `ac`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one at a time, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes.

**Execution.** Each run SHALL use the same execution as `kicadspice run --study <id>`, except that:
- a `tran` or `ac` run SHALL write no CSV files and SHALL return a run summary instead (see "Tran run resource" and "AC run resource");
- a study with at least one enabled sweep axis SHALL run as a background sweep (see "Sweep run resource");
- a study whose `sweep` axes are all disabled SHALL run once with its `parameters`, as it does from the command line.

**Isolation.** Each run SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running.

**Batches.** In a batch (Run selected or Run all), a sweep study SHALL be waited for until its sweep ends before the next study starts, and a study that is already running SHALL be skipped.

**Unsupported types.** The server SHALL reject a request to run a study whose type is not `op`, `tran` or `ac`.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with an `op` study that fails and a `tran` study that succeeds
- **THEN** both are attempted, the failed study shows `error` with its message, and the `tran` study shows `ok` and its waveforms

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a study whose type is not `op`, `tran` or `ac`
- **THEN** the server rejects it with an error that names the unsupported type

#### Scenario: Sweep study runs its sweep
- **WHEN** the user runs an `op` study that has an enabled sweep axis
- **THEN** every point of its sweep runs, and its values tile shows the points table

#### Scenario: Sweep study runs its nominal configuration
- **WHEN** the user runs an `op` study whose sweep axes are all disabled
- **THEN** the study runs once with its `parameters` and shows `ok` with its probe values

#### Scenario: Batch waits for a sweep
- **WHEN** the user runs all studies, and the first is a sweep study and the second an `op` study
- **THEN** the `op` study starts only after the sweep has ended

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error). For a successful `op` study run once, it SHALL show a table of its probed voltages in volts and probed currents in amperes, under **Voltage** and **Current** sub-headings as described in "Results display". For a sweep study's latest run, it SHALL show the run's progress and points table (see "Sweep progress and cancel" and "Sweep points table"). For a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so.

When an `op` study, or a `tran` or `ac` study with an enabled sweep axis, runs and its tab has no values tile, the UI SHALL add a values tile for that study at the end of its tab's bottom-right area (see "Split areas"). When the tab already has the tile, running it SHALL update that tile in place, keeping its area, position and height. A `tran` or `ac` sweep study's tab SHALL offer the values tile under "+ Add tile…" when it has none.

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

#### Scenario: Values tile for a tran sweep
- **WHEN** the user closes a `tran` sweep study's values tile
- **THEN** that tab's "+ Add tile…" offers the values tile
