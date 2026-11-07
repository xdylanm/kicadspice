## Context

`run_study` currently loads the DUT netlist with netlistmod, applies `parameters`, adds the analysis directive, saves a copy to a temp dir, and runs ngspice with `-r` raw output (`src/kicadspice/cli.py`, `ngspice.py`). netlistmod forbids topology changes, so a source cannot be added to that copy. `clk_pulse.cir` includes `~/Source/openjellybean/jellybean.lib` by absolute path; `.env` holds `OPENJELLYBEAN_LIB` for that library. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:**
- Declarative harness sources per study, rendered into a generated wrapper netlist.
- DUT stays authoritative; its topology and the user's file are never modified.
- External libraries stay where they are.

**Non-Goals:**
- Source types other than `V` (no `I`, no behavioral sources), and no AC stimulus.
- Subcircuit-level or multi-DUT harnesses; loads/probes components in the harness.
- Any `.env` loading, environment-variable expansion, or library-path resolution.
- Extending netlistmod.

## Decisions

**1. Harness wraps the (edited) DUT copy via `.include`.** The existing edit pipeline (parameters applied, saved to the temp dir) is kept; the harness netlist is a second file in the same temp dir that includes that copy by absolute path, then the sources, then the analysis directive. Alternative: include the user's original file and apply parameters in the harness — rejected, since parameters are netlistmod edits, not directives. The analysis directive moves from the DUT copy to the harness when sources exist; without sources the current path is untouched (minimal regression risk).

**2. kicadspice authors the harness file; netlistmod is not involved in building it.** netlistmod's remit is editing existing netlists, so it is not extended for this. The harness is a short generated text file (title, `.include` of the DUT copy, source lines, analysis directive, run/output statements as needed) written by kicadspice. This is emitting text, not parsing a netlist, so it respects "no module parses a netlist". netlistmod is still used for everything on the DUT: loading, `parameters` edits, saving the copy, and reading `nets` for validation. Alternative: build via netlistmod `from_text`/`add_include` — rejected by project constitution.

**3. Harness rendering is a small pure module (`harness.py`).** `render_source(source) -> str` maps config to a SPICE element line (`V<name> <n+> <n-> DC <dc> SIN(vo va f [td theta phase])` / `PULSE(...)`), with parameter order fixed per type. Pure functions make unit testing trivial without ngspice. The sketch's key names (`vo`,`va`,`f`) are kept as the config vocabulary.

**4. Net validation via netlistmod.** Check each source net against `Netlist.nets` of the DUT copy (treating `GND`/`0` as ground). Failure is a per-study error (it depends on the netlist, like probes), not a config-level failure.

**5. Libraries are untouched and referenced as written.** The harness only includes the DUT copy; the copy retains the original `.include` lines, so the library is read from its original path and never copied. ngspice does not expand `$OPENJELLYBEAN_LIB`, and kicadspice does not either: any substitution (e.g. rewriting the fixture's include from `.env`) belongs to the test runner and is outside this feature. `clk_pulse.cir` keeps its hardcoded path for now. `.env` is added to `.gitignore`; kicadspice does not load it. Relative includes in the DUT must still resolve from the temp dir (see Risks).

**6. Fixtures.** Commit `tests/assets/clk_pulse` (excluding KiCad lock/backup files, already gitignored). `example_harness.cir` is deleted only after the integration test confirms generation works.

## Risks / Trade-offs

- [Relative `.include` in the DUT breaks when the copy moves to the temp dir] → verify with a fixture; resolve relative includes against the original netlist directory through netlistmod.
- [Library not present on the machine/CI] → integration test skips with a clear reason when the included library file doesn't exist.
- [`clk_pulse` DUT carries commented sample `.tran`/`.control`] → harmless as comments; no special handling.
- [Single source type limits early use] → config shape leaves room (`type`) for later types.

