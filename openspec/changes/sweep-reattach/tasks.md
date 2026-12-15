## 1. Server: keeping results

- [ ] 1.1 Change `RunStore._latest` to hold `Latest(run, response, study)` records (design §1).
  - `start_sweep` creates the entry with `job.head()` and the study.
  - `record(key, response, study)` sets the response on the matching run, or replaces the entry for `op` results and errors.
  - Normalize the study's `probes` as `load_project_config` does.
  - Verify with `RunStore` unit tests:
    - a recorded `tran` response is listed with its study;
    - a record whose `run_id` no longer matches the latest run changes nothing;
    - an `op` record replaces a previous sweep and frees its point runs.
- [ ] 1.2 Record every nominal response in `run_project_study`, including errors, and stop discarding for `op` runs.
  - Verify with web tests: after an `op` run, a failing `tran` run, and an `ac` run, the store holds each response and study.

## 2. Server: results request

- [ ] 2.1 Add `GET /api/projects/results?path=` (design §2), listing the project's entries with `result`, `study` and, for sweeps, the live `state`.
  - Verify with web tests:
    - nominal `op`, error and `tran` entries, where the `tran` entry's `run_id` still returns a waveform;
    - a running sweep listed with state `running`, then `done`;
    - a re-run replaces its entry;
    - another project's studies are left out;
    - an unknown path gives 404, and a project with no runs gives an empty set.

## 3. Front end: restoring and following

- [ ] 3.1 Add `canonical()` and use it for `ranWith` and `sweepStale` (design §5).
  - Verify with a Node test that two studies differing only in key order compare equal, and that a changed axis value doesn't.
- [ ] 3.2 Add `restoreResults()` to `loadConfig` (design §3). Share the tile-adding step with `runStudies`, ignore results for studies not in the config, and follow sweeps with `followSweep`.
  - Verify in the browser on the RC low-pass example. Reload with:
    - an `op` result;
    - a `tran` result: its tiles plot without a re-run;
    - a finished sweep: the points table is complete and downloads work;
    - a running sweep: progress continues and Cancel works;
    - a sweep whose study was edited and saved before the reload: the earlier-version note shows.
- [ ] 3.3 Stop cancelling sweeps on project switch: `cancelRuns` only stops following (design §4).
  - Verify in the browser: start a long sweep, switch to another project and back, and see the sweep still running or finished.

## 4. Docs and checks

- [ ] 4.1 Update `docs/api.md`:
  - the run request's `force` and `nominal`, and its sweep response, with the stale notice text removed;
  - the sweep progress, cancel and files endpoints;
  - the new results request.

  Update `docs/usage.md`: results come back after a reload while the server runs, and switching projects leaves sweeps running.
  - Verify that the docs match the endpoints' actual responses.
- [ ] 4.2 Run the full suite with `NGSPICE_EXE` set to ngspice 47, and `openspec validate sweep-reattach --strict`.
  - Verify that both pass.
