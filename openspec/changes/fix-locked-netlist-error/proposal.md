## Why

When the netlist in `_spice` is open without sharing in another program, `kicadspice run --export-netlist` (and `export-netlist`, the web UI's Export and the MCP `export_netlist` tool) fails with the raw OS error, which names kicadspice's hidden temporary file instead of the netlist (issue #154):

```
Netlist export failed, so no study was run: [WinError 5] Access is denied: '…\_spice\.opa_ckts.Active_Rectifier.cir.ceapkww4.kicadspice-tmp' -> '…\_spice\opa_ckts.Active_Rectifier.cir'
```

The fix for #146 gives one-line descriptions for other output files; the netlist export should give the same.

## What Changes

- When the export cannot write the netlist (the final rename of the temporary file over the netlist), the error is one line that names the netlist, not the temporary file, and gives the likely cause as #146 does for output files: open in another program (with a hint to close it there and run again; no "such as Excel" example, which is for CSV files), permission denied, read-only, a folder in its place, a path that is too long, and so on.
- When the `_spice` folder cannot be created, the error names the folder and the cause, as for an output folder.
- When a temporary file cannot be created (the netlist's temporary file in `_spice`, or a sheet export's temporary schematic and project copies beside the schematic), the error names the netlist or the copied file and the folder, with the cause, and not the temporary name.
- These are export failures like any other: `export-netlist` prints the line and exits 1, `run --export-netlist` prints it after "Netlist export failed, so no study was run:" and runs nothing, the web UI's export endpoint returns it as the error, and the MCP tool fails with it.
- Temporary files are still removed on every failure, and the previous netlist is left unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `netlist-export`: adds a requirement that a netlist export that cannot write its files reports one line naming the netlist (or folder) and the likely cause, never a temporary file's name.

## Impact

- `src/kicadspice/kicad.py` (`_run_export`, `_export_patched`): describe `OSError`s from creating `_spice`, the temporary netlist, the schematic and project copies, and the final replace, raised as `NetlistExportError`.
- `src/kicadspice/oserrors.py`: an option to leave out the Excel example, and a description for a file created under kicadspice's own name in a folder.
- Tests in `tests/test_kicad.py` and `tests/test_oserrors.py`, including a Windows-only test with a real lock.
- No change to exit codes, the endpoints' error status, netlist names or locations.
