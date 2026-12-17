## Context

See proposal.md for motivation. Relevant current state:

- `app.js` owns the study list (`addStudy`, `deleteStudy`, `newStudyId`), per-study `results` and `statuses` keyed by study id, and the config panel template. The panel shows a read-only Type badge at the top, and an Analysis `ConfigSection` only for `tran` and `ac`, summarised by `analysisSummary` in `editors.js`. The note "The operating point uses the stimulus value at t = 0." is shown under each harness source's stimulus preview for `op` studies.
- `workspace.js` keeps a layout tree per study tab (`layout.trees[id]`); `syncTabs` adds an empty tab for a study id it has not seen (at the end of the active pane's strip) and drops tabs of removed studies. `addResultTiles` adds tiles for a study's type only when its tab has none.
- `restoreResults` re-applies the server's kept result for each study id on open, using the study as it ran.
- The CLI refuses device-current probes in AC (`_check_ac_currents`: vectors with `needs_save`). Which elements are branches is known only in `currents.py` (`_TWO_TERMINAL` entries using `_BRANCH`). The netlist info endpoint returns `currents` from `probe_entries` as plain strings.

## Goals / Non-Goals

**Goals:**
- Copy and type change as two independent, small operations on the in-memory config, each an unsaved edit.
- Keep the workspace consistent with the study's type without per-tile conversion logic.
- Give the UI an authoritative branch-current list without duplicating element-type rules in JavaScript.

**Non-Goals:**
- Undo of a type change (issue #77).
- Adjusting test harness sources or parameters for the new type (the user stays responsible; we only hint about AC magnitudes).
- Changing the type of studies the UI cannot edit, or offering types other than `op`, `tran`, `ac`.
- Continuous probe validation for AC studies (the run-time error already covers it).

## Decisions

**1. Copy naming is a pure function in a JS module.** `copyName(name, takenNames)` lives in `editors.js` (next to the other pure study helpers already unit-tested under Node via `tests/test_web_family.py::_node`). It strips a trailing ` (copy)` / ` (copy N)` with one regex, treats an empty name as `Untitled` (what the list shows), and returns `<base> (copy)` if free, else the lowest free `N ≥ 2`. Exact string comparison, because study names are otherwise compared exactly and duplicates are allowed. A pure function makes the numbering rules testable without a browser.

**2. Copy is a deep clone of the config object only.** `structuredClone` (or JSON round trip) of `toRaw(study)` with a fresh `newStudyId` and new name, spliced in at `index + 1`, then selected. Results, statuses, checked state and the layout tree are keyed by id, so a new id gives a clean slate automatically; `syncTabs` creates the empty tab. Copy stays enabled while running because it touches none of the running study's state. Alternatives: copying tiles too (rejected: the issue's main use is to change the copy's type, which would clear them anyway, and tiles reference probes the user may change).

**3. Type select replaces the badge and lives in the Analysis section.** The type is part of "what analysis runs", and putting it in the section that already holds the analysis inputs avoids a second place to look. Showing the section for `op` too (summary `.op`, a note instead of inputs) keeps the section order identical for all editable types. The op note moves from under each source's stimulus preview into the Analysis section, so it is stated once; the per-source note is removed.

**4. Analysis memory is a page-level `Map` keyed by study id, then type.** On a type change the current `analysis` (a deep clone, unsaved edits included) is stored under the type being left; the new type's analysis is taken from memory or from `NEW_TRAN_ANALYSIS` / `NEW_AC_ANALYSIS`, and `op` deletes the key. The map is cleared when a project is opened (and naturally on reload). Session-only memory was chosen over saving inactive analyses in the config because the config schema has one `analysis` per study and the CLI would have to ignore extra keys; persisting them in browser storage was rejected as surprising (stale settings reappearing days later). A copy does not inherit the original's memory (new id).

**5. Results and tiles are cleared, not converted.** On a type change with a result, `confirm()` (the same native dialog used for deletion) asks first; cancel re-renders the select from `study.type`, which is unchanged. On go-ahead: `delete results[id]; delete statuses[id]; layout.trees[id] = null` (tab kept, now empty), and any per-study tile state is dropped with the tree. Conversion was rejected because the tile kinds do not map onto each other: a tran waveform tile can mix voltage and current traces on one chart, an AC tile holds one kind with magnitude/phase settings, op shows a values tile (plus sweep plot tiles for sweeps). The next run's `addResultTiles` builds the right tiles because the tab is empty. Tiles are removed even without a result, so that a manually added tile of the old kind never lingers.

**6. Restore skips results of another type.** The server keeps the latest result per study id across a type change until the study runs again. `restoreResults` already has the study as it ran, so it compares `study.type` with the loaded study's type and skips mismatches. This avoids a tran run summary being shown in an `ac` tab after save + reload. Alternative: drop the server's kept result on save when the type changed (rejected: more server state coupling, and the client check is one line).

**7. Branch currents come from the server.** `currents.py` gains `branch_entries(netlist)` (entries of two-terminal elements whose pattern is `_BRANCH`), and `netlist_info` returns it as `branch_currents`, a subset of `currents` in the same order. The element-type decision (voltage source, inductor, E, H) already lives in Python through netlistmod's element classes; re-deriving it in JS from designator prefixes would contradict the current-probing rule that type, not first letter, decides, and would drift from `_check_ac_currents`. Harness sources are not in the netlist, so the client treats `V<name>` for each study source as a branch. Probes matching no netlist entry are left for the run-time error rather than flagged, since the client cannot tell whether they are valid.

**8. Invalid-probe check and AC hint are pure helpers, run once at the switch.** `invalidAcCurrents(study, netlist)` and `hasAcSource(study)` live in `editors.js` and are unit-tested under Node. The banner's state is a page ref `{ studyId, probes }` set at the switch and cleared on Delete/Dismiss, another type change, study selection change or project open; Delete removes those entries (case-insensitive match as listed) from `probes.current`. The AC hint is a ref `{ studyId }` set at the switch; it is displayed while `!hasAcSource(study)`, so it disappears once a source gains an AC magnitude, and is cleared by the same events as the banner. `hasAcSource` checks harness sources' AC key (any case) and part entries whose ref begins with V/I with a non-empty `ac` (string, number or `{mag}`), matching how `editors.js` reads AC values.

## Risks / Trade-offs

- [Native `confirm()` is blocking and unstyled] → consistent with delete; can be replaced later with an in-panel prompt without spec change.
- [Banner check uses the netlist info for the study's sheet; it may be stale or loading at the moment of the switch] → no banner when unavailable; run-time error remains the backstop.
- [Session memory is invisible; a user may not realise tran settings come back] → this is the intended convenience and only affects values the user set earlier in the same session.
- [Scenario names "No analysis for op studies" / "No Analysis section for op" are kept for archive compatibility although their content now says the section shows] → content is authoritative; names can be tidied after archive.
- [Server kept result for the old type stays in memory] → harmless; ignored by restore and replaced on the next run.

## Migration Plan

No config or storage migration: saved layouts and configs are unchanged in shape. The new `branch_currents` field is additive in the netlist info response.
