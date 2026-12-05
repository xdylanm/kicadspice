## 1. Building blocks

- [x] 1.1 Add `add_circle` to `icons.js` from Material Symbols Outlined 24px, list it in `vendor/VERSION.txt` and add it to `SPEC_ICONS` in the tests. Verify that the icon tests pass.
- [x] 1.2 Add the pure helpers `renameProbe(list, index, text)` and `insertProbe(list, index, text)` to `editors.js`. Each returns `same`/`changed`/`removed`/`duplicate`/`empty`, compares case-insensitively and trims. Verify with Node tests for: rename in place, unchanged name, clear-to-remove, duplicate refused with the list untouched, append at `list.length`, insert at 0 and in the middle, and blank insert.
- [x] 1.3 Add the opt-in `commitEmpty` and `revertOnEscape` props to `Combo`. Verify with static checks, and that the existing Combo tests still pass, which shows the default behaviour is unchanged.

## 2. ProbeTable component

- [x] 2.1 Add `ProbeTable` to `editors.js`:
  - a header row, then one keyed row per probe (a Combo cell with an accessible name such as "Voltage probe /out", the `I(<name>)` tooltip for currents, and a `close` remove button named "Remove voltage probe /out" or "Remove current probe R1"), then the blank row with its placeholder;
  - the `edit(fn)` emit;
  - the `role="status"` duplicate message, cleared on the next input or commit;
  - focus moving to the blank row after an Enter rename or append.

  Verify with a static test of the template, and with Node tests of the message text ("/OUT is already a voltage probe").
- [x] 2.2 Add row insertion: an `.insert-zone` at the top of each occupied row with a bar and an `add_circle` bubble (`tabindex="-1"`, tooltip and accessible name "Insert <kind> probe above <name>"), the `inserting` state, a focused blank row at that index, insert on commit, close on an empty blur or on Escape, at most one open, and the row kept open after a duplicate. Verify with a static test that the blank row has no zone, and in the browser.

## 3. Panel integration

- [x] 3.1 Replace the probes template in `app.js` with two `ProbeTable`s in a `.probe-tables` grid, wired to `probeOptions`/`currentOptions` and to `editableProbes`. Remove `newProbe`, `newCurrent`, `addProbe`, `removeProbe` and their uses. Replace `test_probe_chip_remove_buttons_use_close` with a table test. Verify that the full test suite passes.
- [x] 3.2 Style the tables in `app.css`:
  - the 2-column grid, flex rows (cell grows, 20 px remove button, 12 px text), compact rows with thin separators and ellipsized cells;
  - the insertion bar and bubble;
  - the warning message, in light and dark themes.

  Remove the unused probe chip rules. Verify in the browser at 380 px and 280 px panel widths.
- [x] 3.3 Browser walkthrough on the preview server, covering every spec scenario: append, rename, duplicate in a cell and in the blank row, clear-to-remove, Escape, remove button, insert in the middle and above the first row, an abandoned insert leaving no unsaved edit, no bar above the blank row, suggestions excluding used names, copy-from still filling the tables, and save writing the expected `probes`.

## 4. Docs and checks

- [x] 4.1 Update the probes part of the web UI walkthrough in `docs/usage.md`: the tables, the blank row, renaming, clearing to remove, and the insertion bubble. Verify that the text matches the spec.
- [x] 4.2 Run the full test suite with `NGSPICE_EXE` set to ngspice 47, and confirm that it passes.
