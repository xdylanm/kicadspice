## Context

`upsert_study` calls `POST /api/projects` when `GET /api/projects/config` answers 404. That endpoint (`projects.create_config`) writes a config with one starter study `{"id": "op", "name": "Operating point", "type": "op", ...}`, plus the netlist's top-level `.param` entries as `parameters`. The web UI relies on it to offer a project ready to run, and `validate_config` (the CLI's rules, used by `PUT /api/projects/config`) refuses a config whose `studies` list is empty. So an empty config cannot be written.

`measure`'s `scale` is passed to `POST /api/runs/{id}/measure`, where it selects whether `ac` values are interpolated linearly in log10(f) (`log`, default) or in f (`lin`). It is not a magnitude unit. The server answers linear magnitude and unwrapped phase in degrees.

## Goals / Non-Goals

**Goals:**
- An agent can create a config on purpose, and every answer that creates one says which studies it holds.
- `upsert_study` on a project without a config leaves only the requested study.
- `measure` lists valid values for its options and can answer magnitude in dB.

**Non-Goals:**
- No change to `POST /api/projects`, the web UI's own create-config flow, or `validate_config` (no empty-study configs).
- No dB option in the HTTP measure endpoint; dBm and other references are left to the UI's own units.
- `get_config` and `netlist_info` are untouched (handled by #110 and #111).

## Decisions

**Replace the starter study in `upsert_study` rather than only announcing it.** The agent asked for one study; leaving a second one it never asked for clutters the config and the UI's study list, and the agent would need a follow-up `delete_study`. Announcing alone was the minimum the issue asked for; replacing it is the better outcome and costs little. The rule: when this call created the config, the study the server seeded (as returned by `POST /api/projects`) is dropped before the upserted study is added, but only if it is still exactly as seeded. A user who edited it in the UI between the create and the save keeps it. Upserting a study with id `op` simply replaces it, as before. The starter study's `parameters` (the netlist's `.param` values) are not carried into the agent's study: the agent supplies a complete study and `netlist_info` already lists the params. *Alternative:* create the config with the upserted study directly through a new server endpoint; rejected because it adds an HTTP API change for an MCP-only need, and the two-step path already exists.

**`create_config` keeps the server's starter study.** An empty `studies` list is invalid, so the tool creates exactly what the UI creates and reports the studies (id, name, type), with a hint that `upsert_study` adds studies and `delete_study` removes the starter one once another exists. On an existing config (409 from the server) it reads the config and answers `created: false` with its studies; nothing is written.

**dB as a separate `magnitude` option, computed in the MCP server.** `scale` keeps its meaning (interpolation axis). `magnitude: "db"` converts each interpolated magnitude to 20·log10|value| after the server answers; a magnitude of 0 becomes `null`, since −∞ is not valid JSON. The units become `dBV` / `dBA`; phase stays `deg`. This keeps the HTTP API unchanged. dB of the interpolated magnitude equals the interpolated dB exactly at sample frequencies and differs negligibly between them. *Alternative:* add `magnitude` to the HTTP endpoint; not needed yet, and the page has its own dB units.

**Argument checks before the request.** `scale` must be `log` or `lin` and `magnitude` `abs` or `db`; an invalid value fails naming the valid ones. `magnitude` on a `tran` run fails saying it applies only to `ac` runs (the server already refuses `scale` on a `tran` run).

**A page without a config follows a config created elsewhere.** The server only sends `config` events to pages whose record shows the project, and a page with no config loaded used to report `project: null`, so a config the agent created never reached it. The page now reports the project it shows with version `null` (what the "Page state reporting" requirement already describes). The watcher then sees the file's version differ from `null` once the config exists and sends a `config` event; `configAction` answers `load` for a page with no config loaded, and the page refreshes the project list and loads the config. The page's own "Create config" sets a guard so its own event does not load twice. A side effect: such a page now counts as showing the project for UI actions, so `ui_action` no longer opens a second tab for it; the page replies `not_found`, saying the project has no config yet. *Alternative:* poll the project list while no config is loaded; rejected as slower and redundant with the existing event path.

**Losing the create race.** When `POST /api/projects` answers 409 inside `upsert_study` (another client created the config between the 404 and the POST), the write loop re-reads and applies the study to that config; the other creator's starter study is theirs and is kept.

## Risks / Trade-offs

- [The starter study is dropped while the user is looking at it in the UI] → It exists for at most one write cycle and only when the agent created the config; live sync updates the page.
- [The save is refused after the config was created] → The config exists with the starter study; the error says so, so the agent is not surprised later.
