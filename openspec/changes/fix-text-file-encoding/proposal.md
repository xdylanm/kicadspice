## Why

On Windows, kicadspice reads and writes several text files without naming an encoding or line ending, so Python uses the ANSI code page (cp1252) and CRLF (issue #145). Every study fails with `UnicodeEncodeError` when `%TEMP%` contains a character such as `μ`; a UTF-8 config is silently garbled (`Sum µ Ω` reads as `Sum Âµ Î©`) and a config with a UTF-8 BOM is rejected; ngspice messages that echo UTF-8 paths are garbled; and configs saved by the UI get CRLF, so a project shared with Linux shows every line changed in git.

## What Changes

- Text files kicadspice reads are decoded as UTF-8: study configs (a UTF-8 BOM is accepted), ASCII raw files and the output captured from kicad-cli. ngspice logs and captured ngspice output are decoded line by line, UTF-8 first and the locale encoding otherwise, because ngspice echoes command-line paths in the ANSI code page. A config that is not UTF-8 is reported as a config error instead of being garbled.
- Text files kicadspice writes are UTF-8 with LF line endings on every platform: the test harness netlist, `.spiceinit`, the stimulus-preview netlist, the sweep sidecar JSON, configs saved by the UI, the launcher's server registry and the temporary schematic copies made for sub-sheet export.
- CSV files keep the csv module's `\r\n` row endings on every platform (already identical across platforms) and are written with an explicit UTF-8 encoding instead of the code page.
- Netlists loaded and saved through netlistmod are unchanged: netlistmod already reads and writes bytes, detecting and preserving the encoding.

## Capabilities

### New Capabilities
- `text-files`: the encoding and line endings of text files kicadspice reads and writes, and of text it captures from the tools it runs.

### Modified Capabilities
- `cli-node-voltage`: adds a requirement that configs are read as UTF-8, with or without a BOM, and that a non-UTF-8 config is a config-level error.
- `web-ui`: adds a requirement that configs saved by the UI are UTF-8 with LF line endings on every platform.

## Impact

- Code: `cli.py` (config read, harness write, CSV writers), `ngspice.py` (`.spiceinit`, log reads, captured output), `preview.py`, `rawfile.py`, `sweep.py`, `kicad.py` (captured output, schematic copies), `launcher.py` (registry write), `web/projects.py` (config save).
- No new dependencies. Configs written by Windows builds now use LF; existing CRLF configs are still read.
- Not covered: ngspice 47 on Windows takes its command-line arguments in the ANSI code page, so a netlist, raw or log path that is not representable there cannot be passed on the command line; that is separate from file contents and is left for a separate fix.
