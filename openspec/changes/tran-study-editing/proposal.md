## Why

Transient studies can only be changed by editing the JSON by hand: the UI shows them read-only. Before the UI can run and plot transient studies (`tran-waveform-plots`), it has to be able to create them and adjust them, or the tweak, re-run, look loop would still go through a text editor. This is the second of the four planned changes; its decisions (D19, D22) are recorded in `openspec/changes/archive/2026-11-11-ui-workspace-layout/design.md`.

## What Changes

- `tran` studies get the same editing as `op` studies in the config panel: id, name, probes, parameters and test-harness sources (including **Copy sources from…**).
- A new **Analysis** section for `tran` studies edits `tstep`, `tstop` and `tstart` as free text (SPICE values such as `1u` are allowed) and `uic` as a checkbox. A value the user does not touch keeps its JSON type; clearing `tstart` removes it; other fields in `analysis` are preserved.
- The study list's **+ Add** lets the user choose the new study's type: `op` (as today) or `tran`, which starts with `analysis` `{"tstep": "1u", "tstop": "1m"}`.
- `tran` studies are still **not runnable** from the UI: running and plotting them is the next change. Their run control stays disabled.
- Stimulus (`SIN`/`PULSE`) stays read-only, shown as a badge and preserved on save.
- **`kicadspice run` validation (CLI):** `tstep`, `tstop` and `tstart` must each be a number or a single SPICE value, and `uic` must be `true` or `false`. Today any text is inserted into the `.tran` line unchecked, so a typo such as `"1 u"` silently changes the analysis, and a value containing a line break could add arbitrary netlist lines. This uses the same rule as source `DC` values. Existing configs with numeric values are unaffected.

Out of scope: running or plotting `tran` studies, editing stimuli, changing an existing study's type.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "Test harness sources editing" and "Copy sources between studies" are extended from `op` to `op` and `tran` studies. "Study editing" is replaced by "Op and tran study editing": the same behaviour, extended to `tran` and with a typed **+ Add**. It's a replacement because the old "Non-op study is read-only" scenario can't be kept. A new requirement covers editing the transient analysis.
- `cli-node-voltage`: a new requirement validates transient `analysis` values.

## Impact

- **Code:** `src/kicadspice/web/static/app.js` and `editors.js` (enable editing for `tran`, analysis inputs, typed **+ Add**), `app.css` (analysis fields). `src/kicadspice/cli.py` (`validate_config` checks analysis values, reusing the harness's single-value check).
- **API:** none. Saves already go through `validate_config`, so the new CLI rule also applies to UI saves.
- **Tests:** `tests/test_cli.py` (analysis value validation), `tests/test_web.py` (a `tran` study round-trips through save, a bad `tstep` is rejected).
- **Docs:** `docs/usage.md` (CLI analysis value rule; UI editing of `tran` studies).
