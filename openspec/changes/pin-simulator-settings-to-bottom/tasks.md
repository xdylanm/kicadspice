## 1. Studies panel footer and inline editor

- [ ] 1.1 In `src/kicadspice/web/static/app.js`, remove the settings `li` from `ul.studies` and add a footer section as the last child of `aside.left`: a header row (gear, "Simulator settings", summary, chevron, `aria-expanded`) that toggles `settingsOpen`, and, when open, the editor body rendered above the header. Verify that `ul.studies` holds only study entries and that clicking the header opens and closes the editor.
- [ ] 1.2 Move the settings editor markup from the config panel's `v-if="settingsOpen"` branch into the footer body unchanged, dropping only its `h3` title, and remove that branch so the config panel always shows the selected study. Verify that with settings open the config panel shows the selected study's editors.
- [ ] 1.3 Stop selecting a study from closing the settings: drop `settingsOpen = false` from the study row click handler and from the `selectedId` watcher, and keep the reset in `loadConfig`. Make the study's `selected` highlight independent of `settingsOpen`. Verify that selecting another study keeps the settings open, and that loading a config shows them closed.

## 2. Layout

- [ ] 2.1 In `src/kicadspice/web/static/app.css`, style the footer as `flex: none` with a top border and an open-state highlight on the header. Give `ul.studies` a minimum height of about two rows (keeping `flex: 1; overflow: auto`). Cap the editor body at 60% of the panel height with `overflow-y: auto`. Verify in the browser that with many options the editor scrolls and two study rows stay visible.
- [ ] 2.2 Add footer-scoped rules so the editor fits at 160 px: stacked `.field` label and select, and option rows whose name and value inputs shrink and wrap with the remove button kept visible. Verify at the minimum panel width that there is no horizontal scrollbar and that every control is usable, including renaming an option without losing focus.

## 3. Docs

- [ ] 3.1 Update item 5 of the web UI walkthrough in `docs/usage.md`: the entry is pinned to the bottom of the studies panel, selecting it opens the editor inline above it (selecting again closes it), and the selected study stays in the config panel. Verify with `grep -rn "pinned above\|in the config panel" docs/usage.md` that no outdated wording remains for the settings.

## 4. Verification

- [ ] 4.1 Run `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings` and verify that all tests pass.
- [ ] 4.2 Check in a browser with `kicadspice serve` on a project under `tests/assets`, covering every scenario in the delta spec: pinned with a short list; list scrolls while the entry stays put; opens inline above the entry with the study still in the config panel; toggle closes it; selecting a study keeps it open; height cap with many options; collapse and expand keep the open state and unsaved edits; fits at 160 px; set PSpice + whole netlist and save gives `psa`; Run all gives the entry no status.
