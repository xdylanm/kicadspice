## Why

Agents (Claude Code and other MCP clients) cannot drive kicadspice today except by shelling out to the CLI and parsing its output, and nothing they do shows up in the web UI the user has open. Issue #101 (part A of #59) adds an MCP server so an agent can define, validate, run and inspect studies, and whatever it saves or runs is the same config file and the same result the UI shows.

## What Changes

- New `kicadspice mcp [PATH]` subcommand: a stdio MCP server built on the official Python MCP SDK. It is a thin adapter over `kicadspice serve`: it finds the running server for PATH's root through the launcher registry, or starts one as `kicadspice ui --no-browser` does, and translates each tool call into the existing HTTP API. It adds no simulation, netlist or validation logic of its own.
- Read tools: `list_projects`, `get_config`, `netlist_info`.
- Study-level write tools: `upsert_study`, `delete_study`, `set_simulator`. There is no whole-config write. Each write goes through the server's validated, version-checked save, so errors use the CLI's validation messages, which name the study and field. When the server reports that open pages had unsaved edits (`unsaved_pages`, added by #102), the tool's answer says so.
- `export_netlist`.
- Run tools: `run_study(project, study, wait, …)` and `run_status(run_id)`, covering single runs and sweeps. With `wait`, the call returns the result; without it, it returns a run id at once.
- Results are compact: study and type, signals with units and ranges, the x-axis range and point count, `op` values, and sweep point status. Raw samples are never returned. The full data is written to `<project folder>/_spice/data/` (CSV for a run, Parquet + sidecar for a sweep) and its path is returned so the agent can post-process it.
- `measure` on a finished run (or one point of a sweep): values at times or frequencies and gate statistics, as the server's measure endpoint gives them.
- New runtime dependency: `mcp` (2.x).
- Docs: how to register `kicadspice mcp` with an MCP client (for example `claude mcp add`) in `docs/usage.md`.

## Capabilities

### New Capabilities
- `mcp-server`: the `kicadspice mcp` stdio server: finding or starting the live server for a root, identifying projects, the read, study-write, export, run, status and measure tools, the compact result summary and data file, and error reporting.

### Modified Capabilities
<!-- None: the HTTP API, the launcher and the web UI keep their behavior. The MCP server only calls them. -->

## Impact

- New module `src/kicadspice/mcp.py` (or a small `kicadspice/mcp/` package) and a `mcp` subparser in `src/kicadspice/cli.py`, importing the SDK lazily so `kicadspice run` does not need it.
- Reuses `kicadspice.launcher` (`resolve_target`, `live_servers`, `start_server`) unchanged.
- No HTTP API change. It relies on `PUT /api/projects/config` reporting `unsaved_pages` once #102 lands, and works without it.
- `pyproject.toml`: add `mcp>=2.4,<3` to `dependencies`.
- Writes data files under the project's `_spice/data/`, where `kicadspice run` already writes its output.
- New tests `tests/test_mcp.py`; docs in `docs/usage.md`.
