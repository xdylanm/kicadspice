## 1. Backend: DC as a SPICE value

- [x] 1.1 In `src/kicadspice/harness.py`, let `validate_sources` accept a non-empty string `DC`, validated by parsing a throwaway one-line netlist through netlistmod (single element, `dc` present, no `ac`, no `stimulus`, no newline); keep numbers as is and still reject bools; verify with pytest cases: `"450m"`, `"1k"`, `"{2*3}"` accepted; `"abc!"`, `"5 R1"`, `"5 AC 1"`, `"5 SIN(0 1 1)"`, `""`, `"5\nR1 a 0 1k"` and `true` rejected with a message naming the source
- [x] 1.2 Verify `render_source` emits a string `DC` as written and a numeric `DC` exactly as before (pytest), and that an `op` study with DC-only sources runs through the harness (extend an existing harness test, or use a small test asset with no supply sources) with the probed value reflecting the rails

## 2. Web UI: sources editor

- [x] 2.1 In `src/kicadspice/web/static/app.js` (and `app.css`), add a "Test harness sources" group to the `op` study panel with add/remove rows (name, positive net, negative net defaulting to `GND`, DC), nets from the netlist's net names with free text allowed; write `DC`, preserve existing key spelling and unedited numeric values, delete the `sources` key when emptied; verify in the browser: add three rails, save, and the file contains the expected `sources`; `kicadspice run` accepts it
- [x] 2.2 Show a read-only `SIN`/`PULSE` badge for sources with a `stimulus`, preserve it and any unedited fields on save, and show `tran` study sources read-only without edit controls; verify in the browser with `clk_pulse.json` (load, edit another field, save, `git diff` shows the `tran` study unchanged)
- [x] 2.3 Add the unknown-net and name-clash warnings (highlight and tooltip, non-blocking, `GND`/`0` exempt, case-insensitive, off when the netlist is unavailable); verify in the browser: `/NOPE` flagged, `GND` and `0` not, a source named `1` flagged against `V1`, no warnings with the `.cir` missing
- [x] 2.4 Add the "Copy sources from…" action with merge and the single clash choice (Skip, Overwrite, Keep both with `_copyN` naming, Cancel), hidden when no other study has sources; verify in the browser against each scenario in `specs/web-ui/spec.md` (including a second Keep both producing `_copy2` and the copy being independent of the source study)

## 3. Tests, docs and checks

- [x] 3.1 Add a server save round-trip test: a config with sources (numeric DC, string DC, stimulus) loads and saves unchanged apart from an edited field, and a config with an invalid string `DC` is rejected without writing (pytest)
- [x] 3.2 Update `docs/usage.md`: `DC` accepts a number or SPICE value string with the `450m` example, sources work for `op` studies, and the UI sources section (editing, copy-merge, warnings, stimulus read-only); verify the documented example config passes `kicadspice run`
- [x] 3.3 Run the full pytest suite and `openspec validate add-op-study-sources-ui` and verify both pass
