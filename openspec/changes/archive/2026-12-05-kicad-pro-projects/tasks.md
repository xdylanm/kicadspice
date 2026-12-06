## 1. Listing

- [x] 1.1 In `list_projects`, keep a `.kicad_sch` only when a sibling `<stem>.kicad_pro` (a regular file inside the root) or `<stem>.json` exists, keeping the temporary-copy and symlink checks; verify with the existing listing tests
- [x] 1.2 Add `test_web.py` tests using a copy of `tests/assets/hier`: root listed and sub-sheets not; a sub-sheet with a `.json` listed; an `_autosave-hier.kicad_sch` not listed; a lone `x.kicad_pro` not listed; a config-only schematic (`rc_lowpass`) listed; a `.kicad_pro` symlinked from outside the root doesn't qualify a schematic. Verify they pass
- [x] 1.3 Add a test that the config, netlist and status endpoints still accept an unlisted sub-sheet path; verify it passes

## 2. Docs

- [x] 2.1 Update `docs/usage.md` (the `--root` note and UI step 1) and `docs/api.md` (`GET /api/projects`) to say which schematics are listed; verify by reading the rendered sections

## 3. Check

- [x] 3.1 Run the full test suite with ngspice 47 and `openspec validate kicad-pro-projects --strict`; verify both pass
