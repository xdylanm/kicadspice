## Context

`kicad.export_netlist` runs kicad-cli through `_run_export`, directly on the schematic or on temporary patched copies for a sheet export (`_export_patched`). On a non-zero exit it raises `NetlistExportError` with the exit status and the tail of kicad-cli's output. Every caller (CLI, web server, MCP server) shows that text. KiCad 8 and later write `(generator_version "X.Y")` near the top of each `.kicad_sch`. `kicad_cli_info` already runs `kicad-cli version`.

## Goals / Non-Goals

**Goals:** name the version mismatch in the error that every caller already shows.

**Non-Goals:** checking versions before an export; enforcing a minimum KiCad version (a separate #95 item); telling a release candidate from a final release.

## Decisions

- **Check after a failure only.** A newer `generator_version` does not always mean kicad-cli can't read the file (a minor version may keep the format). Checking first could refuse exports that would work, and would add a `kicad-cli version` run (slow for a cold AppImage) to every export. Alternative considered: compare the file's format `version` number, but there is no mapping from kicad-cli versions to the newest format they read.
- **Which files:** the schematic files of the design being exported (the original files, not the temporary copies). For a sheet export or a sub-sheet file exported as the project, that is the root schematic and its sheet files; the newest `generator_version` among them is used. `schematic_files` already lists them.
- **Reading `generator_version`:** read the file's opening text and match `(generator_version "<X.Y>")` with a regular expression. This is a schematic file, not a netlist, so the netlistmod boundary does not apply. A missing or malformed value means "unknown".
- **kicad-cli's version:** run `kicad-cli version` with the same executable the export used and the existing version timeout, and keep major.minor of its first line. A failure or timeout means "unknown".
- **Comparison:** compare (major, minor) as integers. Only "schematic newer than kicad-cli" changes the message.
- **Message:** the new explanation goes first, followed by kicad-cli's exit status and output, e.g. `opa_ckts.kicad_sch was saved by KiCad 11.0, but kicad-cli is from KiCad 10.0 and can't read files from newer versions. Use kicad-cli from KiCad 11.0 or later (set KICAD_CLI to its path).` then the existing lines. It is still a `NetlistExportError`, so callers and HTTP statuses are unchanged.

## Risks / Trade-offs

- [A nightly kicad-cli reports a version like `10.99`] → it compares as older than 11.0, which is the right answer for a nightly before 11.0.
- [A failure unrelated to versions on a newer file] → the message suggests a version fix that may not be the cause; kicad-cli's own output stays in the message, so the real cause is still visible.
