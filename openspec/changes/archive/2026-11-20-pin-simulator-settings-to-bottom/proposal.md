## Why

The "Simulator settings" entry sits at the top of the study list, above the studies, so the first thing in the panel is a project-wide setting that is rarely changed, and it pushes the studies down. Opening it also replaces the selected study's editors in the config panel, so you cannot see a study and the settings at once. Issue [#28](https://github.com/xdylanm/kicadspice/issues/28) asks for it to be pinned to the bottom of the studies panel so that it expands upward when opened.

Source: https://github.com/xdylanm/kicadspice/issues/28

## What Changes

- Move the "Simulator settings" entry from above the studies to the bottom edge of the studies panel, outside the scrolling study list. It stays visible however many studies there are and wherever the list is scrolled.
- Selecting the entry now opens the settings editor **inline in the studies panel**, anchored to the bottom and growing upward. The study list above shrinks and still scrolls. Selecting the entry again closes it.
- The config panel no longer shows the settings editor. It keeps showing the selected study's editors while the settings are open, and selecting a study does not close the settings.
- The open editor's height is capped so the study list stays usable, and the editor scrolls internally when its content is taller.
- The editor fits the studies panel's minimum width (160 px), not the config panel's 280 px, without horizontal scrolling.
- Unchanged: the summary on the entry, the editor's fields and save rules, no run button or checkbox, and the entry is not a study.
- Update the usage docs, which say the entry is "pinned above the studies" and opens in the config panel.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `web-ui`: the "Simulator settings editing" requirement changes where the entry is pinned (bottom of the studies panel) and where the editor opens (inline in the studies panel, growing upward, instead of in the config panel). It adds rules for opening and closing, height and width limits, and collapsing the panel, with scenarios for each.

## Impact

- `src/kicadspice/web/static/app.js`: the studies panel template, moving the settings editor markup out of the config panel, and the open/close state (`settingsOpen` no longer resets when a study is selected).
- `src/kicadspice/web/static/app.css`: the footer and editor layout, the height cap, and the stacked fields for narrow widths.
- `docs/usage.md`: item 5 of the web UI walkthrough.
- No server, API, config format or CLI changes. No new dependencies.
