## Why

The config panel is a long column of uppercase headings, and every section's actions sit at its bottom. Seeing one part of a study means scrolling past all the others. Analysis, the setting that defines a `tran` or `ac` study, sits below the probes and parameters. Issue #43 asks for collapsible sections with Analysis at the top.

This is the first of four layout changes: `section-chrome`, then `probe-tables`, `parameter-grid` and `compact-sources`. It builds the section title bar the other three put their contents and actions into.

## What Changes

- **Section title bars.** Each section of an editable study's config (Analysis, Probes, Parameters, Test harness sources) gets a title bar holding, from left to right:
  - an expand/collapse toggle;
  - the section title;
  - a short muted summary (e.g. `3 V · 2 I`, `4 entries`, `tstep 1u · tstop 5m`);
  - the section's copy-from action, right-aligned, where it has one.
- **Collapsible sections (#43).** A collapsed section shows only its title bar. The collapsed state is remembered per browser and per section, and applies to every study and project. Copying into a collapsed section expands it.
- **Copy from… as an icon.** "Copy probes/parameters/sources from…" becomes an icon button in the title bar that opens a menu of the candidate studies with counts. The copy rules and the clash prompt are unchanged. The icon is hidden when there is nothing to copy from.
- **Analysis first.** For `tran` and `ac` studies, Analysis comes right after Name and Description, before Probes.
- **Compact Analysis.** The analysis inputs sit in one row with their captions above them (`tstep`, `tstop`, `tstart`, then the UIC checkbox; or sweep, points, `fstart`, `fstop`). The row wraps when the panel is narrow.
- **Unchanged:** the add buttons and the bodies of Probes, Parameters and Sources stay as they are. The later changes replace them with tables whose last row adds an item. No title bar gets an add button.

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `web-ui`: adds requirements for config panel sections (order, title bars, summaries, collapsing), the copy-from icon menu, and the compact Analysis layout. "Material Symbols icons for icon-only controls" gains the section toggle and the copy-from icon.

## Impact

- `src/kicadspice/web/static/app.js`: the config panel template is reorganized into sections, with Analysis first; collapsed state is stored in browser storage.
- `src/kicadspice/web/static/editors.js`: a section component and a summary helper per section. `CopyFrom` becomes an icon button with a menu, with the same props and event.
- `src/kicadspice/web/static/icons.js`: adds the `content_copy` icon path.
- `src/kicadspice/web/static/app.css`: title bar, menu and compact analysis styles.
- `tests/test_web.py`, `docs/usage.md`.
- No server, API or config format changes.
