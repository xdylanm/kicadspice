## Context

After `ui-workspace-layout`, the config panel's editors live in `static/editors.js` (`useStudyEditors`) with markup in the `App` template. They are gated on `editable = study.type === "op"`, and the study list shows a run arrow only for `op` studies. `kicadspice run` validation (`cli.validate_config`) checks that a `tran` study has `analysis.tstep` and `analysis.tstop`, but not their values: `run_transient` formats them straight into `.tran {tstep} {tstop} [tstart] [uic]`. UI saves go through the same `validate_config`. Source `DC` strings are already validated by `harness._is_bare_value`, which asks netlistmod whether `V1 a 0 DC <text>` parses as a single DC value.

See proposal.md for the motivation and the specs for the requirements.

## Goals / Non-Goals

**Goals:**
- Edit `tran` studies with the existing editors plus an Analysis section, without forking the editor code by study type.
- Close the gap where unchecked analysis text reaches the netlist.

**Non-Goals:**
- Running `tran` studies from the UI (next change, `tran-waveform-plots`).
- Stimulus editing; changing an existing study's type.

## Decisions

### D-C1: Split "editable" from "runnable" in the UI

Today one flag (`type === "op"`) means both. Introduce two: `EDITABLE_TYPES = {op, tran}` drives the config panel (editors, sources, copy sources), and `RUNNABLE_TYPES = {op}` drives the run arrow, the checkbox and **Run all**. The workspace's **+ Add tile** list keeps using runnable types, since values tiles only make sense for `op`. The next change adds `tran` to `RUNNABLE_TYPES`. *Alternative:* sprinkle `type === "op" || type === "tran"` checks, which is error-prone when B1 changes only one of the two meanings.

### D-C2: Analysis inputs reuse the DC editing pattern

`analysisValue(study, key)` shows `String(value)` or `""`. `setAnalysis(study, key, text)` stores the text as typed, or deletes the key when the text is empty. This is the same "untouched keeps its JSON type, edited becomes text" rule as source `DC` (`setDc`). Keys are the lowercase names the CLI reads (`tstep`, `tstop`, `tstart`); the CLI matches them exactly, so there's no case-preservation logic. `uic` is a checkbox: checking sets `true`; unchecking sets `false` if the key exists, otherwise leaves it absent. Other `analysis` fields are never touched. The section renders only for `tran` studies.

### D-C3: Typed "+ Add"

The **+ Add** button becomes a small select ("+ Add study…" with `op` and `tran` options), matching the existing "Copy sources from…" and "+ Add tile…" selects. `addStudy(type)` builds `{id, name: "New study", type, probes: []}`, plus `analysis: {tstep: "1u", tstop: "1m"}` for `tran`. Defaults are strings so they read as SPICE values in the UI, and they pass the new CLI check.

### D-C4: Analysis value check goes through netlistmod

netlistmod is the only component allowed to interpret SPICE text. Rename `harness._is_bare_value` to a public `is_bare_value` (it is netlistmod-backed: it builds `V1 a 0 DC <text>` and asks netlistmod whether that is a single element with only a DC value) and call it from `cli.validate_config` for `tstep`, `tstop` and `tstart` strings. Numbers (excluding booleans) pass as before. `uic` must be a `bool`. The diagnostic names the study, the field and the value: `Study 'tran' has an invalid 'analysis.tstep' value '1 u': not a single SPICE value.` A probe showed netlistmod accepts `1u`, `20e-3`, `10m` and `1ms`, and rejects `1 u`, `1u 2m`, embedded line breaks, `""` and `abc!`. *Alternative:* a local regex for SPICE numbers, which is ruled out by the project's netlistmod-only rule and would drift from what ngspice accepts.

## Risks / Trade-offs

- **[Existing configs with odd analysis strings now fail validation]** → Only strings that netlistmod does not read as a single value are rejected; those would already have produced a different or broken `.tran` line. Numeric configs (all checked-in assets and docs examples) are unaffected.
- **[`tran` studies can be edited but not run yet, which may confuse]** → The list entry keeps its `tran` badge in place of a run arrow, and the docs say running comes in the next change.
- **[`1ms` is accepted although SPICE reads it as 1 milli]** → The value is what ngspice would use anyway. The UI doesn't interpret units.

## Migration Plan

No data migration. Rollback is reverting the commit; configs written by the UI stay valid for the previous version (string analysis values were already accepted structurally).
