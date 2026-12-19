## Context

See proposal.md for the motivation. Current state that shapes the approach:

- Live sync (#102) gives every page an id (`sync.js` `newPageId`), an SSE stream `GET /api/events?page=<id>` and a server record (`web/events.py` `EventHub`, `PageRecord{project, version, unsaved, queue, last_seen}`). A record's `queue` is `None` while the tab is hidden (stream closed after 30 s; state re-reported every 60 s; records expire after 5 min without either). `EventHub._deliver` hands frames to a stream's `asyncio.Queue` from any thread. A page reports its project only once its config is loaded (`pageState`), so "a record shows project P" means "a page has P open and ready".
- Most handlers in `web/server.py` are plain `def` and run in the thread pool, so a handler can block on a `threading.Event` without stalling the event loop. `LocalOnlyMiddleware` (#106) refuses foreign Hosts and non-GET requests whose `Origin` is not the server's own; the MCP server sends no `Origin`, the page sends its own.
- The static directory is mounted at `/` (`NoCacheStaticFiles(STATIC_DIR)`), so a file `static/actions.json` is served as `/actions.json` and is readable from Python as `STATIC_DIR / "actions.json"` (it ships with the package like the other static files).
- `mcp_server.py` builds an `MCPServer` with tools registered by decorators in `build_server(root, default_project, link)`; `ServerLink.request` talks to the server; tests inject `testclient_transport`. `launcher.ui_url(port, project)` builds the deep link and `launcher.launch` opens it with `webbrowser.open`. The `serve` process is spawned detached by the launcher (from `kicadspice ui`, the KiCad plugin, or the MCP server itself).
- Page code: `app.js` owns the study list (`selectedId`, `runStudies(ids, {nominal})`, `cancelSweep(id)`, `running`, `dirty`, `statuses`, `results`) and wires the `Workspace` component; `workspace.js` holds the layout model as pure exported functions (`addTile`, `addWaveformTiles`, `addTrace`, `removeTrace`, `toggleTraceKey`, `closeTile`, `acSettings`, `allTiles`, `areaOf`, …) and component methods for the rest (`pressFit`, `toggleTrace`, `togglePart`, `setAc`, `setOhms`, `close`, `add`, `removeTraceAt`, `overflowPick`). The layout is saved to browser storage on every change (`watch(layout, saveJSON)`); it is not part of the config or the undo history.
- `runStudies` saves a dirty config before running and shows `confirm()` for sweeps over `POINT_LIMIT`; both are wrong for an agent action (an agent may not change the config through the UI, and a dialog would block the reply).
- Node-tested pure modules: `tests/test_web_family.py::_node` imports a static module and prints JSON. `tests/compile_templates.mjs` already extracts every `template:` literal from the static JS files.

## Goals / Non-Goals

**Goals:**
- One catalogue file, read by the page, the web server and the MCP server; adding an action later means a catalogue entry plus its page handler, with no new tool and no new endpoint.
- Agent actions and the user's clicks go through one dispatcher, so they behave the same.
- Delivery reuses the live-sync page records and streams.
- Every piece testable without a browser: catalogue/validation in Python, dispatcher in Node, delivery with fake page streams through `TestClient`, tools with an injected transport and browser opener.

**Non-Goals:**
- Config or study-editor actions (config stays with `upsert_study`, `delete_study`, `set_simulator`).
- The later actions (move tiles/tabs, split panes, cursors, sweep roles, slice values, curve selection), batch runs (Run selected / Run all), exports and downloads.
- Driving a page on another machine; everything stays on loopback.

## Decisions

### 1. The catalogue: `src/kicadspice/web/static/actions.json`

A JSON object `{"version": 1, "actions": [ ... ]}`; each entry `{name, target, tile_kind?, study_types?, delivery, params, description, agent_only?}` as the `ui-actions` spec lists. `params` is a JSON Schema object (`type: object`, `properties`, `required`, `additionalProperties: false`, plus `anyOf` of `required` lists for "at least one of"). Names are snake_case verbs (`select_study`, `add_tile`, `close_tile`, `add_trace`, `remove_trace`, `show_trace`, `hide_trace`, `show_ac_parts`, `set_ac_units`, `set_x_scale`, `fit`, `run`, `run_sweep`, `cancel`): flat names read well in a tool call and in `data-action` attributes, and the target is a field, not a prefix.

- Show/hide are separate idempotent actions (`show_trace`, `hide_trace`) rather than a toggle, so an agent can state the wanted end state without reading it first. The same holds for `show_ac_parts` (booleans) and the `set_*` actions.
- `target` names what must be addressed: `workspace` (nothing; unused in 0.1.0, reserved for pane/tab actions), `study` (a study id) or `tile` (a tile id). The issue groups "select study, add a tile, close a tile" under *workspace*; here `select_study` and `add_tile` target the study they act on and `close_tile` the tile, so the target says which argument is required.
- `delivery` (`all` | `one`) is a catalogue field because it is a property of the action (see 4).
- Python reads it with `kicadspice/ui_actions.py`: `load()` (cached), `validate(action, study, tile, params) -> str | None` (the message, or None), `describe()` (the text for the `ui_action` description). Validation uses `jsonschema` (Draft 2020-12), declared as a direct dependency; it is already installed as a dependency of `mcp`. Messages are rewritten to name the parameter and its allowed values (`jsonschema`'s own text is too noisy for an agent).
- The page fetches `/actions.json` once at start (JSON module imports are not yet usable across the browsers we support) and keeps it for its own consistency checks; its dispatcher table is keyed by the same names.
- A catalogue test checks names unique, schemas valid and closed, every `tile_kind`/`study_types`/`delivery` value known, and that the dispatcher (`actions.js`) has a handler for every name and none extra.

### 2. MCP: three fixed tools

`ui_actions()` (read-only), `ui_state(project?)` (read-only) and `ui_action(action, project?, study?, tile?, params?)`. One tool per action was rejected: the tool list would change with every catalogue addition and would multiply tool descriptions; a single `ui_action` whose description is generated from the catalogue (one line per action: `name (target[, tile kind][, study types]) params — description`) gives the agent the same knowledge. `ui_action` validates with `ui_actions.validate` before any HTTP request; the web server validates again (it is reachable by other clients).

The answer adds a `summary` built from the per-page statuses: counts per status ("shown in 2 pages", "queued for 1 page in a background tab", "refused in 1 page: <message>", "not found in 1 page: <message>", "no answer from 1 page"), prefixed by "opened a browser; " when it did. The tool's `INSTRUCTIONS` gain a paragraph: use `ui_state` to see what the user sees and to get tile ids; use `ui_action` to show things; `run_study` to run and read results headless, `ui_action run` to run where the user watches.

### 3. Transport: requests on the event hub

`EventHub` gains a request table: `UiRequest{id, kind ("action" | "state"), project, body, targets: set[page_id], replies: dict, done: threading.Event}`, and per-record `pending: deque[str]` (frames queued for a background page).

- `POST /api/ui/actions` (`def`, thread pool): validate → resolve `project` with `projects.project_key` → `hub.send_action(project, body, delivery, wait_for_page)`. The hub picks targets under its lock, sends `frame("action", {...})` to each open stream, appends it to `pending` for background records (`all` only), then the handler waits on `done` (set when every open target has replied) with `ACTION_WAIT = 5.0` s, and returns `{id, action, project, pages}`. Missing replies become `no_answer`; background targets `queued`.
- `POST /api/ui/state`: the same with kind `state`, sent to every open record on the project (or all records when `project` is null), answered with each page's `view`.
- `POST /api/ui/replies/{id}` with `X-Kicadspice-Page`: stores the reply if the request exists, is not finished, and the page is a target; else 404. Bodies: `{status, message?, tile?}` or `{status, view}`; size-limited (the view of a busy page is a few kB).
- `attach()` flushes `pending` right after `hello` (the stream generator yields the queued frames after `hello`), so a page that comes back from the background applies them in order.
- Wait for a page: with `wait_for_page` (≤ 30 s), when no record shows the project, the handler waits on a hub condition that `report()` notifies; once a record shows the project with an open stream, the action is sent to it. `close()` (shutdown) sets every waiter's event so handlers return at once, keeping the 5-second shutdown requirement.
- Request ids: `secrets.token_urlsafe(9)`. Finished requests are removed when their handler returns, so the table holds only in-flight requests.
- Why not a separate stream or WebSocket: the live-sync stream already reaches every page and already handles reconnects and hidden tabs; replies are short POSTs like page-state reports.

### 4. `delivery: one` for runs (adjusts the orchestrator's "every page")

Sending `run` to every page showing the project would start the study once per page (each page's `runStudies` posts its own `/api/projects/run`). So run-type actions go to one page: the connected record with the latest `last_seen` (it last opened its stream or reported, a fair proxy for the tab the user is on). The other pages see the run through their `result` events (live sync), exactly as when one of them runs it. `cancel` is `one` too: every page that follows a sweep can cancel it, and once is enough. Viewing actions stay `all`, as the issue asks ("if several do, all follow").

### 5. Background tabs (adjusts the orchestrator's "queue everything")

Viewing actions are queued for background records and applied when the tab returns, as the issue asks. Run-type actions are not queued: a run that fires minutes later, whenever the user happens to show the tab, would surprise the user and would not be what the agent asked for. With only background pages, `run` answers `refused` ("the page is in a background tab"), the MCP summary points to `run_study`, and no browser is opened (a record exists). The queue is bounded (50, oldest dropped) and dies with its record (5-minute expiry), so a forgotten tab does not accumulate work.

### 6. The MCP process opens the browser

The browser is opened by `kicadspice mcp`, through a new `launcher.open_in_browser(url) -> bool` used by `launch()` too. Reasons: the MCP process is started by the agent client in the user's session, on the machine whose loopback the server listens on, and the decision to open a tab is the agent's request; the `serve` process may be started by anyone (KiCad plugin, CLI, MCP) and stays a passive HTTP service: an endpoint that opens browser tabs would let any local client that can reach the API pop tabs on the desktop. The MCP flow: post with no wait → empty `pages` and no record for the project (it checks `GET /api/pages`) → open `ui_url(port, project)` → post again with `wait_for_page: 20` → summary "opened a browser; …". A per-project timestamp (in `build_server`'s closure) makes a second `ui_action` within 60 s of opening a tab skip opening and just wait (a slow browser may take longer than the 20 s wait; the window is longer than the wait so it does not get a second tab). When the browser cannot be opened the tool answers at once with the URL and does not wait. `build_server` takes an `open_browser` callable (default `launcher.open_in_browser`) so tests inject a fake that starts a fake page.

### 7. The page's dispatcher: `static/actions.js`

- `performAction(ctx, name, target, params) -> Promise<{status, message?, tile?}>`. `ctx` is the page's surface: `{layout, studies, selected, select(id), statusOf, isRunning, unsaved, isSwept, pointCount, pointLimit, startRun(id, opts), cancelSweep(id), fit(tileId), runningStudy(id)}`, filled by `app.js` with the Workspace's `pressFit` exposed through a template ref.
- The pure parts are exported and Node-tested: `findTile(layout, id)`, `checkTarget(entry, ctx, target)` (tile kind, study type, study/tile existence → `not_found`/`refused` with messages), and one function per layout action applying the existing `workspace.js` model functions (`addTile`, `addWaveformTiles` + `addTrace` for extra traces, `toggleTraceKey`-like add/remove, `trace.hidden`, `showMag`/`showPhase`, `tile.ac`, `closeTile` via `areaOf`). Each returns the reply. `add_tile` also calls `showTab` so the study's tab comes forward and selects the study.
- The page's own controls call `act(name, target, params)` (a method on App and Workspace that calls `performAction` and shows a `refused`/`error` message in the message area as other UI errors are), and each such element carries `data-action="<name>"`. Controls whose UI semantics are a toggle (the chip eye, the magnitude/phase buttons, a traces-list checkbox) call the matching idempotent action with the target state (`hide_trace` when shown, else `show_trace`), so the click behaves as before.
- Run actions: `startRun` calls `runStudies([id], {nominal, fromAgent: true})`, which with `fromAgent` neither saves nor confirms; `performAction` checks unsaved edits, `running`, the study's status, `isSwept` and the point limit first and replies `refused` with the reason; otherwise it starts the run and replies `applied` without awaiting it (op and tran runs answer only when finished, which can exceed the 5-s wait).
- Incoming events: `app.js` adds `stream.addEventListener("action", …)` and `("state", …)`; an action whose `project` is not the page's current one replies `not_found` (the page switched projects meanwhile). Replies are POSTed with the page header.
- No undo: actions touch `layout`, the Workspace's view state, and run state only; none go through the config history (`history.js`), so Ctrl+Z is unaffected. Layout changes are saved to browser storage by the existing watcher, like a click.

### 8. The view report: `viewOf(...)` in `actions.js`

A pure function of `(project, config, layout, statuses, selectedId, unsaved)` producing the spec's `view`: panes from `allPanes(layout.panes)` with `activePane`, tiles from `allTiles` over every tab in layout order, titles as the Workspace shows them (study name for values tiles, trace labels for waveform tiles: the same helpers `tileTitle` / `tileLabel` use, moved to exported functions), trace `shown = !hidden`, and `ac` from `acSettings(tile, study)` with keys renamed to the catalogue's vocabulary (`mag`→`magnitude`, `r`→`reference_ohms`, `xscale`→`x_scale`). Node-tested.

### 9. Control coverage test

`tests/test_ui_actions_coverage.py` reads each `template:` literal as text and, for every element with a static `data-action` attribute, scans its opening tag (quote-aware) for the event handler attributes (`@click`, `@change`, `@input`, `@select`, `v-on:`). It asserts: each `data-action` value is a catalogue name; each such element has an event handler that calls `act(` with the same name inside a handler attribute (a name that only appears in a title or label does not count, so the mark cannot drift from the behaviour); and each catalogue action has at least one marked element or an `agent_only` reason. A known-components floor (as in `test_web_templates.py`) prevents passing by finding nothing. In 0.1.0 every action has a control, so no entry needs `agent_only`; the field is there for later actions such as multi-trace `add_tile` variants.

### 10. Endpoint security

All three endpoints sit behind `LocalOnlyMiddleware`: the MCP server posts without `Origin`; the page posts same-origin; a foreign page's POST is refused before it reaches the handler, so a website cannot drive the UI. Replies are accepted only from a page that the request targeted.

## Risks / Trade-offs

- [A page replies after 5 s (busy main thread, slow first render)] → it is reported `no_answer` while the action may still take effect; the summary says "no answer", and the agent can confirm with `ui_state`.
- [Several pages on one project with different layouts] → tile ids differ between pages, so a tile action reaches the page that has that tile and the others reply `not_found`; the summary reports both. `add_tile` creates one tile per page, each with its own id, and the answer lists all of them.
- [The "most recent" page for runs may not be the tab the user looks at] → acceptable: every page shows the result through live sync. A `visible` flag in page reports could refine it later.
- [The opened tab loads slowly or the default browser is on another display] → bounded wait (20 s) and an honest summary with the URL.
- [Agent actions mixed with the user's clicks] → no locking; last change wins, as with two pages today.
- [Catalogue/dispatcher drift] → the catalogue test and the coverage test both fail on a missing or extra name.

## Migration Plan

Additive: new endpoints, events, file and tools. Pages of an older build ignore unknown events (`EventSource` only dispatches named listeners), so an old open tab simply never replies (`no_answer`) until reloaded.

## Open Questions

None blocking. Choosing the run page by recent activity rather than visibility (decision 4) can be refined later without changing the spec's wording ("exactly one page").
