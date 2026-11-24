## Why

Running a study whose netlist pulls in a library by a relative path (e.g. `.include "jellybean.lib"` beside the `.cir`) fails with `Could not find include file jellybean.lib`. kicadspice runs ngspice on an edited copy in a private temp directory, and ngspice resolves relative paths from there. The error doesn't say where ngspice looked or how to fix it. Reported in [#32](https://github.com/xdylanm/kicadspice/issues/32).

Source: https://github.com/xdylanm/kicadspice/issues/32

## What Changes

- Op and tran studies, from `kicadspice run` and the web UI, resolve relative `.include` / `.lib` paths against the directory of the original netlist, with or without harness sources. Absolute paths keep working.
- Run files (edited netlist, harness, raw, log, private `.spiceinit`) stay in the private run directory. Nothing is written into the project directory, and a project `.spiceinit` is still ignored.
- When ngspice can't find an include or library file, the study's error names each missing file and the directory relative paths were resolved against. It also says how to fix it: put the file beside the netlist, or use an absolute path or KiCad project variable in the symbol's `Sim.Library` field and re-export the netlist. The simulator's own output is still included.
- The stimulus preview has no user netlist and is unchanged.

## Capabilities

### New Capabilities

_None._

### Modified Capabilities

- `cli-node-voltage`: new requirement saying relative library paths resolve against the netlist's directory, and that a missing library is reported by name with a fix hint.

## Impact

- `src/kicadspice/ngspice.py`: `run_ngspice` takes an optional working directory for path resolution and recognizes missing-include failures in the log.
- `src/kicadspice/cli.py`: op and tran runs pass the original netlist's directory.
- Tests: new integration tests that run a netlist with an unmodified relative include, plus a test for the missing-library message. `tests/support.py`'s include rewriting stays in place for the shared jellybean fixtures.
- Docs: `docs/usage.md` gets a note on library paths and the error; `docs/api.md` documents the new `run_ngspice` parameter if that function is documented there.
- No new dependencies. netlistmod is unchanged, and no netlist text is parsed outside it.
