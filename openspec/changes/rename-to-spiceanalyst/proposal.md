## Why

The project is widening beyond what "kicadspice" says: more SPICE engines are planned (issue 75), and KiCad will be the primary netlist source but not the only one. 0.1.0 reached PyPI on 2026-12-23, so renaming now affects very few installs and configs; every later release makes it more expensive.

## What Changes

- **BREAKING**: the project becomes `spiceanalyst`: the PyPI package, the import package, the `spiceanalyst` command, and the GitHub repository (`xdylanm/spiceanalyst`).
- **BREAKING**: every other identifier follows: the environment variables (`SPICEANALYST_EXE`, `SPICEANALYST_KICAD_CLI`, `SPICEANALYST_CACHE_DIR`), the cache folder, the HTTP headers, the browser storage keys, the MCP server name, the KiCad plugin's identifier, button and icons, and the temporary and generated file names.
- No aliases for the old command, variables or import package.
- The config schema is published only at its URL under the new name; the old URL gets no special handling. A config that carries it still loads and runs, and keeps the line until the user changes it.
- A last `kicadspice` release, 0.1.1, holds only a `kicadspice` command that says the project was renamed and how to switch.
- The rename ships by itself as `spiceanalyst` 0.2.0, with an upgrade note in the changelog and usage guide.

Unchanged: the config format (still format 1), the `_spice/` folder, the HTTP routes, the MCP tool names, the `kicad_plugin/` folder, `KICAD_CLI`, and all simulation behavior.

**Not in this change:** other SPICE engines, netlists from other sources, and the design principles that go with them. The project's description keeps naming KiCad and ngspice, because they are what it supports today.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `packaging`: the name used for the package, command and identifiers; the final release under the old name; the version example.

The other specs change only in the name they use. They are updated in place (see design.md, decision 5).

## Impact

- **Code:** `src/kicadspice/` moves to `src/spiceanalyst/`; imports, the web UI, `kicad_plugin/`, `scripts/`, tests, workflows and issue templates follow. About 112 files, almost all mechanical.
- **Users of 0.1.0:** install the new package, replace the KiCad plugin folder, re-register the MCP server, rename any `KICADSPICE_*` variables, and update the `$schema` line in their configs. Saved browser layouts start fresh.
- **Outside the repository (maintainer):** rename the GitHub repository, add the trusted publisher on TestPyPI (PyPI's is ready), and upload the final `kicadspice` release.
