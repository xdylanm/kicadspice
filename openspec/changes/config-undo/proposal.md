## Why

Issue #77: "Every delete action has a ctrl+z undo". Today only parameter resets can be undone (Ctrl+Z). Deleting a study, removing a probe, a parameter entry, a source or a sweep axis, overwriting entries from another study, or changing a study's type cannot be taken back, so a slip costs re-entering the config by hand, or for a study its result and tiles.

## What Changes

- One undo history for the config, replacing the reset-only history. Every committed change to the config is a step: the UI records a snapshot of the config before it, with a label. **Ctrl+Z** (Cmd+Z on macOS) restores the most recent one, and **Ctrl+Shift+Z** or **Ctrl+Y** (Cmd+Shift+Z on macOS) redoes it. Any new step clears the redo steps. Because every change is a step, undo walks back through edits and actions in order and never reverts a later change with an earlier one.
- Labelled actions, one step each: every config action that removes or replaces something (delete study; remove voltage or current probe; remove parameter entry; remove a setting line; remove source; remove sweep axis; remove a zipped-axis row; remove a PWL/list point; remove a simulator option; every copy-from (probes, parameters, sources, including Skip, Overwrite and Keep both); parameter and `.param` reset), plus copy study, change type, **Delete invalid probes**, and moves (parameter entry, source, sweep axis).
- Edits: any other committed change (a text field's commit on change/blur, not each keystroke; other controls after a 500 ms quiet period) is its own step, labelled simply: `edit <field>` for a study's name, description, sheet or an analysis field, else `edit <study name>`, `edit settings` or `edit config`. Within a focused text field, Ctrl+Z stays the browser's text undo.
- Undoing a study delete brings back the study at its position with its result, run status, checked state and its tab with its tiles and layout. Undoing a type change brings back the result, run status and tiles it cleared.
- Ctrl+Z and the redo keys inside an input, text area or editable text keep the browser's text undo.
- The history survives Save (undoing after a save makes the config unsaved; undoing back to the saved state makes it clean), is cleared when a config is loaded, on Reload, or when another project opens, and keeps at most 100 steps.
- After an undo or redo a short message ("Undid: remove probe I(R1)", "Undid: edit tstop", "Redid: …") shows for a few seconds and goes away by itself. With nothing to undo or redo the keys do nothing.
- Undo and redo are not available while a run, batch or sweep is in progress; a short message says so.
- **BREAKING (behaviour)**: "Undoing a type change is not provided" no longer holds; a type change is undoable.
- Out of scope: workspace actions (closing tiles, removing traces, layout), which live in browser storage, not the config; toolbar undo/redo buttons.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: adds "Undo and redo of config actions" (the shared history, its keys, labelled actions and edit steps, commit and coalescing rules, study delete and type change side state, lifetime, cap, feedback, runs); modifies "Reset parameters to netlist values" and ".param entry editing" to use the shared history instead of the reset-only one, "Reordering parameter entries" to make a move a step, and "Changing a study's analysis type" to make a type change undoable.

## Impact

- `src/kicadspice/web/static/history.js` (new): pure undo/redo history (record, undo, redo, cap, clear) and the edit coalescer and edit-label helper.
- `src/kicadspice/web/static/app.js`: history ownership, the config watcher that records edit steps, the document key handler, the status message, wrapping of source moves, wrapping of delete study, copy study, change type, Delete invalid probes; side state for study delete and type change; clearing on load, reload and project open.
- `src/kicadspice/web/static/editors.js`: remove `resetHistory`/`undoReset`/`clearResetHistory` and its key listener; wrap resets, probe removal, parameter entry and setting line removal, copy-from merges, parameter entry and sweep axis moves, source, PWL/list point and simulator option removal, sweep axis and row removal (sweep.js stays pure).
- `tests/`: Node unit tests for the history module, template compile test.
- `docs/usage.md`: the undo/redo keys and what they cover.
- No server or config format changes.
