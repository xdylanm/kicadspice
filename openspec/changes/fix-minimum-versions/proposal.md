## Why

The docs state KiCad 9 and ngspice 47 as minimum versions, but kicadspice checks neither (#162). With an older one, the user gets a wrong-looking netlist or ngspice's own error, with nothing pointing at the version.

## What Changes

- A netlist export with a `kicad-cli` older than 9.0 fails with an error naming the version found, its path and the minimum. This includes one named by `KICAD_CLI`.
- When `KICAD_CLI` is unset, a `kicad-cli` older than 9.0 is passed over for one that is new enough, also when the schematic's saved version is unknown or older than 9.0.
- A study run with an ngspice older than 47 still runs, with one warning per run or sweep naming the version found and the minimum: on stderr for `kicadspice run`, in a banner in the web UI, and in the result summary of the MCP server.
- The "ngspice executable not found" message names 47.
- A version that can't be read blocks nothing and gives no warning.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `netlist-export`: adds the KiCad minimum, and changes how kicad-cli is chosen and when its version is checked.
- `cli-node-voltage`: adds the ngspice minimum, its warning and the "not found" message.
- `web-ui`: adds the warning to run responses and the page; a too-old kicad-cli is reported unavailable.
- `mcp-server`: adds the warning to result summaries.

## Impact

- `src/kicadspice/kicad.py`, `ngspice.py`, a new `processes.py`, `cli.py`, `mcp_results.py`, `web/projects.py`, `web/static/app.js`.
- The first export in a process with `KICAD_CLI` set now also runs `kicad-cli version` (about 0.5 s).
- Run responses of the HTTP API can have a new optional `warning` field.
- `docs/usage.md`, `docs/api.md`, `CHANGELOG.md`.
