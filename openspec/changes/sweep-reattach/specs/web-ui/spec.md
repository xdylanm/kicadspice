## ADDED Requirements

### Requirement: Latest results resource
The server SHALL keep each study's latest run result, identified by project path and study id, in server memory only, whatever the study's type and whether the run succeeded or failed. A result SHALL be replaced when the study runs again and SHALL be lost when the server stops.

A request for a project's latest results SHALL return one entry per study that has a kept result, keyed by study id. Each entry SHALL hold:
- `result`: the response the run request returned when the study ran:
  - an `op` study's probed values;
  - a `tran` or `ac` study's run summary;
  - for a sweep, the start response with `status` `running`, its `sweep_id` and `total`;
  - for a failed run, `status` `error` with the error message;
- `study`: the study as it was when the run started.

For a sweep, the entry SHALL also give the sweep's current `state` (`running`, `done`, `cancelled` or `error`). Its points SHALL be read through the sweep's progress request.

The results SHALL hold only studies of the requested project. A project with no kept results SHALL return an empty set. A `tran` or `ac` result's `run_id`, and a sweep's `sweep_id`, SHALL work with the run and sweep requests as they did when the run returned them.

#### Scenario: Results after runs
- **WHEN** `op` study `a` and `tran` study `b` of a project have run, and `a` failed
- **THEN** the project's latest results hold `a` with status `error` and its message, and `b` with its run summary, whose `run_id` still returns waveforms

#### Scenario: Running sweep listed
- **WHEN** study `s`'s sweep is running and the project's latest results are requested
- **THEN** the entry for `s` has status `running`, its `sweep_id` and `total`, state `running`, and the study as it ran

#### Scenario: Replaced result
- **WHEN** study `a` runs, its study is edited and saved, and it runs again
- **THEN** the latest results hold only the second run, with the edited study

#### Scenario: Other projects left out
- **WHEN** studies of projects `p` and `q` have run, and `p`'s latest results are requested
- **THEN** only `p`'s studies are listed

### Requirement: Restoring results on open
When the UI opens a project or loads its config, it SHALL request the project's latest results and show each one for its study as if the study had just run, for the studies that are in the loaded config:
- the study's status SHALL be set from the result;
- its values tile SHALL show its values, its error, or its sweep's points table and progress;
- its waveform tiles SHALL plot the run, or the sweep's selected point;
- a sweep that is still running SHALL be followed as one started from this page: its progress updates and its Cancel action works.

Restoring SHALL add a tile only where running would. It SHALL NOT change the layout the user has saved, apart from adding the tiles a run adds when the study's tab has none. A result for a study id that is not in the config SHALL be ignored. When the request fails, the UI SHALL show the project without results and SHALL NOT report an error beyond the message area.

#### Scenario: Reload keeps a finished sweep
- **WHEN** study `s`'s 9-point sweep has finished and the user reloads the page and reopens the project
- **THEN** `s` shows `ok`, its values tile shows all nine points without a progress bar, and its downloads work

#### Scenario: Reload reattaches to a running sweep
- **WHEN** study `s`'s sweep is at point 3 of 9 and the user reloads the page and reopens the project
- **THEN** `s` shows running, its values tile shows `Point 3 of 9` or later and keeps updating, and "Cancel s" stops the sweep

#### Scenario: Reload keeps a tran run
- **WHEN** `tran` study `tr` has run and its tab has waveform tiles for `/in` and `/out`, and the user reloads the page and reopens the project
- **THEN** the tiles plot `/in` and `/out` from that run without running it again

#### Scenario: Deleted study ignored
- **WHEN** study `a` has run, its entry is removed from the config file outside the UI, and the user reopens the project
- **THEN** no tab or result for `a` is shown and the other studies' results are

## MODIFIED Requirements

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with a **Voltage** sub-heading, followed by one row per probed net and its recorded value in volts, and then a **Current** sub-heading, followed by one row per probed current, labelled `I(<entry>)`, and its value in amperes. A sub-heading is omitted when the study has no probes of that kind; for a successful `tran` study, each probe's waveform (see "Waveform tile"); for a successful `ac` study, each probe's frequency response (see "AC waveform tiles"); for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies. They SHALL be shown again after a page reload, or after reopening the project, for as long as the server keeps them (see "Restoring results on open"). They SHALL NOT survive a server restart.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table

#### Scenario: Waveforms shown
- **WHEN** study `tr` with probes `/in` and `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting each of `/in` and `/out` against time

#### Scenario: Frequency response shown
- **WHEN** `ac` study `bode` with probe `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting `/out`'s magnitude and phase against frequency

#### Scenario: Results after a reload
- **WHEN** study `op` has succeeded with `/Vout` at 2.5 V and the user reloads the page and reopens the project
- **THEN** the values tile for `op` shows `/Vout` with 2.5 and the study shows `ok`

### Requirement: Sweep progress and cancel
While a study's sweep runs, its status SHALL be running, and its values tile SHALL show the progress as `Point <done> of <total>` with a progress bar and a Cancel button. The study list's Run sweep action and the tab's Run sweep action for that study SHALL be replaced by a Cancel action with the accessible name "Cancel <study name>". The UI SHALL update the progress and the points table at least once a second while the run is in progress. Cancelling SHALL send a cancel request. A cancelled run SHALL show `Cancelled after <done> of <total> points` above its points table. A run's status SHALL be `ok` or `error` as the server ends it.

Running a single sweep study SHALL release the UI once the sweep has started. While it runs, the user MAY edit and save the config, view other studies' results, and run other studies. Switching to another project SHALL stop following the project's sweeps and SHALL NOT cancel them. They SHALL continue on the server, and reopening the project SHALL reattach to them (see "Restoring results on open").

#### Scenario: Progress shown
- **WHEN** a 9-point sweep has finished 3 points
- **THEN** its values tile shows `Point 3 of 9` with a progress bar, three rows in its points table, and a Cancel button

#### Scenario: Other studies run meanwhile
- **WHEN** study `a`'s sweep is running and the user runs `op` study `b`
- **THEN** `b` runs and shows its result while `a`'s sweep continues

#### Scenario: Cancel from the tab
- **WHEN** the user activates "Cancel a" on the running sweep of study `a`
- **THEN** the sweep stops after its current point and shows `Cancelled after <n> of 9 points` with the finished points

#### Scenario: Switching projects leaves a sweep running
- **WHEN** study `a`'s sweep is running, and the user opens another project and then reopens `a`'s project
- **THEN** `a`'s sweep has kept running, and its values tile shows its progress or its finished points

### Requirement: Results from an earlier version
When a study's latest sweep ran with a version of the study that differs from the study as it now is in the editor (saved or not), its values tile SHALL show the note "These results are from an earlier version of this study." The version a result ran with SHALL be the study as the server ran it, so the note SHALL be right for results restored after a reload. Two versions SHALL be compared by content, so that the order of an object's keys does not make them differ. The note SHALL go away when the study matches that version again, and when the study is run again.

#### Scenario: Edited after the run
- **WHEN** a sweep has finished and the user changes one of its axis values
- **THEN** the study's values tile shows that its results are from an earlier version

#### Scenario: Restored results match
- **WHEN** a sweep has finished and the user, without changing the study, reloads the page and reopens the project
- **THEN** the restored values tile shows no earlier-version note

#### Scenario: Restored results from an edited study
- **WHEN** a sweep has finished, the user changes an axis value and saves, then reloads the page and reopens the project
- **THEN** the restored values tile shows that its results are from an earlier version
