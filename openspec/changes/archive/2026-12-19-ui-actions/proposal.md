## Why

Through the MCP server (#101) an agent can edit configs and run studies headless, and with live sync (#102) the open page follows those changes. But the agent cannot touch what the page *shows*: it cannot answer "show me the Bode plot" by selecting the study, adding a waveform tile for the output, switching its magnitude to dB and fitting it. This is part C of #59 (issue #103): the agent should be able to do in the UI what the user does there, for viewing and running.

## What Changes

- **One action catalogue** shipped with kicadspice: a JSON file in the package (`web/static/actions.json`) listing each UI action with a name, a target (`workspace`, `study` or `tile`, plus an optional tile kind and study types), how it is delivered when several pages show the project (`all` or `one`), its parameters as a small JSON Schema, and a one-line description. The page and the MCP server both read it.
- **0.1.0 core set** (viewing and running only):
  - study: `select_study`, `add_tile` (values or waveform tile with initial traces), `run`, `run_sweep`, `cancel`;
  - tile: `close_tile`; on waveform tiles `add_trace`, `remove_trace`, `show_trace`, `hide_trace`, `fit`; on `ac` waveform tiles `show_ac_parts` (magnitude / phase), `set_ac_units` (abs, dB, dBm with reference impedance; deg, rad) and `set_x_scale` (log / lin).
  - The shape allows later actions (move tiles and tabs, split panes, cursors, sweep roles, slice values, curve selection) without new tools.
- **Page dispatcher**: a new `static/actions.js` with one `performAction(name, target, params)`; the in-scope buttons, menus and fields call it instead of their inline handlers and carry a `data-action="<name>"` attribute. A test checks that every `data-action` names a catalogue action and every catalogue action has a control or is marked agent-only with a reason.
- **Delivery through the running server**:
  - `POST /api/ui/actions` takes an action for a project, validates it against the catalogue, and sends an `action` event over the live-sync stream (#102) to the pages showing that project: every such page for viewing actions, one page for running actions (`run`, `run_sweep`, `cancel`) so a study is never run twice. Each page applies it and posts an outcome (`POST /api/ui/replies/{id}`); the server waits a few seconds and answers with each page's outcome.
  - A page showing the project in a background tab (record kept, stream closed) gets viewing actions queued and applied when it reconnects; running actions are not queued.
  - `POST /api/ui/state` asks the connected pages for what they show (project, selected study, studies with status, panes and tabs, tiles with ids, kinds, titles, traces and settings) and returns it, so the agent can address tiles by id.
  - Pages showing another project are never switched.
- **MCP tools** (fixed, catalogue-driven): `ui_state(project?)`, `ui_action(action, project?, study?, tile?, params?)` whose description is generated from the catalogue and whose arguments are checked against it before anything is sent, and the read-only `ui_actions()` returning the catalogue. When no page shows the project, `kicadspice mcp` opens the deep link (`?project=<root-relative .kicad_sch>`) in a new browser tab, waits up to 20 s for the page to connect and delivers the action there. Each answer says what happened ("shown in 1 page", "opened a browser", "queued for 1 page in a background tab").
- Agent actions never enter the config undo history and never change the config; layout changes behave exactly as the user's clicks. `ui_action` `run` runs through the page (it saves nothing and is refused on a page with unsaved edits); `run_study` stays the headless way to run.
- Docs: `docs/api.md` (catalogue, endpoints, events), `docs/usage.md` (asking the agent to show things).

## Capabilities

### New Capabilities
- `ui-actions`: the action catalogue, the page's action dispatcher and control coverage, the server's action and state delivery to pages (all/one pages, background tabs, outcomes, timeouts), and the page's view report.

### Modified Capabilities
- `web-ui`: "Live update stream" gains the `action` and `state` events.
- `mcp-server`: new `ui_state`, `ui_action` and `ui_actions` tools, opening a browser when no page shows the project.

## Impact

- Code: new `src/kicadspice/web/static/actions.json`, `src/kicadspice/ui_actions.py` (load and validate the catalogue), `src/kicadspice/web/static/actions.js` (pure dispatcher parts, view report); `web/events.py` (action and state requests, outcome collection, background queues, waiting for a page), `web/server.py` (three routes); `static/app.js` and `static/workspace.js` (controls call `performAction`, `data-action` attributes, handle `action`/`state` events); `mcp_server.py` (three tools, browser opening through `launcher`).
- API: three new endpoints and two new event types on the existing stream; no breaking change.
- Dependencies: `jsonschema` declared directly (already installed as a dependency of `mcp`).
- Tests: catalogue and validation (Python), dispatcher (node), control coverage (template scan), hub/endpoint delivery with fake pages (TestClient), MCP tools with an injected browser opener.
- Out of scope: config or study-editor actions through `ui_action` (config changes stay with `upsert_study` etc.); the later actions listed above; batch runs (Run selected / Run all).
