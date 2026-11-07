## Context

See proposal.md - Why. `src/kicadspice/cli.py` uses spicelib in exactly two functions, `run_operating_point` and `run_transient`, which share the same shape: copy the netlist to a temp directory, edit it (`set_component_value`, `add_instruction`), run ngspice via `SimRunner`, and read traces via `RawRead`. Everything else (config loading and validation, probe-name sanitizing, CSV writing, rendering) is independent of spicelib. Probe names are KiCad net names such as `/Vout`; ngspice writes raw variable names lower-cased (`v(/vout)`), verified against `bjt_inverter.cir`.

netlistmod only edits netlists: its README states it never launches a solver, and it has no raw-file reader. It requires Python >=3.13 and has no release yet; a sibling checkout lives at `../netlistmod`. The `.venv` is currently Python 3.12.3 and has no `python3.13`/`uv` on the system PATH.

## Goals / Non-Goals

**Goals:**
- Remove every spicelib import and dependency from `src/` and `tests/`.
- Preserve all externally visible behavior: configuration format, flags, result shapes, CSV format, per-study isolation, exit codes.
- Keep netlist editing behind netlistmod only; no local netlist parsing.

**Non-Goals:**
- Specifying behavior when the netlist already has an analysis directive (deferred).
- Supporting non-ngspice dialects, complex (AC) or binary raw files, or `.step` multi-plot results.
- Pre-flight validation of probes/refs via netlistmod queries, and `.model` parameter overrides (possible follow-up changes).
- Adding a pinned netlistmod version constraint (done once netlistmod is released).

## Decisions

**Editing via netlistmod, always the NGSPICE dialect.** Load with `Netlist.load(path, dialect=Dialect.NGSPICE)`, apply `set_value(ref, value)` per override in order, then `directives.add(".op")` / `".tran ..."`, then `save(temp_path)`. Edits return new netlist objects, so the original file is never touched and the existing "private copy" guarantee holds without an extra write of the unmodified text. Alternative: keep editing by string manipulation - rejected, it violates the no-netlist-parsing principle. Opaque blocks (`.control`, `.include`, `.lib`) are accepted as-is.

**Own subprocess runner.** A small function runs `ngspice -b -r <run>.raw -o <run>.log <run>.cir` with `SPICE_ASCIIRAWFILE=1`, `cwd` at the temp directory, and a timeout. The executable comes from the `NGSPICE_EXE` environment variable, else `shutil.which("ngspice")`; if neither resolves, the study fails with a clear message. A nonzero exit code, a timeout, or a missing raw file raises `RuntimeError` whose message keeps the existing text and appends the tail of the log. This replaces the `task.retcode / exception_text / log_file` handling one-for-one. Alternative: ngspice's shared-library API - rejected, the README treats ngspice as a batch-mode engine only.

**Own ASCII raw reader in a separate module.** ASCII output is chosen over binary because the format is trivial to parse and verify, and ngspice's ASCII output keeps full double precision. The reader parses the header (`No. Variables`, `No. Points`, `Variables:`), then `Values:` in which each point starts with `<index> <first value>` followed by one value per line. It returns variable names lower-cased mapped to value lists. Probe lookup is case-insensitive on `v(<node>)`. Real-valued data only; a `Flags: complex` file raises a read error. Errors are raised as `RawReadError(Exception)`, defined in that module and caught by `run_study`. Alternative: keep spicelib's `RawRead` as a results-only dependency - rejected by the user in favor of dropping spicelib; binary parsing - deferred as an optimization.

**Error mapping.** `run_study` catches `RuntimeError`, `LookupError`, `RawReadError`, and `netlistmod.SpiceNetlistError` (covers `ParseError`, `UnsupportedConstruct`, `EditError`, `TopologyError`), replacing `SpiceReadException` and `ComponentNotFoundError`. The prior `ValueError` catch is retained only if a value-format failure can still raise it; otherwise netlistmod's `EditError` covers a bad `value`. A missing `ref` surfaces as `EditError` and keeps the error text identifying the reference.

**Module layout.** Add `kicadspice/ngspice.py` (runner) and `kicadspice/rawfile.py` (reader) so `cli.py` shrinks to orchestration, and each unit is testable without ngspice (reader against recorded raw fixtures, runner with a fake executable). `cli.py` keeps its public function names so existing monkeypatching tests continue to work.

**Python and dependencies.** `requires-python = ">=3.13"`, classifiers trimmed to 3.13, `spicelib` removed, `netlistmod` installed editable from `../netlistmod` into `.venv` (unpinned in `pyproject.toml` until a release). The `.venv` must be recreated with Python 3.13, which is not installed on this machine.

## Risks / Trade-offs

- [netlistmod rejects or mis-handles constructs spicelib tolerated, e.g. KiCad-exported `.cir` files] → verify both fixtures (`basic_R_divider`, `bjt_inverter` with a Q device) load and round-trip early; report real gaps upstream to netlistmod, which is the point of this validation.
- [netlistmod has no release and a moving API; docs are partly stale (Q/M support)] → pin only via the local editable install for now; record the commit tested against in the change's task notes.
- [Python 3.13 is not available locally] → the interpreter must be installed before the venv can be rebuilt; first task in the list.
- [Hand-written raw parser diverges from ngspice output across versions] → tests built from real ngspice 47 ASCII raw files for both `op` and `tran`, plus malformed-file cases.
- [Mixed-case or slash-prefixed hierarchical nets (`/sub/Vin`) map differently into raw names] → case-insensitive lookup; add a hierarchical-net test if a fixture can be produced.
- [Existing analysis directive in the netlist may now produce two analyses] → explicitly deferred; unchanged semantics are not guaranteed.
