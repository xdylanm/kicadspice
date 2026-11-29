## Why

Phase 3a gave each study a tab of its own, but only one tab shows at a time, so comparing two studies (a transient run beside its bias point, or two load cases) means switching back and forth. This is phase 3b of the waveform workspace refinement: the workspace splits into panes, each with its own tab strip, so tabs can be viewed side by side or stacked, as in the VS Code editor.

## What Changes

- **Panes.** The workspace is split into one or more panes, side by side or stacked, capped at 3 × 3 the same way a tab's areas are. Each pane has its own tab strip, its own active tab, and its own **+ Add tile…** for that tab. Every study still has exactly one tab, in exactly one pane. Dividers between panes resize them, and panes keep their proportions when the window is resized.
- **The active pane.** One pane is active: the one last clicked, or the one whose tab was last activated. Its strip shows an accent line. The selected study in the list is the active pane's active tab. A study added in the UI gets its tab at the end of the active pane's strip. Selecting a study in the list, or running it, activates its tab in whichever pane holds it, and makes that pane active.
- **Dragging tabs between panes.** A tab can be dragged:
  - onto any pane's strip, where an insertion mark shows where it goes (within its own strip this reorders, as now);
  - onto a pane's body, to append it to that pane's strip;
  - onto a pane's left, right, top or bottom edge, to split that pane and put the tab in a new pane on that side;
  - onto the workspace's edge, to put it in a new pane along that whole edge.

  A dropped tab becomes active in its pane, and that pane becomes active. A pane whose last tab leaves disappears, unless it is the only pane. A tab drag highlights only pane places, and a tile drag only area places inside its own tab.
- **Split menu.** Each strip ends with a split menu offering **Split right** and **Split down**, which move the pane's active tab into a new pane beside or below it. The items are disabled while the pane has one tab, or when the split would exceed 3 × 3.
- **Moving a tab keeps its state.** A tab moved to another pane keeps its tiles, x-groups, time ranges, value-axis zoom, cursors and selected traces.
- **Saved layouts.** The layout also saves the panes' arrangement and sizes, each pane's tabs and active tab, and which pane is active. A layout saved before panes existed loads as a single pane.

### Out of scope

- Closing tabs or panes from their own controls (a pane goes away only when its last tab moves out).
- Moving a tile between tabs or panes (a tile stays in its study's tab).
- Keyboard shortcuts for moving tabs between existing panes, or for focusing panes.
- Showing one study's tab in two panes at once.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: the workspace is split into panes, each with a tab strip. Tabs can be dragged between panes and onto their edges, or split off from a strip's menu, and one pane is active. Study tabs, reordering tabs, adding tiles, tile dragging, saved layouts and the icon list change to match.

## Impact

- **Browser:**
  - `src/kicadspice/web/static/workspace.js`:
    - the layout model (version 4: a split tree of panes, plus the active pane) and migration from version 3;
    - rendering panes with their own strips and dividers;
    - the active pane, tab drop places across panes, and the split menu;
    - keeping a moved tab's state.
  - `src/kicadspice/web/static/app.js`: little or none. The selection link stays `selected` and `activate`.
  - `src/kicadspice/web/static/app.css`: panes, pane dividers, the active-pane accent, and the tab drop overlay.
  - `src/kicadspice/web/static/icons.js`, `vendor/VERSION.txt` and `tests/test_web.py` (`SPEC_ICONS`): the split menu icon.
- **Server:** none.
- **Docs:** `docs/usage.md` (the workspace section).
