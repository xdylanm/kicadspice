Test command: `PYTHONPATH=$PWD/src NGSPICE_EXE=<ngspice 47> .venv/bin/pytest --no-header --tb=short -rfEs --disable-warnings -p no:cacheprovider`

## 1. Catalogue

- [x] 1.1 Create `src/kicadspice/web/static/actions.json` (`{"version": 1, "actions": [...]}`) with the fourteen 0.1.0 entries of the `ui-actions` spec (name, target, tile_kind, study_types, delivery, closed params schema, one-line description); verify `GET /actions.json` from a TestClient returns it
- [x] 1.2 Add `jsonschema>=4.20` to `pyproject.toml` dependencies and create `src/kicadspice/ui_actions.py` with `load()` (cached, from `STATIC_DIR`), `validate(action, study, tile, params) -> str | None` (unknown action lists names; missing/unused study or tile; schema errors rewritten to name the parameter and allowed values) and `describe()`; verify `tests/test_ui_actions.py`: names unique, schemas valid and closed, known enum values, and the three "Validating an action" scenarios

## 2. Server delivery (`web/events.py`, `web/server.py`)

- [x] 2.1 Extend `EventHub` with the request table (`UiRequest{id, kind, project, body, targets, replies, done}`), target selection (`all`: every open record on the project; `one`: the open record with the latest `last_seen`), per-record `pending` queue (≤ 50, `all` only, dropped with the record), `reply(request_id, page_id, body) -> bool`, and a wait-for-page condition notified by `report()`; `close()` releases every waiter; verify unit tests in `tests/test_web_events.py` (no HTTP) for target choice, queueing, bound, reply from a non-target refused, and close releasing a waiter
- [x] 2.2 Flush a record's `pending` frames right after `hello` in the `/api/events` generator; verify a TestClient test that a queued action is the event after `hello` (web-ui scenario "Queued actions after hello")
- [x] 2.3 Add `POST /api/ui/actions` (validate with `ui_actions.validate` → 400; resolve project; send; wait ≤ 5 s; `queued` / `no_answer` / `refused` for background `one`; `wait_for_page` ≤ 30 s), `POST /api/ui/state`, and `POST /api/ui/replies/{id}` (page header required; 404 otherwise); verify `tests/test_web_ui_actions.py` with fake pages (streams read in threads that post replies) covering every scenario of "Delivering an action to pages", "Pages in a background tab" and "Page view report", plus a foreign-`Origin` POST refused with 403 and shutdown with a waiting request completing within 5 s

## 3. Page dispatcher (`static/actions.js`)

- [x] 3.1 Export from `workspace.js` the title helpers the view needs (`tileTitleOf(tile, study)`, `tileLabel`) without changing the Workspace's output; verify `tests/test_web_templates.py` and the existing workspace Node tests pass
- [x] 3.2 Create `src/kicadspice/web/static/actions.js` with `findTileById`, `checkTarget`, the layout handlers (`add_tile` incl. extra traces, new x-group, `showTab` and refusals; `close_tile`; `add_trace`/`remove_trace` incl. closing on the last trace; `show_trace`/`hide_trace`; `show_ac_parts`; `set_ac_units`; `set_x_scale`) and `performAction(ctx, name, target, params)` (run/run_sweep/cancel checks and `ctx` calls; `fit` through `ctx.fit`); verify `tests/test_web_actions.py` (Node via `_node`): every handler's `applied` / `not_found` / `refused` replies, "Bode plot" on a layout model, run refused with unsaved edits / while running / big sweep without `force`, and that the dispatcher's names equal the catalogue's
- [x] 3.3 Add `viewOf(project, config, layout, statuses, selectedId, unsaved)` to `actions.js`; verify a Node test for the "Tiles addressed by id" view (panes, active pane, tiles with titles, traces with `shown`/`magnitude`/`phase`, `ac` with renamed keys)

## 4. Page wiring (`app.js`, `workspace.js`)

- [x] 4.1 In `app.js`, load `/actions.json`, build the dispatcher `ctx` (Workspace `pressFit` through a template ref; `runStudies` gains `fromAgent` that neither saves nor confirms), and handle `action` and `state` events (project mismatch → `not_found`; reply with the page header); verify in the running UI with `curl -X POST /api/ui/actions` that `select_study`, `add_tile` and `fit` take effect and the answer lists the page as `applied`
- [x] 4.2 Route the in-scope controls through `act(name, target, params)` with `data-action="<name>"`: study list entry (`select_study`), Run / Run sweep / Cancel buttons, each pane's "+ Add tile…" (`add_tile`), tile Close and Fit and their "…" items, chip eye (`show_trace`/`hide_trace`), chip remove and traces list (`add_trace`/`remove_trace`), chip magnitude/phase (`show_ac_parts`), tile settings magnitude/impedance/phase (`set_ac_units`) and frequency axis (`set_x_scale`); show `refused`/`error` replies in the message area; verify `tests/test_web_templates.py` passes and, in the UI, each control behaves as before
- [x] 4.3 Add `tests/test_ui_actions_coverage.py`, which scans the `template:` literals as text (quote-aware opening tags, no AST): every `data-action` names a catalogue action and a handler attribute (`@click`, `@change`, `@input`, `@select`, `v-on:`) of its element calls `act(` with that name; every catalogue action has a marked control or `agent_only`; a known-components floor; verify it passes, and fails when a mark is renamed to an unknown action (checked once by hand)

## 5. MCP tools (`mcp_server.py`, `launcher.py`)

- [x] 5.1 Add `launcher.open_in_browser(url) -> bool` and use it in `launch()`; verify `tests/test_launcher.py` passes
- [x] 5.2 Add `ui_actions` and `ui_state` (read-only) and `ui_action` (description from `ui_actions.describe()`, client-side validation, summary text) to `build_server`, which gains an `open_browser` parameter; open the deep link when `GET /api/pages` has no record for the project, then post with `wait_for_page: 20`; skip reopening within 60 s per project (answer at once with the URL when the browser cannot be opened); update `INSTRUCTIONS`; verify `tests/test_mcp_ui.py` with `testclient_transport`, fake pages and a fake opener covering every scenario of "UI tools" and "Open a browser for a UI action"

## 6. Docs and checks

- [x] 6.1 Document the catalogue, the three endpoints and the `action`/`state` events in `docs/api.md`, and the agent UI tools with a "show me the Bode plot" example and the `run_study` vs `ui_action run` difference in `docs/usage.md`; verify the examples match the catalogue names and parameters
- [x] 6.2 Run the full test suite with ngspice 47 and check in the browser, with an MCP client, the Bode-plot flow, a two-tab `fit`, a background-tab queue, `run` going to one tab only, and opening a browser when no tab shows the project; verify all pass and record any gap
  - Gap found and fixed: a tab that ended without its close beacon kept its page record for 5 minutes, so viewing actions were queued for a page that no longer existed and no browser opened. Records now expire after 150 seconds without a stream or report (hidden tabs report every minute); see the web-ui delta "Page state reporting".
