## Why

Test harness sources are the last part of the config panel still drawn as nested boxes. Each source is a bordered card with two wrapping rows. Every field carries its own caption (`DC`, `AC`, `phase`), so the captions repeat on every source, and at the default 380 px panel width the rows wrap into three or four lines. A plain DC rail, the most common source, takes about as much height as a pulse source.

This is change 4 of the four-part config panel redesign, after `section-chrome`, `probe-tables` and `parameter-grid`. It gives sources the same flat, captions-once look as the probe tables and the parameter grid.

## What Changes

- **One table.** The Test harness sources section becomes one table with a header row shown once, with the columns *name | + net | − net | DC | AC | ∠ | remove*.
  - Each source's fields sit in those columns on its first line, without per-field captions. The header names each column, and every input keeps its tooltip and accessible name.
  - Thin separators between sources replace the bordered boxes. Text is 12 px, like the probe tables and the parameter grid.
- **Stimulus line.** A source with a stimulus has a second line, indented under the name, that holds:
  - the function picker;
  - the one-line SPICE summary;
  - the sparkline;
  - the expand toggle.
- **DC-only sources take one line.** A source without a stimulus shows just its first line. While focus is inside that source, a second line shows its function picker set to "DC only", so you can choose a stimulus. This works like the parameter grid's "+ param" line.
- **AC always shown.** The AC and ∠ columns show on every study type the UI edits, as they do today. A loaded `AC` the UI can't show still appears as a read-only warning badge, now spanning the AC and ∠ cells.
- **Expanded editor.** The stimulus editor opens below the source's lines, across the table's full width. The open source is marked with an accent bar at its left edge, instead of the accent border it has today. At most one source is open at a time, as today.
- **Add row.** The **+ Add source** button becomes a blank row at the bottom of the table with the placeholder "+ source". This matches the probe tables and the parameter grid's "+ new" row. Committing a name in it appends a source with that name, negative net `GND` and no DC, then focuses the new source's positive net.
- **Warnings unchanged.** The unknown-net and name-clash warnings stay on the affected cells.
- **Style cleanup.** Sources were the last user of the old `.param` box styles, so those styles are removed.

The config format, server, CLI, copy-sources, stimulus editing rules and preview are unchanged. Read-only display of sources for other study types is unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`:
  - New requirement **Source table**, covering the table, its columns and header, the stimulus line, the add row and the expanded editor's placement.
  - **Test harness sources editing**: the "Collapsed row" paragraph points to the source table, and adding a source goes through the add row.
  - **Editable field typography**: the source's DC, AC and phase are table cells now, with no captioned labels, and they follow the table's 12 px text.
  - **AC values on parts and sources**: the sources part names the AC and ∠ columns.

## Impact

- `src/kicadspice/web/static/app.js`: the sources template.
- `src/kicadspice/web/static/editors.js`: possibly a small `SourceTable` component, built in the same way as `ProbeTable` and `ParameterGrid`, plus an add-row helper.
- `src/kicadspice/web/static/app.css`: source table styles. The `.param` rules and the `.param.source` rules are removed.
- `tests/test_web.py`: static and Node tests for the new layout and the add row. Tests that look for the old markup are updated.
- `docs/usage.md`: the sources description.
