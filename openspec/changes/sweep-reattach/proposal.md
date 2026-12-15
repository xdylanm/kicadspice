## Why

Results live in the server's memory, but the page only knows them by the ids its own run requests returned. Reloading the page, or reopening the project, loses those ids. The tiles come back empty, and a sweep that is still running carries on unseen. With sweeps, that means minutes of simulation to repeat just to see results the server still holds. The family plots planned next make this worse, because their tiles are only worth looking at with the data behind them.

This is the first of three changes that follow `sweep-runs`: reattaching to results, then family-of-curves plots for `tran`/`ac` sweeps, then sweep plots for `op` sweeps.

## What Changes

**Reattaching**
- **Latest results request.** The server returns each study's latest result for a project. That's the run response the page got when it ran the study, plus the study as it ran.
  - **Sweep studies:** what the start response gave, plus the sweep's state.
  - **Nominal studies:** the `op` values, the `tran`/`ac` run summary, or the error.
- **On opening a project or loading its config,** the UI asks for those results and shows them as if it had just run the studies:
  - values tiles and points tables fill in, and waveform tiles plot again;
  - a sweep that is still running is followed again, with its progress and its Cancel action;
  - the "earlier version" note compares against the study as it ran, so it is right after a reload too.
- **Kept on the server.** A nominal `op` result is now kept on the server as the study's latest result, as `tran` and `ac` runs already are. Failed runs are kept as their error.

**Switching projects**
- **No cancel on switch.** Switching to another project no longer cancels the sweeps the page started. The page stops following them, and they finish on the server. Reopening the project reattaches to them. This matches what a page reload already does.

**Docs**
- **`docs/api.md`:**
  - describes the run request as it is now (`force`, `nominal` and the sweep response, with the stale "does not run sweeps yet" notice removed);
  - adds the sweep endpoints;
  - adds the new results request.

## Non-goals

- **Saving results to disk** or keeping them across server restarts. After a restart there is nothing to reattach to, and the tiles stay empty until the next run, as now.
- **Restoring view state** that isn't in the layout, such as the point selected in a points table. It goes back to its default.
- **Coordinating several pages on one project.** Each page reattaches to the same server results. A run started from one page shows in another only after it reloads or reopens the project.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `web-ui`:
  - a latest-results request;
  - restoring results when a project opens;
  - results surviving a page reload while the server runs;
  - switching projects without cancelling sweeps;
  - the earlier-version comparison against the study as it ran.

## Impact

- **`src/kicadspice/web/runs.py`:**
  - The store keeps, per study, the run response and the study as it ran, next to the latest run. Replacing the run replaces both.
  - A nominal `op` result gets an entry too.
- **`src/kicadspice/web/projects.py` and `server.py`:**
  - record each nominal run's response;
  - a new `GET /api/projects/results?path=` lists the project's latest results.
- **`src/kicadspice/web/static/app.js`:**
  - fetch and apply the results after loading a config;
  - resume following running sweeps;
  - stop cancelling on project switch;
  - compare the study with the version it ran with using a key-order-independent form.
- **`src/kicadspice/web/static/workspace.js`:** the earlier-version check uses the same comparison.
- **Tests:** web tests for the results request (nominal, error, sweep running and ended, replaced, other projects), and a browser check of reload and reattach.
- **Docs:** `docs/api.md` (see above) and `docs/usage.md` (results survive a reload while the server runs).
