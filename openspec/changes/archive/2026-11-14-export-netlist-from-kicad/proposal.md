## Why

kicadspice simulates the `<name>.cir` netlist beside each schematic. Today the only way to refresh it is to open the KiCad schematic editor and click through File > Export > Netlist > SPICE. After editing the schematic it's easy to forget, and then studies silently run on an old circuit (GitHub issue #21). KiCad 9's `kicad-cli sch export netlist --format spice` produces the same netlist as the editor's export (checked on five projects: identical apart from line order) in about half a second. kicadspice can therefore offer the export itself, and tell the user when the schematic has been saved since the netlist was written.

## What Changes

- **Export:** kicadspice exports a project's SPICE netlist by running `kicad-cli sch export netlist --format spice` on the project's schematic. It writes `<name>.cir`, the same file `kicadspice run` resolves, replacing it as KiCad's own export does. The new file is written under a temporary name and renamed into place, so a failed export leaves the previous netlist untouched. kicad-cli is located through the `KICAD_CLI` environment variable, otherwise on `PATH`. When it's missing, or the export fails, the error carries kicad-cli's message.
- **Out-of-date status:** a netlist is out of date when the schematic, or any sub-sheet file it references, was modified after the netlist. The status is one of `missing`, `stale` or `current`.
- **CLI:** a new `kicadspice export-netlist <schematic>` command, and a `--export-netlist` flag on `kicadspice run` that refreshes the config's netlist before running and stops with an error if the export fails.
- **Web UI:**
  - An **Export netlist** button in the header, plus a banner when the netlist is missing or out of date, offering the same action.
  - The UI checks the status every few seconds while the page is visible, and when the window regains focus, so saving the schematic in KiCad flags the netlist without a reload.
  - After an export, the net and component pickers reload.
  - Nothing is exported automatically.
- **Server:** two new endpoints, for the netlist status (including whether kicad-cli is available, and its version) and for running the export. Both are confined to the server root like the existing routes.

## Capabilities

### New Capabilities
- `netlist-export`: exporting a project's SPICE netlist with kicad-cli, locating kicad-cli, the atomic replace, the out-of-date rule, and the CLI command and flag.

### Modified Capabilities
- `web-ui`: adds the requirement for the export control, the status banner and status polling.

## Impact

- New `src/kicadspice/kicad.py`: finding kicad-cli and its version, the export, sub-sheet discovery and the status.
- `src/kicadspice/cli.py`: the `export-netlist` subcommand and `run --export-netlist`.
- `src/kicadspice/web/projects.py`, `server.py`: the status and export endpoints.
- `src/kicadspice/web/static/app.js`, `app.css`: the button, banner and polling.
- `docs/usage.md`, `docs/api.md`.
- Tests: unit tests with a fake kicad-cli, as `tests/test_ngspice.py` does for ngspice, plus integration tests against the real kicad-cli, skipped when it's absent. No new Python dependencies. kicad-cli (KiCad 8 or later) is an optional runtime dependency, needed only to export.
