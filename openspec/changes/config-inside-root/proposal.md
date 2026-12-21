## Why

A project's config, netlists and data folder are found by deriving a path from the schematic (`<name>.json`, `_spice/<name>.cir`, `_spice/data/`), and those derived paths are used without checking where they really point. A `<name>.json` symlinked to a file outside the root (for example `~/.docker/config.json`) is read and returned in full by `GET /api/projects/config`, shown in the page's editor and handed to an agent by the MCP `get_config` tool. Shared or cloned projects keep symlinks (git, zip, tar), so the user would not notice (#128). The "Root confinement" requirement already forbids reading outside the root; only the request path is checked today.

## What Changes

- Every project file the server finds by a derived path — the config, the `_spice` netlists (whole design and sheets), the old netlist beside the schematic, the netlist export target and the MCP server's `_spice/data/` folder — SHALL be used only when it resolves inside the root.
- A config that resolves outside the root is an error that names it ("`<name>.json` resolves outside the project root"), on load, save, create, run and the netlist lookups that read the config's `project`. It is not reported as missing, so creating a config (the page's Create config, MCP `create_config` and `upsert_study`) never writes over it.
- The project listing does not count such a config or netlist: `has_config` / `has_netlist` are false for it.
- Netlist information reports an outside netlist as unavailable with that reason; netlist status and export refuse it with the error, and export writes nothing outside the root.
- The MCP server writes no data file when `_spice/data/` resolves outside the root; the summary says why.
- A symlink that resolves inside the root keeps working as before.

## Capabilities

### New Capabilities

### Modified Capabilities
- `web-ui`: adds a requirement that project files found by derived paths are refused when they resolve outside the root, with the error behaviour and listing flags.
- `mcp-server`: adds a requirement that `get_config`, `create_config` and `upsert_study` fail on a config resolving outside the root, and that data files are not written into a data folder resolving outside it.

## Impact

- `src/kicadspice/web/projects.py`: a confinement check on derived paths (config, netlists, legacy netlist, export target), used by load/save/create/run/listing/netlist info/status/export and the config-version watcher.
- `src/kicadspice/mcp_results.py`: `data_dir` checks the whole `_spice/data` path.
- `src/kicadspice/mcp_server.py`: no logic change expected (it already fails on any non-404 config error); verified by tests.
- Tests in `tests/test_web.py` and `tests/test_mcp.py` using real symlinks (skipped where they cannot be created).
- No API shape changes; the CLI `kicadspice run` is unchanged.
