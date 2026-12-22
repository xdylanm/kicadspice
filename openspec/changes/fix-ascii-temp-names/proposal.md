## Why

On Windows every study fails ("ngspice could not complete the … analysis") when the project's schematic name holds a character outside the system's ANSI code page, such as `opa μ é.kicad_sch` or `放大器 #1.kicad_sch` (issue #153). kicadspice names its temporary netlist, harness, raw file and log after the netlist, puts those paths on ngspice's command line, and ngspice on Windows reads its command line in the ANSI code page, so it cannot open them. Netlist export works, and folder names outside the code page already work, so only the file names are at fault.

## What Changes

- The files kicadspice writes in a run's private temporary directory and names on ngspice's command line (the edited netlist copy, the harness netlist, the raw file and the log) get fixed ASCII names (`kicadspice-netlist.cir`, `kicadspice-harness.cir`, and `.raw`/`.log` beside the netlist simulated) whatever the project's netlist is called. This applies to op, tran and ac studies, sweeps, and runs from the CLI, the web UI and MCP. The stimulus preview already uses an ASCII name (`preview.cir`).
- Unchanged: the user-visible netlist `_spice/<name>.cir` and every output file keep their names; relative `.include`/`.lib` paths still resolve against the netlist's folder; error messages and log tails are as before.
- Not in scope: a temporary directory (`%TEMP%`) whose path is outside the code page (issue #150, deferred).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `text-files`: adds a requirement that the file names kicadspice passes to the simulator are ASCII, so a study runs whatever characters the project's file names hold.

## Impact

- `src/kicadspice/cli.py` (`_prepare`: names of the netlist copy and the harness).
- `src/kicadspice/ngspice.py` (docstring only: callers name the netlist; raw and log follow it).
- Tests: `tests/test_harness.py` and `tests/test_simulator_settings.py` assert the old `<stem>.harness.cir` name and are updated; new tests in `tests/test_text_files.py` (the command line ngspice gets is ASCII, any platform) and `tests/test_workflows.py` (a KiCad project named with `μ` and CJK characters runs op, tran and ac end to end).
