## 1. Server: parameter values in netlist introspection

- [x] 1.1 In `projects.netlist_info`, add `params: {"components": {...}, "models": {...}}` built from netlistmod element/model params (text as written, `Formula` wrapped in braces, first-wins duplicates, components without named params omitted); keep `models` unchanged; verify with the tests in 1.2
- [x] 1.2 Add tests in `tests/test_web.py`: `clk_pulse` gives `XRV1` `{"R": "100k", "POS": "0.2"}` in order and no entry for `R1`; `attenuverters` gives `__RV1` `{"r": "100k", "position": "0.5"}`; a temp netlist with `XRV1 a b c POT R={2*rr} POS=0.5u` gives `{"R": "{2*rr}", "POS": "0.5u"}`; unavailable netlist has no `params`; existing `models` tests still pass
- [x] 1.3 Add a test that a brace setting taken from the response (e.g. `{"ref": "XRV1", "params": {"R": "{2*rr}"}}` on the temp netlist) is applied by the study parameter path without error and writes `R={2*rr}` back into the edited netlist, proving the round-trip; verify with pytest

## 2. UI: autopopulate on commit

- [x] 2.1 In `editors.js`, add a pure merge helper (add missing params case-insensitively, never overwrite or delete, ignore the blank `""` row) and component/model lookup helpers using the netlist `params` (case-insensitive); expose them to the template
- [x] 2.2 In `app.js`, wire `@commit` (with `commit-on-blur`) on the component `ref` Combo and the model Combo to autopopulate; mark unsaved only when something was added; nothing on load or while the netlist is unavailable
- [x] 2.3 Add the `resetParams` helper and a small **Reset to defaults** button with tooltip (names the params, mentions Ctrl+Z) on component and model entries (replaces params with exactly the part's netlist params, clearing leftovers): shown only while the netlist gives values for the entry's ref/model, disabled when nothing would change; reset is an unsaved edit
- [x] 2.4 Add the reset-only undo stack and a document `keydown` handler for Ctrl+Z / Cmd+Z (ignored in inputs/textareas, skips removed entries, restores params exactly incl. order, unsaved edit); clear it on config/project load
- [x] 2.5 Verify in the browser with `kicadspice serve --root tests/assets` (or a temp copy): picking `XRV1` on `clk_pulse` and `__RV1` on `attenuverters` fills the rows, typing `xrv1` + blur works, existing params are kept, changing ref removes nothing, loading a config adds nothing; reset sets `XRV1` to exactly `R=100k POS=0.2` removing other params, the button is hidden for `R1` and disabled when values match; Ctrl+Z outside inputs undoes resets in reverse order and does nothing to resets while typing in an input; saved file matches the spec scenarios and `kicadspice run` accepts it

## 3. Docs

- [x] 3.1 Update `docs/api.md`: the `netlist` response row and a short paragraph with an example of `params`
- [x] 3.2 Update `docs/usage.md` parameter-rows paragraph: picking a ref or model fills its params from the netlist as written, existing params are kept; **Reset to defaults** and Ctrl+Z undo

## 4. Final check

- [x] 4.1 Run `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`; all pass with no unexpected skips

## 5. Review follow-up

- [x] 5.1 Autopopulate only when the committed ref/model differs (case-insensitive, trimmed) from the value the input held when it gained focus; tabbing through or retyping `xrv1` over `XRV1` on a loaded entry adds nothing and leaves the config clean; verify in the browser alongside the existing 2.5 scenarios still passing
- [x] 5.2 Make the reset button an icon button: the Material Symbols `restore_page` icon (inline SVG, no CDN or font download; keep the Apache-2.0 attribution with it), no text, tooltip and `aria-label` "Restore params to netlist values", same height as the Remove button in both entry types and in light and dark themes; update the `docs/usage.md` wording; verify in the browser (measure both buttons' heights)
