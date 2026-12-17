## Why

Setting up a study (probes, parameters, sweep, test harness sources) takes work, and today the only way to get a second study of another analysis type over the same setup is to add a new study and copy each section into it. Issue #54 asks for two separate operations: copy a study, and change a study's analysis type, with a warning (and a fix) for probes that the new type cannot use, such as a resistor current in an AC study.

## What Changes

- **Copy a study.** Each study list entry gets a copy button (`content_copy`, "Copy <name>") beside its delete button. It inserts a deep copy of the study's config with a new id directly after the original and selects it. The copy is named `<name> (copy)`, or `<name> (copy N)` with the lowest free N; copying `X (copy)` or `X (copy N)` counts from base `X`. Results, run status, checked state and the tab's tiles are not copied: the copy gets an empty tab. The copy is an unsaved edit.
- **Change a study's analysis type.** The read-only Type label and badge at the top of the config panel are removed. Every editable study (`op`, `tran`, `ac`) gets an **Analysis** section whose first row is a **Type** select (`op`, `tran`, `ac`), followed by the tran fields, the AC fields, or (for `op`) a note that the operating point uses the stimulus value at t = 0. The op summary is `.op`. The select is disabled while the study runs or sweeps.
  - The study's `analysis` is replaced with the new type's defaults (none for `op`). The previous analysis of each type is remembered per study for the session, so tran → ac → tran restores the earlier tran settings.
  - When the study has a result, the user confirms first that the result will be cleared and its tiles removed. On confirm, or when there is no result, the result and status are cleared and the study's tab is emptied, so the next run adds tiles for the new type. Cancel reverts the select.
  - Switching to `ac` with device-current probes (not branch currents) shows a banner listing them, with **Delete invalid probes** and **Dismiss**.
  - Switching to `ac` with no source that has an AC magnitude shows a non-blocking note.
- **Read-only note** for other study types names the type.
- **Netlist info** gains `branch_currents`: the current probe entries that have an AC response (voltage sources, inductors, E and H sources), a subset of `currents`.
- **Restoring results** ignores a kept result whose study type differs from the loaded study's type (it ran before a type change).
- Undo of a type change is out of scope (issue #77).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `web-ui`: study list gains a copy action; a study's type becomes editable from a Type select in the Analysis section (with result/tile clearing, per-session analysis memory, invalid AC probe banner and AC source hint); netlist introspection returns branch-current entries; result restoring skips results of another type; config panel section rules and analysis editing requirements change accordingly.

## Impact

- `src/kicadspice/web/static/app.js`: study list copy button, config panel Type select and Analysis section for op, type change flow, banners, read-only note, restore type check.
- `src/kicadspice/web/static/editors.js` (or a small new pure module): copy naming, `.op` summary, invalid-probe and AC-source checks.
- `src/kicadspice/web/static/workspace.js`: emptying a study's tab.
- `src/kicadspice/currents.py`: branch-current entries; `src/kicadspice/web/projects.py`: `branch_currents` in the netlist info response.
- Tests: `tests/test_web.py` (netlist info), node-run JS unit tests, `tests/test_web_templates.py`.
- `docs/usage.md` Web UI section.
- No config format change: a study's `type` and `analysis` are already saved as edited.
