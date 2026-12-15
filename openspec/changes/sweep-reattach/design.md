## Context

The motivation is in proposal.md, and the behaviour is in `specs/web-ui/spec.md`. This section covers the current code the approach builds on.

- **What the server keeps.** `RunStore` in `web/runs.py` keeps `_latest[(project, study id)]`, which is a `Run`, `AcRun` or `SweepJob`.
  - **`op` runs:** `run_project_study` returns the values and keeps nothing; a nominal `op` run calls `runs.discard(key)`.
  - **Failed `tran`/`ac` runs:** they discard the key, so no error is kept either.
  - **The responses themselves** (`{id, name, status, type, …summary}`) are built in `projects.py` and never stored.
- **The study as it ran.**
  - **Sweeps:** a `SweepJob` already holds a deep copy of the study it ran (`job.study`).
  - **Nominal runs:** keep no copy.
  - **Normalization:** `run_project_study` loads the config with `load_config`. The UI's config comes from `load_project_config`, which also normalizes old list-form `probes` with `normalized_probes`.
- **What the page tracks.**
  - **`results[id]`:** in `app.js`, holds the run response plus `ranWith = JSON.stringify(target)`. `Workspace.sweepStale` compares that with `JSON.stringify(currentStudy)`.
  - **Followed sweeps:** `sweepsInFlight` maps the study id to the `sweep_id` this page follows.
  - **On switching:** `cancelRuns` bumps `runGeneration` and posts cancel for each sweep in `sweepsInFlight`.
  - **On loading a config:** `loadConfig` calls `clearRun()`, then restores the layout from `localStorage`.
- **The sweep follower.** `followSweep(id, sweepId, live)` polls `GET /api/sweeps/{id}?since=n` until the state isn't `running`. A single poll of an ended sweep returns all its points and ends the loop.

## Goals / Non-Goals

**Goals:**
- **One source of truth.** The page restores exactly what the server's run request returned: no rebuilt or re-derived responses.
- **No second path.** A restored result goes through the same code paths as a fresh one (results, statuses, tiles, `followSweep`).

**Non-Goals:**
- **No push updates.** Pages aren't notified of runs started elsewhere; they see them on the next open.
- **No change to the sweep, run or waveform endpoints.**

## Decisions

### 1. The store keeps a `Latest` entry: run, response and study

`_latest[key]` becomes a small record: `Latest(run, response, study)`.
- **`run`:** the `Run`, `AcRun` or `SweepJob`, or `None` for an `op` result or a failed run.
- **`response`:** what the run request returned. For a sweep it's `job.head()`.
- **`study`:** the study as it ran, normalized the same way as the UI's config (`normalized_probes`).

The rules:
- **Replacing an entry** drops its run exactly as `_drop` does now.
- **`_by_id` and `_sweeps`** are unchanged.
- **Recording a nominal response:** `projects.run_project_study` builds the response as now, then calls `runs.record(key, response, study)`:
  - with a `run_id`, it sets `response`/`study` on the latest entry only if that entry's run has the same `run_id`, so a newer run is never overwritten;
  - without a `run_id` (`op`, or an error), it replaces the entry with `Latest(None, response, study)`.
- **Sweeps:** `start_sweep` creates the entry with `job.head()` and `job.study`.
- **`op` runs** stop calling `discard`, because `record` replaces the entry.

*Alternative:* a separate `_responses` dict beside `_latest`. This was rejected because two maps would have to be kept in step on every replace and discard, and a record keeps them together by construction.

### 2. `GET /api/projects/results?path=`

- **Response:** `{"results": {study_id: {"result", "study", "state"?}}}`.
- **Which entries:** only those whose key's project equals the requested project path, using the same `relative_to(root)` form `run_project_study` uses, and which have a `response`. An entry momentarily without one, between `add` and `record`, is skipped.
- **Sweep entries:** `state` is the job's live state, read under the lock. `result` stays the start response (`status: "running"`), so the page treats it exactly like a fresh start and lets `followSweep` read the points and the end state.
- **Unknown paths:** a path that isn't a project gives 404, as the other project requests do. A project with no results gives `{"results": {}}`.

*Alternative:* include the sweep's points in the response. This was rejected because `followSweep` already fetches them with `since=0`, and duplicating that would mean two shapes for the same data.

### 3. The page restores after loading a config

`loadConfig` runs `restoreResults()` after setting up the layout, alongside `loadNetlist()`, under the current `runGeneration`. For each entry whose study id is in the config:
- `results[id] = { ...result, ranWith: canonical(study) }`, and `statuses[id]` is set from the status;
- tiles are added only where `runStudies` would add them (the tab has none). `runStudies` and `restoreResults` share that step as one helper;
- for a sweep, `results[id].sweep` is initialized as `runStudies` does, and `followSweep(id, sweepId, live)` is started.

A failed request is silent apart from the message area, and leaves the page as it is today.

### 4. Switching projects stops following and doesn't cancel

`cancelRuns` keeps bumping `runGeneration` and clears `sweepsInFlight`, but no longer posts cancel. The bumped generation ends every `followSweep` loop through `live()`. A page reload already leaves sweeps running, so a switch now behaves the same, and reattaching makes both recoverable.

*Alternative:* keep cancelling on switch. This was rejected because it would make a switch lose work that a reload keeps. It would also need a confirmation, since reattaching makes "leave it running" a reasonable thing to want.

### 5. Comparing versions by content

A `canonical(value)` helper in `app.js` stringifies with object keys sorted. It's exported for the `Workspace`.
- **Where it's used:** `ranWith` stores `canonical(study)`, for fresh runs from the client study and for restored ones from the server's snapshot, and `sweepStale` compares it with `canonical(currentStudy)`.
- **Why:** the server's study, from Python's `json`, and the client's, from the parsed and edited config, can order keys differently.
- **Normalization:** this is why the snapshot is normalized as in decision 1. A config with old list-form `probes` would otherwise always look edited.

## Risks / Trade-offs

- **[Two pages on one project]** Both reattach to the same sweep, and either can cancel it. A run started in one page replaces the other page's result without that page knowing. → The proposal lists this as a non-goal; reopening the project shows the current state.
- **[Orphaned background sweeps]** Not cancelling on switch means sweeps can keep running for projects nobody is looking at. → Each study still has at most one run, a new run replaces it, and `RunStore.close()` cancels everything on shutdown. The cost is the CPU until the sweep ends.
- **[Restored tiles where the user closed them]** If the user closed a study's tiles, the restore adds them back, as a run would. → This matches the run rule and needs no new state. Revisit if it proves annoying.
- **[Memory]** Nominal `op` results and errors are now kept too. → They're small dicts, one per study.

## Migration Plan

Nothing is stored on disk, so there's nothing to migrate. The new request is additive. Rollback is reverting the change, after which reloads lose results again.
