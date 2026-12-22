## Why

With several KiCad versions installed, kicadspice uses `KICAD_CLI` if set, else the first `kicad-cli` on PATH, even when that kicad-cli is too old for the project (issue #155). Opening a KiCad 10.0 project from the KiCad 10.0 plugin, with KiCad 9.0's `bin` on PATH, fails at Export netlist with "saved by KiCad 10.0, but kicad-cli is from KiCad 9.0". One web-UI server can also serve several projects saved by different KiCad versions, so a single kicad-cli chosen at server start is not enough.

## What Changes

- kicad-cli is chosen for each export from the schematic being exported: an explicitly set `KICAD_CLI` still always wins; otherwise kicadspice tries, in order, the kicad-cli named by the KiCad plugin (`KICADSPICE_KICAD_CLI`), the one on PATH, and the kicad-cli of KiCad's standard install folders (Windows: `%ProgramFiles%\KiCad\<ver>\bin`, `%LOCALAPPDATA%\Programs\KiCad\<ver>\bin`; macOS: `/Applications/KiCad*/KiCad.app`), and uses the first one new enough to read the schematic's saved version.
- When no candidate is new enough, the export runs as before with the first one found, and the existing version-mismatch error also lists the other installs that were checked.
- When kicad-cli is neither set, given by the plugin, nor on PATH, a standard install is used, so a user with KiCad installed but not on PATH can export. The "not found" message says where kicadspice looked.
- `kicad-cli version` results are cached per executable (path, modification time and size) for the life of the process.
- The KiCad plugin asks the running KiCad for its own kicad-cli (`get_kicad_binary_path("kicad-cli")`), passes it to `kicadspice ui` in `KICADSPICE_KICAD_CLI`, and records it in its log.
- The rule "a successful export runs no version check" now holds only when `KICAD_CLI` is set (or the schematic's version is unknown); choosing among candidates needs their versions.

## Capabilities

### New Capabilities

### Modified Capabilities
- `netlist-export`: "Locating kicad-cli" gains the per-schematic choice, plugin hint, standard install folders and version cache; "Export of a schematic saved by a newer KiCad" lists the installs checked and narrows the no-version-check rule.
- `kicad-plugin`: the plugin passes KiCad's own kicad-cli to the launcher and logs it ("Report failures to the user" log contents; new requirement "Pass KiCad's kicad-cli to kicadspice").

## Impact

- `src/kicadspice/kicad.py`: `find_kicad_cli(schematic=None)`, candidate listing, version cache, mismatch note, `NOT_FOUND`.
- `kicad_plugin/plugin.py`: ask kipy for the kicad-cli path, pass it in the launcher environment, log it.
- Tests: `tests/conftest.py` (autouse fixture hiding standard installs and the plugin variable), `tests/test_kicad_cli_choice.py` (new), `tests/test_kicad_plugin.py`.
- Docs: `docs/usage.md`, `kicad_plugin/README.md`.
- A server already running for a root keeps the environment it started with; the per-schematic search covers projects of other versions regardless.
