## Why

The Probes section shows each kind as a wrapping row of chips followed by a picker. With several probes, the chips wrap unevenly and the picker floats wherever the last chip ends. A probe can't be renamed without removing it and adding it again, and it can't be added anywhere but the end. This is change 2 of the four-part config panel redesign (after `section-chrome`). It makes probes as compact and directly editable as a small spreadsheet.

## What Changes

- The Probes section shows two tables side by side, **Voltage** and **Current**. Each has a header and one row per probe, in the study's order.
- Each occupied row is an editable cell (the same suggestion combo as today, offering nets or current entries) followed by a remove button (`close`).
- Below the occupied rows, each table has a blank row with the placeholder "+ net" or "+ element". Committing text there appends a probe, and a new blank row appears.
- Editing a cell renames that probe in place. If the new name is already a probe of the same kind (case-insensitive), the edit is refused, the cell reverts, and a short message says why. Clearing a cell and committing removes the probe. Escape reverts an edit that hasn't been committed.
- Row insertion: when the mouse is over the boundary between two rows, or above the first row, a bar shows across the table and a + bubble (`add_circle`) shows at its left end. Clicking the bubble opens a blank, focused row at that position. Committing text inserts the probe there. Leaving the row blank closes it without changing the study.
- No reordering of probes.
- The Combo gains opt-in behaviour for table cells: committing an empty value, and reverting on Escape. Existing Combo uses are unchanged.
- The icon table replaces "probe chip: remove" with "probe table row: remove" (`close`) and adds the insertion bubble (`add_circle`).

There are no changes to the config format, the server or the CLI. The Probes summary, copy-from and waveform tiles keep working as they do today.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: changes the probes paragraph and scenarios of "Editing and running op and tran studies" to describe the tables, adds a "Probe tables" requirement, and updates the icon table in "Material Symbols icons for icon-only controls".

## Impact

- `src/kicadspice/web/static/app.js`: replaces the probes template.
- `src/kicadspice/web/static/editors.js`:
  - adds probe table helpers (`renameProbe`, `insertProbe`) and a `ProbeTable` component;
  - adds the Combo `commitEmpty` and `revertOnEscape` props;
  - the `newProbe`/`newCurrent` refs are no longer needed.
- `src/kicadspice/web/static/app.css`: probe table, insertion bar and bubble styles. Removes the probe chip styles.
- `src/kicadspice/web/static/icons.js` and `vendor/VERSION.txt`: add `add_circle`.
- `tests/test_web.py`: replaces the chip test and adds Node-run tests for rename, duplicate refusal, clear-to-remove and insertion.
- `docs/usage.md`: a short description of the probe tables.
