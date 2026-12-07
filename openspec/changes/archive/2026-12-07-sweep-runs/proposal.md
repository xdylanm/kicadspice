## Why

The web UI can now edit a study's sweep (`sweep-editor`), but it still can't run one. Running a sweep study from the UI runs it once at its parameters and shows a notice pointing to `kicadspice run --sweep`. So every sweep you edit means a trip to the terminal, and the results come back as files rather than in the workspace.

This is the second phase 2 change of #72. It runs a sweep from the UI in the background, shows its progress, keeps its results for the session, and offers the same data files the CLI writes. Plotting across points (one chart of all points, measurements against a swept value) stays deferred. That kind of analysis is better done with your own view: Python, the downloaded Parquet file, and a plotting library.

## What Changes

**Running a sweep**
- **Background sweep runs.** A study that has an enabled sweep axis gets a Run sweep action in the study list, next to its Run action, which still runs the study once. Run sweep starts a background run of every point on the server, with the same execution as `kicadspice run --sweep`. The request returns at once. The UI follows the run's progress (points done out of the total, each point's status) and stays usable meanwhile: the user can edit, plot other results, and run other studies.
- **Cancel.** A running sweep can be cancelled. It stops after the point that is running. The finished points are kept and can be viewed and downloaded.
- **One run per study.** A study can have one run at a time. The server refuses to start a second one, and the UI shows a Cancel action in place of that study's Run while it runs.
  - **Run selected / Run all:** these still run studies one at a time, in order. A sweep study is waited for before the next study starts, and a study that is already running is skipped.
- **Point limit.** Running a sweep of more than 100 enabled points asks for confirmation, in place of the CLI's `--force-sweep`. Without that confirmation the server refuses, naming the count.
- **The run keeps its config.** A sweep runs the saved config as it was when the run started. Edits made during the run don't change it. Results whose study has changed since they ran are marked as being from an earlier version of the study.
- **No more nominal run with a notice.** Run runs a study once at its parameters with no notice, swept or not, as the CLI does without `--sweep`. Run selected and Run all run each swept study's sweep.

**Results**
- **Kept in server memory for the session.** A study's latest sweep replaces its previous run, sweep or nominal, as other runs do. Nothing is cached in the project.
- **Points table.** The study's values tile shows one row per point: the point number, its swept values and its status.
  - For an `op` study, each row also shows the point's probed voltages and currents.
  - For a `tran` or `ac` study, selecting a row plots that point in the study's waveform tiles, which work as they do for a single run. The tiles' headers say which point is shown.
- **Download.** The values tile offers the files `kicadspice run --sweep` writes: the Parquet table, the `.sweep.json` sidecar and, for an `op` study, the CSV, named as the CLI names them. A cancelled run's files hold the points that ran.

## Non-goals

- Charts across points: overlaying every point, or plotting a measurement or probe value against a swept value.
- Caching results on disk, or keeping them across server restarts. Detecting stale cached data goes with that.
- Running points in parallel from the UI (the CLI's `--jobs`). UI sweeps run one point at a time.
- Resuming a cancelled sweep.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `web-ui`:
  - running a sweep study in the background, with its progress, cancel, point limit confirmation and config snapshot;
  - keeping a sweep's results and its per-point runs;
  - the values tile's points table and the "plot this point" selection for waveform tiles;
  - downloading the sweep's data files;
  - per-study run state in place of the nominal run with a notice.

## Impact

- **`src/kicadspice/sweep.py`:** `run_sweep_study` reports each point as it finishes and can be stopped between points, writing its files from the points that ran. The CLI's behaviour and output are unchanged.
- **`src/kicadspice/web/runs.py`:** a store of sweep runs per study, with background threads, progress, cancel, per-point `tran`/`ac` runs that the existing waveform endpoints can read, and data files in the scratch directory.
- **`src/kicadspice/web/projects.py` and `server.py`:**
  - `POST /api/projects/run` starts a sweep, and takes a `force` flag for the point limit;
  - new `GET /api/sweeps/{id}` (progress and results), `POST /api/sweeps/{id}/cancel`, and `GET /api/sweeps/{id}/files/{kind}` (downloads);
  - the sweep notice is removed.
- **`src/kicadspice/web/static/app.js`:** per-study run state, polling, cancel, the confirmation, and the earlier-version flag.
- **`src/kicadspice/web/static/workspace.js`:** the points table in the values tile (also added for swept `tran` and `ac` studies), point selection for waveform tiles, and the download menu.
- **Tests:** `tests/test_sweep.py` for the progress and stop hooks; web tests for starting, polling, cancelling, the limit, downloads and per-point waveforms.
- **Docs:** `docs/usage.md` ("Editing sweeps in the web UI" becomes editing and running).
