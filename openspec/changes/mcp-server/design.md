## Context

See proposal.md for the motivation. The pieces this builds on:

- `kicadspice.launcher` keeps a registry of live `kicadspice serve` processes by resolved root (`live_servers()`), starts a detached one (`start_server(root)`, output to a log in the cache directory, nothing on stdout), and resolves a `ui` PATH to a root and default project (`resolve_target`).
- The HTTP API (`docs/api.md`) already covers everything the tools need: projects, config load/save with a version token and validation (`validate_config`, the CLI's rules, whose messages name the study and field), netlist info/status/export, run, latest results, sweep progress and files, run CSV and measure.
- `POST /api/projects/run` **blocks** for a single `op`/`tran`/`ac` run and returns its result; for a swept study it returns at once with a `sweep_id`, and the sweep runs in a server thread.
- A UI `tran`/`ac` run writes **no file**: samples live in server memory (latest run per study) and are served by `GET /api/runs/{id}/csv`. A sweep's Parquet/sidecar (and `op` CSV) live in the server's private scratch directory and are served by `GET /api/sweeps/{id}/files/{kind}`, named as `kicadspice run --sweep` names them. The CLI's own run writes to `<project folder>/_spice/data/`.
- The parallel live-sync change (#102) adds `"unsaved_pages": <int>` to the response of `PUT /api/projects/config`.
- MCP SDK: `mcp` 2.4.0. FastMCP was renamed: `from mcp.server.mcpserver import MCPServer`; tools are registered with `@server.tool(name=..., annotations=ToolAnnotations(...))`; sync tool functions are run in a worker thread (`anyio.to_thread`); `server.run("stdio")` serves stdio; raising `mcp.server.mcpserver.exceptions.ToolError` returns an `is_error` result with our message (any other exception shows only "Error executing tool"); `mcp.Client(server)` connects in-process for tests, and `mcp.Client(StdioServerParameters(...))` launches a subprocess.

## Goals / Non-Goals

**Goals:**
- One small module that maps tool calls onto existing endpoints; every behavior that already exists (validation, running, sweeps, measuring, file naming) stays in the server and CLI code.
- Tool results small enough for an agent's context, with a file path for the bulk data.
- Testable without a real subprocess for most tests.

**Non-Goals:**
- No HTTP API change, no web UI change, no launcher change. (Live notification of pages is #102; UI actions are #103.)
- No tool for results the agent did not start (UI-started runs), no `cancel_run`, no waveform/curve tools returning sample arrays, no MCP resources or prompts. These can be added later without changing this design.
- No remote/HTTP MCP transport: stdio only.

## Decisions

### D1. Module layout and CLI entry
`src/kicadspice/mcp_server.py` holds the link to the server, the run jobs, summaries/data files and the tool definitions; it MAY be split into `mcp_server.py` + `mcp_results.py` if it grows past ~600 lines. It is not named `kicadspice/mcp.py` to avoid confusion with the SDK package `mcp`. `cli.py` gets an `mcp` subparser (`PATH`, optional) whose handler resolves `PATH` with `launcher.resolve_target` (a `LauncherError` → stderr, exit 1, before any protocol output), then imports `kicadspice.mcp_server` lazily (as `serve` imports uvicorn lazily) and runs `build_server(root, default_project).run("stdio")`. `MCPServer(name="kicadspice", instructions=..., log_level="WARNING")`; the SDK logs to stderr. The `instructions` string sketches the workflow (list_projects → get_config/netlist_info → upsert_study → export_netlist → run_study → measure) and says results come as a summary plus a data file path.

Dependency: `mcp>=2.4,<3` in `[project].dependencies` (the user asked for a normal dependency; the lazy import still keeps `kicadspice run` start-up free of it).

### D2. Finding the server: `ServerLink`
`ServerLink(root)` owns the port and a *transport*. `port()` returns the cached port, else `launcher.live_servers().get(str(root))["port"]`, else `launcher.start_server(root)` (which waits for the registry record). It never calls `launcher.launch` (that would open a browser and print).

`request(method, path, query=None, body=None, stream_to=None)` sends JSON over `urllib.request` to `http://127.0.0.1:<port>/api/...` (the launcher already uses urllib; no extra HTTP client). On a *connection refused* (the server is gone) it forgets the port, finds or starts a server again, and retries once; a refused connection means the request was never received, so retrying a POST is safe. Other connection failures are tool errors. Timeouts: 30 s for ordinary calls, none for the run POST (it runs in a background thread, D5). HTTP errors become `ApiError(status, message)` with the server's `{"error"}` text; tools turn them into `ToolError`.

The transport is injectable: tests pass one built on `fastapi.testclient.TestClient(create_app(root))`, so the in-process tests exercise the real API with no subprocess or port. `stream_to` writes a download into a temporary file in the target folder and `os.replace`s it, so a half-written data file is never left behind.

*Alternative considered:* calling `kicadspice.web.projects` functions directly. Rejected: it would bypass the running server's run store, so the UI would not see the agent's runs (the reason the user chose option B).

### D3. Identifying the root and project
The root is fixed for the MCP process (PATH, resolved as `ui` resolves it). Tools take `project` as the root-relative POSIX schematic path, the API's own identifier, so no translation is needed. The default project comes from `resolve_target`; if none, `list_projects` is consulted and its only project is used; otherwise a `ToolError` lists the paths. No fuzzy matching by name.

### D4. Study-level writes: read-modify-write with the version token
Each write tool does, up to 3 attempts:
1. `GET /api/projects/config?path=` → `{config, version}` (a `404` on `upsert_study` → `POST /api/projects {path}` to create the config with the starter `op` study, noted as `created_config: true` in the answer, then continue with its `{config, version}`).
2. Apply the one change to the fresh copy: replace-in-place or append by `id` (`upsert_study`), remove by `id` (`delete_study`, unknown id → `ToolError` listing ids before any save), set or pop `simulator` (`set_simulator`).
3. `PUT /api/projects/config?path=` `{config, version}` (never `overwrite`). `200` → done. `409` → loop (someone saved in between; the change is re-applied to their version, so their edit is kept). `422` → `ToolError` with the server's validation message; nothing was written.

After 3 conflicts: `ToolError("The config kept changing while saving; try again.")`. The MCP layer checks only what it needs to locate the change (`study` is an object with a non-empty string `id`); everything else is the server's `validate_config`. Because the server validates the whole config, an already-invalid other study also fails the write; the message names that study, which tells the agent (or user) what to fix.

The `GET` shows list-form probes in object form, so a write also migrates any list-form probes in the file, exactly as a UI save does.

**`unsaved_pages` (contract with #102):** if the PUT's JSON has `unsaved_pages` > 0, the answer gets `"notice": "The user has unsaved edits to this project in N open page(s) of the UI; they were notified that the file changed on disk."` Absent or 0 → no `notice`. Nothing else depends on #102, so this change can merge before or after it.

Answers: `{"project", "action": "added"|"replaced"|"deleted"|"simulator set"|"simulator removed", "study_id"?, "created_config"?, "notice"?}`.

### D5. Runs as background jobs with an MCP run id
The server has no run handle for a single run until it finishes (the POST blocks), so the MCP server keeps its own jobs. `run_study` creates a `Job` (id = short random hex, `project`, `study_id`, `state`, `threading.Event done`, `summary`) and starts a daemon thread that:
1. POSTs `/api/projects/run {path, study_id, force, nominal}` (no timeout).
2. If the response has `sweep`, polls `GET /api/sweeps/{sweep_id}` every 0.5 s (recording `done`/`failed`/`total` for `run_status`) until `state` is not `running`.
3. Writes the data file(s) (D7), builds the summary (D6), sets `state` (`done`, or `cancelled` for a sweep the UI cancelled; a sweep the server ended in `error` is `done` with `status` `error`) and sets `done`.

A refusal at step 1 (`404` unknown study, `409` still running, `422` invalid config or point limit) ends the job as *refused*, and `run_study` raises it as a `ToolError` with the server's message instead of returning a run id. Because `run_study` always waits at least briefly for the job (up to `timeout` with `wait=true`, up to ~1 s with `wait=false`), an immediate refusal is reported to the caller; a run still going after that is returned as `running`, and a refusal that arrives later is reported by `run_status` as `done` with `status` `error`. `run_study` first reads the config and fails with the list of study ids when the id is unknown (so the commonest refusal is never late), and finds or starts the server synchronously so a server that cannot start is a tool error. A run that the server *ran* but that failed (a `200` with `"status": "error"`, or a sweep whose every point failed) ends `done` with `status` `error` in its summary. States are `running`, `done` and `cancelled` (a sweep cancelled from the UI).

`run_study(wait=True)` returns after `done` or `timeout` (default 120 s, clamped to 0–3600). `run_status(run_id, wait_seconds=0)` (clamped to 0–60) returns `{run_id, project, study, state, progress?}` plus the summary once ended. Jobs live only for the MCP process; an unknown id → `ToolError` saying ids last only for the session. Ended jobs are kept (they are small); the dict is capped at the last 200 jobs.

*Alternative considered:* returning the server's `sweep_id`/`run_id` directly. Rejected: single runs have no id until finished, and one id type for the agent is simpler; `measure` maps the MCP id to the server's run id.

### D6. Summary shape
Built from the server's own responses, never from samples:
```json
{"run_id": "a1b2c3d4", "project": "rc/rc_lowpass.kicad_sch", "state": "done",
 "study": {"id": "step", "name": "Step response", "type": "tran"}, "status": "ok",
 "x": {"quantity": "time", "unit": "s", "start": 0, "stop": 0.002, "points": 412},
 "signals": [{"name": "/out", "kind": "voltage", "unit": "V", "min": 0, "max": 0.98},
             {"name": "I(Q1:c)", "entry": "Q1:c", "kind": "current", "unit": "A", "min": 5e-12, "max": 4.9e-4}],
 "data_file": {"path": "/abs/rc/_spice/data/step-response_tran.csv", "format": "csv",
               "columns": ["time", "/out", "I(Q1:c)"]}}
```
- `ac`: `x` is `{"quantity": "frequency", "unit": "Hz", "start", "stop", "points", "variation"}`; signal `min`/`max` are of the magnitude (`"quantity": "magnitude"`); columns `frequency, <p>_re, <p>_im, …`.
- `op`: `"values": [{"name", "kind", "unit", "value"}]`, no `data_file`.
- error: `"status": "error", "error": "<message>"`.
- sweep: `"sweep": {"total", "done", "failed", "columns": {"R1": ["1k", "2k", "4k"]}, "failed_points": [{"point", "values", "error"}]}` (at most 20 failed points listed, with a count), per-signal `min`/`max` over ok points for `tran`/`ac` (and over ok points' values for `op`), `x` as the union of the points' ranges, and `"data_files": [{"path", "format": "parquet"|"json"|"csv"}]`. The sidecar describes the Parquet table's columns, so the summary does not repeat its schema.
Units: `V`/`A` by kind (as `render_text` uses); currents are shown with their `I(<entry>)` label and keep the entry for `measure`.
"Measurements" in the summary: studies define no measurements today, so there is no such section; `measure` returns them on request.

### D7. Data files: the MCP layer saves them under `_spice/data/`
Nothing on the server writes a UI run's data to the project, so the MCP job fetches it once the run ends and writes it to `<root>/<dirname(project)>/_spice/data/` (created when missing), the folder `kicadspice run` writes to by default:
- `tran`/`ac`: `GET /api/runs/{run_id}/csv?probe=…&kind=…` with every probe of the summary, streamed to `<stem>_<id>.csv` (`<id>` = the study id, file-safe, so studies sharing a name do not share a file) where `<stem>` = `study_file_stem({"id","name","type"})` from `kicadspice.cli` (the server's own file name joins every probe, which can exceed file-name limits). The CLI writes `<stem>_<probe>.csv` for a single `tran`/`ac` study, so nothing of the CLI's is overwritten. Columns come from the CSV's header line.
- Sweeps: `GET /api/sweeps/{id}/files/parquet`, `.../sidecar`, and `.../csv` for an `op` sweep, saved under the server's `Content-Disposition` file names (basename only) — the same names `kicadspice run --sweep` gives them.
- `op`: no file; the values are in the summary.
A `404` while fetching (the study was re-run from the UI in between) → the summary gets `"data_file": null, "data_note": "The run's data was replaced by a newer run of the study."` and the job still ends `done`.

*Alternatives considered:* (a) add a server endpoint that saves a run to `_spice/data/` — rejected, it changes the API and the server would write project files on a UI run's behalf, which it avoids today; (b) return the server's download URL — rejected, the agent would need an HTTP fetch and the data would vanish on the next run; (c) one file per probe like the CLI — rejected, one table per run is easier to post-process.

### D8. Measure
`measure(run_id, probe, kind="voltage", point=None, times=None, gate=None, frequencies=None, scale=None)` finds the job; for a sweep, `point` is required and maps to that point's `run_id` from the sweep's results (a failed or unknown point → `ToolError`); for a single `tran`/`ac` run it uses the summary's server `run_id`; an `op` run → `ToolError` ("op results have no waveform; their values are in the summary"). It POSTs `/api/runs/{server_run_id}/measure` with only the fields given, and returns the server's answer plus `"unit"` (`V`/`A`; for `ac`, magnitude in `V`/`A` and phase in degrees). A `404` for the run (not the probe: the message names the run) → `ToolError("The result was replaced by a newer run of the study; run it again.")`.

### D9. Read and export tools
- `list_projects()` → `{"root", "default_project", "projects": GET /api/projects}`.
- `get_config(project?)` → `{"project", "config"}` (`version` dropped: writes re-read it).
- `netlist_info(project?, sheet?)` → `GET /api/projects/netlist` merged with `{"status", "netlist"}` from `/netlist/status`; when `available` is false the reason and status are returned (not an error) so the agent knows to call `export_netlist`.
- `export_netlist(project?, sheet?)` → `POST /api/projects/netlist/export`; `422`/`503` → `ToolError` with the server's message.

Tool annotations: `readOnlyHint` for `list_projects`, `get_config`, `netlist_info`, `run_status`, `measure`; `destructiveHint` for `delete_study`; `idempotentHint` for `upsert_study` and `set_simulator`.

### D10. Tests
- **In-process (most tests):** a fixture copies an asset project into `tmp_path`, builds `ServerLink` with a TestClient transport over `create_app(root)` (used as a context manager so the run store starts and stops), builds the server with `build_server`, and calls tools through `mcp.Client(server)` inside `anyio.run` (anyio ships with starlette; no new test plugin). Covers project resolution, reads, every write path (add/replace order, invalid → field named and file unchanged, version conflict via a transport wrapper that rewrites the file between GET and PUT, unknown id, simulator set/remove, config creation), `unsaved_pages` relay via a wrapper that adds the field, error-then-success.
- **ngspice-dependent** (`needs_sim` from `tests/support.py`, the `basic_R_divider` and `rc_lowpass` assets, `rc_lowpass_sweep.json` copied over the config): op summary, `tran` and `ac` summaries with CSV written to `_spice/data/` and its header, no sample arrays anywhere in the result, `wait=false` + `run_status`, a sweep's files and failed-point reporting, `timeout=0` returning `running`, `measure` on a run and on a sweep point, `measure` after a re-run → "replaced".
- **Launcher integration:** `ServerLink` starts a server when none is live (the `servers`-style fixture: free `BASE_PORT`, `_spawn` tracked, everything stopped after), and re-finds it after it is stopped.
- **CLI / stdio:** `kicadspice mcp missing/` exits 1 with nothing on stdout; one end-to-end test launches `python -m kicadspice.cli mcp <root>` with `mcp.Client(StdioServerParameters(...))` against a `kicadspice serve` already registered in the private cache (as `root_server` in `test_launcher.py`), lists tools and calls `list_projects`. The private `KICADSPICE_CACHE_DIR` from `conftest.py` is inherited by the subprocess, so the user's registry is never touched.

## Risks / Trade-offs

- [Long blocking calls hit the MCP client's tool timeout] → `run_study` waits at most `timeout` (default 120 s) and then returns `running` with a `run_id`; `run_status` has a bounded `wait_seconds`.
- [Run ids are lost when the MCP process restarts] → documented; the result is still the study's latest result in the UI, and the data file stays on disk.
- [The agent's data file is overwritten by its next run of the same study] → intended (mirrors the server's "latest result" and the CLI's fixed names); the agent can copy it if it needs both.
- [A big `tran` run makes a big CSV] → streamed to disk, never held in memory or returned; only its path and columns are in the result.
- [An already-invalid config blocks study-level writes] → the server's message names the bad study; the user can fix it in the UI. A whole-config write is deliberately not offered.
- [Two MCP processes or a `ui` launch start a server for the same root at once] → the same race exists for two `kicadspice ui` launches today; the registry keeps one record and the loser exits. Not addressed here.
- [Retrying a request after the server died] → only after *connection refused*, where the request never reached a server.
- [SDK API churn (FastMCP → MCPServer in 2.x)] → pin `<3`; the tool code uses only `MCPServer`, `tool()`, `ToolAnnotations`, `ToolError` and `run("stdio")`.

## Migration Plan

Additive: a new subcommand and dependency. Users register it with their MCP client (docs/usage.md), e.g. `claude mcp add kicadspice -- kicadspice mcp /path/to/project`. Rollback is removing the subcommand; nothing on disk changes format.

## Open Questions

- Should a later change add `cancel_run` and a tool to summarize a result the user started from the UI (`GET /api/projects/results`)? Both fit this design (a job can wrap an existing `sweep_id` or `run_id`) and are left out only to keep part A to the agreed tool list. Deferrable; nothing here depends on the answer.
