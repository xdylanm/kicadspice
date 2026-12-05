## 1. Merge helpers

- [x] 1.1 Add `mergeProbes(study, from)` to `editors.js`: it appends the missing voltage and current probes in order, compares case-insensitively and handles list-form probes. Verify with a Node test in `tests/test_web.py` covering the "Probes already present are skipped" and "Kinds are kept apart" scenarios.
- [x] 1.2 Add `parameterKey`, `parameterClashes` and `mergeParameters(list, incoming, mode)` with Skip and Overwrite-in-place. Verify with Node tests for the merge, skip, overwrite, kinds-don't-clash and unnamed-entry scenarios. They are skipped without Node.
- [x] 1.3 Rebuild copy sources on the shared pieces without changing its behavior. Verify that the existing copy-sources tests still pass, and add a Node test for Keep both naming (`_copy1`, then `_copy2`).

## 2. Shared controls

- [x] 2.1 Add a `CopyFrom` component: a native select with a placeholder, `label` and `candidates` props, a `pick` event, and reset after picking; it renders nothing without candidates. Verify with a static test that all three sections use it.
- [x] 2.2 Change `copyPrompt` to `{ section, clashes, modes, apply }`, add a `CopyPrompt` component, and render it in the Test harness sources and Parameters sections, filtered by section. Starting any copy clears an open prompt. Verify with a static test, and check in the browser that a sources prompt is dismissed when a parameter copy starts.

## 3. Wire up the sections

- [x] 3.1 Add "Copy probes from…" to the Probes section, with candidates and counts (voltage + current). Verify in the browser by copying probes between two attenuverters studies.
- [x] 3.2 Add "Copy parameters from…" to the Parameters section, with counts of named entries and clash labels (`R1`, `model __RV1`, `.param R_base`). Verify in the browser with a clash, using each of Skip, Overwrite and Cancel.
- [x] 3.3 Move copy sources onto `CopyFrom` and `CopyPrompt`. Verify in the browser that Skip, Overwrite and Keep both still work.

## 4. Docs and checks

- [x] 4.1 Update the web UI section of `docs/usage.md` to mention Copy probes from… and Copy parameters from…, and their clash choices. Verify that the text matches the spec.
- [x] 4.2 Run the full test suite with `NGSPICE_EXE` set to ngspice 47, and confirm that it passes.
