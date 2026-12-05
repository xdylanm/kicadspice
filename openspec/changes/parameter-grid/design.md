## Context

**Current template.** The parameters template in `app.js` has three `v-if` branches, one per entry kind. Each renders a bordered `.param` box with its own rows, and the section ends with three **+ Add …** buttons.

**Logic in `useStudyEditors`** (`editors.js`):
- Target suggestions: `refOptions`, `modelOptions`, `paramDefOptions`.
- Setting-name suggestions: `paramNameOptions` (models only; part params have no name picker today).
- Target commits: `autopopulateEntry`, `fillParamValue`.
- Reset and its undo history: `canReset`, `resetIsNoop`, `resetEntry`, plus the Ctrl+Z handler.
- Part settings: `setValue` and `setSource`, which delete the key when cleared, and `partAc`/`setPartAc`/`editAc` for AC.
- Params: `addParam`, `renameParam`, `removeParam`.

**Save.** `withoutBlankParameters` strips blank param rows and entries that set nothing.

**Probe tables.** `probe-tables` set the patterns this change follows:
- a component that reads its data and emits edits;
- pure, Node-tested list helpers;
- Combo cells with `commitEmpty`/`revertOnEscape`;
- 12px rows with thin separators;
- an insertion bar.

## Goals / Non-Goals

**Goals:**
- One data model for every line: a *setting* is `{ name, slot }`, where `slot` is `value | dc | ac | param` (and `param` carries the params key). Rendering, renaming, adding and removing all go through it.
- Keep the existing per-kind behaviour (suggestions, autopopulation, fill-in, reset and its undo, AC phase, warnings, key-case preservation) by reusing the existing functions, not rewriting them.
- Pure, Node-testable helpers for every rule the spec states. The component stays thin.

**Non-Goals:**
- Reordering settings within an entry, which the spec rules out.
- Inserting an entry mid-list. Append, then drag.
- Changing harness sources. That's `compact-sources`.
- Validating names or values beyond today's warnings.

## Decisions

**Settings as derived lines, not stored rows.** `entrySettings(entry)` derives the lines from the entry on every render:
- part entries: `value`/`dc`/`ac` (each found with the existing case-insensitive key match, last spelling wins as today), then the `params` keys;
- model entries: their `params` keys;
- `.param` entries: one fixed value line, drawn with a blank name cell.

A part's `value` line carries the label `[value]`, which is used for display and suggestions. `settingName()` maps `[value]` (and `value`) back to the slot, so a commit of the unchanged label is a no-op and typing either form adds the part's value.

Each line has a stable key such as `slot:value` or `param:<name>`. The alternative, keeping a parallel array of row objects in the component, would have to be kept in sync with copies, resets, undo and reloads. Deriving lines from the config avoids all of that.

**Empty value/dc/ac stored as `""`.** For a part's `value`/`dc`/`ac`, the grid sets the text as typed, including `""`, rather than deleting the key the way `setValue`/`setSource` do. That keeps the line on screen while the user types. `withoutBlankParameters` gains one rule: on part entries, drop `value`/`dc`/`ac` keys whose text is blank. That covers an `ac` whose magnitude is blank too. A blank `ac` magnitude also clears the phase (stored as `"ac": ""`).

The old `setValue`/`setSource` stay, because harness sources still use `setSource`'s semantics until `compact-sources`. The grid uses new helpers `setSettingText(entry, setting, text)` and `setSettingAc(entry, field, text)`. The AC helper wraps `editAc` with a flag that leaves `""` in place instead of deleting.

**Pure helpers** (exported from `editors.js`, Node-tested):
- `entryKind(entry)`: already exists internally as the kind of an entry. Export it, mapped to `E`/`M`/`P`.
- `entrySettings(entry)`: the lines, as above, with flags for the ambiguous-param warning.
- `renameSetting(entry, setting, to)`: returns `same | changed | duplicate | refused`, applying the moves between keys and params from the spec, and rebuilding `params` in order the way `renameParam` does.
- `addSetting(entry, name)`: returns `changed | duplicate | empty`.
- `removeSetting(entry, setting)`: removes the setting, and deletes `params` when it's left empty, as `removeParam` does.
- `resolveKinds(name, netlist)`: the set of kinds the name resolves to.
- `kindBlockers(entry, kind)`: the settings that would be dropped by converting to `kind`. An empty list means the kind is allowed. The badge's disabled tooltip is built from it.
- `convertEntry(entry, kind)`: converts the entry in place, keeping key order (target key first).
- `moveEntry(list, from, to)`: returns whether the list changed.
- `kindForNewTarget(name, pickedKind, netlist)`: the add-row rule (the pick, else part, then model, then `.param`, then `.param` as the fallback).

**`ParameterGrid` component.** It's a component rather than inline template, for the same reason as `ProbeTable`: three kinds of rows, a drag, and focus logic would make `app.js` unreadable.
- Props: `entries` (the study's `parameters`, read-only) and `editors` (the `useStudyEditors` object, which supplies the suggestion, autopopulate, reset and warning functions).
- Emits: `edit(fn)`, with `fn(list)` applied to the study's (created-if-missing) `parameters` array, as with probes. Edits to an existing entry mutate that entry's reactive object directly through the helpers, the way the current template does. Structural changes (add, remove, move) go through `edit`, so the array is created only when needed and a no-op stays clean.
- Local state: `focusedEntry` (which entry shows its "+ param" line), `drag`, `message`.

**Layout.** Each line is a flex row with the same cells: fixed `14px` handle, `20px` badge, `10px` `=` and `20px` remove, and flexible target (`1.15`), name (`1`) and value (`1`) cells with `flex-basis: 0`. Every line spans the same width, so the columns line up across entries without a `<table>` or `display: contents`. Each entry is a positioned wrapper, which carries the separator and lets the drag bar and the hover actions be placed absolutely.
- At 280px the value column is about 55px. `ac` splits it into magnitude and `∠` phase inputs of about 22px each, with 2px padding so a two-character phase like `90` fits. Longer values scroll within the input.

**Line keys.** Lines are rendered with a positional key for params (`param#<n>`), so renaming a param keeps its inputs mounted and Tab out of the name cell keeps focus. `data-line` still carries the name-based key, for lookups such as focusing a new setting's value.

**Focus visibility of the "+ param" line.** It's tracked with `focusin`/`focusout` on each entry wrapper and stored as the entry's id in `focused` (an id, because an entry object stored in component data comes back as a reactive proxy and would never compare equal), with the leave check deferred one tick so moving between the entry's own inputs doesn't flicker. CSS `:focus-within` alone can't keep the line rendered while its own Combo list is being clicked; Combo already uses `mousedown.prevent`, so focus stays put.

**Entry actions overlay.** The reset and remove buttons are absolutely positioned inside the target cell, at its right edge, with `opacity: 0`. They become visible on `.entry:hover`, on `.entry:focus-within`, and when a button itself has `:focus-visible`. The target input gets extra right padding only while they show, so text doesn't run under them.

**Kind badge.** A native `<select>` styled as the badge (`appearance: none`, fixed width, centred letter). It gets keyboard access and disabled options for free. The tooltips come from the `<option>`'s `title`, plus a `title` on the select itself. The alternative, a custom popover like `CopyFrom`, means more code for three options.

**Combo `notes` prop.** An optional `notes` object (option → muted note text), rendered as a right-aligned `<span class="note">` in each list item. The add row passes `{R1: "part", __RV1: "model", R_base: ".param"}`. The filtering and the committed value stay the plain name. When one name is offered under two kinds, which is rare, the add row lists it once, with the first kind in the precedence order.

**Drag.** Pointer events on the handle, following the tile drag in `workspace.js`:
- A press starts a pending drag, which begins after `DRAG_START_PX` (4px) of movement, so a click keeps focus on the handle.
- On start, the entry wrappers' bounding boxes are measured to compute the boundary y-positions (above each entry, and below the last).
- While dragging, the nearest boundary gets the bar, except the two next to the dragged entry. A release with a shown bar calls `moveEntry` through `edit`.
- Escape, or a release with no bar, cancels.
- Arrow keys on the focused handle call `moveEntry(i, i±1)` and refocus the handle after re-render. Entries are keyed by object identity (a `WeakMap` id), so the moved entry's DOM, and focus, survive.

**Add-row commit.** `kindForNewTarget` picks the kind. The new entry is created (`{ref}`, `{model}` or `{param, value: ""}`) and appended through `edit`. Then `autopopulateEntry(entry, name)` or `fillParamValue(entry, name)` runs with `was` undefined, which is the existing "commit of a new target" path. Focus then moves on `nextTick` to the new entry's first value input or its "+ param" input.

**Removing old code.** These go: `addParameter`, `addModelParameter`, `addParamEntry`, `addParam`, `renameParam` and `removeParam`. The part-only `setValue`, `setSource`, `sourceValue`, `showValue`, `showSource` and `partAc`/`setPartAc`/`partAcKnown` go too, since harness sources use their own `dcValue`/`setDc`/`setSourceAc`. `acKnown` and `acPart` move to module level, because the grid uses them. The `.param` box CSS stays until `compact-sources`, since the source rows still use it.

## Risks / Trade-offs

- [The hidden entry actions are less discoverable than today's always-visible buttons] → This was accepted in the explore session. They show on hover and focus, they're in the tab order, and each has a tooltip.
- [Empty `value`/`dc`/`ac` now stay in the editor as `""`, so a config edited and saved has the same file content but the in-memory config differs from a fresh load] → It's only visible as the warned line until reload. Unsaved-edit detection compares the in-memory JSON, so clearing a value and saving leaves no false "unsaved" marker, because the snapshot is taken from the in-memory config.
- [Typed free text defaults to `P`, so with the netlist unavailable, typing `R1` makes a `.param`] → This was the user's chosen rule. The badge picker fixes it in one step, and the mismatch warning shows it once the netlist is back.
- [A drag inside the scrolling config body may need auto-scroll for long lists] → Parameter lists are short. Auto-scroll is left out, and the keyboard move covers long moves.
