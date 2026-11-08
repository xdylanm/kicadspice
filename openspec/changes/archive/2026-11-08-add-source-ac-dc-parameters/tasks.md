## 1. CLI configuration and application

- [x] 1.1 Extend parameters validation in `src/kicadspice/cli.py` so entries may carry `dc`/`ac` (keys matched in any case, last spelling wins), need at least one of `value`/`params`/`dc`/`ac`, and require non-empty strings; verify with new pytest cases (dc-only accepted, empty/non-string rejected, bare `ref` rejected)
- [x] 1.2 Extend `_apply_parameter` to call `set_dc` then `set_ac` between `value` and `params`, wrapping `SpiceNetlistError` with ref and setting name; verify with a test that sets `dc`/`ac` on a source and checks the temporary netlist/operating point, and a test that `dc` on a resistor yields a study error naming the ref and `dc`
- [x] 1.3 Verify `DC`/`Ac`/`dc` spellings produce the same result, and that the last of several spellings wins (pytest)

## 2. Web UI

- [x] 2.1 In `src/kicadspice/web/static/app.js`, show DC and AC inputs in a parameter row when the ref starts with `V`/`I` (case-insensitive) or the entry already has a `dc`/`ac` key (any case), labelled "DC"/"AC"; write lowercase for new keys, edit existing keys in place, empty text deletes the key; verify in the browser: shown for `V1`, hidden for `R1`, appear after changing ref to `I2`
- [x] 2.2 Add tests for the server save round-trip preserving `dc`/`ac` entries, and verify the UI end to end against a project with a V source: set DC, save, run, see the changed probe value
- [x] 2.3 Add the warning style (and tooltip) for `dc`/`ac` present on a non-`V`/`I` ref in `app.js`/`app.css`; verify in the browser that a loaded `{"ref": "R1", "dc": "5"}` shows a highlighted DC input that disappears from the saved JSON once cleared

- [x] 2.4 Hide the `value` input for `V`/`I` refs unless a value is stored (then show it highlighted), and start new rows without an empty `value`; verify in the browser: `V1` row has no value input, `R1` does, stored `{"ref":"V1","value":"5"}` shows it highlighted

## 3. Documentation

- [x] 3.1 Document `dc`/`ac` in the Parameter Overrides section and UI instructions of `docs/usage.md` (example `{"ref": "V1", "dc": "5", "ac": "1"}`, order of application, no extra validation); verify the example config passes `kicadspice run`
- [x] 3.2 Run the full pytest suite and `openspec validate add-source-ac-dc-parameters` and verify both pass
