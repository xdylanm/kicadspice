## Why

On a new project, `get_config` fails with `<project>.json does not exist`, while `netlist_info` on a project with no netlist returns a normal result with a status and a reason (#110). The server's instructions tell agents to call `get_config` early, so every new project starts with an error the agent must interpret, and nothing tells it how to proceed.

## What Changes

- `get_config` on a project whose schematic exists but has no config returns a normal (non-error) result: `has_config: false`, the `project`, `config: null`, and a `hint` saying to add a study with `upsert_study`, which creates the config.
- `get_config` on a project with a config also returns `has_config: true`, so both results have the same keys apart from the hint.
- An unknown project (no such schematic), a path that is not a schematic, and a path outside the root still fail as before.
- The server instructions and `docs/usage.md` mention that a new project has no config until the first `upsert_study`.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `mcp-server`: the "Read tools" requirement — `get_config` reports a missing config as `has_config: false` with a hint instead of failing.

## Impact

- `src/kicadspice/mcp_server.py`: `get_config` and `INSTRUCTIONS`.
- `docs/usage.md`: the MCP tool table.
- `tests/test_mcp.py`: new tests for the missing-config, unknown-project and outside-root cases.
- No web API change: `GET /api/projects/config` still answers 404 for a missing config.
