## Why

A study run or netlist export can run past its time limit, and never returns if the program never exits, when `NGSPICE_EXE` or `KICAD_CLI` is a wrapper script (#166). At the limit only the wrapper is killed; kicadspice then waits without limit for the output pipes that the wrapped program still holds, and that program keeps running.

## What Changes

- At the time limit (300 s for an ngspice run, 60 s for an export), the program is stopped together with the programs it started, and the existing "timed out" error is reported promptly.
- A file that the stopped program still holds for a moment on Windows does not replace that error with a "permission denied" one.
- When the temporary files for a program's output can't be created, the error says so rather than that the program could not be started.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `netlist-export`: the export's time limit covers the programs kicad-cli starts.
- `cli-node-voltage`: adds the time limit of an ngspice run, which no spec stated.

## Impact

- `src/kicadspice/processes.py` (`run_briefly` becomes `run_program`, used for every ngspice and kicad-cli run), `ngspice.py`, `kicad.py`, `cli.py`, `sweep.py`.
- ngspice and kicad-cli no longer inherit kicadspice's standard input.
- `CHANGELOG.md`.
