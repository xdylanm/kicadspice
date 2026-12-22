## 1. Describe output path errors

- [x] 1.1 Add `src/kicadspice/oserrors.py` with `OutputError(RuntimeError)` and `describe_output_error(error, path, folder=False)` covering a missing drive or parent, a path too long, a file in the way (the first non-folder among the path and its parents), a folder where a file goes, an invalid Windows name (winerror 123 or EINVAL without winerror; with the trailing-backslash hint), a locked file (Windows write probe to tell a lock from access denied), a read-only file, other permission errors and a fallback
- [x] 1.2 Unit tests for each cause in `tests/test_oserrors.py` (platform-independent, constructing the errors; the lock probe by monkeypatching the Windows flag and the probe)

## 2. kicadspice run

- [x] 2.1 `report_run`: catch `OSError` from creating the output directory, print the described error, return 1 before running any study
- [x] 2.2 CSV writers raise `OutputError` with the described error, so `run_study` reports it as the study's error and the other studies run
- [x] 2.3 `run_sweep_study`: describe `OSError` opening, writing rows to and closing the CSV and Parquet files and writing the sidecar, returning a study error result
- [x] 2.4 Tests (in `tests/test_oserrors.py`): output dir below a regular file (exit 1, one line, no traceback); a CSV that cannot be written (a folder in its place) fails only its study; a Windows-only test with a real lock; a sweep whose Parquet cannot be opened, or fails on a row write or on close

## 3. ngspice working folder

- [x] 3.1 `run_ngspice`: when starting ngspice raises `OSError` on Windows and the working folder is longer than 258 characters, raise the too-long-path message (folder, length, limit, move the project)
- [x] 3.2 Tests (in `tests/test_oserrors.py`) by monkeypatching `subprocess.run` and the Windows flag; a short folder keeps the existing message

## 4. MCP

- [x] 4.1 `finish_single`/`follow_sweep`: use the described error in the "could not be saved" note for an `OSError`
- [x] 4.2 Test that a data file that cannot be saved gives a note naming the file and cause

## 5. Docs and checks

- [x] 5.1 Note the long-path limit in docs/usage.md (Windows troubleshooting)
- [x] 5.2 Full test suite, KiCad 10.0 tests, manual reproduction of the four cases before/after, `openspec validate fix-output-path-errors --strict`
