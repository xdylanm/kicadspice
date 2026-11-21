## 1. CLI: study selection and output header

- [ ] 1.1 In `src/kicadspice/cli.py`, make `--study` (help: "run only the studies with this name") and the new `--study-id` (help: "run only the study with this id") an argparse mutually exclusive group. Rework `select_studies` so `--study` returns every exact name match in config order or raises `ConfigError` naming the unmatched name, and `--study-id` returns the one match or raises `ConfigError` naming the unmatched id. Pass both through `main` → `report_run`. Verify with new `tests/test_cli.py` tests:
  - Single name match
  - Shared name runs both studies, in config order
  - `--study-id` match
  - Unknown name fails
  - Unknown id fails
  - Both flags together: nonzero exit, stderr mentions the conflict
  - Duplicate names pass validation
  - A study with a `description` runs unchanged
- [ ] 1.2 Change `render_text` so each section header is `== <name> (<type>) ==`, getting the type from the selected studies without adding keys to the `--json` result entries. Update the existing header assertions in `tests/test_cli.py`. Add a test that a study with id `k7q2m9xd` doesn't show its id in the text output, and that `--json` entries still have `id` and `name` and no new keys.

## 2. CLI: CSV file naming

- [ ] 2.1 Add `kebab_name(name, fallback)` and `study_file_stem(study)` to `cli.py` (design §3), with a comment pointing to the JS copy in `workspace.js`. Verify with unit tests for:
  - `"Transient analysis"` → `transient-analysis`
  - `"  Clock / 10 MHz!"` → `clock-10-mhz`
  - `"***"` with id `t1` → `t1`
- [ ] 2.2 Plan the CSV names for every probe of the selected `tran` studies before running. Add `_<sanitized id>` to any name shared by two or more probes. Make `_write_tran_csv` take the planned file name (design §4). Update the existing CSV-name tests in `tests/test_cli.py` and any others that check `<id>.<probe>.csv` (e.g. `tests/test_currents.py`, `tests/test_stimulus_sim.py`, `tests/test_harness.py`). Add tests:
  - `transient-analysis_tran__Vout.csv`
  - `step-response_tran_I_Q1_c_.csv`
  - Two `Check` studies (ids `a1`, `b2`) probing `/out` → `check_tran__out_a1.csv` and `check_tran__out_b2.csv`
  - `--study-id a1` alone → `check_tran__out.csv`

## 3. Server: CSV download name

- [ ] 3.1 In `src/kicadspice/web/runs.py` (and `web/projects.py` if the run head needs the type), make `Run.csv_name` return `<kebab-name>_<type>_<sanitized-probe>.csv` using `study_file_stem`, with the name from when the study ran. Leave the run API response keys unchanged. Update the existing `Content-Disposition` assertions in `tests/test_web.py`, and add one for a study named `Step response` → `step-response_tran__out.csv`.

## 4. Web UI: hide the id, generate ids

- [ ] 4.1 In `src/kicadspice/web/static/app.js`:
  - Replace `uniqueId()` with `newStudyId(taken)`: 8 characters from `0-9a-z` via `crypto.getRandomValues`, drawn again on a collision (design §2).
  - Remove the ID field from the editor, and remove `renameStudy`, plus `moveKey` if it's then unused.
  - Remove `renameStudyTiles` from `workspace.js` and its import.

  Verify in the browser that adding three studies gives three different 8-character ids in the saved file, and that existing ids are unchanged after a save.
- [ ] 4.2 Study list: show the name and a type badge for every study, with no `<small>` id. Make the checkbox `aria-label`, run and delete tooltips, the delete `confirm()` text, the copy-sources options and the add-tile menu labels (`name (type)`) use the name, falling back to "Untitled", never to the id. Verify in the browser that no study id appears anywhere in the studies panel, config panel or add-tile menu.
- [ ] 4.3 In `src/kicadspice/web/static/workspace.js`:
  - Tile headers show the study name and type instead of `<small>{{ tile.study }}</small>`, for both values and waveform tiles.
  - The PNG title becomes `name (type) — probe`.
  - Add a `kebabName` mirroring the Python rule (with a comment pointing to `cli.py`), and change `exportName` to produce `<kebab-name>_<type>_<probe>.<ext>` from the study.

  Verify in the browser that a tran study named `Step response` exports `step-response_tran__out.png` and `.csv`, and that its tile header shows `Step response` and `tran` but not the id.

## 5. Web UI: description editor

- [ ] 5.1 Add the description display and editor between Name and Probes (design §6):
  - Show the text with a "(click to edit)" hint, or the "Add a description..." hint when there's no text.
  - Click, or Enter/Space when focused, opens a focused textarea.
  - Blur commits only when the text changed; a whitespace-only description removes the key.
  - Esc discards. Enter inserts a newline.
  - Changing the selected study closes the editor without committing.

  Add the `.hint` (muted colour) and `pre-wrap` styles to `app.css`. Verify in the browser:
  - Hint contrast in light and dark themes
  - A two-line description saves and reloads with its line break
  - Esc leaves no unsaved-edit marker
  - Clearing removes `description` from the saved file
- [ ] 5.2 Add a `tests/test_web.py` test that saving a config with a per-study `description` (including a line break) round-trips unchanged, and that a study without one has no `description` key after the save.

## 6. Docs

- [ ] 6.1 Update `docs/usage.md`:
  - `--study <name>` and `--study-id <id>` with an example
  - The `== name (type) ==` header in the sample output
  - The new CSV naming rule with examples, including the `_<id>` clash suffix
  - Item 8's export names
  - The per-study `description` in a config example and in the web UI walkthrough
  - Remove mentions of editing the study id
- [ ] 6.2 Update `docs/api.md`: the CSV download file name (`Content-Disposition`) and the example names (`tran.I_Q1_c_.csv`, `tran._Vout.csv`). Keep the JSON result shapes as they are. Verify with `grep -n "<study>\.\|tran\._\|tran\.I_" docs/` that no old-style names are left.

## 7. Final check

- [ ] 7.1 Run `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings` and verify all tests pass with no unexpected skips. Run `grep -rn "s\.id }}\|tile\.study }}\|renameStudy" src/kicadspice/web/static --exclude-dir=vendor` and verify no displayed-id bindings remain.
