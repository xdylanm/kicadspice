Source: https://github.com/xdylanm/kicadspice/issues/76

## Why

kicadspice writes its netlists (`<name>.cir`, `<name>.<sheet>.cir`) beside the schematic and, by default, `kicadspice run` writes its CSV/Parquet output beside the config. A KiCad project folder fills up with generated files that are hard to keep out of version control. Putting everything kicadspice generates in one `_spice/` sub-folder leaves only the config(s) next to the `.kicad_pro`, and lets a user ignore the generated files with one pattern.

## What Changes

- **BREAKING** Netlists are read and written only at `_spice/<schematic stem>.cir` and, for a sheet, `_spice/<schematic stem>.<sheet names>.cir`, in the folder of the project schematic. The naming rule is unchanged. A netlist beside the schematic is no longer read.
- Netlist export (`kicadspice export-netlist`, `kicadspice run --export-netlist`, and the web UI's **Export netlist**) creates `_spice/` when it is missing.
- When the `_spice/` netlist is missing and an old netlist exists beside the schematic, the "netlist missing" message (CLI error, web UI status banner and netlist-unavailable notice) names the old file and says netlists now live in `_spice/`: export again or move it.
- **BREAKING** `kicadspice run` writes its output (CSV files, sweep tables) to `_spice/data/` in the project schematic's folder by default, creating it as needed. `--output-dir` still overrides.
- The config `<name>.json` stays beside the schematic / `.kicad_pro`. Web UI run results stay in the server's scratch directory (unchanged).
- Relative `.include`/`.lib` paths still resolve against the netlist's folder, which is now `_spice/`. `_spice/lib/` is the documented place for libraries referenced by a relative path; kicadspice never creates it. The missing-library error points there and keeps the absolute path / KiCad path variable advice.
- No `.gitignore` is created. docs/usage.md documents the layout, the `_spice/*` + `!_spice/lib/` ignore pattern, and recommends a shared model folder referenced through a KiCad path variable.
- Test assets move their netlists into `_spice/` (and the `relative_include` libraries into `_spice/lib/`).

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `netlist-export`: export target and sheet netlist names move into `_spice/`; export creates the folder; the missing status carries the old-netlist hint.
- `cli-node-voltage`: netlist resolution reads only `_spice/`; missing-netlist error names an old sibling netlist; default output directory becomes `_spice/data/`; relative include resolution and the missing-library error refer to the `_spice/` netlist folder and the `_spice/lib/` convention.
- `web-ui`: project listing's netlist flag, netlist introspection and the netlist export / out-of-date banner use the `_spice/` netlist and show the old-netlist hint.

## Impact

- Code: `src/kicadspice/kicad.py` (`sheet_netlist_path`, `export_netlist`, a shared old-netlist helper), `src/kicadspice/cli.py` (`resolve_netlist`, `report_run` output directory, `report_run`/`report_export` messages and `--help` text), `src/kicadspice/ngspice.py` (`_failure` message), `src/kicadspice/web/projects.py` (`list_projects`, `_netlist_path`, `netlist_status_info`), `src/kicadspice/web/static/app.js` (missing-netlist banner).
- Tests and assets: 12 `.cir` files under `tests/assets/*/` move into `_spice/`; `tests/assets/relative_include` libraries move into `_spice/lib/`; `tests/support.py` (`localized_project`) and about 17 test modules that build netlist paths.
- Docs: `docs/usage.md`, `docs/api.md`, README (CI paragraph on asset netlists).
- Users: existing projects must re-export (or move) their netlists into `_spice/`; scripts that relied on CSVs landing beside the config must pass `--output-dir`.
