## Context

The config panel template in `app.js` is one flat sequence. Each section is an `<h3>` followed by its controls, and the order is Name, Description, Probes, Analysis, Parameters, Sources. The `tran` and `ac` Analysis blocks are two `<template v-if>` branches with labelled inputs in a `.analysis` flex row, where each caption sits beside its input.

Copy actions use the `CopyFrom` component (`editors.js`): a native `<select>` with `label` and `candidates` props and a `pick` event. Clash prompts render inside their section, keyed by `copyPrompt.section`.

Panel widths are stored in browser storage through `storage.js` (`loadJSON`/`saveJSON`, key `kicadspice:panels`), and are watched and saved in `app.js`. Icons are inline SVG paths in `icons.js`, vendored from Material Symbols and listed in `vendor/VERSION.txt`. Web tests are Python static checks plus Node-run tests of pure helpers, which are skipped without Node.

## Goals / Non-Goals

**Goals:**
- One section component that the later layout changes (`probe-tables`, `parameter-grid`, `compact-sources`) fill. They change a section's body and never its title bar.
- Summaries computed by pure functions, so Node tests cover them.

**Non-Goals:**
- Changing the bodies of Probes, Parameters or Sources. Their add buttons stay where they are until the later changes replace them.
- Sections in the read-only view of other study types.
- Collapsing Name/Description, or a collapse-all control.

## Decisions

**A `ConfigSection` component.**
- Props: `id` (`analysis`, `probes`, `parameters` or `sources`), `title` and `summary`.
- An `actions` slot for the title bar's right end, and a default slot for the body.
- The title bar is an `<h3>` holding the toggle button (icon only, `aria-expanded`, `aria-controls` pointing at the body), then the title text and the summary span, then the actions.

Keeping the `<h3>` keeps the document outline and the current heading style. An alternative was to make the whole title bar the toggle. It was rejected because the copy button lives inside the bar, and nested interactive controls are invalid and awkward for keyboards.

**Collapsed state: a reactive set saved under `kicadspice:sections`.** `app.js` owns `collapsedSections`, loaded with `loadJSON` and saved by a watcher, the same way as `panels`. The value is stored as an array of section ids. `ConfigSection` receives `collapsed` and emits `toggle`, so it stays free of storage. An unknown id in storage is ignored. Storing a per-study state was rejected per the explore discussion: the user wants one setting per section, wherever it is used.

**`CopyFrom` becomes an icon button with a menu, keeping the same props and event.**
- The button shows `content_copy`, and its accessible name and tooltip are `label` + "…".
- The menu is an absolutely positioned `role="menu"` list, right-aligned under the button, with `role="menuitem"` entries. It reuses the Combo list's look (`.combo-list`).
- Keyboard: Down/Up move the active entry, Home/End jump, Enter/Space choose, Escape closes and refocuses the button, Tab closes. Focus moves into the menu when it opens. A `mousedown` listener on `document` closes it on outside clicks.
- Fitting: the menu opens at most to the panel's left edge. Its width is capped like the Combo list's, and long study names are cut short with an ellipsis and a `title`.

A native `<select>` was considered, styled as an icon with a transparent select overlaid. It was rejected because it can't show a real button focus state, and its popup can't be styled or right-aligned.

**Expand on copy.** `CopyFrom` emits `pick`, and the section's handler first expands the section, then calls the existing `copyProbes`, `copyParameters` or `copySources`. This happens in the template wiring, not inside the copy functions, so their merge rules stay untouched.

**Summary helpers, exported pure functions in `editors.js`:**
- `analysisSummary(study)`
- `probesSummary(study)`
- `parametersSummary(study)`, which counts entries with a non-null `parameterKey`, consistent with the copy rules
- `sourcesSummary(study)`

The analysis summary is the `.tran`/`.ac` line in the same form as `tran_directive` and the `.ac` line in `cli.py`. Values are shown as stored, and missing ones as `?`.

**Compact Analysis.** Each input becomes a `<label class="field-stack">` with the caption span above the input. The row is a wrapping flex container, and inputs get a fixed width of about 7ch, so they fit four across at 280px. The UIC checkbox keeps its inline label and aligns to the inputs' baseline. The existing input bindings, placeholders and `aria-label`s are reused unchanged, so the editing behavior and its tests carry over.

**Icons.** Add `content_copy`, `expand_circle_down` and `expand_circle_up` to `icons.js` from the same Material Symbols source and style as the other icons, and list them in `vendor/VERSION.txt`. The section toggle uses the circled chevrons rather than `expand_content`/`collapse_content`, so it doesn't look like a source's stimulus-editor toggle.

## Risks / Trade-offs

- [Departs from #43's icon suggestion] #43 suggested `expand_content`/`collapse_content`, but the user chose the circled chevrons on review. Those keep section toggles distinct from the stimulus-editor toggle. → The spec's icon table records the choice.
- [Collapsing hides validation context] A collapsed section can hold a highlighted field, such as an incomplete parameter row from #15. → The save error names the entry. Highlighting a collapsed section's title bar when it contains a warning would be a later refinement, not in scope.
- [Menu focus handling] A hand-built menu needs care with focus and outside clicks. → The scenarios include keyboard use, and it will be checked in the browser.
- [Summary width] Long `ac` summaries at 280px. → The summary is cut short with a tooltip. The title and actions take priority, per the spec.
