## 1. Plugin

- [ ] 1.1 Add `"schematic"` to the action's `scopes` in `kicad_plugin/plugin.json`; verify by updating `test_plugin_json_declares_one_pcb_button` (renamed for both editors) to expect `["pcb", "schematic"]` and checking the manifest is still valid JSON with the same identifier and icons.
- [ ] 1.2 In `kicad_plugin/plugin.py`, find the project from the open board and otherwise from the open schematic, treating a failed schematic query as none, and report "No board or schematic open" when neither is open; keep the "KiCad API not reachable" error for a failed connection. Verify with tests in `tests/test_kicad_plugin.py` using a fake kipy `KiCad`: board only, schematic only, board failing then schematic, schematic query raising, nothing open.
- [ ] 1.3 Update the plugin's own texts (module docstring, `GUIDE_HINT` section name, the API help naming the per-version setting); verify by reading them and by `test_plugin_does_not_import_kicadspice` still passing.

## 2. Docs

- [ ] 2.1 In `docs/usage.md`, rename the section to "KiCad plugin" and update it: the button's editors per KiCad version (PCB editor in 9 and 10; PCB and schematic editors in 11), the plugins folder for `11.0`, that **Enable KiCad API** must be turned on in each KiCad version, and the per-version setting under "No button"; verify any link or reference to the old section name is updated (`grep -rn "PCB editor plugin"`).
- [ ] 2.2 Update `kicad_plugin/README.md` to match; verify it reads consistently with the usage section.

## 3. Check

- [ ] 3.1 Run the full test suite and verify it passes.
