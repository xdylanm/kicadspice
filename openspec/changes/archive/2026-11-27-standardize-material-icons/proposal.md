## Why

The web UI draws its icon buttons with assorted Unicode glyphs (`«`/`»` chevrons rotated with CSS, `▶`, `×`, `⚙`, `▲`/`▼`, `✓`/`✗`/`…`) next to one Material Symbols SVG (the reset-params `restore_page`). They differ in weight, size and meaning: for example `×` means "delete", "remove" and "close". Issue [#39](https://github.com/xdylanm/kicadspice/issues/39) asks to standardize on Material icons.

Source: https://github.com/xdylanm/kicadspice/issues/39

## What Changes

- Every icon-only control in the web UI shows a Material Symbols (Outlined) icon instead of a Unicode glyph:
  - Studies and Config panels: the collapse button shows `left_panel_close`, and the collapsed rail's expand control shows `left_panel_open`.
  - Simulator settings entry: a `settings` gear, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open.
  - Source stimulus toggle: `expand_content` while collapsed and `collapse_content` while expanded.
  - Deleting an item uses `delete` (trash can). This covers delete study, remove simulator option, remove PWL point, remove source, and the text **Remove** button on component/model parameter entries, which becomes an icon button. Removing a probe chip uses `close`, and removing a single param row uses `remove` (minus).
  - Per-study run button: `play_circle`.
  - Decided under "others": closing a workspace tile and dismissing a notice show `close`; tile move up/down show `arrow_upward`/`arrow_downward`; study run status shows a spinning `progress_activity` (running), `check_circle` (ok) and `error` (error); reset-params keeps `restore_page`.
- The panel collapse toggles and rails show a bare icon with no button box, and remain keyboard-focusable.
- Icon-only buttons keep their existing tooltips and accessible names. Buttons that lacked one get one (the former text **Remove** button and the param-row `×`).
- Icons are bundled as inline SVG, so the UI still needs no network access.
- Out of scope: text-labelled buttons (Save, Reload, Overwrite, Run selected/all, Fit, X/Y, "+ Add …", Export netlist, Refresh, copy-prompt choices) stay text.

## Capabilities

### New Capabilities

### Modified Capabilities
- `web-ui`: adds a requirement that icon-only controls use the listed Material Symbols icons with tooltips and accessible names, and updates the reset-params requirement to refer to the entry's delete button instead of its **Remove** text button.

## Impact

- `src/kicadspice/web/static/`: new `icons.js` module; `app.js`, `workspace.js` and `app.css` markup and styles; `vendor/VERSION.txt` attribution.
- `tests/test_web.py`: static-asset checks.
- No server, API or config-format changes, and no new runtime dependency.
