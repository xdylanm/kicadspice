## 1. Plugin

- [x] 1.1 Add `"schematic"` to the action's `scopes` in `kicad_plugin/plugin.json`; verify by updating `test_plugin_json_declares_one_pcb_button` (renamed for both editors) to expect `["pcb", "schematic"]` and checking the manifest is still valid JSON with the same identifier and icons.
- [x] 1.2 In `kicad_plugin/plugin.py`, find the project from the open board and otherwise from the open schematic, treating a failed schematic query as none, and report "No board or schematic open" when neither is open; keep the "KiCad API not reachable" error for a failed connection. Verify with tests in `tests/test_kicad_plugin.py` using a fake kipy `KiCad`: board only, schematic only, board failing then schematic, schematic query raising, nothing open.
- [x] 1.3 Update the plugin's own texts (module docstring, `GUIDE_HINT` section name, the API help naming the per-version setting); verify by reading them and by `test_plugin_does_not_import_kicadspice` still passing.

## 2. Docs

- [x] 2.1 In `docs/usage.md`, rename the section to "KiCad plugin" and update it: the button's editors per KiCad version (PCB editor in 9 and 10; PCB and schematic editors in 11), the plugins folder for `11.0`, that **Enable KiCad API** must be turned on in each KiCad version, and the per-version setting under "No button"; verify any link or reference to the old section name is updated (`grep -rn "PCB editor plugin"`).
- [x] 2.2 Update `kicad_plugin/README.md` to match; verify it reads consistently with the usage section.

- [x] 2.3 Give the install notes per KiCad version (#95, release plan > Docs): in `docs/usage.md` a table with one row each for 9.0, 10.0 and 11.0 (Linux and Windows plugins folders, editors with the button), version-neutral steps, and one statement that **Enable KiCad API** and the Linux interpreter are set per version; mirror it briefly in `kicad_plugin/README.md`; verify by reading both.

## 3. Check

- [x] 3.1 Run the full test suite and verify it passes.

## 4. Re-test findings (KiCad 9 and 10)

- [x] 4.1 Treat a project with no folder or name as no board, and on a KiCad older than 11 (or an unknown version) make the "No board or schematic open" message say to open the project's board in the PCB editor; verify with fake-KiCad tests: board with an empty project and schematic query raising on version 9 (message names the PCB editor), the same on version 11 (generic message), and version unreadable.
- [x] 4.2 Log every run: append an entry (time, KiCad version when known, project source board/schematic, project path, outcome and launcher output) to the log, dropping older entries past about 64 KB; the error dialog still names the log. Verify with tests: a successful run adds an entry and shows no dialog; a failure adds an entry and shows the dialog; the log is trimmed past the limit.
- [x] 4.3 When the launcher exits 0 but its output says it could not open a browser, show an error dialog with that output (it names the URL); verify with a test using a fake run result.
- [x] 4.4 Docs: in KiCad 9 and 10 the button also appears in the schematic editor but works only while the board is open in the PCB editor (update the table's "Button in" column and the troubleshooting list, including the log now recording every run); verify by reading the section.
- [x] 4.5 Run the full test suite and verify it passes.

## 5. PCB scope by default (second re-test)

- [x] 5.1 Set `plugin.json`'s scopes back to `["pcb"]` and add a test that the same manifest with `"schematic"` added is still one valid action (the KiCad 11 edit); verify with the plugin tests.
- [x] 5.2 Docs: table "Button in" is the PCB editor for 9.0, 10.0 and 11.0; an optional KiCad 11 step to change `"scopes": ["pcb"]` to `["pcb", "schematic"]` and restart KiCad, warning not to do it on 9 or 10; remove the 9/10 schematic-editor wording; mirror in `kicad_plugin/README.md`; verify by reading both and `grep -n schematic` in the section.
- [x] 5.3 Plugin texts: the "No board or schematic open" messages still fit with the PCB scope (KiCad 11 with the edit, and 9/10 with an empty board); verify by reading `plugin.py`.
- [x] 5.4 Run the full test suite and verify it passes.
