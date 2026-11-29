## Context

See proposal.md for why.

**Layout model.** `workspace.js` holds layout version 3 (from `study-tabs`):

```
layout = { version: 3, panes: { type: "pane", id, tabs, active }, trees: { [studyId]: node | null } }
```

`panes` was kept apart from `trees` so that it could become a split tree of panes. The tree functions (`normalise`, `across`/`down`/`withinCap`, `dropCandidates`/`applyDrop`, `bottomRight`) take one tab's root. `syncTabs` reconciles the tabs with the config.

**Workspace component.**
- It renders one strip and every tab's body. Inactive bodies are hidden with `v-show`, and `WaveformPlot` gets `shown`.
- x-group views and Y cursors live in the Workspace. Value-axis zoom and fetched data live in each `WaveformPlot`.
- Tab drags reorder one strip, with a pending press, pointer capture, an insertion bar and edge scrolling.
- `selected` (the app's `selectedId`) and `activate` link the active tab to the study list.

## Goals / Non-Goals

**Goals:**
- Reuse the split-tree machinery (normalising, the cap, dividers, drop candidates with no-op and duplicate filtering) for the pane tree.
- Keep the app's selection link unchanged: `selected` in, `activate` out.
- Moving a tab between panes keeps all its state, including value-axis zoom.

**Non-Goals:**
- Closing tabs or panes, moving tiles between tabs, one tab in two panes, keyboard pane navigation (see proposal).

## Decisions

### D1. Layout version 4

```
layout = { version: 4, panes: pnode, activePane: paneId, trees: { [studyId]: node | null } }
pnode  = { type: "split", dir: "row" | "column", children: [pnode, ...], sizes: [weight, ...] }
       | { type: "pane", id, tabs: [studyId, ...], active: studyId | null }
```

Invariants (restored by `normalisePanes` after every edit, and by `syncTabs`):
- every study id appears in exactly one pane's `tabs`;
- no pane is empty unless it is the only pane (a config with no studies has one empty pane);
- no split has one child, directions alternate by level, and `sizes` match `children`;
- `activePane` names an existing pane, and each pane's `active` is one of its tabs (or null when it has none).

`trees` is unchanged, so moving a tab between panes edits two `tabs` lists and nothing else.

*Migration:* version 3 `panes` (a single pane) becomes the root leaf, and `activePane` becomes its id. Versions 2 and 1 go through version 3 as now.

### D2. Shared tree code

`normalise`, `across`, `down` and `withinCap` treat any non-split node as a leaf. The pane tree can use them if leaf handling is made generic: a pane counts as 1 × 1, as an area does. `normalise` removes empty areas. `normalisePanes` wraps it and removes empty panes, unless that would leave none. The cap is `CAP` (3) for both trees, counted separately: a tab's areas count within its pane, and panes count within the workspace.

### D3. Reconciling with the config

`syncTabs(layout, studies)` works over every pane:
- a study with no tab is appended to the **active pane**'s `tabs`, with `trees[id] = null`;
- a tab whose study is gone is removed from whichever pane holds it, and its tree deleted;
- a pane left empty is removed (`normalisePanes`), and a stale `activePane` falls back to the first pane in tree order;
- each pane's stale `active` falls back as in 3a (the tab at the same index, else the last).

### D4. Active pane and selection

- **The selected study is the active pane's active tab.** `follow()` runs when `selected` changes. It finds the pane holding the study and sets `activePane` and that pane's `active`. This covers list clicks, runs (`runStudies` already selects `ids[0]`), and a study's tab appearing.
- **Pressing a tab** (released without a drag) sets `activePane` to its pane and that pane's `active` directly. It then emits `activate`. Setting them directly matters when the selection is unchanged.
- **Pressing anywhere in an inactive pane** activates it. The pane listens for `pointerdown` in the capture phase, sets `activePane`, and emits `activate` for its active tab, so the list follows. This does not stop the press: a press on a tile control or a chart still does what it does.
- **Pane of a moved tab.** A dropped tab becomes its new pane's `active`, the new pane becomes `activePane`, and `activate` is emitted.
- **The accent.** The active pane's strip shows a 2 px accent line along its top. Every pane marks its own active tab as now. Only the active pane's strip has the accent.

### D5. Rendering panes without remounting tabs

A recursive `PaneView` renders the pane tree, as `SplitView` does for areas. It reuses `.split` and `.split-divider` with `startResize` on the pane split's `sizes`, and a larger minimum size (`MIN_PANE_ACROSS_PX` 200, `MIN_PANE_DOWN_PX` 140). Each pane leaf renders:
- its strip: tabs, the insertion bar, **+ Add tile…** for its active tab, and the split menu (D7);
- an empty body element with `data-pane` as a target.

Tab bodies are rendered once by the Workspace, as now, in a fixed order (`Object.keys(trees)`). Each body is wrapped in `<Teleport :to="paneBodySelector(paneOf(id))" defer>`. When a tab moves to another pane, only the Teleport target changes. Vue moves the body's DOM without unmounting it, so each `WaveformPlot` keeps its uPlot instance, value-axis zoom and fetched data. Its `ResizeObserver` resizes it to its new pane. `shown` is true when the tab is its pane's active tab.

*Risk:* a pane removed in the same update that moves its tab away. The Teleport target change and the old target's removal happen in one patch. `defer` makes targets resolve after the pane tree has rendered, and the tab moves out before its old target unmounts. If this is unreliable in practice:
- *Fallback:* lift each plot's value-axis zoom into Workspace state (`yzoom[tileId]`, like `ycursors`), and let moved tabs remount. Fetched data reloads on mount.

*Alternative:* render bodies inside each pane (`v-for` per pane). Rejected because any move remounts, and value-axis zoom would need lifting anyway.

*As implemented:* Teleport worked; the fallback was not needed. Each body's target is the pane's body **element**, not a selector string. A pane whose position in the tree changes (when it moves under a new split) is rendered anew, with a new body element but the same id, so a selector would not change and Vue would leave the body in the old, detached element. Instead each pane registers its body element with the Workspace (`paneEls`), and the Teleport's `to` is that element. A tab moved into a pane that has not registered yet stays in its previous target until it has; both steps happen in one flush, before paint. The Teleports render once the panes are mounted (`ready`), with `defer`. Checked in the browser: moving a zoomed tab with X and Y cursors, and moving a pane's only tab to a split that recreates its target pane, keep the same uPlot canvas.

### D6. Tab drop places

Pure functions, alongside the tile ones:
- `tabDropCandidates(layout, tabId)` → `[{ place, offer }]`;
- `applyTabDrop(layout, tabId, place)` → a new layout, normalised.

A `place` is one of:

| kind | fields | result |
|---|---|---|
| `strip` | `pane, index` | insert at `index` in `pane`'s tabs; a reorder when it is the tab's own pane |
| `body` | `pane` | append to `pane`'s tabs |
| `split` | `pane, side` | replace `pane` by a split of it and a new pane on `side` ("left", "right", "top", "bottom") holding the tab |
| `edge` | `side` | a new pane along the workspace's `side`, spanning it, holding the tab |

**Filtering**, as for tiles:
- **No-op places are not offered:** the tab's own pane's body; its own strip at its own index or the one after; and its own pane's split and edge places when it is that pane's only tab and the result would be the same arrangement.
- **The cap:** places whose result exceeds 3 × 3 panes are not offered.
- **Duplicates:** places whose result has the same pane shape and the same tab placement as an earlier candidate offer the earlier one. The order is strips, workspace edges, pane split edges, then pane bodies. Unlike areas, a pane's top and bottom edges are offered, since panes do not stack tabs.

**Hit testing** (`tabPlaceAt(x, y)`), against rectangles taken at drag start:
1. any pane's strip, within `TAB_SLACK_PX`, gives `strip` with an insertion index from the tab midpoints (the 3a code, per strip);
2. the workspace's `EDGE_BAND_PX` edge bands give `edge`;
3. a pane body's edge band gives `split`. The band is a third of the pane's width (or height), at most `PANE_BAND_PX` (120); the nearest edge wins;
4. elsewhere in a pane body gives `body`.

The first candidate that is offered wins; an un-offered hit gives no place.

**Feedback:**
- `strip` shows the insertion bar in that strip.
- `body` shows an overlay over the whole pane body.
- `split` shows an overlay over the half of the pane where the new pane goes.
- `edge` shows an overlay over the band the new pane would take: a third of the workspace, or a half when it holds one pane.

The overlay uses the `.drop-overlay` style, positioned within the workspace.

**Dropping.** A drop applies the place, then the D4 activation rules. The source pane's `active` falls back as in D3, and an emptied source pane is removed. A new pane takes an equal share of the split it joins.

Escape, pointer cancel, or a release with no place cancels the drag. A press released without moving activates the tab (3a).

Strip edge scrolling stays, applied to the strip under the pointer.

**Tile drags** are unchanged: candidates from the dragged tile's tab tree and its body's rectangles only. That tab is always shown, since it is its pane's active tab. Tab drags and tile drags never offer each other's places.

### D7. Split menu

A `Menu` at each strip's right end, after **+ Add tile…**, with the icon `splitscreen_right`. It is labelled "Split pane" with the tooltip "Split: move the active tab into a new pane", and has two items:
- **Split right**: `applyTabDrop(layout, pane.active, { kind: "split", pane: pane.id, side: "right" })`;
- **Split down**: the same with `side: "bottom"`.

An item is disabled when the pane has fewer than two tabs, or when that split exceeds the cap. The whole menu is disabled when both items are. The `Menu` component needs disabled items if it lacks them.

The icon is vendored as the others are: its path goes in `icons.js`, its name in `vendor/VERSION.txt` and in `SPEC_ICONS` in `tests/test_web.py`.

### D8. Strip contents per pane

Every 3a strip behaviour applies per pane:
- sideways scrolling, and revealing the pane's active tab on activation and on resize;
- **+ Add tile…** built from that pane's active tab, not the Workspace-wide `activeTab`;
- empty tabs with their Run button.

`addable` becomes a method taking a study id. The strip observer watches every strip.

## Risks / Trade-offs

- **Teleport moves with `defer` (D5).** It is the least-tested part. → Its fallback is stated, and the user check includes moving a zoomed tab, with Y cursors, into a pane that is then emptied.
- **Clicking a chart in another pane changes the selected study, and so the config panel.** → This follows the agreed link: the active pane's tab is the selection. Unsaved edits are kept as in 3a.
- **Narrow panes at 3 × 3.** Strips scroll and tile side bars fold controls already. The pane minimum sizes keep them usable on wide screens. On small screens the user should not split so far.
- **Many drop places on large layouts.** Candidates are computed once at drag start. Hit testing is a rectangle scan over at most nine panes.

## Migration Plan

Version 3 layouts load as one pane (D1) and are saved back as version 4. Older layouts migrate through version 3. An older app that reads a version 4 layout does not recognise it and starts with empty tabs, which is acceptable for browser-only state.

## Open Questions

None. The pane cap (3 × 3), drop places, the active pane and the split menu were agreed in exploration.
