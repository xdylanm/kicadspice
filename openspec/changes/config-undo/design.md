## Context

The only undo today is the reset history in `useStudyEditors` (editors.js ~1308-1342): `resetHistory` holds `{parameter: toRaw(entry), before}`, `undoReset()` finds the entry by raw identity across all studies, and a document `keydown` listener calls it on Ctrl/Cmd+Z outside `input`/`textarea`/contenteditable. app.js clears it (`editors.clearResetHistory()`) in `loadConfig` and `openProject`.

Other relevant state in app.js:
- `config` (a ref, deep reactive) and `snapshot` (the saved config as JSON); `dirty = JSON.stringify(config) !== snapshot`.
- Per-study page state keyed by id: `results`, `statuses`, `checked` (a Set), and the workspace `layout` (`panes` tree with tab ids per pane, `trees[id]` per tab). A `watch` on the joined study ids calls `syncTabs`, which drops tabs of gone studies and appends tabs for new ones at the end of the active pane.
- `deleteStudy` confirms, splices, drops `checked`/`statuses`/`results`, and fixes the selection; `copyStudy` inserts a deep copy after the original and selects it; `changeType` confirms when there is a result, clears result/status, `clearTab`s, applies `withAnalysisForType` with the session `analysisMemory`, and opens the AC banner/hint; `deleteInvalidAcProbes` splices current probes.
- Removal controls live in several places: ProbeTable `remove(index)` (emits `edit`), ParameterGrid `removeEntry`/`removeLine` (emit `edit` / call `removeSetting`), editors.js `removeSource`, `removePoint`, `removeOption` (simulator editor), `resetEntry`, copy-from (`copyProbes`, `copyParameters`, `copySources` through `startCopy` and the CopyPrompt's `apply(mode)`), and SweepEditor `removeAxis`/`removeRow` (calling the pure sweep.js functions).

## Goals / Non-Goals

**Goals:**
- One linear undo/redo history in which every committed config change is a step: labelled actions (every removal or replacement, copy study, change type, Delete invalid probes, moves) and edits. Undo never reverts a later change together with an earlier one.
- Undoing a study delete or a type change also brings back the page state the action threw away (result, status, checked state, tab and tiles).
- Each labelled action is wrapped once at its call site; edits are caught by one config watcher; no per-action inverse code.
- A pure, Node-testable history module.

**Non-Goals:**
- Per-keystroke undo outside text fields (the browser's text undo covers typing inside a focused field).
- Undo of workspace actions (tiles, traces, layout) — browser storage, not config.
- Toolbar buttons, a history list, persistence across page reloads.

## Decisions

### Config snapshots, not per-action inverses
Each step stores the config as a JSON string taken just before the change (`before`). Undo replaces the config with `JSON.parse(before)`; redo with the state that was current when the undo happened. Alternatives: per-action inverse operations (as `resetHistory` does) need an inverse for each of ~15 actions and must find the touched objects again by identity, which breaks as soon as anything replaces them; a diff/patch layer is more machinery than a config of a few KB needs. Snapshots make every action undoable with one wrapper (and every edit with one watcher) and are exact by construction.

Because every committed change is a step (labelled actions explicitly, everything else through the edit watcher below), each step's `before` equals the state the previous step left. Undoing one step therefore reverts only that change; nothing made later is reverted with it. Redo is the usual stack: any new step, an edit included, clears it.

### History module (static/history.js)
Pure, no Vue:
```js
createHistory({ cap = 100 }) -> {
  record({ label, before, side }),              // pushes; clears redo; drops oldest beyond cap
  undo(current, currentSide) -> step | null,    // pops undo, pushes {label, state: current, side: currentSide} to redo
  redo(current, currentSide) -> step | null,    // pops redo, pushes the current state back to undo
  clear(), canUndo(), canRedo(),
}
editLabel(beforeConfig, afterConfig) -> string  // see "Edit labels"
```
`step` carries `{ label, state, side }`. States are JSON strings, so comparisons are string equality and nothing aliases the live config. The edit coalescer's pure part (pending edit keyed by changed path, "same path or not") also lives here so it can be unit-tested.

### Edit steps: one deep watcher with a pending edit
app.js keeps `baseline`, the JSON of the config as of the last recorded step (or load). A `watch(config, …, { deep: true })` compares `JSON.stringify(config.value)` with `baseline` (and with the pending edit's latest state); when it differs and recording is not suppressed, it opens or extends a **pending edit** `{ before: baseline, path, label }`:
- `path` is the first differing leaf path between `before` and the new state (a cheap recursive walk over the two parsed objects); a change at a different path first commits the pending edit, then opens a new one.
- **Commit points.** A pending edit is committed (recorded with its `before` and `editLabel`, `baseline` set to the current JSON, redo cleared) when:
  - focus is in a text field (input, textarea, contenteditable) at the time of the change and that field fires `change` or `focusout` (one document listener each, capture phase). Inputs bound with `@input` write the config on every keystroke; keying their commit on the field's change/blur, not on a timer, keeps slow typing in one field one step;
  - otherwise (checkbox, select, button-driven changes) after a 500 ms quiet period with no further change at that path;
  - before any labelled action, undo, redo or save.
- An uncommitted in-progress edit in a focused field is not a step yet. Ctrl+Z there is the browser's text undo; once focus leaves, the edit is committed and Ctrl+Z outside the field undoes it as one step.
- Changes made in the same tick (e.g. a ref commit that also autopopulates params, `fillParamValue`) arrive as one watcher call and become one step.

### Edit labels
`editLabel` uses the first differing path: `studies[i].name|description|sheet` → `edit name|description|sheet`; `studies[i].analysis.<key>` for the tran/ac keys → `edit <key>`; anything else inside `studies[i]` → `edit <study name>` (the name after the change); inside `simulator` → `edit settings`; else `edit config`. Deliberately simple: it says where, not what.

### Suppressing the watcher
A `suppress` counter is raised around: labelled actions (`undoable`), undo/redo `applyState`, `loadConfig` (load, Reload after a conflict, Create config) and `openProject`. Each of these sets `baseline` to the resulting JSON before lowering the counter, so the watcher's later (async, pre-flush) call sees no difference and records nothing; load and open also `clear()` the history and drop any pending edit. This is what keeps a labelled action from being recorded twice and keeps restoring from recording a step.

### Labelled actions: `undoable(label, fn)`
In app.js: commit any pending edit, raise `suppress`, take `before = JSON.stringify(config.value)` and `side = captureSide()`, run `fn()`, take `after`; record only when `after !== before` (so cancelled confirms, cancelled clash choices, cancelled drags and no-op resets record nothing, and do not clear redo); set `baseline = after`; lower `suppress`. `label` may be a function evaluated before `fn` runs, so it can name what is about to be removed. It is provided to components with `provide("undoable", …)` and passed to `useStudyEditors` / `useSimulatorEditor` in their options.

Call sites:
- app.js: `deleteStudy` (inside, after the confirm), `copyStudy`, `changeType` (after the confirm, around the clear + `withAnalysisForType`), `deleteInvalidAcProbes`, source moves (the `sourceRowDrag` drop and `moveSourceByKey`, `move source <name>`).
- editors.js: `resetEntry`; `removeSource`; `removePoint`; `removeOption`; `copyProbes`; in `startCopy`, the `merge` passed as `apply` and the direct `merge("skip")` call, so the step is recorded when the copy actually lands.
- Components: ProbeTable `remove` and ParameterGrid `removeEntry` emit `edit` with a label (e.g. `edit(fn, "remove probe I(R1)")`) and `editProbes`/`editParameters` wrap when a label is given (renames that empty a probe stay plain edits); ParameterGrid `removeLine` and SweepEditor `removeAxis`/`removeRow` wrap through the injected `undoable`; ParameterGrid entry moves (drop and arrow keys, `move entry <target>`) and SweepEditor axis moves (`move sweep axis <n>`) likewise. sweep.js stays pure.
- Each move is its own step (one per released drag or arrow press); consecutive arrow presses are not merged, to keep the rule simple.

### Side state for studies brought back or removed
`captureSide()` returns, per study id: `result` (reference to `results[id]`), `status`, `checked`, the tab's placement `{ paneId, index }` and a deep clone of `layout.trees[id]`. References to results are safe: a result object is replaced, not mutated, once a run finishes, and undo is disabled while anything runs. Trees are cloned because the workspace mutates them in place.

On restore (`applyState(state, side)`), compare the current studies with the target's:
- **present in target, absent now** (undo delete, redo copy): restore `results`/`statuses`/`checked` from `side`; set `layout.trees[id]` to a clone of the side tree and insert `id` into the pane `paneId` at `index` (clamped) when that pane exists. This is done synchronously in the same tick as the config replacement, before the `syncTabs` watcher runs, so `syncTabs` sees the tab already present; when the pane is gone it appends the tab to the active pane itself, and `trees[id]` is already set so the tiles survive.
- **absent in target, present now** (undo copy, redo delete): drop `checked`/`statuses`/`results` as `deleteStudy` does; `syncTabs` removes the tab. The current side was captured into the opposite stack first, so the next undo/redo can bring it all back.
- **present in both with a different `type`** (undo/redo of a type change): set `results`/`statuses` and `layout.trees[id]` from `side` (absent → cleared). Studies whose type is unchanged keep their live result and tiles untouched.

Each history entry thus holds the side state of the moment it describes; when undo pushes the current state to the redo stack it captures the current side with it.

### Restoring the config and keeping selection
`config.value = JSON.parse(state)` replaces the objects (simplest, and identical key order keeps `dirty` exact: undoing back to the saved JSON makes it clean with no special case). Selection: keep `selectedId` when that id exists in the target; else pick the study at the old selected index (clamped), else null — the same fallback as `deleteStudy`. Then reset transient references that point at replaced objects: `copyPrompt = null`, `closeTypeNotices()`, `expandedSource = null`, `focusedSource = null`, `sourceRowDrag.end()`, `cancelDescription()`. `analysisMemory` is left alone.

### Keyboard: one document listener in app.js
Replaces the listener in editors.js. Undo: `key` `z`/`Z` with Ctrl or Meta, no Shift, no Alt. Redo: `z` with Ctrl/Meta + Shift, or `y` with Ctrl (no Meta; Cmd+Y is not a macOS convention). Skipped when the target is a text field: `textarea`, contenteditable, or an `input` whose type is text-like (not checkbox, radio, button, range, color, file). When a step is applied, `preventDefault()`; when there is nothing to do, return without preventing default and without a message. While `running` or any status is `running` (covers sweeps reattached outside a batch), prevent default, show "Undo is not available while studies are running." and leave the history alone. Rationale: restoring a study whose run is being followed, or removing one, would race with `runStudies`/`followSweep` writing `results`/`statuses`; deleting and copying are already disabled during runs, so this keeps the same rule.

### Feedback: a top-bar status, not the banner
A `undoMessage` ref shown as a muted `<span role="status" aria-live="polite">` in the top bar next to "unsaved changes"; a 4 s timer clears it, a new message restarts the timer. The existing `message` banner is for errors and needs a Dismiss click; reusing it would hide or replace real errors. There is no "(and later edits)" suffix: with every change a step, nothing extra is ever reverted.

### Lifetime and cap
`history.clear()` replaces `editors.clearResetHistory()` in `loadConfig` (which also covers Reload after a conflict and Create config) and in `openProject`. Save commits a pending edit and otherwise does not touch the history. Cap 100, oldest dropped (raised from 50 because edits now take steps too); with configs of a few KB this is around a MB of strings at most, plus retained result references.

## Risks / Trade-offs

- **Many more steps** → every committed edit is a step, so undoing an action made long ago takes many presses, and the cap (100) can drop it sooner. Accepted for the guarantee that nothing is reverted silently.
- **Watcher cost** → a deep watcher plus `JSON.stringify` of the whole config on every reactive change (each keystroke in `@input` fields). Configs are a few KB, so this is well under a millisecond; if it ever shows up, the stringify can be debounced to the next frame without changing behaviour.
- **Coalescing edge cases** → the changed-path key is the first differing leaf, so one change touching several paths (autopopulate) is one step labelled by its first path; a change event that never fires (an input removed while focused) leaves the pending edit to be committed at the next commit point (another change, action, undo, redo or save), which still records it before anything else. A non-user write to the config outside load (any normalising code) would show up as an edit step; implementation must check for such writes (see tasks) and suppress them or move them into load.
- **Replaced objects break cached references** (expanded/focused source, open clash prompt closure, ProbeTable insert row, ParameterGrid line focus, drags in progress) → reset the known ones on restore; the spec allows row expansion/focus to reset. Any missed cache shows as stale UI, not data loss, because all edits go through `study` which is recomputed from `selectedId`.
- **Stimulus "set aside" memory** (a WeakMap keyed by source objects) is lost for restored sources → switching a restored source's function back starts from defaults. Minor.
- **Retained results**: up to 100 steps may hold references to large sweep results → cleared on load/open; acceptable for a desktop tool.
- **Restoring a tab next to a pane that was split or merged since** → falls back to the active pane's strip end, as specified.
- **Key collisions**: workspace components register capture-phase keydown listeners for drags/menus; they handle Escape/arrows, not Z/Y, so the bubbling document listener does not conflict. A focused `select` is not a text field, so Ctrl+Z there undoes a step.
- **Type-change redo skips the confirmation** → the user just undid it, so asking again adds friction without protecting anything; the cleared result is kept in the history for the next undo.
- **Analysis memory** from study-copy-and-type is page state outside the config and is untouched by undo/redo.
