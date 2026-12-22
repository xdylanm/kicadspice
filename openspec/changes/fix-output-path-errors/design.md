## Context

Output files are written in three places: `kicadspice run` creates the output directory (`cli.report_run`) and writes per-probe CSVs (`cli._write_tran_csv`, `cli._write_ac_csv`); sweeps write Parquet, CSV and a sidecar (`sweep.run_sweep_study`); the MCP server downloads run and sweep data into `_spice/data/` (`mcp_server.ServerLink.download`, notes in `finish_single`/`follow_sweep`). The web UI writes only to its private scratch folder, so its user-facing path failure is the ngspice start failure. None of the CLI paths catch `OSError`, so they end in a traceback; `run_ngspice` reports any start failure as "ngspice could not be started: <error>".

Observed on Windows 11 (Python 3.14):
- `Path("Q:/x").mkdir(parents=True)` → `FileNotFoundError` (winerror 3, filename `Q:\`).
- `Path('C:\\out dir"').mkdir()` → `OSError` errno 22, winerror 123.
- mkdir below a regular file → `FileExistsError` (winerror 183, filename = the file).
- `open(path, "w")` on a file locked with no sharing → `PermissionError` errno 13, `winerror` None (same as a read-only file); pyarrow gives `PermissionError` with winerror 32 and no filename.
- `os.replace(tmp, target)` onto a locked target → `PermissionError` with `filename2` = target.
- `subprocess.run(..., cwd=p)` fails with `NotADirectoryError` (winerror 267) once `len(p) > 258`, even with long paths enabled.

## Goals / Non-Goals

**Goals:** one line naming the path and the likely cause, no traceback, for the four cases in #146, in the CLI, web UI and MCP; regression tests that run on every platform where possible.

**Non-Goals:** fixing stdout/stderr encoding (#144) or text file encodings (#145); changing where output goes; making long project paths work.

## Decisions

1. **One describer, `kicadspice.oserrors.describe_output_error(error, path, folder=False)`.** It returns the full one-line message: `Cannot create the output folder <path>: <cause>.` or `Cannot write <path>: <cause>.` Every output site calls it, so the wording is the same in the CLI, sweeps and MCP. The cause is chosen by error type, `winerror` and a look at the file: missing drive or parent (`FileNotFoundError`, naming the failing component), a file in the way (`FileExistsError`/`NotADirectoryError` on a folder), an invalid Windows name (winerror 123, with the trailing-backslash-before-quote hint when the name has a `"`), a lock (winerror 32/33, or on Windows a `PermissionError` on an existing file that is not read-only), read-only, other permission denied, else the OS's `strerror`. Alternative: map errors at each site — rejected, it repeats the logic.

2. **Write errors become `OutputError(RuntimeError)`.** The CSV writers raise it, so `run_study`'s existing `STUDY_ERRORS` handling turns it into that study's error and the other studies still run. `run_sweep_study` opens its CSV and Parquet writer and writes its sidecar with the same conversion and returns a study error result. The folder error in `report_run` is printed and returns 1 before any study runs, like a config error.

3. **Long working folder: a clear message, not a workaround.** `run_ngspice` keeps the netlist's `_spice` folder as ngspice's working folder (relative `.include` resolution depends on it). When starting ngspice raises `OSError` on Windows and the working folder is longer than 258 characters, the error says the project path is too long for ngspice on Windows, with the folder, its length and the limit, and to move the project to a shorter path. Reacting to the failure rather than refusing up front keeps working any system where the limit does not apply. Alternatives: the folder's 8.3 short name (not available on every volume, e.g. when 8.3 names are disabled) or rewriting relative includes (would mean parsing the netlist outside netlistmod) — both rejected as not simple and safe.

## Risks / Trade-offs

- [A `PermissionError` on an existing, writable-looking file can also be an ACL denial, not a lock] → the message says "probably open in another program" and still names the file.
- [The 258-character limit is a Windows constant that could change] → the check only runs after the start has already failed, so it cannot block a run that would work.
