## Context

`cli._prepare` loads the netlist with netlistmod, applies the study's edits, and saves the copy into a private run directory. That directory is a `TemporaryDirectory` for CLI op/tran runs and the run's work dir in the web UI, which goes through `simulate_transient` from `web/projects.py`. When the study has sources, `_prepare` also writes a harness that `.include`s the copy by absolute path. `ngspice.run_ngspice` writes a private `.spiceinit` beside the netlist it is given and runs ngspice with `cwd` set to that netlist's directory, so a relative `.include` in the copy is looked up in the temp directory.

netlistmod keeps `.include` / `.lib` statements opaque (`OpaqueStatement.raw`) and exposes no path field.

## Goals / Non-Goals

**Goals:**
- Relative `.include` / `.lib` paths resolve against the original netlist's directory for op and tran runs, with and without sources.
- A clear, actionable error when an include file can't be found.
- Keep the current isolation: run files stay private, and a project `.spiceinit` is still ignored.

**Non-Goals:**
- Resolving KiCad variables such as `${KIPRJMOD}` inside the netlist. KiCad expands them on export.
- Copying libraries into the run directory, or validating include paths before the run.
- Changing the stimulus preview, which builds its own netlist with no includes.

## Decisions

1. **Run ngspice with `cwd` set to the original netlist's directory.** Add a keyword-only parameter `search_dir: Path | None = None` to `run_ngspice`. When it is given, the subprocess runs with `cwd=search_dir`; otherwise it keeps today's `cwd=netlist.parent`. The netlist argument, `-r` and `-o` stay absolute paths in the run directory, and the private `.spiceinit` is still written beside the run netlist. ngspice tries a relative include first next to the including file (the temp copy) and then in the working directory, so the original folder is searched. It looks for `.spiceinit` in the netlist's own directory first and reads only one, so a project `.spiceinit` is still ignored. Both behaviors were checked by hand on ngspice 47. `run_operating_point` and `simulate_transient` pass `netlist_path.parent.resolve()`.
   - *Rejected: `set sourcepath` in the private `.spiceinit`.* Tested on ngspice 47: it does not apply to `.include`.
   - *Rejected: rewriting relative paths to absolute in the copy.* This needs the path out of the opaque statement text, which means parsing netlist text outside netlistmod. It would also miss relative includes nested inside included files that refer back to the project folder.
   - *Rejected: copying libraries into the run directory.* Same parsing problem, and nested includes make it worse.

2. **Missing-file message from the simulator log.** After a failed run, `run_ngspice` scans ngspice's log and output for `Could not find include file <name>`, collecting the distinct names in order. This reads simulator output, not netlist text. If any are found, the `RuntimeError` message reads:
   `ngspice could not find the library file(s): jellybean.lib. Relative .include/.lib paths are resolved against <search_dir>. Put the file(s) there, or reference them by an absolute path or a KiCad project variable (e.g. ${KIPRJMOD}) in the symbol's Sim.Library field and re-export the netlist.`
   The existing `Simulator output:` tail follows. With no `search_dir`, the directory named is the netlist's own. Matching ignores case. Only names ngspice reports are listed; ngspice stops at the first fatal include, so usually only one name appears.

3. **Tests use a small dedicated fixture.** A new `tests/assets/relative_include/` holds a tiny resistor netlist with `.include "local.lib"` defining a subcircuit or model, the library beside it, and one under `models/` for the subdirectory scenario. It does not need openjellybean, so it always runs when ngspice is present. The fixture is copied to `tmp_path` and run unmodified with op, tran and harness sources. The test then checks the folder's file list is unchanged. A missing-library variant checks the message. The existing `test_simulator_settings` project-`.spiceinit` test keeps guarding isolation; it must still pass.

## Risks / Trade-offs

- [ngspice writes cwd-relative files during a run (e.g. a user `.control` block with `write foo.raw`)] → such files would now land in the project folder instead of the temp directory. kicadspice-generated runs write nothing to cwd, and a user `.control` block writing relative files is already doing that on purpose. This is documented as a note.
- [The log message wording changes in a future ngspice] → in that case only the hint disappears; the plain simulator failure with its output is still reported.
