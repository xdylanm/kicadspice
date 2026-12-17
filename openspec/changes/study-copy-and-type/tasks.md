## 1. Server: branch-current entries

- [x] 1.1 Add `branch_entries(netlist)` to `src/kicadspice/currents.py`: the `probe_entries` of two-terminal elements whose vector pattern is `_BRANCH` (voltage source, inductor, E, H), same order and spelling. Verify with new tests in `tests/test_currents.py` (a netlist with V, L, E, H, R, C, D, Q: only V, L, E, H listed; result is a subset of `probe_entries`).
- [x] 1.2 Return `branch_currents` from `netlist_info` in `src/kicadspice/web/projects.py`. Verify with tests in `tests/test_web.py`: `basic_R_divider` gives `["V1"]`; a netlist with `Q1` and `R1` lists neither; an unavailable netlist has no `branch_currents`.

## 2. Pure JS helpers (editors.js), unit-tested under Node

- [x] 2.1 Add `copyName(name, takenNames)`: strips a trailing ` (copy)` / ` (copy N)`, empty name → `Untitled`, returns `<base> (copy)` or the lowest free `(copy N)`, N ≥ 2, exact comparison. Verify with a node-run pytest (pattern of `tests/test_web_expr.py` via `tests.test_web_family._node`, `module="editors.js"`) covering: first copy, next number, lowest free gap, copy of `X (copy)`, copy of `X (copy 4)` when `X (copy)` is free, empty name, names that only look similar (`X (copyedit)`, `X(copy)`).
- [x] 2.2 Extend `analysisSummary` to return `.op` for `op` studies. Verify with a node-run test, and that tran/ac summaries are unchanged.
- [x] 2.3 Add `invalidAcCurrents(study, netlist)`: current probes matching (case-insensitively) an entry of `netlist.currents` that is not in `netlist.branch_currents` and is not `V<name>` of a study harness source; `[]` when the netlist is unavailable; unknown entries not reported. Verify with node-run tests (R1, Q1:c reported; V1, L1, Vin with source `in`, unknown `R99` not; unavailable netlist → `[]`; case-insensitive match).
- [x] 2.4 Add `hasAcSource(study)`: true when a harness source has a non-empty AC (any key case; string, number or `{mag}`), or a part entry whose ref begins with V/I (any case) has a non-empty `ac` magnitude (any key case). Verify with node-run tests (harness `AC`, `ac`; part `ac` string, number, `{mag, phase}`; empty magnitude; `ac` on `R1` ignored).
- [x] 2.5 Add `withAnalysisForType(study, type, memory)` (or equivalent): stores a deep clone of the current analysis under `memory[study.id][oldType]`, sets `type`, restores the remembered analysis or the defaults (`NEW_TRAN_ANALYSIS` / `NEW_AC_ANALYSIS`, moved to editors.js if needed), deletes `analysis` for `op`. Verify with node-run tests: op→tran defaults; tran→ac→tran restores edited tran; tran→op removes key; ac memory survives a round trip; other study keys untouched.

## 3. Copy a study

- [x] 3.1 Add `copyStudy(target)` in `app.js`: deep clone of the raw study, `newStudyId`, `copyName` against all study names, splice at index + 1, select it. Results, statuses, checked and layout stay untouched (new id → empty tab via `syncTabs`). Verify manually: copy appears after the original, selected, unsaved-edit indicator on, empty tab, original's tiles unchanged; editing the copy does not change the original.
- [x] 3.2 Add the copy button (`content_copy`, title/aria-label "Copy <name>", `@click.stop`) immediately before the delete button on every study row, always enabled. Verify manually it works while a sweep runs and on a read-only study, and that `tests/test_web_templates.py` passes.

## 4. Type select and analysis swap

- [x] 4.1 Remove the Type label/badge at the top of the config panel; change the read-only note to "Read-only: this is a <type> study; only op, tran and ac studies can be edited here." Verify manually with a non-editable study type in a test config.
- [x] 4.2 Show the Analysis `ConfigSection` for every editable study; first row a captioned **Type** select (`op`, `tran`, `ac`) bound to `study.type`, disabled while `statusOf(id) === 'running'` or the study is sweeping. Below it the tran fields, the AC fields, or for `op` the note "The operating point uses the stimulus value at t = 0."; remove that note from under each source's stimulus preview. Verify manually that the summary shows `.op` / `.tran …` / `.ac …` and section order is Analysis, Probes, Parameters, Sweep, Test harness sources for all three types.
- [x] 4.3 Keep a page-level analysis memory map, cleared when a project is opened; on select change apply the helper from 2.5. Verify manually: tran (edited) → ac → tran restores; reload loses memory; saved file holds only the current type's analysis and `kicadspice run` accepts it.

## 5. Results and tiles on type change

- [x] 5.1 Before swapping, if `results[id]` exists (single run or sweep, ok or error) ask `confirm()` that the result will be cleared and its tiles removed; on cancel reset the select's displayed value to `study.type` and stop. Verify manually that cancel leaves type, analysis, result, tiles and dirty state unchanged.
- [x] 5.2 On go-ahead (or no result): delete `results[id]` and `statuses[id]`, set the study's layout tree to empty (add a small `clearTab(layout, id)` helper in `workspace.js` if useful, with a node-run test that the tab stays and holds no tiles), then swap the analysis. Verify manually: tab stays, empty; next run adds tiles of the new type (values tile for op, waveform tiles for tran, AC tiles for ac); other studies untouched.
- [x] 5.3 In `restoreResults`, skip a kept result whose `study.type` differs from the loaded study's type. Verify manually: run tran study, change to ac, save, reload → study shows not run, no tiles added.

## 6. Banners after switching to ac

- [x] 6.1 Invalid-probe banner: on a switch to `ac` that goes ahead, compute `invalidAcCurrents(study, netlist)` for the study's netlist info; if non-empty show a warning banner below the Type row listing `I(<entry>)`, explaining branch currents, with **Delete invalid probes** (removes those entries from `probes.current`, unsaved edit) and **Dismiss**. Clear on another type change, study selection change, project open. Verify manually with a netlist having `R1` and `V1` probed, and with the netlist unavailable (no banner, run error still shown).
- [x] 6.2 AC source hint: on the same switch, remember the study id; show the non-blocking note while the study is selected, still `ac`, and `!hasAcSource(study)`. Clear with the same events. Verify manually that entering AC on a harness source hides it and that loaded/added `ac` studies never show it.

## 7. Tests and docs

- [x] 7.1 Run `pytest tests/test_web_templates.py` (template compile) and fix any template error.
- [x] 7.2 Run the full suite (`pytest`; use ngspice 47 per project notes so simulation tests are not skipped) and confirm it passes.
- [x] 7.3 Update `docs/usage.md` Web UI section: copy button and naming; Type select in the Analysis section (op shows `.op` and the t = 0 note), session memory, result/tile clearing with confirmation, invalid AC probe banner and AC source note; read-only note wording. Verify the text matches the spec deltas.
