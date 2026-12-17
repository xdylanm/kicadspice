## 0. Branch

- [x] 0.1 After `sweep-xy-plots` (archived on `feat/sweep-xy-plots`) merges, cut `feat/trace-checklist` from `main` and commit this proposal. Verify `openspec validate trace-checklist --strict` passes.

## 1. Helpers (`static/workspace.js`)

- [ ] 1.1 Add `traceChoices(tile, study, filter, order)` (design: pure helpers). It returns `{ key, label, checked, disabled }` entries: the tile's traces first in trace order, then the study's other probes (voltages then currents, in study order); the AC kind rule; the case-insensitive filter on the chip label; the only trace disabled; and, given a snapshot `order`, that order with new keys appended. Verify with Node tests:
  - the checked-first order;
  - an AC tile leaving out the other kind;
  - the filter `OUT` matching `/out` and `/out2`;
  - a single trace disabled;
  - snapshot order kept after a toggle.
- [ ] 1.2 Add `toggleTraceKey(tile, key)`: it adds a shown trace at the end without changing the selection, or removes one with the next-selection rule, and returns false instead of removing the last trace. Verify with Node tests from the "Chart traces" scenarios (add `I(L1)`, remove the selected `/out`, last trace refused).
- [ ] 1.3 Read and write `tracesPanel` in `readTile`, keeping it only when `true`. Verify with a Node test: a stored tile with `tracesPanel: true` round-trips, and one without it (or with another value) reads as closed.

## 2. Components (`static/workspace.js`, `static/app.css`)

- [ ] 2.1 Factor the popover placement out of `Menu.show` into a shared helper, with no behaviour change. Verify the existing web tests pass and that a side bar menu still opens beside its trigger and flips left at the window's right edge.
- [ ] 2.2 Add `TraceList`: a filter field and checklist, using `traceChoices` with a snapshot taken on open and on filter change, emitting `toggle`. It has menu semantics (`menuitemcheckbox`, ↓/↑ between the field and the list, Enter toggles the first entry) or panel semantics (`checkbox` buttons in a labelled group). Verify in the browser check (4.1).
- [ ] 2.3 Add `TracesMenu`: the `vital_signs` side bar button, a popover holding a `TraceList` that stays open on toggle and closes on Escape or an outside press, and a header expand button (`left_panel_open`, "Open traces panel") that closes the popover and emits `expand`. While the panel is open, the button shows `on` and closes the panel. Verify in the browser check (4.1).
- [ ] 2.4 Add the traces panel to the waveform tile body, between the side bar and the plot. It has a header with the title "Traces" and a `close` button ("Close traces panel"), and the plot narrows. A container-query fallback draws the panel over the plot on narrow tiles. Verify in the browser check (4.1), including a tile narrowed below the threshold.

## 3. Wiring (`static/workspace.js`)

- [ ] 3.1 Replace Add trace in the side bar (`BAR.waveform` entry `add` becomes `traces`) with `TracesMenu`. Its `toggle` handler sets the family to `none` before an add and never on a remove, and closes the tile never. `expand` sets `tile.tracesPanel`. Remove `addChoices`/`addTraceTo` if nothing else uses them. Verify the existing web tests pass, updated where they assert Add trace choices.
- [ ] 3.2 In `overflowItems`/`overflowPick`, list Traces as a single `Traces…` entry that opens the panel. Verify with the existing overflow test, updated to expect `Traces…`.
- [ ] 3.3 Remove the `Remove` optgroup and its `remove-trace` path from `SweepRoleBar`'s probe select. Verify in the browser check that the probe menu lists only the tile's traces.

## 4. Check and docs

- [ ] 4.1 Browser check on the `basic_R_divider` project (a `tran` or `ac` study with several probes, and an `op` sweep), covering:
  - the Traces menu order;
  - the filter, with Enter;
  - toggling with the menu staying open and entries not moving;
  - the last trace disabled;
  - expanding to the panel and closing it;
  - the panel over the plot on a narrow tile;
  - `Traces…` from the overflow menu;
  - a family view: checking `/in` switches to `none`, unchecking the selected trace keeps the family and plots the next trace;
  - the panel restored after a reload;
  - no console errors.
- [ ] 4.2 Update `docs/usage.md` (side bar controls and the family-view probe text) for Traces, the filter, the panel and the probe menu without Remove. Verify the doc no longer mentions Add trace or the Remove group.
- [ ] 4.3 Run the full suite with ngspice 47 and `openspec validate trace-checklist --strict`. Verify that both pass.
