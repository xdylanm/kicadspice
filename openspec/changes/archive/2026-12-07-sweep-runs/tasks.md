## 1. Sweep runner hooks

- [x] 1.1 Add the optional `on_point` and `should_stop` arguments to `sweep.run_sweep_study`, as in design §1.
  - `on_point` is called after each point is written.
  - `should_stop` is checked before each later point. A stop writes the sidecar and result from the points that ran, and sets `"cancelled": true`.
  - Verify with `tests/test_sweep.py` tests: `on_point` sees points 0 to N−1 in order with their data; stopping after 2 of 5 points gives a Parquet table and sidecar with only points 0 and 1; and the existing CLI sweep tests pass unchanged.

## 2. Server: sweep jobs

- [x] 2.1 Add `SweepJob` and its background thread to `web/runs.py`.
  - Record each point. `tran` and `ac` points become `Run`/`AcRun` entries under their own `run_id`, and `op` points carry `probes`.
  - Store the job as the study's latest result. Replacing it discards its point runs and its scratch directory.
  - Keep a `running` map so a study has one run at a time, and have `close()` cancel and join jobs.
  - Verify with unit tests on `RunStore`: point runs can be fetched by `run_id`; replacing a job makes its ids raise `RunNotFound`; a second start for the same key is refused; `close()` stops a running job.
- [x] 2.2 Start a job from `run_project_study` for a study with an active sweep, as in design §3.
  - Without `force`, more than 100 points is refused, naming the count.
  - Return the `running` response, and remove `SWEEP_NOTICE`.
  - Have `_run_tran` and `_run_ac` refuse while the study is running.
  - Verify with web tests: a `tran` sweep returns `running` with `sweep_id` and `total`; an 11 × 11 sweep is refused without `force` and starts with it; an all-disabled sweep runs once with no notice.
- [x] 2.3 Add the sweep endpoints to `server.py`:
  - `GET /api/sweeps/{id}?since=N` and `POST /api/sweeps/{id}/cancel`;
  - `GET /api/sweeps/{id}/files/{kind}`, using the CLI file names;
  - 404 for unknown or replaced ids, and 409 for a study that is already running.
  - Verify with web tests against the test project:
    - progress reaches `done`;
    - `since` returns only newer points;
    - a waveform request for a point's `run_id` returns samples;
    - cancelling mid-run ends in `cancelled` with the finished points;
    - the Parquet download's table matches the one `kicadspice run --sweep` writes for the study;
    - CSV is 404 for a `tran` sweep;
    - running a running study gives 409.

## 3. Front end: running and progress

- [x] 3.1 Move `app.js` to per-study run state, as in design §4:
  - running a single sweep releases the UI once it starts;
  - batches wait for each sweep through `followSweep` and skip studies that are running;
  - Cancel replaces Run for a running study in the study list and the tab, with the accessible name "Cancel <study name>";
  - a project switch cancels this page's sweeps.
  - Verify in the browser on the attenuverters sweep config: while a sweep runs, an `op` study runs and shows its values; Run all waits for the sweep before its next study; Cancel stops it after the current point.
- [x] 3.2 Ask for confirmation above 100 enabled points and send `force` on a yes; declining leaves the study's previous result.
  - Verify in the browser with an 11 × 11 sweep, declining and then confirming.
- [x] 3.3 Record the study as it ran with each result, and show "These results are from an earlier version of this study." in the values tile while the current study differs.
  - Verify in the browser by editing an axis value after a run, then undoing the edit.

## 4. Front end: values tile and plotting

- [x] 4.1 Show the sweep in the values tile:
  - the progress line and bar with Cancel, and `Cancelled after <n> of <total> points`;
  - the points table: point, target columns, status, and the probe columns for `op`;
  - failed rows highlighted with their error;
  - add the values tile for `tran` and `ac` sweep studies on run, and offer it in "+ Add tile…".
  - Verify in the browser for an `op` and a `tran` sweep, and with a web or Node test of the table's columns built from a sample progress response.
- [x] 4.2 Add point selection for `tran` and `ac` sweeps:
  - the first `ok` point is selected by default;
  - rows can be selected by pointer and keyboard;
  - waveform tiles plot the selected point through its `run_id`, keeping x ranges and cursors, with headers like `point 2: R5=3k`.
  - Verify in the browser by selecting two points and checking that the plot changes while the cursors stay.
- [x] 4.3 Add the download menu to the values tile (Parquet, Sidecar, and CSV for `op`), enabled once the run has ended with at least one point.
  - Verify in the browser that each download saves the CLI's file name, and that a cancelled run's sidecar lists only the points that ran.

## 5. Run and Run sweep

- [x] 5.1 Split the study's run actions:
  - `nominal` on `POST /api/projects/run` runs a swept study once;
  - the study list has a `playlist_play` Run sweep button before Run on swept studies, and Run runs once;
  - Cancel replaces Run sweep while the sweep runs, and Run is disabled;
  - the empty tab offers both actions;
  - batches still run sweeps;
  - add `playlist_play` to `icons.js`, `vendor/VERSION.txt` and the icon test.
  - Verify with a web test that `nominal` runs a swept `op` study once, and in the browser that Run and Run sweep do what they say.

## 6. Docs and checks

- [x] 6.1 Update `docs/usage.md`. "Editing sweeps in the web UI" becomes editing and running: progress, cancel, the 100-point confirmation, the points table, plotting a point, the downloads, and the earlier-version note. Remove the "does not run sweeps yet" note.
  - Verify that the docs match the UI.
- [x] 6.2 Run the full suite with `NGSPICE_EXE` set to ngspice 47, and `openspec validate sweep-runs --strict`.
  - Verify that both pass.
