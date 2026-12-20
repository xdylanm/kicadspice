## Context

`netlist_info` (MCP) calls `GET /api/projects/netlist` and `GET /api/projects/netlist/status`. The first returns `{"available": false, "reason"}` for an unreadable netlist; when the config names no project, the reason comes from `web/projects._netlist_path` and ends " Export it from KiCad.". The web UI shows that reason to people, so the server's text stays as it is. The status response already carries `kicad_cli` (`{"available": true, ...}` or `{"available": false, "reason"}`), so the MCP side can tell whether `export_netlist` would work without another request.

`run_study` posts `/api/projects/run`; a missing netlist makes the server refuse at once with "Cannot resolve netlist for project ...: <path> does not exist.", which `run_study` raises as a tool error.

## Goals / Non-Goals

**Goals:**
- Tell an agent to call `export_netlist` for a missing or stale netlist, from `netlist_info` and from a `run_study` refused for a missing netlist.
- When kicad-cli is unavailable, say so and point the user at KiCad's menu or `KICAD_CLI`.

**Non-Goals:**
- Changing the web API's messages, the web UI's wording, `kicad.py` or how kicad-cli availability is checked (#115 changes that).
- Warning on a successful `run_study` with a stale netlist (that would add a status request, and so a kicad-cli check, to every run).
- `export_netlist`'s own failure message (already the server's kicad-cli error, which names `KICAD_CLI`).

## Decisions

- **A separate `hint` field** on `netlist_info` rather than rewriting `reason`: the hint also applies to a stale netlist, which is readable and has no `reason`. The hint text is built in `mcp_results.netlist_hint(status_response)` so both tools share it.
- **Strip the people-only advice from `reason`**: the MCP side removes a trailing " Export it from KiCad." from the server's reason (a module constant), so the agent never sees advice that contradicts the hint. The alternative, moving that sentence from the server into `app.js`, would change the web API's message, which other changes and the UI rely on.
- **kicad-cli "unavailable" means `kicad_cli.available is False` and not `checking`**: #115 reports a slow kicad-cli start as `{"available": false, "checking": true}`, during which an export still goes ahead, so that state (and any other) gets the `export_netlist` advice. The `KICAD_CLI` advice is left out when kicad-cli's reason already names it.
- **A sheet path that doesn't resolve** (the status's `problem`) gets that message and "fix the sheet path" instead of export advice, since an export would fail too; `netlist_info` also returns `problem`.
- **`run_study` asks for the status only after a refusal**: on a refused run, it requests `/projects/netlist/status` for the project (and the study's `sheet`, read from the config it already fetched); if the status is `missing` and the refusal's message names the status's netlist path (so the refusal is about that netlist, not an invalid config), the hint is appended to the error. A failure of that lookup leaves the server's message alone. Detecting the case by status rather than by matching the server's message text keeps it robust to wording changes.

## Risks / Trade-offs

- The stripped suffix is matched as text (a constant in `mcp_results`, not shared with `web/projects.py`: importing the web module would pull the server's dependencies into the MCP results code, and the sentence is the server's own wording); if the server's wording changes, the agent sees both pieces of advice, which is harmless. A test pins the current text.
- A refused run costs one more request (and possibly a cached kicad-cli check) only on the error path.
