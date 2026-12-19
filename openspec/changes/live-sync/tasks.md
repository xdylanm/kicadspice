Test command (worktree): `cd /home/dmcguire/Source/modular/kicadspice-live-sync && PYTHONPATH=$PWD/src NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice /home/dmcguire/Source/modular/kicadspice/.venv/bin/pytest --no-header --tb=short -rfEs --disable-warnings -p no:cacheprovider`

## 1. Result identifiers

- [ ] 1.1 In `web/runs.py`, give every kept `Latest` entry a `run_id` (the run's `run_id`, the sweep's `sweep_id`, else `new_run_id()` in `record`), add `RunStore.result_id(key)`, and add `run_id` to each `results()` entry; verify with a test that two `op` records get different ids and a tran entry's id equals its summary's `run_id` (spec "Latest results resource", scenario "Result identifiers")

## 2. Event hub and page registry

- [ ] 2.1 Create `src/kicadspice/web/events.py` with `EventHub`: page records (project, version, unsaved, queue, last_seen) under a lock, page-id validation, `report(page_id, project, version, unsaved)`, `forget(page_id)`, `pages()`, thread-safe frame delivery through `loop.call_soon_threadsafe`, `close()`; verify with unit tests in `tests/test_web_events.py` (no HTTP)
- [ ] 2.2 Add the comparison rule `notify_config(project, current_version, origin=None) -> unsaved_count` (sets the origin's record first, sends to differing pages, records the new version, counts `unsaved` ones) and `publish_result(project, study, run_id, origin)`; verify unit tests for own-save suppression, `unsaved_pages` counting, `null` for a removed file, a stale report notified at once, and origin excluded from results
- [ ] 2.3 Add the watcher tick (distinct shown projects → config `stat` via `asyncio.to_thread` → `notify_config`; expire records with no stream and no report for 5 minutes); verify a test that rewrites a config with a new mtime (`os.utime`) and gets exactly one event, and a test of expiry with an injected clock

## 3. Server routes and hooks

- [ ] 3.1 In `web/server.py`, create the hub in `create_app` (`app.state.events`), start the watcher task (1 s) in the lifespan and close the hub and cancel the task on exit; verify existing `tests/test_web.py` still passes
- [ ] 3.2 Add `GET /api/events?page=` (400 for a bad id; `retry: 2000`, `hello`, 15 s `: ping`; ends on hub close, `server.should_exit`, or client disconnect; a reconnect with the same id replaces the old stream); verify TestClient tests reading `hello` and a `config` frame, then `app.state.events.close()`
- [ ] 3.3 Add `PUT /api/pages/{page_id}` (`{project, version, unsaved}`, project normalized to the root-relative schematic path and confined to the root), `DELETE /api/pages/{page_id}`, `POST /api/pages/{page_id}/close`, `GET /api/pages`; verify TestClient tests for each, including a path outside the root rejected
- [ ] 3.4 Make `PUT /api/projects/config` read `X-Kicadspice-Page`, call `notify_config` after a successful save and return `{"version", "unsaved_pages"}`; verify tests for the three "unsaved pages" scenarios of "Load and save a project config"
- [ ] 3.5 Make `POST /api/projects/run` read `X-Kicadspice-Page` and publish `result` with `RunStore.result_id` when the result was kept; verify a test (ngspice, skipped without it like the other run tests) that another page's stream gets a `result` frame for an `op` run and the origin's does not
- [ ] 3.6 In `cli.serve`, pass `timeout_graceful_shutdown=3` to `uvicorn.Config`; verify a subprocess test that starts `kicadspice serve`, opens `/api/events` with a socket, posts `/api/shutdown` with the token from the registry, and sees the process exit within 5 s

## 4. Page helpers (`static/sync.js`)

- [ ] 4.1 Create `src/kicadspice/web/static/sync.js` with pure `configAction`, `resultAction`, `keepOnReload`, `pageState` and `sameState`, and a `newPageId()`; verify Node tests in `tests/test_web_sync.py` (using `_node`) covering own origin, same version, clean → reload, dirty → conflict, `null` → removed, result for a missing study / other type / running study / same run id ignored

## 5. Page wiring (`static/app.js`)

- [ ] 5.1 Send `X-Kicadspice-Page` from `api()`; open the stream (`connectEvents`), report state on `hello` and on change of project, version or unsaved (dirty or an open description editor), send the close beacon on `pagehide`; verify in the running UI that `GET /api/pages` lists the tab and follows its unsaved flag
- [ ] 5.2 Factor the per-entry body of `restoreResults` into `showResult(id, entry)` keeping `run_id` on `results[id]`, and add `refreshConfig(loaded)` (quiet reload: keeps selection, layout, kept results and runs; clears undo; status note "Config reloaded: changed on disk"); verify existing Node/pytest suites pass and, in the UI, an outside edit of the config file updates the page within 2 s without a banner
- [ ] 5.3 Handle `config` events (`reload` → `refreshConfig`, `conflict` → banner at once, `removed` → message) and `result` events (`show` → fetch results, replace and show the study's entry); verify in the UI with two tabs: a save in one reloads the other quietly, or shows the banner when it has unsaved edits; a run in one shows in the other; neither reacts to its own save or run
- [ ] 5.4 Add `recheck()` on every `hello`, the 5 s re-create of a closed `EventSource`, and the hidden-tab handling (close after 30 s hidden, 60 s state reports while hidden, reconnect on show); verify in the UI that restarting the server on the same port after editing the config reloads the page within 10 s, and that a tab hidden during a save and a run catches up when shown

## 6. Documentation

- [ ] 6.1 Update `docs/api.md`: the events stream (frames, events, fields, `origin`, reconnect), the page endpoints, the `X-Kicadspice-Page` header, `unsaved_pages` in the save response, and `run_id` in results entries; verify each new endpoint and field appears with an example
- [ ] 6.2 Update `docs/usage.md` near the Reload / Overwrite text: open pages follow changes from other tabs, the MCP server and outside edits; unsaved edits get the banner at once; quiet reloads clear undo; results of runs started elsewhere appear; hidden tabs catch up when shown; verify the section reads correctly

## 7. Verification

- [ ] 7.1 Run the full test command above and `openspec validate live-sync --strict`; both pass
