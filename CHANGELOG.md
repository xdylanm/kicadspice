# Changelog

All notable changes to spiceanalyst (called kicadspice in 0.1.0) are listed here, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [0.2.0] - Unreleased

The project is now called **spiceanalyst**; it was kicadspice. Nothing else changes: the config format, the `_spice/` folder and the simulation results are the same.

### Changed
- **Breaking:** the package, the import package and the command are `spiceanalyst`. There is no `kicadspice` command any more.
- **Breaking:** the environment variables are `SPICEANALYST_EXE`, `SPICEANALYST_KICAD_CLI` and `SPICEANALYST_CACHE_DIR`. The `KICADSPICE_*` ones are not read.
- **Breaking:** the HTTP API's own headers start with `X-Spiceanalyst-`.
- The cache folder, the KiCad plugin, the MCP server and the config schema's URL use the new name.

### Upgrading from kicadspice 0.1.0
1. Stop its servers, while it is still installed: `kicadspice ui --stop --all`.
2. Replace the package: `uv tool uninstall kicadspice`, then `uv tool install spiceanalyst` (or the same with pipx or pip).
3. In KiCad's plugins folder, delete the old plugin's folder and copy in the new `kicad_plugin/`.
4. Rename any `KICADSPICE_*` environment variables you set.
5. Register the MCP server again: `claude mcp remove kicadspice`, then `claude mcp add spiceanalyst -- spiceanalyst mcp /path/to/project`.
6. If a config has a `$schema` line, change it to the new URL (below) so that your editor finds the schema. The config runs either way.

```
https://raw.githubusercontent.com/xdylanm/spiceanalyst/main/src/spiceanalyst/schemas/config-v1.schema.json
```

Panel sizes and plot layouts saved in the browser are not carried over.

## [0.1.0] - 2026-12-23

The first release.

### Studies and the command line
- Describe simulations as studies (`op`, `tran` and `ac`) in a JSON config file and run them with ngspice using `kicadspice run`, with text or JSON results.
- Sweep a study over parameter values and record the results as one parameterized dataset.
- Probe the currents through circuit elements alongside node voltages.
- Set a project-wide ngspice compatibility mode and solver options once in the config.
- Wrap a circuit module in a generated test harness that applies stimulus the schematic doesn't contain.
- Version the config format (`format_version`, currently 1; a newer format is refused with a message to update kicadspice) and publish a JSON Schema for it, printed by `kicadspice schema` and referenced by a config's `$schema`, so editors can check and complete configs.
- Refuse config keys kicadspice does not know, with a suggestion for a misspelled one, instead of ignoring them.
- Warn when ngspice is older than 47, the minimum version; the study still runs.
- Stop a simulation that runs longer than 300 s and report it, also when ngspice is started by a wrapper script.
- Read text files as UTF-8, and write redirected output as UTF-8, on every platform.

### Netlist export
- Refresh a project's SPICE netlist from its KiCad schematic with `kicad-cli` (KiCad 9, 10 and 11), and report when the netlist is older than the schematic. An export with an older `kicad-cli` than 9.0 fails with a clear error. An export that takes longer than 60 s is stopped and reported, also when `kicad-cli` is started by a wrapper script.

### Web UI
- `kicadspice serve` serves a local browser UI to create and edit studies, run them, read probed values, and plot, measure and export waveforms.
- `kicadspice ui` opens the UI for a KiCad project, starting a background server when needed.

### KiCad plugin
- A toolbar button in KiCad's PCB editor (KiCad 9, 10 and 11) opens the UI for the open project. On KiCad 11 it can also be added to the schematic editor by editing the plugin's `plugin.json`.

### MCP server
- `kicadspice mcp` lets an AI agent read projects and netlists, change studies, export netlists, run studies and inspect results, and drive what the web UI shows.

### Packaging
- Distributed under the MIT license with the license texts of the vendored Vue, uPlot and Material Symbols files.
- Releases are published from a version tag by a workflow, as exactly the files the distribution check passed, with a rehearsal on TestPyPI.

### Fixed
- The stimulus preview defines the study's `.param` values a stimulus or DC uses (such as `SIN({offset} 1 1k)`) instead of failing with "Undefined parameter", and names a parameter defined nowhere in plain words (#135).
