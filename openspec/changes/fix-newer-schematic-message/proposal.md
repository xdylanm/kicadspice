## Why

Exporting a project saved by a newer KiCad with an older `kicad-cli` fails with only kicad-cli's own words, which don't mention versions ([#137](https://github.com/xdylanm/kicadspice/issues/137)). For example, the KiCad 11.0 `opa_ckts` project exported with KiCad 10.0's kicad-cli reports `kicad-cli could not export the netlist of opa_ckts.kicad_sch (exit status 3). Failed to load schematic`. People who keep several KiCad versions, or switch `KICAD_CLI`, can't tell the cause from that. The 0.1.0 release plan (#95, "File format" in the KiCad version matrix) asks for a clear message in this case.

Source: https://github.com/xdylanm/kicadspice/issues/137

## What Changes

- When an export fails, kicadspice compares the KiCad version that saved the schematic files with the kicad-cli version. When a file was saved by a newer KiCad, the error says so, names both versions and says how to fix it: use kicad-cli from that KiCad version or later, set with `KICAD_CLI`. kicad-cli's exit status and output stay in the message.
- The check runs only after a failed export, so a newer file that the older kicad-cli can still read exports as before, and a successful export costs nothing extra.
- This applies everywhere netlists are exported: `kicadspice export-netlist`, `kicadspice run` when it exports, the web UI's Export netlist button and the MCP `export_netlist` tool, for a whole design and for a sheet.
- When the versions can't be read (an older file without `generator_version`, or `kicad-cli version` fails), the message stays as it is today.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `netlist-export`: a new requirement, "Export of a schematic saved by a newer KiCad": a failed export of a schematic saved by a newer KiCad than kicad-cli names both versions and the fix.

## Impact

- `src/kicadspice/kicad.py`: the export's failure path, a reader for a schematic's `generator_version`, and the kicad-cli version.
- Tests: unit tests with a fake kicad-cli, and a real-kicad-cli test that exports each newer saved `opa_ckts` project with each older installed kicad-cli.
- `docs/usage.md`: a short note on the message in the netlist export section.
- No new dependencies. The web UI and MCP server show the export's error text as before, so they need no change.
