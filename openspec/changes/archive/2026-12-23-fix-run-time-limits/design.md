## Context

`processes.run_briefly`, added for the version checks (#162), writes a program's output to temporary files and kills its whole tree on a timeout. `run_ngspice` and `_run_export` still use `subprocess.run(capture_output=True, timeout=...)`.

## Goals / Non-Goals

**Goals:** one way to run ngspice and kicad-cli, whose time limit holds for wrapper scripts; Ctrl+C and other ways of stopping kicadspice no worse than before; ordinary runs no slower.

**Non-Goals:** new or configurable limits, cancelling a sweep in the middle of a point, the other subprocess calls (`launcher.py`, the KiCad plugin).

## Decisions

1. **`run_briefly` becomes `run_program`,** with `cwd`, `env` and `writes`, and both functions use it.
2. **On POSIX the program stays in kicadspice's process group,** instead of a session of its own. A session of its own makes the tree easy to kill, but Ctrl+C and a closing terminal then no longer reach ngspice. That is harmless for a version check, but `run --jobs 4` and `serve` wait for runs in worker threads, which Ctrl+C doesn't interrupt: they would hang for up to 300 s, and a closed terminal would leave ngspice running. The tree is found from the parent process ids instead (`/proc`, or `ps` where there is none), as `taskkill /T` does on Windows. The programs found are suspended, and the search repeated until it finds no new ones, before any is killed, so one started meanwhile doesn't escape. Like `taskkill`, this misses a program whose parent has already exited. After Ctrl+C that can be the wrapper script itself, ended by the same signal: then ngspice is stopped by that signal, or not at all if it ignores it, as before this change.
3. **Waiting is neither slow nor deaf to Ctrl+C.** `Popen.wait(timeout)` is wrong on both platforms. On Windows it can't be interrupted, so Ctrl+C would take effect only when ngspice ends; `subprocess.run` with pipes doesn't have this problem. Waiting in slices of 0.2 s solves it, and still returns as soon as the program ends. On POSIX it polls, up to 50 ms apart, which adds up to about 30 ms to a 30 to 60 ms run and is noticeable in a large sweep. On Linux a `pidfd` is waited for instead; where there is none (macOS, old kernels), polling remains.
4. **After a kill, `run_program` waits up to 5 s for the files in `writes` to be released.** On Windows a killed program can hold its files a moment longer, and deleting them then fails. A file is free when it can be renamed to itself. Should one stay locked anyway, the cleanup leaves it behind rather than hide the timeout error. For an export, `writes` holds its temporary netlist and, for a sheet, the temporary schematic copies.
5. **`TemporaryOutputError`, an `OSError`, for the output's temporary files.** Callers that treat every `OSError` alike (the version checks) are unaffected; the two that say "could not be started" catch it first and report its own message.
6. **Standard input is empty.** Neither program reads it in batch use, and in `kicadspice mcp` the inherited one carries the MCP protocol.

## Risks / Trade-offs

- [A wrapper that starts ngspice in the background and exits used to be waited for through the pipes, and is not any more] → such a wrapper gave no exit status either; wrappers must wait for the program, as the documented one does.
- [An export now needs a usable temporary folder] → a study run already did; the error names the problem.
