## Why

The study configuration panel carries a "Study" group with "Delete study" and "Run" buttons that duplicate the run arrow already on each entry in the study list. Per-study actions belong in one place: the list.

## What Changes

- Remove the "Study" group (heading, "Delete study" and "Run" buttons) from the study configuration panel.
- Add a delete button to each study list entry, beside the existing run arrow. Clicking it asks the user to confirm before the study is removed.
- The run arrow in the list is unchanged.

## Capabilities

### New Capabilities
<!-- none -->

### Modified Capabilities
- `web-ui`: study deletion moves from the configuration panel to the study list entry; the panel no longer offers per-study Run or Delete.

## Impact

- `src/kicadspice/web/static/app.js` (template and CSS-adjacent markup), `src/kicadspice/web/static/app.css` (list button styling).
- No server, API or config-format changes.
