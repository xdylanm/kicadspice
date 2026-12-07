## Context

The motivation is in proposal.md, and the observable behaviour is in `specs/web-ui/spec.md`. This section covers the current code the approach builds on.

- **UI runs are synchronous.** `POST /api/projects/run` calls `projects.run_project_study`, which loads and validates the saved config, then runs the study in the request.
  - **`op`:** returns the probed values.
  - **`tran` and `ac`:** the samples go into `web/runs.py`'s `RunStore` as a `Run` or `AcRun`, under a new `run_id`. The store keeps the latest run per `(project, study id)`, and `GET/POST /api/runs/{run_id}/…` (waveform, waveforms, measure, csv) read from it.
  - **Sweep studies:** a study with a `sweep` gets `SWEEP_NOTICE`.
- **The front end runs one request at a time.** In `app.js`, `runStudies` sends one request per study, in order, under a single `running` flag. `cancelRuns` bumps a generation counter so stale responses are ignored when the project changes. `results[id]` and `statuses[id]` feed the `Workspace`, whose values tile renders an `op` result and whose waveform tiles read `result.run_id`.
- **The CLI's sweep runner is already per point.** `sweep.run_sweep_study` loads the netlist once (`iter_points`, then `load_study_netlist`), runs points in order through `_run_point`, and streams each `ok` point into a `ParquetWriter` (plus a CSV for `op`). It writes the sidecar at the end and returns the CLI's result dict.
  - **Point data:** each `PointResult.data` already holds what a single run returns. An `op` point has `{"voltage", "current"}`. A `tran` or `ac` point has the pair `(axis, by_kind)`, which is exactly what `RunStore.add` and `add_ac` take.
- **Validation and counts:** the saved config is validated with `validate_config`, which includes `validate_sweep`. Point counts come from `sweep.point_count` and `cli.has_active_sweep`.

## Goals / Non-Goals

**Goals:**
- Keep one execution path for sweeps. The UI drives the same `run_sweep_study` the CLI uses, so the files and the per-point behaviour match the CLI by construction.
- Waveform tiles plot a sweep point with no change to the plot or the waveform endpoints. A point is just another `run_id`.
- Leave the non-sweep run path (`op`, `tran`, `ac` once) as it is.

**Non-Goals:**
- A general job queue, or server-push transport (SSE or WebSocket). Polling is enough at one point at a time.
- Persisting runs or files beyond the server process.
- Running points in parallel from the UI.

## Decisions

### 1. Hooks on `run_sweep_study`, not a second runner

`run_sweep_study` gains two optional keyword arguments, both defaulting to the current CLI behaviour:

- **`on_point(point: PointResult)`:** called after each point, in order, once its rows are written.
- **`should_stop() -> bool`:** checked before each point after the first. When it returns true, the loop stops and the sidecar and result are written from the points that ran. The result gets `"cancelled": true`.

`iter_points` stays a generator, so stopping is simply leaving the loop. With `jobs=1`, no further point has started. The CLI passes neither hook, so its output and tests are unchanged.

*Alternative:* write a web-specific loop over `iter_points` and reimplement the file writing. This was rejected because the downloads must match the CLI's files, and two writers would drift apart.

### 2. A `SweepJob` per run, held in `RunStore`

`web/runs.py` gets a `SweepJob`: `sweep_id`, the project and study key, `total`, a `threading.Event` for cancel, the list of finished point entries, the per-point `run_id`s, `state`, `status` and `error`, the files' paths, and the study snapshot's stem and type.

- **One background thread per job.** A daemon thread runs `run_sweep_study` with `output_dir` set to the job's own scratch directory (`scratch/<sweep_id>/`), `on_point` set to record the point, and `should_stop` set to `event.is_set`.
- **What `on_point` records:**
  - **`op`:** the point entry gets `probes`, built from `point.data`.
  - **`tran` or `ac`:** the samples are added as a `Run` or `AcRun` under a fresh `run_id`, which goes in `_by_id` but not `_latest`. The summary is added to the point entry.
- **Locking.** Appends happen under the store's lock, so progress reads see a consistent prefix of the points.
- **Latest run per study.** `_latest` becomes "latest result per study", which is either a `Run`/`AcRun` or a `SweepJob`. Replacing a job discards its point `run_id`s and deletes its scratch directory.
  - **`running` map:** a separate `running: dict[key, SweepJob]` enforces one run per study. A run request for a key in it is refused with HTTP 409.
  - **Nominal runs too:** `_run_tran` and `_run_ac` check `running` as well, so a nominal run can't replace a running sweep.
- **Shutdown.** `RunStore.close()` sets every job's cancel event and joins the threads (with a timeout) before it removes the scratch directory.

*Alternative:* a separate `SweepStore`. This was rejected because "a new run discards the old one" and the shared `run_id` space both need the two to live together.

### 3. HTTP surface

- **`POST /api/projects/run`, `{path, study_id, force?}`:** for a study with an active sweep, it validates and checks the limit (HTTP 422 naming the count when above `POINT_LIMIT` without `force`), starts the job, and returns `{id, name, status: "running", type, sweep: {sweep_id, total}}`. Other studies behave as today, minus the notice. With `nominal: true`, a swept study runs once at its parameters instead, as it does without `--sweep`.
- **`GET /api/sweeps/{sweep_id}?since=N`:** returns `{state, status, total, done, failed, results, error?, cancelled?}`, where `results` are the points with index ≥ N. The client passes `since` = the count it already holds, so polls stay small.
- **`POST /api/sweeps/{sweep_id}/cancel`:** sets the event and returns the current progress. It's idempotent.
- **`GET /api/sweeps/{sweep_id}/files/{kind}`**, with `kind` in `parquet | sidecar | csv`: a `FileResponse` with `Content-Disposition` set to the CLI's file name. It returns 404 while the job is still running, or for `csv` on a non-`op` study.
- **Not found:** an unknown or replaced `sweep_id` raises the existing `RunNotFound`, which becomes a 404.

The snapshot is the config that `run_project_study` loads at the start of the request. The thread only ever sees that dict and the netlist that `iter_points` loads before the first point, so later saves can't affect it.

*Alternative:* a separate `POST /api/sweeps` to start. This was rejected because keeping `/api/projects/run` lets `runStudies` treat sweep and non-sweep studies the same until the response says `running`.

### 4. Front end: per-study run state and polling

- **Per-study status.** `app.js` keeps `statuses[id]`, and `running` now means only "a request or batch is in flight".
  - **Single run:** running one sweep study clears `running` once the start response arrives.
  - **Batch:** a batch `await`s a `followSweep(id, sweepId)` promise, which polls every 500 ms until the job ends.
  - **Disabled controls:** the Run and Cancel buttons are disabled per study from `statuses[id] === "running"`, not from the global flag. Run selected and Run all stay disabled while a batch is in flight, and a batch skips studies whose status is running.
- **Polling.** `followSweep` merges `results` into `results[id].sweep.results` and updates `done` and `failed`. It ends when `state !== "running"`. A project switch (`cancelRuns`) sends cancel for every sweep this page started, then stops polling.
- **Confirmation.** The 100-point confirmation uses `confirm()`, as deleting a study and discarding edits already do. The count comes from `sw.pointSummary(study.sweep).total`. The request sends `force: true` after a yes.
- **Earlier-version flag.** When a run starts (after the save), `results[id].ranWith` stores `JSON.stringify` of the study. The values tile compares it with `JSON.stringify(currentStudy)` to show the note. This is cheap at config sizes, and covers both saved and unsaved edits.
- **Point selection.** The `Workspace` holds `selectedPoint[id]`. `resultOf(tile)` for a waveform tile of a sweep study returns the selected point's summary merged with `{id, name, status, type}`, so `WaveformPlot`, the exports and the measurements see an ordinary run result with that point's `run_id`. Changing the selected point therefore refetches through the existing waveform path. Because the x-groups and cursors live in `views`, which is keyed by group and not by run, they are kept.

- **Run and Run sweep.** A swept study's entry in the study list has two buttons: Run sweep (`playlist_play`) and Run (`play_circle`). Run always runs the study once (`nominal: true`), and Run sweep runs its sweep, so each button does one thing. Run sweep goes before Run so the Run buttons line up across entries. While the sweep runs, Cancel (`stop_circle`) takes Run sweep's place and Run is disabled. Run selected and Run all run sweeps for swept studies.

### 5. Values tile layout for sweeps

```text
Step . tran                                   [download v]
Point 4 of 9  [#########.........]  [Cancel]
(These results are from an earlier version of this study.)
point | R5    | C1   | status
   0  | 1k    | 10n  | ok
>  1  | 2k    | 10n  | ok          <- selected (tran/ac only)
   2  | 3k    | 10n  | ERROR: ngspice exited ...
```

For an `op` study, the probe columns follow `status`, with values formatted by `siFormat` as in the single-run table. The table reuses the dense-table styles, and the rows are a listbox for keyboard selection (Up/Down/Enter). For `tran` and `ac` sweep studies, `addable()` offers the values tile, and `runStudies` adds it next to the waveform tiles when the tab has none.

## Risks / Trade-offs

- **[Memory]** A `tran` sweep keeps every point's samples, up to 100 points without confirmation and more with it. Each `Run` is `array('d')` per probe, the same as a single run. → Only the latest run per study is kept. Replacing or switching projects frees it. The limit confirmation names the count. Revisit if it proves a problem, for example by keeping only the selected point and re-running on demand.
- **[Abandoned runs]** A page reload loses the client's `sweep_id`, and the server run continues until it's done or replaced. → Its results are freed on the study's next run. Re-attaching after a reload is out of scope (results aren't persisted across reloads today either).
- **[Cancel latency]** Cancel waits for the running point, which can be a long `tran`. → The spec says "after the current point". The UI shows a "Cancelling…" state until the job ends. Killing ngspice is left for later.
- **[Thread safety of netlistmod]** Background threads load and edit netlists. → The CLI's `--jobs` path already runs `_run_point` in a thread pool after `netlistmod_ready()`. The run endpoint already depends on `netlistmod_ready`, so the thread starts after it.
- **[Polling cost]** A request every 500 ms per running sweep, with `since` keeping replies small. Acceptable for a local single-user server.

## Migration Plan

There's nothing to migrate. Removing `SWEEP_NOTICE` changes the run response for sweep studies, which only the bundled UI uses. Rollback is reverting the change.
