## Why

Testing the MCP server with an agent before 0.1.0 (#113) turned up two rough edges. When `upsert_study` created a project's config, the config also held a starter "Operating point" study the agent never asked for, and the answer only said `created_config: true`. And `measure` rejected `scale: "db"` without saying which values it takes: `scale` is the frequency axis used to interpolate (`log` or `lin`), not a magnitude unit, so an agent reading an `ac` run had no way to get dB.

## What Changes

- **New tool `create_config(project?)`**: creates the project's config as the web UI does (`POST /api/projects`), so an agent can set up a project without inventing a study. A config must hold at least one study, so the new config holds the server's starter `op` study; the answer lists the studies it holds (id, name, type). When the project already has a config, nothing changes and the answer says so, with the config's studies; it is not an error.
- **`upsert_study` no longer leaves an unrequested study behind**: when it creates the config, the starter `op` study is replaced by the requested study (unless it was changed meanwhile), and the answer lists the config's study ids along with `created_config: true`. When the save is refused, the error says that the config was created and which studies it holds.
- **`measure` names its options**: the tool description and errors list the valid values of `scale` (`log`, `lin`: how values are interpolated between frequency points on an `ac` run). A new option `magnitude` (`abs`, the default, or `db`) returns an `ac` run's magnitude as 20·log10|value|, with the unit `dBV` or `dBA`. Both apply only to `ac` runs.
- Web UI behaviour is unchanged: creating a config from the page still gives the starter `op` study.
- Docs: `INSTRUCTIONS` in the MCP server and the agent section of `docs/usage.md`.

## Capabilities

### New Capabilities

### Modified Capabilities
- `mcp-server`: "Study-level config writes" (upsert_study replaces the starter study when it creates a config and lists the studies), a new "Create a config" requirement, and "Measure a run" (valid `scale` values listed, new `magnitude` option with dB units).

## Impact

- `src/kicadspice/mcp_server.py`: new `create_config` tool; `modify`/`upsert_study` handling of a newly created config; `measure` argument checks and dB conversion; `INSTRUCTIONS`.
- No change to the web server's API or to `web/projects.py`.
- Tests: `tests/test_mcp.py`, `tests/test_mcp_sim.py` (real `ac` run in dB), tool count in `tests/test_mcp_cli.py`.
- `docs/usage.md` (MCP section).
