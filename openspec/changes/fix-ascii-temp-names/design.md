## Context

`cli._prepare` writes the run's edited netlist copy as `<tmp>/<netlist name>` and, for a study with `sources`, a harness `<tmp>/<stem>.harness.cir` that `.include`s the copy. `ngspice.run_ngspice` puts the netlist path, and raw/log paths derived from it with `with_suffix`, on ngspice's command line. ngspice 47 on Windows reads `argv` in the ANSI code page, so a file name outside it (`μ` arrives best-fit as `µ`, CJK as `?`) cannot be opened. Its working folder is passed wide, and paths inside files are read as UTF-8, so those already work. Every analysis (op, tran, ac; sweeps via `simulate_*`/`run_operating_point`; web UI and MCP through the same functions) goes through `_prepare`. The stimulus preview names its netlist `preview.cir` already.

## Goals / Non-Goals

**Goals:** every file name on ngspice's command line is ASCII, for every analysis path.

**Non-Goals:** a non-code-page temporary directory (issue #150, deferred); renaming any user-visible file.

## Decisions

- **Fixed names, not a sanitized stem.** The copy is `kicadspice-netlist.cir` and the harness `kicadspice-harness.cir`; raw and log follow (`kicadspice-netlist.raw`/`.log` or `kicadspice-harness.raw`/`.log`). The `kicadspice-` prefix keeps a library's relative `.include` of a plain name such as `netlist.cir`, which ngspice looks for beside the simulated netlist first, from picking up the working copy. Each run has its own private temporary directory, so fixed names cannot clash, and nothing reads these names: errors are built from the log's contents and the description, outputs are named from the study. A sanitized stem (`opa___.cir`) would keep a hint of the project in the name but adds a rule for nothing and could still collide in odd cases (a netlist called `harness`).
- **Name the files in `_prepare`, not in `run_ngspice`.** `run_ngspice` keeps naming raw and log after the netlist it is given; the one place that names working files fixes them. `run_ngspice`'s docstring notes that the caller must give an ASCII file name.

## Risks / Trade-offs

- [The temporary directory's path still goes on the command line] → unchanged behaviour; tracked by #150, and its strict xfail test keeps failing.
- [Tests that asserted `<stem>.harness.cir`] → updated to the new names.
