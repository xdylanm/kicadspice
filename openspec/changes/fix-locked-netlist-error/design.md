## Context

`kicad._run_export` has kicad-cli write to a fresh temporary file (`mkstemp` in `_spice`, suffix `.kicadspice-tmp`) and then `os.replace`s it over the netlist. Any `OSError` there escapes as is; callers catch `OSError` alongside `NetlistExportError` and print `str(error)`, which for `os.replace` names both the temporary file and the target. `_export_patched` also writes temporary schematic copies (`write_text`) and a project copy (`shutil.copyfile`) beside the schematic, whose errors escape the same way. The #146 module `kicadspice.oserrors` already describes output-file `OSError`s (including a Windows `CreateFile` probe that tells a lock by another program from access denied).

## Goals / Non-Goals

**Goals:** one-line errors that name the netlist or folder for every write in `kicad.py`, reaching the CLI, web UI and MCP unchanged; keep the temp-file cleanup and the old netlist on failure.

**Non-Goals:** errors reading the schematic or project files (already `SheetPathError` for schematics; reading the `.kicad_pro` stays as it is); errors removing temporary files in the `finally` cleanup; retrying a locked replace.

## Decisions

- **Raise `NetlistExportError` with the described message.** Every caller (CLI `EXPORT_ERRORS`, web `export_project_netlist`, so MCP through the web API) already handles it as an export failure, so no caller changes. Alternative: `OutputError` — callers would need to catch a new class.
- **Netlist replace: `describe_output_error(error, target, example=None)`.** `os.replace` names the target as `filename2`, which #146's `_cause` already prefers, so the lock probe runs on the netlist. A new keyword `example` (default `"Excel"`) lets the netlist message say "open in another program; close it there and run again" without the CSV-specific example; CSV wording is unchanged.
- **`_spice` folder: `describe_output_error(error, folder, folder=True)`**, as for `--output-dir`.
- **Temporary files: a new `describe_temporary_error(error, folder, what)`** giving `Cannot write <what> in <folder>: <cause>.` with the cause worked out for the folder and the error's own file name ignored, so the temporary name never appears and a locked netlist is not probed when the failure was creating a new file. `what` is `the netlist <name>` for the temporary netlist and `a temporary copy of <name>` for schematic and project copies.
- **Project copy: read the project then write the copy**, instead of `shutil.copyfile`, so only the write is described as a write failure.
- Cleanup is unchanged: the `finally` blocks still remove the temporary netlist and `_remove_companions` removes partial copies (their names carry the export's token and `.kicadspice-tmp`).

## Risks / Trade-offs

- [`_cause` grows parameters] → kept private; public functions get keyword arguments with defaults, so #146 callers are unchanged.
- [The probe can't tell a lock in some cases] → falls back to "probably open in another program", as for CSVs.
