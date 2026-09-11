## Context

See proposal.md for motivation and specs/cli-node-voltage/spec.md for the full behavioral contract. The current `op` command runs a single-node operating-point simulation via `spicelib`/`ngspice` against a `.cir` netlist supplied directly on the command line. That simulation path (write to a temp copy, add `.op`, run via `SimRunner`, read the trace via `RawRead`) is retained; this change replaces the CLI's input/output layer around it, not the simulation mechanics.

## Goals / Non-Goals

**Goals:**
- Parse and validate a strict-JSON study configuration file before running anything.
- Resolve a schematic `project` path to its sibling `.cir` netlist by naming convention.
- Run one or more independent "op" studies per invocation, each producing its own success/error outcome.
- Render results as grouped text by default, or as one JSON document with `--json`.

**Non-Goals:**
- Parameterization, sweeps, or any study `type` other than `"op"` (the schema anticipates them via the `type` field, but only `"op"` is implemented now).
- YAML or any format other than strict JSON.
- KiCad schematic parsing or netlist export/watching — `project` is resolved purely by filename convention.

## Decisions

### Replace `op` with a `run` subcommand backed by a config-loading pipeline

`main(argv)` drops the `op` subparser and adds `run`, taking a positional config path, an optional `--study <id>`, and an optional `--json` flag. The command pipeline is:

1. Read and `json.load` the config file. Parsing/`OSError` failures are config-level.
2. Validate structure: `project` and `studies` present; each study has `id`, `name`, `type`, `probes`; `id`s are unique; every `type` is `"op"`. Any violation is a config-level failure.
3. Resolve `project` to a sibling `.cir` path (`project_path.with_suffix(".cir")`); missing file is a config-level failure.
4. If `--study` is given, look it up by `id`; no match is a config-level failure. Otherwise select all studies.
5. Run each selected study independently (see below), collecting a per-study result.
6. Render collected results as text or JSON; exit nonzero if any study's result is an error.

Config-level failures are raised as a single exception before step 5 begins, so no partial per-study output is ever mixed with a config-level diagnostic. This was chosen over validating lazily per-study because several config-level checks (duplicate ids, unknown `--study`, unresolved netlist) are properties of the whole file, not of an individual study, and reporting them once up front is simpler for callers to reason about than surfacing the same problem multiple times.

### One simulation run per study, covering all of its probes

`run_operating_point` is generalized to accept a netlist path and a list of node names, returning a `dict[str, float]`. It still writes one temporary netlist copy, adds `.op`, and runs `ngspice` once; it then loops over the requested nodes reading each corresponding trace from the same `RawRead` result. This keeps one study's cost at one simulation regardless of how many nodes it probes, rather than re-running `ngspice` per probe.

### Per-study isolation via a result object, not exceptions crossing study boundaries

Each study's run is wrapped so that `RuntimeError` (simulation failure) and `LookupError` (missing probe) are caught at the per-study boundary and turned into that study's error result, rather than propagating out of the loop over studies. This directly implements the "per-study execution and failure isolation" requirement: one study's exception must not stop the loop from reaching the next study.

### Text and JSON rendering share one internal result structure

Both output modes are built from the same list of per-study results (`id`, `name`, `status`, `probes` or `error`), so adding `--json` is a rendering choice, not a second code path for running studies. Text rendering emits a header line per study followed by `node: voltage V` lines (or the error message); JSON rendering serializes the same list directly with `json.dumps`.

## Risks / Trade-offs

- [A study's `type` will eventually need parameters beyond `probes` (sweeps, sources)] -> The schema already scopes `type` per study, so future types are additive; rejecting non-`"op"` types now avoids silently accepting a shape that isn't implemented.
- [Netlist resolution by convention breaks if a project's `.cir` lives in a different directory or under a different base name] -> Documented as a hard convention in the spec; revisit if real projects need an explicit override.
- [Strict JSON is less pleasant to hand-author than YAML for larger configs] -> Explicitly deferred; strict JSON avoids adding a YAML dependency for this first structured-input step and the format can be revisited later without breaking the underlying config model.
- [Removing `op` is a breaking CLI change for any existing scripts] -> Called out as **BREAKING** in the proposal; no deprecation period was requested.

## Migration Plan

No data migration is required. Existing `op` invocations must be rewritten as a JSON config file plus `kicadspice run`. Rollback consists of reverting the CLI and spec changes; the underlying `spicelib`/`ngspice` simulation path is unchanged and not at risk.
