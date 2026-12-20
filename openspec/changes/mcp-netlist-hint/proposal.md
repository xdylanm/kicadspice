## Why

When a project's netlist is missing, the MCP `netlist_info` tool returns the web server's reason, which ends "Export it from KiCad." That is advice for a person at the web UI. An agent has the `export_netlist` tool and should be told to call it (#111). A stale netlist gets no advice at all, and `run_study` refused for a missing netlist says only that the file does not exist.

## What Changes

- `netlist_info` adds a `hint` when the netlist is `missing` or `stale`: call `export_netlist`. When kicad-cli is unavailable, the hint says that `export_netlist` cannot export the netlist, gives kicad-cli's reason, and tells the agent to ask the user to export it from KiCad (Export › Netlist › SPICE, saved as the netlist path) or to set `KICAD_CLI`.
- `netlist_info`'s `reason` drops the trailing "Export it from KiCad." advice meant for people; the `hint` replaces it.
- `run_study`, when the server refuses the run and the study's netlist is missing, appends the same hint to the tool error.
- The web API and the web UI's wording for people are unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `mcp-server`: the read tools' `netlist_info` reports a hint for a missing or stale netlist, and `run_study`'s refusal for a missing netlist carries the hint.

## Impact

- `src/kicadspice/mcp_server.py` (`netlist_info`, `run_study`), `src/kicadspice/mcp_results.py` (the hint text).
- `docs/usage.md` (MCP tool table).
- Tests in `tests/test_mcp.py`.
- No change to `web/projects.py`, `web/server.py`, `kicad.py` or `web/static/app.js`.
