## Context

See proposal.md for motivation and specs/cli-node-voltage/spec.md for the full behavioral contract. `run_operating_point` and `run_transient` already copy the resolved netlist into a temporary directory and build a `SpiceEditor` over that copy before calling `add_instruction` and running it. This change inserts component-value overrides into that same copy, before any analysis instruction is added, using `SpiceEditor.set_component_value(ref, value)` — already used implicitly by spicelib's own component-editing surface and requiring no change to the vendored fork.

## Goals / Non-Goals

**Goals:**
- Let a study declare `parameters: [{"ref": ..., "value": ...}, ...]` and have each entry applied to that study's private netlist copy before its analysis runs.
- Treat an unresolvable `ref` as a per-study failure, isolated the same way a missing probe already is.
- Validate only the shape of `parameters` up front (list of objects with non-empty `ref`/`value`); never pre-check whether a `ref` exists in the netlist outside of a study run.

**Non-Goals:**
- Overriding `.model` card parameters (e.g. a BJT's `BF`). Verified that spicelib has no API to edit `.model` statements, and ngspice rejects an unknown parameter appended to a BJT instance line. Deferred to a future change that extends the spicelib fork.
- Sweeps or generating multiple result sets from one study — a study's `parameters` is a single fixed set of overrides for that study's single run. Running the "same" study at several parameter values means declaring several studies (or a follow-up change adds sweep syntax on top of this).
- Overriding anything beyond a simple value settable through `SpiceEditor.set_component_value` (e.g. no support for `set_component_parameters`/instance-level SPICE parameters in this change).

## Decisions

### `parameters` lives on each study, not at config level
A study's `parameters` is a plain list under that study object, mirroring how `probes` and `analysis` are already per-study. This lets two studies in the same config apply different overrides to the same `ref` (e.g. compare `R1=47k` vs `R1=100k`) without needing separate config files, and keeps the existing per-study execution/isolation model as the natural place to apply and fail on overrides.

Alternative considered: a config-level `parameters` default merged with per-study overrides. Rejected — no current requirement calls for shared defaults, and it would add config-shape complexity (merge order, override precedence) with no concrete use case yet.

### Overrides applied via `set_component_value`, raising `ComponentNotFoundError` is caught at the same point as other per-study failures
Both `run_operating_point` and `run_transient` gain a `parameters: list[dict[str, str]]` argument, applied in a loop (`editor.set_component_value(entry["ref"], entry["value"])`) right after constructing the `SpiceEditor` over the temp-copied netlist and before `add_instruction`. `SpiceEditor.set_component_value` already raises `spicelib.editor.editor_errors.ComponentNotFoundError` (subclass of `Exception`) when `ref` doesn't match a component; `run_study`'s existing `try/except (RuntimeError, LookupError, SpiceReadException)` block adds `ComponentNotFoundError` so an unresolvable `ref` is reported as that study's error, matching how a missing probe is already isolated.

Alternative considered: pre-resolving all `parameters` refs against the netlist inside `validate_config`, before any study runs. Rejected per the user-confirmed scope: this would require loading/parsing the netlist during config validation, duplicating a check spicelib already performs when applying the override, and the proposal explicitly treats an unresolvable ref as a per-study failure rather than a config-level one.

### Config-shape validation for `parameters` follows the existing required-field pattern
`validate_config` adds: if a study has a `parameters` field, it must be a list where every entry is an object containing non-empty `ref` and `value`. This is a shape check only (types and presence), consistent with how `REQUIRED_TRAN_ANALYSIS_FIELDS` is checked today — it never inspects the netlist.

## Risks / Trade-offs

- `set_component_value` accepts `value` as `str | int | float` and reformats numeric values into engineering notation; a `value` that isn't a valid SPICE value format (e.g. a nonsense string) raises `ValueError` inside spicelib → Accepted: caught by the same broadened per-study `except` clause (add `ValueError` alongside `ComponentNotFoundError`), so it is reported as a study failure rather than crashing the command.
- Two `parameters` entries in the same study targeting the same `ref` silently apply in list order, last one wins → Accepted for this scope; no requirement calls for duplicate-ref detection, and the behavior (last write wins) is unsurprising.

## Migration Plan

No data migration required. Additive to the existing `run` command and config schema: configs without `parameters` are unaffected. Rollback consists of reverting the CLI and spec changes.
