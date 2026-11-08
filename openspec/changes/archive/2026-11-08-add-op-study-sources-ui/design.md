## Context

`harness.py` validates a study's `sources` (`validate_sources`) and renders each as one SPICE line (`render_source`); `cli.py` runs it for both `op` and `tran` studies (`run_study` passes `study.get("sources")` into `run_operating_point`). So `op` studies with sources already work from a hand-written config. The browser UI (`web/static/app.js`, a Vue app) edits `op` studies' `probes` and `parameters` only; it already receives the netlist's net names and component designators from the netlist introspection route and preserves unedited fields on save. `validate_sources` currently requires `DC` to be a JSON number. See proposal.md for motivation and the specs for requirements.

## Goals / Non-Goals

**Goals:**
- Create and edit harness sources for `op` studies in the UI, with merge-copy between studies.
- Accept SPICE value strings (`450m`) for `DC`, validated by netlistmod, not by a local parser.

**Non-Goals:**
- Editing `SIN`/`PULSE` stimulus, `AC` values, `I` sources, or other source types in the UI.
- Editing sources of `tran` (or any non-`op`) study.
- Project-level shared harnesses; per-study `sources` plus copy covers the need.
- Accepting a lowercase `dc` key in the backend (the existing `DC`-only reading is a separate cleanup).

## Decisions

- **Per-study sources, no schema change.** Alternative: a project-level `harness` that studies inherit. Rejected for now: extra merge rules and UI, while copy-with-merge removes most duplication. The per-study shape is a subset of any later project-level design.
- **Validating a string `DC` through netlistmod.** `validate_sources` builds `".title t\nV1 a 0 DC <text>\n.end\n"`, parses it with `Netlist.from_text(..., dialect=Dialect.NGSPICE)` and accepts only if parsing succeeds, the netlist has exactly the one `V1` element, its `dc` text is present, and it has no `ac` part and no `stimulus`. This rejects `abc!`, `5 R1` (parse error) and `5 AC 1`, `5 SIN(0 1 1)` (extra parts), and still accepts `450m`, `1k` and `{2*3}`. Text containing a newline is rejected up front, since it could add lines. A non-empty-string check precedes it. Alternative considered: a local regex of SPICE suffixes, rejected because it duplicates netlistmod's grammar and the project rule that no module parses SPICE locally. The throwaway netlist is built in memory and never written, so this is validation of a value, not editing of the user's netlist. Numbers skip it and render as today; bool is still rejected.
- **Rendering.** `render_source` already interpolates `DC`; a validated string is emitted as written.
- **Number versus string in the UI.** The row keeps the loaded JSON value in the config until the user edits that field; edits store the entered text as a string (empty removes the key). So `12` stays `12` and `450m` is never coerced to `0.45`. The input is a plain text field.
- **Source rows in `app.js`.** Sources live on the selected `op` study as `study.sources`. Source `type` is fixed to `"V"` for new rows. Unknown fields (including `stimulus` and any future ones) are untouched because rows edit the entry objects in place. Removing the last row deletes the `sources` key so saved configs stay free of empty lists.
- **Copy-with-merge.** Done client-side on the loaded config: deep-copy the source study's entries (JSON clone), then for each copied entry compare names exactly against current names. With no clashes the entries are appended. With any clash one dialog applies a single choice to all clashes: Skip (drop the copy), Overwrite (replace in place, preserving position), or Keep both (name + `_copy1`, or the lowest unused `_copyN`, checked against current names and names already added in this copy). Cancel returns with no change. The result is an unsaved edit, like other UI edits.
- **Warnings.** Computed in the UI from data it already has. Nets compare case-insensitively against the net list with `GND`/`0` exempt, mirroring the backend's `missing_nets`. Name clash compares `"V" + name` case-insensitively to component designators. Both only highlight (existing warning style, tooltip) and are off when the netlist info says unavailable. The backend remains the authority and still reports an unknown net as a per-study error at run time.

## Risks / Trade-offs

- [Advisory warnings can be stale or wrong if the netlist is re-exported after editing] → they never block; the run reports the real error.
- [A lowercase `dc` key hand-written on a source is ignored by the backend] → documented in usage; the UI writes `DC` and preserves existing spelling.
- [Formula strings like `{2*3}` pass validation but may not resolve in a given harness context] → ngspice reports the error for that study.
- [Validation depends on netlistmod's parser behavior for `V` lines] → covered by tests with valid and invalid strings; a netlistmod upgrade that changes it fails those tests.
- [A name made of characters that are valid in the JSON but awkward in SPICE] → unchanged from today; not validated in the UI.

## Open Questions

None blocking.
