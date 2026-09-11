## Context

See proposal.md for motivation and specs/cli-node-voltage/spec.md for the full behavioral contract. `run_operating_point` already isolates one simulation run per study behind `SimRunner`/`RawRead` and returns a `dict[str, float]`; this change adds a parallel transient path that returns waveforms instead of scalars and writes them to CSV.

## Goals / Non-Goals

**Goals:**
- Add a `"tran"` study type that runs one `.tran` simulation per study and writes one CSV file per probe.
- Add an `--output-dir` flag controlling where those CSV files land, defaulting to the config file's directory.
- Keep `"op"` and `"tran"` studies isolated from each other under the existing per-study failure-isolation model.

**Non-Goals:**
- Waveform visualization (yaml2plot or any plotting) — this change only writes CSV files.
- Sweeps, parameterization, or any study type beyond `"op"` and `"tran"`.
- Any output format other than CSV (e.g. raw file passthrough).

## Decisions

### Generalize the simulation helper by return shape, not by branching inside one function

Add `run_transient(netlist_path, node_names, analysis) -> dict[str, list[tuple[float, float]]]`, mirroring `run_operating_point`'s temp-copy/`add_instruction`/`SimRunner`/`RawRead` pipeline but adding `.tran <tstep> <tstop> [<tstart>] [uic]` instead of `.op`, and reading the full time and value vectors per trace (`raw.get_wave("time")`, `raw.get_wave(f"V({node})")`) instead of a single scalar. This keeps `run_operating_point` unchanged and avoids threading an `if type == "tran"` branch through the scalar path.

Alternative considered: one generic `run_analysis` function parameterized by instruction string and a result-shape callback. Rejected as premature — two concrete functions are easier to follow with only two study types, and a shared abstraction can be extracted later if a third type needs it.

### CSV writing and filename sanitization live at the `run_study` boundary

`run_study` dispatches on `study["type"]`: `"op"` calls `run_operating_point` and builds the existing `probes` voltage map; `"tran"` calls `run_transient`, then for each probe writes a CSV (stdlib `csv.writer`, header `time,<probe>`) to `<output_dir>/<study_id>.<sanitize(probe)>.csv` and builds a `probes` map of probe name to the written path string. `sanitize(name)` replaces every character outside `[A-Za-z0-9._-]` with `_` (covers `/` and any other filesystem-unsafe character without hand-maintaining a `/`-only special case). This keeps both study types producing the same `{"id", "name", "status", "probes"|"error"}` result shape that `render_text`/`render_json` already consume, so rendering only needs an if/else on whether a probe's value is a float or a path string.

Alternative considered: writing CSVs inside `run_transient` itself. Rejected because `run_transient` would then need the output directory and study id, mixing simulation concerns with file-naming/output-location concerns that belong to the per-study orchestration step.

### `--output-dir` resolves once per invocation, before any study runs

`report_run` computes `effective_output_dir = Path(args.output_dir) if args.output_dir else config_path.parent`, creates it if missing (`mkdir(parents=True, exist_ok=True)`), and passes it to every `run_study` call. Resolving it once (rather than per-study) keeps all `"tran"` studies in one invocation writing to the same place, matching the flag's single, invocation-level scope.

### Analysis parameter validation stays in `validate_config`

`validate_config` adds: when a study's `type` is `"tran"`, its `analysis` field must be a dict containing `tstep` and `tstop`. This follows the existing pattern (required fields checked up front, config-level failure) rather than deferring to a `KeyError` inside `run_transient`, keeping all config-shape problems in one place before any study runs.

## Risks / Trade-offs

- [Sanitizing to `[A-Za-z0-9._-]` could collide two distinct probe names onto the same filename (e.g. `/Vout` and `.Vout` both becoming `_Vout` or `.Vout` under different rules)] -> Accepted for this scope; the config already requires unique study `id`s, and probe lists within a study are expected to be small and distinct enough in practice. Revisit with a collision check if this becomes a real problem.
- [Transient raw files can be large for long/fine-grained sweeps, and this change reads the full waveform into memory via `RawRead` before writing CSV] -> Accepted; matches the existing `RawRead`-based `"op"` path and keeps the implementation simple. Streaming directly from the raw file would be a follow-up if memory becomes an issue.
- [`--output-dir` writing to an existing directory could silently overwrite CSV files from a previous run] -> Accepted as the simplest behavior consistent with re-running any study; no new data is at risk since these are generated artifacts, not user input.

## Migration Plan

No data migration required. This is additive to the existing `run` command and config schema: existing `"op"`-only configs and invocations without `--output-dir` are unaffected. Rollback consists of reverting the CLI and spec changes.
