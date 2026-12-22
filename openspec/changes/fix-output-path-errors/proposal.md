## Why

When kicadspice cannot create or write an output folder or file on Windows it ends with a raw Python error or a traceback, and a project path that is too long fails every study with "[WinError 267] The directory name is invalid" (issue #146). The user cannot tell which path is wrong or what to do about it.

## What Changes

- `kicadspice run` reports an output folder it cannot create (`--output-dir` on a drive that does not exist, a name Windows rejects such as `C:\out dir"`, a file in the way) as one line naming the folder and the likely cause, exits 1, and runs no study. No traceback.
- A study whose output file cannot be written (a CSV, or a sweep's Parquet, CSV or sidecar file) fails with one line naming the file and the likely cause; on Windows a file that is open in another program (as Excel locks it) is reported as such, with a hint to close it. The other studies still run. No traceback.
- When ngspice cannot be started on Windows because its working folder (the project's `_spice` folder) is longer than Windows allows for a working folder, the study error says the project path is too long for ngspice on Windows, gives the length and the limit, and says to move the project to a shorter path. This message reaches the CLI, the web UI and MCP unchanged, as the study's error.
- The MCP server's "data file could not be saved" note uses the same description of the cause.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `cli-node-voltage`: adds requirements for clear output folder/file errors from `kicadspice run`, and for a clear error when the ngspice working folder is too long on Windows (applies to every study run, CLI and web UI).
- `mcp-server`: adds a requirement that a data file that cannot be saved is reported with its path and likely cause.

## Impact

- `src/kicadspice/cli.py` (`report_run` folder creation, CSV writers), `src/kicadspice/sweep.py` (`run_sweep_study` file writes), `src/kicadspice/ngspice.py` (`run_ngspice` start failure), `src/kicadspice/mcp_server.py` (data file notes).
- A new small module for describing output-path `OSError`s, shared by the above.
- Tests in `tests/test_cli.py`, `tests/test_ngspice.py`, `tests/test_sweep.py`, `tests/test_mcp*.py`.
- No change to output names, locations, exit codes for successful runs, or `.include` resolution.
