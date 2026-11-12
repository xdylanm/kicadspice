## 1. CLI analysis validation

- [ ] 1.1 Rename `harness._is_bare_value` to public `is_bare_value` and update its callers; verify `pytest tests/test_harness.py` passes
- [ ] 1.2 In `cli.validate_config`, reject `tstep`, `tstop` and `tstart` values that are neither a non-boolean number nor a string `is_bare_value` accepts, and a `uic` that is not a boolean, with a message naming the study, field and value; add `tests/test_cli.py` tests for `"1u"` and numbers accepted and for `"1 u"`, a line-break injection and `"uic": "yes"` rejected; verify `pytest tests/test_cli.py` passes
- [ ] 1.3 Add a `tests/test_web.py` test that saving a config with a `tran` study whose `tstep` is `"1 u"` is rejected with that message and leaves the file unchanged, and that a `tran` study with string analysis values round-trips; verify `pytest tests/test_web.py` passes

## 2. UI editing for tran studies

- [ ] 2.1 Split `editable` and `runnable` into `EDITABLE_TYPES` (`op`, `tran`) and `RUNNABLE_TYPES` (`op`) per design D-C1, so the config panel edits `tran` studies while the run arrow, checkbox, **Run all** and **+ Add tile** stay `op`-only; verify by selecting the `clk_pulse` `tran` study: probes, parameters and sources are editable, its list entry shows the `tran` badge and a disabled checkbox, and **Run all** skips it
- [ ] 2.2 Add the Analysis section (`tstep`, `tstop`, `tstart` text inputs, `uic` checkbox) with `analysisValue` and `setAnalysis` per design D-C2; verify each "Transient analysis editing" scenario in the browser, checking the saved file on disk
- [ ] 2.3 Replace **+ Add** with an "+ Add study…" select offering `op` and `tran` (design D-C3); verify adding a `tran` study with probe `/Vout` saves with `analysis` `{"tstep": "1u", "tstop": "1m"}` and is accepted by `kicadspice run`
- [ ] 2.4 Check the Analysis section and the typed add control at the config panel's 280 px minimum width; verify no horizontal scrolling

## 3. Verification and docs

- [ ] 3.1 Re-check by hand in the browser the modified web-ui scenarios for `tran` studies: sources edit, stimulus badge preserved, removing the last source, copying sources from `op` into `tran`, and other types read-only; verify all pass and the saved files match
- [ ] 3.2 Update `docs/usage.md`: the CLI analysis value rule, editing `tran` studies in the UI (Analysis section, typed **+ Add**), and that running them from the UI comes later; verify the doc matches the behaviour
- [ ] 3.3 Run the full `pytest` suite with ngspice 47 (`NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice`) and `openspec validate tran-study-editing --strict`; verify both pass with no ngspice-47 skips
