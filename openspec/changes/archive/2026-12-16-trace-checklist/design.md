## Context

See proposal.md for why. Today, in `static/workspace.js`:

- The side bar's Add trace is a generic `Menu` (icon `vital_signs`) fed by `addChoices(tile)`, the study's probes the tile lacks. `Menu.pick` closes the menu on every choice, and the menu has no header or text field. `Menu` already renders checked entries (`menuitemcheckbox` with a ✓).
- `addTraceTo` sets the family to `none` before adding a trace; `removeTrace(tile, index)` picks the next selection and returns false when the tile would be empty (the chip × then closes the tile).
- `overflowItems` lists each Add trace choice directly when the control is folded.
- `SweepRoleBar`'s probe `<select>` has a `Remove` optgroup that emits `remove-trace`.
- A waveform tile body is `.tile-body.wave`, a column of the role bar and `.wave-inner` (the plot and readout). `WaveformPlot` resizes itself through a `ResizeObserver`.
- Tiles are stored through `readTile`; optional fields (`grid`, `ac`, `sweep`) are written only when they differ from the default, and `LAYOUT_VERSION` is 4.

This change follows `sweep-xy-plots`. Its spec delta modifies requirements that change adds ("Op sweep plot tiles") or rewrites, so it can only be archived after `sweep-xy-plots`.

## Goals / Non-Goals

**Goals:**
- One list component behind both the floating menu and the docked panel, so filter, order and toggling behave the same in both.
- Toggling rules as pure, exported functions that the node-based web tests can call.

**Non-Goals:**
- Reordering traces from the list, or hiding them from it (hiding stays on the chip).
- Listing probes of other studies.
- Changing the chip ×, trace dragging, or how the family view picks its probe beyond dropping the `Remove` group.

## Decisions

**A `TraceList` component, hosted by a `TracesMenu` popover and by the panel.** `TraceList` holds the filter field and the checklist and emits `toggle(key)`. `TracesMenu` is the side bar button plus a fixed-position popover around a `TraceList`, with an expand button in the header. The panel is a `TraceList` with a header holding a close button, rendered in the tile body. *Alternative:* extending the generic `Menu` with a filter slot and a stay-open flag. Rejected: every other menu would carry options only this one uses, and `Menu`'s arrow-key focus model assumes every row is a menu item, which the filter field is not. The popover placement (open beside the trigger, flip left at the window edge, clamp to the workspace bottom) is factored out of `Menu.show` into a shared helper rather than copied.

**Pure helpers for the list and toggling.** `traceChoices(tile, study, filter, order)` returns the entries (`key`, `label`, `checked`, `disabled`) for the AC kind rule, the filter and the checked-first order; `toggleTraceKey(tile, key)` adds or removes, returns false when asked to remove the last trace, and leaves the family to the caller. The workspace's handler sets the family to `none` before an add (as `addTraceTo` does now) and never on a remove. Unit tests cover the helpers; the browser check covers focus, keys and layout.

**Stable order while open.** When the list opens or the filter changes, `TraceList` records the keys in the order `traceChoices` gives (checked first). While that snapshot holds, entries are shown in snapshot order with live checked states, so a toggled entry stays under the pointer. A trace added from elsewhere while the list is open (dragged in) is appended to the snapshot. *Alternative:* re-sorting on every toggle. Rejected: the clicked entry would jump between groups.

**List semantics.** In the popover the list is a `role="menu"` of `menuitemcheckbox` buttons, with the filter field above it (outside the menu role); ↓ from the field focuses the first entry, ↑ from the first entry returns to the field, Enter in the field toggles the first entry. In the panel, which is not a menu, entries are `role="checkbox"` buttons in a labelled group, in the normal tab order.

**Panel state in the tile.** `tile.tracesPanel = true` while open; `readTile` keeps it only when it is `true`, and closed tiles store nothing, so older layouts load with panels closed and `LAYOUT_VERSION` stays 4. The panel's open state is per tile and not shared by the x-group.

**Layout.** `.tile-body.wave` gets a row wrapper: the panel (fixed width, about 180 px) then `.wave-inner`. The plot narrows through its existing `ResizeObserver`. Narrow tiles use a CSS container query on the tile body: below the panel width plus the plot's smallest useful width (about 200 px), the panel is positioned absolutely over the plot's left part with a shadow, and `.wave-inner` keeps the full width. Value-axis widths stay shared across the area (the area's alignment code reads axis widths, not offsets); a tile with an open panel is simply offset by the panel's width, as the spec now states.

**Traces button state.** The side bar button shows `on` (as the settings toggle does) while the panel is open, and activating it then closes the panel instead of opening the popover. In the overflow menu, a single `Traces…` entry opens the panel, since a flat menu cannot hold the filter.

**Icons.** `vital_signs` stays on the button; the expand button uses `left_panel_open`, which already means "open a panel on the left" in the Studies/Config rail; the panel close uses `close`. All three paths are already in `icons.js`.

## Risks / Trade-offs

- [The open panel offsets one tile's plotting area from its neighbours in the same area, breaking the visual line-up] → Accepted and stated in the spec; the panel closes in one click, and axis widths stay shared, so the plots line up again when it closes.
- [A study with many probes makes the popover tall] → The list scrolls inside the popover, which is clamped to the workspace height like `Menu`; the filter stays visible above it.
- [Container queries need a current browser] → The UI already targets current Chromium/Firefox; without support the panel stays docked and the plot narrows, which is still usable.
- [The delta cannot be archived before `sweep-xy-plots`] → Implement on a branch cut from `main` after `sweep-xy-plots` merges; `openspec validate --strict` reports the missing header as information only until then.

## Migration Plan

No data migration: the stored flag is optional and absent means closed. Rolling back the code leaves an unread `tracesPanel` key in stored layouts, which older code ignores.
