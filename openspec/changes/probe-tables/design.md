## Context

The Probes section (in `app.js`) renders each kind as `.chips`: a `v-for` of chips with a `close` button, then a `Combo` bound to `newProbe` / `newCurrent` that commits through `addProbe`. `useStudyEditors` provides `probeOptions` and `currentOptions`, which exclude names already used. Probe lists are read with `probesOf` and edited through `editableProbes` (both in `probes.js`), which also upgrade the older list form. `Combo` already emits `commit(text, was)`, but it ignores a blank commit, and Escape only closes its list.

`section-chrome` made the section a `ConfigSection` whose summary and copy-from already follow the probe lists, so neither needs to change.

## Goals / Non-Goals

**Goals:**
- One reusable `ProbeTable` component, used once per kind.
- Pure, Node-testable list operations for rename, insert and remove that enforce the duplicate rule.
- Keep `Combo`'s behaviour unchanged for every existing use.

**Non-Goals:**
- Inserting rows from the keyboard. Appending through the blank row covers it, and probe order only changes the order of auto-created tiles.
- Updating waveform tiles when a probe is renamed. A rename behaves like removing a probe and adding another, which the spec already covers ("Probe no longer recorded").
- Row insertion in the parameter and source sections. Those come in later changes.

## Decisions

**Pure helpers in `editors.js`.** `renameProbe(list, index, text)` and `insertProbe(list, index, text)` trim the text and return an outcome: `"same" | "changed" | "removed" | "duplicate" | "empty"`. They mutate the list only on `changed` or `removed`, and compare case-insensitively against the other entries. Appending is `insertProbe(list, list.length, text)`. The component maps `duplicate` to the message. Keeping the rules in pure helpers lets `_run_editors` test them without a DOM, the way `mergeProbes` is tested.

**`ProbeTable` component** (exported from `editors.js`, registered in `app.js`):
- Props: `kind`, `title`, `probes` (the current list, read-only), `options`, `placeholder`.
- Emits `edit(fn)`, where `fn(list)` applies the change to the list from `editableProbes`. The parent runs it as `editableProbes(study, kind)`. The component never touches the study directly, so the older list form keeps being upgraded in one place.
- Local state: `inserting` (an index or `null`) and `message`.
- The rows, the inserted row and the blank row are all `Combo`s with `commit-on-blur`, `commit-empty` and `revert-on-escape`.

Alternative: keep the template inline in `app.js`, as it is today. Rejected: the row, insertion and message logic for two kinds would double the template.

**Combo opt-in props.** `commitEmpty` lets blur and Enter commit `""` (today a blank commit is dropped). `revertOnEscape` makes Escape clear `draft` and close the list, so the input shows `modelValue` again. Both default to false, so other Combos are unchanged. Each cell binds `:model-value` one way to the stored name. A refused or reverted edit then only has to clear the draft, and the stored value shows again with no bookkeeping. Each row's `Combo` is keyed by index plus name, so a removal can't leave a stale draft on the next row.

**Insertion bar in CSS, not mouse tracking.** Each occupied row holds a zero-height `.insert-zone` at its top edge. Its hit area is about 8 px tall, centred on the boundary. `:hover` on the zone shows the bar (a 2 px accent line across the table) and the bubble, a `tabindex="-1"` button showing `add_circle` that sits on the left edge, slightly into the gutter. Clicking it sets `inserting = i` and focuses the new row's input on `nextTick`. The blank row has no zone, which meets "no bar above the blank row". Alternative: track the pointer's y across the table in JS. Rejected: more code, and the zones get hover and click targets for free.

**Layout.** `.probe-tables` is a two-column CSS grid (`1fr 1fr`, 8 px gap). Each table is a column of flex rows (`div`s, not a `<table>`, so each row can be the positioning box for its full-width insertion bar): the cell grows to fill the row and the remove button is fixed at 20 px. Cells use 12 px text, and the `close` icon follows it because icons are sized to the control's text line. A cell input is `width: 100%` with `text-overflow: ellipsis`. Rows are compact, about 24 px, with thin row separators instead of boxes, in keeping with the redesign. At the 280 px minimum, each table is about 115 px wide, which fits a typical net name. Longer names elide, and the combo list can still grow past the cell (`fitBox` caps it at the panel edge).

**Message.** It goes in a `role="status"` line under the table, in warning colour. It is set on `duplicate` and cleared on the next commit or input in that table.

**Removing `newProbe` / `newCurrent` / `addProbe`.** The blank row keeps no shared ref, since each table owns its draft through `Combo`. `addProbe` and `removeProbe` are replaced by the helpers. `newProbe` stops being passed to `useStudyEditors`.

## Risks / Trade-offs

- [Blur commits on an occupied cell can fire while the user only meant to look at the list] → Combo's existing `@mousedown.prevent` on the list keeps focus during picks. An unchanged name is a no-op.
- [Clear-to-remove can lose a probe if the user clears the cell to retype it and then clicks away] → This is a deliberate decision from the plan. The edit is unsaved and can be undone by not saving or by re-entering the name. The remove button remains the explicit route.
- [A hover-only insertion target is invisible on touch screens] → Appending still works. Touch isn't a target for this desktop tool.
- [A row removed while focused can still blur as it leaves the page, and its Combo then commits the old name, which would land on whatever now sits at that index] → Each row's commit carries the name the row was rendered with, and `ProbeTable` ignores a commit whose row no longer holds that name.
- [Keyed rows plus one-way binding: a rename re-keys the row and re-mounts its Combo, which drops focus after Enter] → After a `changed` outcome, focus moves to the blank row, like a spreadsheet's Enter moving down. A blur commit already has focus elsewhere.
