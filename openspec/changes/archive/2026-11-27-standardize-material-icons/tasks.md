## 1. Icon module

- [x] 1.1 Create `src/kicadspice/web/static/icons.js` exporting `ICONS` (Material Symbols Outlined 24px `d` paths for `left_panel_open`, `left_panel_close`, `settings`, `bottom_panel_open`, `bottom_panel_close`, `expand_content`, `collapse_content`, `delete`, `play_circle`, `close`, `arrow_upward`, `arrow_downward`, `progress_activity`, `check_circle`, `error`, `restore_page`), copied from `google/material-design-icons` `symbols/web/<name>/materialsymbolsoutlined/<name>_24px.svg`, and an `Icon` component rendering an `aria-hidden`, `focusable="false"`, `currentColor` SVG with class `icon`. Verify the file loads in the browser without console errors.
- [x] 1.2 Add the `.icon` sizing rule to `app.css` (`display:block; width:1lh; height:1lh`), remove the `.param .reset-params svg` rule and the rotated `.chevron` rules, and verify that the reset button keeps the same height as its neighbours.
- [x] 1.3 Update `static/vendor/VERSION.txt` so that one Material Symbols (Apache-2.0) entry lists every icon in `ICONS` and the source path pattern. Verify the list matches the keys of `ICONS`.

## 2. Replace glyphs in app.js

- [x] 2.1 Register `Icon` in the app's components. Studies and Config panels: the header collapse button shows `left_panel_close` and the rail shows `left_panel_open` beside its label. Tooltips and labels stay unchanged.
- [x] 2.2 Simulator settings entry: the gear `&#9881;` becomes `settings`, and the chevron becomes `bottom_panel_open`/`bottom_panel_close` according to `settingsOpen`.
- [x] 2.3 Source row stimulus toggle: `expand_content` when collapsed and `collapse_content` when expanded. Existing aria-label and title stay.
- [x] 2.4 Study list: the run button shows `play_circle`, the delete button shows `delete`, and the status span renders the `STATUS_ICON` icon (see 3.2).
- [x] 2.5 Every remove control shows `delete`: simulator option, voltage probe, current probe, param row (both component and model entries), PWL point, source, and the text **Remove** button on component and model entries. Add `title`/`aria-label` where they are missing ("Remove parameter entry", "Remove param <name>").
- [x] 2.6 Replace both inline `restore_page` SVGs with `<Icon name="restore_page"/>`.

## 3. Replace glyphs in workspace.js

- [x] 3.1 Register `Icon` in `Workspace`. Tile move up/down become `arrow_upward`/`arrow_downward`, tile close becomes `close`, and notice dismiss becomes `close` with an added title "Dismiss". Existing labels are kept.
- [x] 3.2 Change `STATUS_ICON` to icon names (`idle` → none, `running` → `progress_activity`, `ok` → `check_circle`, `error` → `error`) and render it with `Icon` in the tile header. Verify that the status colors still apply.

## 4. Tests and docs

- [x] 4.1 In `tests/test_web.py`, add tests that read the static assets and check that (a) `icons.js` defines a non-empty path for every icon name in the spec's table, (b) every `<Icon name="…">` / quoted icon name used in `app.js`/`workspace.js` exists in `ICONS`, (c) `app.js` and `workspace.js` no longer contain the replaced glyphs (`&times;`, `&#171;`, `&#187;`, `&#9654;`, `&#9650;`, `&#9660;`, `&#9881;`, `✓`, `✗`) and no raw `<svg` for `restore_page`, and (d) `VERSION.txt` names each icon. Run the suite with `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q` and confirm it passes.
- [x] 4.2 Update `docs/usage.md` wherever it names a control by its old glyph or as a text **Remove** button, so that it names the icon instead (for example "the trash-can button"). Keep the edits short. Verify with `grep` that no stale glyph references remain.
- [x] 4.3 Manually check with `kicadspice serve` on a `tests/assets` project: every control in the spec table shows its icon in the light and dark themes, tooltips appear, and rows have not grown taller.

## 5. Review revisions

- [x] 5.1 Add `remove` (Material Symbols Outlined 24px, copied verbatim) to `ICONS`, to the `VERSION.txt` list, and to `SPEC_ICONS` in `tests/test_web.py`. Verify that the icon tests pass.
- [x] 5.2 Voltage and current probe chip remove buttons show `close` instead of `delete`, with aria-labels unchanged. Verify with a static-asset test that the probe chip buttons use `close`.
- [x] 5.3 Param-row remove buttons (component and model entries) show `remove`. Entry remove buttons keep `delete`. Verify with a static-asset test that the `Remove param` buttons use `remove`.
- [x] 5.4 Spin the running status icon: add `@keyframes spin` and a `.status.running .icon` animation under `@media (prefers-reduced-motion: no-preference)` with `transform-origin: center`. Verify with a CSS test that the animation rule exists inside the reduced-motion media query.
- [x] 5.5 Make the panel-header collapse buttons borderless and backgroundless (muted, with hover color), keeping the focus-visible outline. Check that the rail icon has no box. Verify with a CSS test that `.panel-head .collapse` sets `border: 0` and a transparent background.
- [x] 5.6 Run the full suite with `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q` and confirm it passes. In 4.3's manual check, also confirm the spin, the reduced-motion behavior and the look of the borderless toggles.
