## 1. Test fixture

- [x] 1.1 Add `tests/assets/param_divider/` by copying `basic_R_divider`. Its schematic gets a `.param` text directive (`n=2`, `m=2`, `R_base=10k`) and resistor values `{n*R_base}` / `{m*R_base}`, and its checked-in `param_divider.cir` matches (`.param` lines, `R1 VCC /Vout {n*R_base}`, `R2 /Vout 0 {m*R_base}`, `V1 VCC 0 DC 5`). Leave out backups and any `.json` config unless a test needs one. Verify that netlistmod loads the `.cir` and lists `n`, `m` and `R_base` in `Netlist.params`.

- [x] 1.2 Add `tests/assets/sallen_key_param/` by copying `sallen_key`: same nets, TL072 through `jellybean.lib` (not committed), and no `-backups` or lock files. Its schematic and `.cir` use `.param R=10k C=10n m=1 n={sqrt(2)}`, input resistor `{m*R}`, second resistor `{R/m}`, feedback capacitor (resistor junction to `/OUT`) `{n*C}` and ground capacitor (non-inverting input to `GND`) `{C/n}`. Add a config with harness sources like `sallen_key.json`. Verify that netlistmod loads the `.cir` and `Netlist.params` lists `R`, `C`, `m` and `n`.

## 2. CLI: validation

- [x] 2.1 In `cli.py`, route entries with `param` to a new `_validate_param_entry`. It requires a non-empty string `param` and `value`, and rejects `ref`/`model` alongside `param` and any `params`, `dc` or `ac` key (any case). Broaden the ref/model exclusivity message to cover `param`. Verify with `tests/test_cli.py` tests for each "Malformed .param entry" and "More than one entry kind" example, and for acceptance of `{"param": "not_in_netlist", "value": "{a*b}"}`.

## 3. CLI: applying entries

- [x] 3.1 Add `_apply_param_entry`, which uses `netlist.params.set(name, value)` and re-raises `SpiceNetlistError` naming the param. Dispatch it first in `_apply_parameter`. Verify with unit tests on the private netlist text:
  - an existing `.param` is replaced (`r_base` → `R_base`, no duplicate);
  - a new name is added;
  - `n*2` is refused with an error naming `n` that includes netlistmod's reason;
  - the `.cir` on disk is unchanged.
- [x] 3.2 Add ngspice simulation tests against `param_divider`. Verify:
  - the baseline `/Vout` is 2.5 V;
  - `{"param": "n", "value": "3"}` gives 2 V;
  - `[{"param": "k", "value": "3"}, {"ref": "R2", "value": "{k*R_base}"}]` gives 3 V;
  - a harness study (with `sources`) picks up the `.param` override;
  - two studies with different `n` each use their own value;
  - `{"param": "R_base", "value": "{undefined_name*2}"}` fails only its own study, with the simulator output, while another study succeeds and the exit status is nonzero.

- [x] 3.3 Add placement tests on the private netlist text. On `basic_R_divider`, `{"param": "k", "value": "2"}` puts `.param k=2` on the line right after `.title`. On `param_divider`, a new `k` goes right after the last `.param` line.
- [x] 3.4 Add an ngspice AC test on `sallen_key_param`, skipped when `jellybean.lib` is unavailable, as for `sallen_key`. At f0 = 1/(2π·10k·10n) ≈ 1591.5 Hz, the phase must be −90° ± a few degrees in every case. The magnitude must be ≈ 0.707 without entries, ≈ 1.0 with `n=2`, and ≈ 0.8 with `m=2, n=2`, each within a few percent. Read f0 through a narrow `lin` sweep or by interpolation.

## 4. Web server

- [x] 4.1 Add `param_defs` (name as first spelled → effective value text through `_setting_text`, netlist order) to `netlist_info` in `web/projects.py`. Verify with `tests/test_web.py`:
  - `param_divider` gives `{"n": "2", "m": "2", "R_base": "10k"}` in order;
  - `sallen_key_param` gives `"n": "{sqrt(2)}"`;
  - `basic_R_divider` gives `{}`;
  - a temporary netlist with `.param n=2` then `.param N={2*m}` gives `{"n": "{2*m}"}`.
- [x] 4.2 Make `create_config` start its `op` study with `parameters` built from the netlist's `.param` definitions, through a helper shared with `netlist_info`. A missing or unreadable netlist, or one without `.param`, leaves out `parameters` and still succeeds. Verify with `tests/test_web.py`: `param_divider` gives `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]` and the CLI accepts the config; `basic_R_divider` and a schematic without a netlist give no `parameters`.
- [x] 4.3 Add a test that a config saved through `PUT /api/projects/config` with a `{"param": "n", "value": "3"}` entry round-trips unchanged and is accepted by the CLI's config validation.

## 5. Web UI

- [x] 5.1 In `editors.js`, add:
  - `isParamEntry` and `addParamEntry` (pushes `{param: "", value: ""}`);
  - `paramDefOptions(index)` (netlist `param_defs` names minus the study's other `.param` names, case-insensitive);
  - `fillParamValue(p, text, was)` (fills an empty value on commit of a defined name; does nothing when the name is unchanged).

  Restrict `refOptions` and `modelOptions` to their own entry kinds. Export the new helpers. Verify with source-level tests in `tests/test_web.py`, following the existing static-check style.
- [x] 5.2 Extend `canReset`, `resetIsNoop`, `resetEntry` and `undoReset` so that a `.param` entry resets and undoes its `value` from `param_defs`, in the same history. Verify with a source-level test, and by hand: reset `R_base` from `47k` to `10k`, then Ctrl+Z restores `47k`.
- [x] 5.3 In `app.js`, add the **+ Add .param** button next to the existing add buttons and a `.param` entry template. The template has a name Combo (`commit-on-blur`, `@commit` → `fillParamValue`), a value input, a reset button (`class="reset-params"`, `restore_page` icon, title and aria-label "Restore value to netlist value") before the Remove button, and no params, DC or AC inputs. Update `test_reset_button_precedes_delete_button_in_param_entry_rows` to expect three reset buttons. Verify by hand in the UI on `param_divider`: add `.param` → pick `n` → value fills with `2` → set `3` → save → the file holds `{"param": "n", "value": "3"}` and Run shows `/Vout` = 2 V.

- [x] 5.4 In `app.js` `addStudy`, start the new study's `parameters` with `{param, value}` entries from `netlist.param_defs` when the netlist is available (none otherwise). Nothing is added on load or when netlist info arrives. Verify with a source-level test, and by hand on `param_divider`: adding a `tran` study shows the three `.param` entries as an unsaved edit; reopening the project adds nothing to existing studies.

## 6. Docs and full check

- [x] 6.1 In `docs/usage.md` → Parameter Overrides, add a short `.param` subsection with the issue's example. It covers replace-or-add, braces for expressions, that new variables go after existing `.param` lines, the UI's **+ Add .param**, and that new studies start with the netlist's `.param` values. In `docs/api.md`, add `param_defs` to the netlist response row and its description, with an example. Verify that the docs render and the examples match the implemented behaviour.
- [x] 6.2 Run the full suite with `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`. Verify that all tests pass with no new skips.
