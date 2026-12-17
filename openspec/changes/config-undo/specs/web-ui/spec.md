## ADDED Requirements

### Requirement: Undo and redo of config actions
The UI SHALL keep one undo history for the open config. Every committed change to the config SHALL be an **undo step**, recording the whole config as it was just before the change, with a label. A step SHALL be either a labelled action or an edit.

**Labelled actions.** Each of these actions SHALL record exactly one step, with the label given:
- deleting a study: `delete study <name>`;
- copying a study (see "Copy a study"): `copy study <name>`, naming the original;
- changing a study's analysis type (see "Changing a study's analysis type"): `change <name> to <type>`;
- **Delete invalid probes** (see "Invalid AC current probes after a type change"): `delete invalid probes`;
- removing a voltage or current probe with its remove control: `remove probe V(<net>)` or `remove probe I(<entry>)`;
- removing a parameter entry: `remove entry <target>`;
- removing a setting line from a parameter entry: `remove setting <name> of <target>`;
- resetting a parameter or `.param` entry to netlist values (see "Reset parameters to netlist values" and ".param entry editing"): `reset <target>`;
- removing a test harness source: `remove source <name>`;
- removing a PWL or list point from a source's stimulus: `remove point <n> of <source>`;
- removing a sweep axis: `remove sweep axis <n>`;
- removing a row of a zipped sweep axis: `remove row <n> of sweep axis <n>`;
- removing a simulator option: `remove option <name>`;
- every copy from another study, whatever is chosen at a clash (Skip, Overwrite or Keep both) or when there is no clash: `copy probes from <name>`, `copy parameters from <name>` or `copy sources from <name>`, as one step;
- moving a parameter entry: `move entry <target>`; moving a source: `move source <name>`; moving a sweep axis: `move sweep axis <n>`. Each completed drag or arrow-key press SHALL be one step.

An action SHALL record a step only when it changes the config; a cancelled confirmation, a cancelled clash choice, a cancelled drag or an action that changes nothing SHALL record none.

**Edits.** Any other change to the config (typing in a field, choosing from a picker, toggling a checkbox, adding an item) SHALL be recorded as an edit step once it is committed. A change made while focus is in a text field SHALL be committed when that field's change event fires or focus leaves it (for example on Enter, a picker choice or moving to another field), not on each keystroke, so typing in one field however slowly SHALL be one step. Any other change (a checkbox, a select, a button) SHALL be committed after 500 ms with no further change, so a burst of changes to the same item SHALL be one step. A change to another field or item SHALL first commit the pending one. A pending edit SHALL also be committed before a labelled action, an undo, a redo or a save. Changes that happen together in one action (for example a ref commit that also fills the entry's params) SHALL be one step. The edit's label SHALL be:
- `edit <field>` when the change is to one study's `name`, `description` or `sheet`, or to one analysis field (`tstep`, `tstop`, `tstart`, `uic`, `variation`, `points`, `fstart`, `fstop`), e.g. `edit tstop`;
- otherwise `edit <study name>` when the change is within one study;
- `edit settings` when it is within the simulator settings;
- `edit config` otherwise.
Labels SHALL be kept this simple; they name where the change was, not what it was.

**Keys.** Pressing Ctrl+Z (Cmd+Z on macOS) SHALL undo the most recent step not yet undone; repeated presses SHALL undo earlier steps in reverse order. Pressing Ctrl+Shift+Z or Ctrl+Y (Cmd+Shift+Z on macOS) SHALL redo the most recently undone step. While focus is in a text input, a text area or editable text, these keys SHALL be left to the browser's text undo and the history SHALL NOT act. When there is nothing to undo or redo, the keys SHALL do nothing and SHALL show no message.

**What undo restores.** Undoing a step SHALL return the config to exactly the state recorded for it, which is the state just after the previous step, so no other change is reverted with it. The config SHALL show unsaved edits unless that state equals the saved config, in which case it SHALL show none. Redoing SHALL return the config to the state it had just before the undo. Any new step, an edit included, SHALL discard every step that could be redone. An undo or redo, and loading a config, SHALL NOT itself record a step.

**Studies brought back or removed.** When an undo or redo brings back a study that the current config does not have (for example undoing a study delete), the study SHALL reappear at its position in the list with the result, run status, sweep progress and checked state it had when it was removed, and its tab SHALL reappear in the pane and at the place in that pane's strip it had, with its tiles and layout as they were. When that pane no longer exists, the tab SHALL be added at the end of the active pane's strip. When an undo or redo removes a study (for example undoing a study copy, or redoing a study delete), the study's result, status, checked state and tab SHALL go as they do when the study is deleted, and SHALL be kept with the history so that a later undo or redo brings them back. Undoing a type change SHALL bring back the study's result, run status and tab tiles that the change cleared, and redoing it SHALL clear them again.

**Selection and open choices.** After an undo or redo, the selected study SHALL stay selected while it exists. When it no longer exists, the study now at its position in the list SHALL be selected, else the last study, else none. An undo or redo SHALL close an open clash choice (see "Copy clash prompt"), the invalid AC current probes banner and the AC source hint. Which row of a table is expanded or holds focus MAY be reset by an undo or redo. The analyses remembered per study and type (see "Changing a study's analysis type") SHALL NOT be changed by an undo or redo.

**Feedback.** After an undo or redo, the top bar SHALL show a short status message, "Undid: <label>" or "Redid: <label>", beside the unsaved changes indicator, announced politely to assistive technology. The message SHALL NOT block other controls, SHALL be replaced by a newer one, and SHALL disappear by itself after about 4 seconds. It SHALL NOT replace or dismiss an error banner.

**Runs.** While a run or batch is in progress, or any study is running or sweeping, the undo and redo keys outside text fields SHALL change nothing and SHALL show the status message "Undo is not available while studies are running." The history SHALL be kept unchanged.

**Lifetime.** The history SHALL be kept across saves. It SHALL be cleared when a config is loaded, when the config is reloaded after a save conflict, and when another project is opened. It SHALL hold at most 100 steps; recording a step beyond that SHALL drop the oldest. Workspace actions (closing tiles, removing traces, changing the layout) SHALL NOT be undo steps, and an undo or redo SHALL NOT change the workspace except to bring back or remove the tabs and tiles described above. The UI SHALL offer no undo or redo buttons.

#### Scenario: Undo a probe removal
- **WHEN** a study's current probes are `R1` and `Q1:c`, the user removes `R1`, and presses Ctrl+Z with focus outside any text input
- **THEN** the current probes are `R1` and `Q1:c` again, in that order, and the top bar shows "Undid: remove probe I(R1)"

#### Scenario: Redo
- **WHEN** the user removes source `p12`, presses Ctrl+Z, then presses Ctrl+Shift+Z
- **THEN** `p12` is back after the undo and removed again after the redo, and the top bar shows "Redid: remove source p12"

#### Scenario: Ctrl+Y redoes
- **WHEN** the user removes a sweep axis, presses Ctrl+Z, then presses Ctrl+Y
- **THEN** the axis is removed again

#### Scenario: Several steps in reverse order
- **WHEN** the user removes parameter entry `R1`, then removes source `p12`, then presses Ctrl+Z twice
- **THEN** the first press brings back `p12` and the second brings back `R1` at its position

#### Scenario: Undo a study delete
- **WHEN** studies `A`, `B` and `C` are listed, `B` has run, is checked, and its tab holds two waveform tiles in the second pane, and the user deletes `B`, confirms, and presses Ctrl+Z
- **THEN** the list shows `A`, `B`, `C`, `B` shows its result and status, is checked, and its tab is back in the second pane at its place with the same two tiles and layout

#### Scenario: Declined delete records nothing
- **WHEN** the user clicks delete on study `B` and cancels the confirmation, then presses Ctrl+Z
- **THEN** nothing changes and no message is shown

#### Scenario: Undo a study copy
- **WHEN** the user copies study `B`, which selects `B (copy)`, and presses Ctrl+Z
- **THEN** `B (copy)` and its tab are gone, and the study that now follows `B` in the list is selected, or `B` when it is last

#### Scenario: Undo a type change
- **WHEN** `tran` study `s` has run and its tab holds two waveform tiles, the user changes it to `ac` and confirms, and presses Ctrl+Z
- **THEN** `s` is a `tran` study with its previous analysis, its result and status are back, and its tab holds the same two tiles

#### Scenario: Undo Delete invalid probes
- **WHEN** after a change to `ac` the user activates **Delete invalid probes**, removing `R1` and `Q1:c`, and presses Ctrl+Z
- **THEN** the current probes include `R1` and `Q1:c` again and the study is still an `ac` study

#### Scenario: Undo an Overwrite copy
- **WHEN** the current study has parameter entry `R1` with `value` `1k`, the user copies parameters from a study whose `R1` has `value` `47k` and chooses Overwrite, then presses Ctrl+Z
- **THEN** `R1` has `value` `1k` again, and the top bar shows "Undid: copy parameters from <that study's name>"

#### Scenario: Undo Keep both
- **WHEN** the user copies sources and chooses Keep both, adding `p12_copy1`, then presses Ctrl+Z
- **THEN** `p12_copy1` is gone and the other sources are as before the copy

#### Scenario: Cancelled clash records nothing
- **WHEN** a copy finds a clash and the user chooses Cancel, then presses Ctrl+Z
- **THEN** nothing changes

#### Scenario: Text fields keep their own undo
- **WHEN** the user removes a probe, then types in a source's DC input and presses Ctrl+Z there
- **THEN** only the browser's text undo happens in that input and the probe is not brought back

#### Scenario: Edits and actions undone in order
- **WHEN** the user removes probe `R1`, then changes the study's `tstop` from `1m` to `5m` and leaves the input, then presses Ctrl+Z outside any text input
- **THEN** `tstop` is `1m`, `R1` is still removed, and the top bar shows "Undid: edit tstop"; a second Ctrl+Z brings `R1` back and shows "Undid: remove probe I(R1)"

#### Scenario: Typing coalesced into one step
- **WHEN** the user types `150k` into a parameter setting, character by character, leaves the input, and presses Ctrl+Z
- **THEN** the setting returns to its value before the typing in one press, and the message reads "Undid: edit <study name>"

#### Scenario: Name edit label
- **WHEN** the user renames study `A` to `Bias`, leaves the input and presses Ctrl+Z
- **THEN** the study is named `A` and the message reads "Undid: edit name"

#### Scenario: Simulator settings edit
- **WHEN** the user changes a simulator option's value, leaves the input and presses Ctrl+Z
- **THEN** the option has its previous value and the message reads "Undid: edit settings"

#### Scenario: Move is a step
- **WHEN** a study's sources are `p12`, `n12`, and the user drags `n12` above `p12`, then presses Ctrl+Z
- **THEN** the sources are `p12`, `n12` and the message reads "Undid: move source n12"

#### Scenario: New step clears redo
- **WHEN** the user removes source `p12`, presses Ctrl+Z, removes source `n12`, then presses Ctrl+Shift+Z
- **THEN** nothing is redone and `p12` is still present

#### Scenario: Edit after undo clears redo
- **WHEN** the user removes source `p12`, presses Ctrl+Z, edits a field and leaves it, then presses Ctrl+Shift+Z
- **THEN** nothing is redone and `p12` is still present

#### Scenario: Undo across a save
- **WHEN** the user removes probe `R1`, saves, and presses Ctrl+Z
- **THEN** `R1` is back and the UI shows unsaved edits; pressing Ctrl+Shift+Z removes it again and the UI shows no unsaved edits

#### Scenario: Undo back to the saved state
- **WHEN** a config with no unsaved edits has a source removed and the user presses Ctrl+Z
- **THEN** the source is back and the UI shows no unsaved edits

#### Scenario: Cleared on load and project change
- **WHEN** the user removes a probe and then reloads the config after a save conflict, loads the config, or opens another project and comes back, and presses Ctrl+Z
- **THEN** nothing changes and no message is shown, and loading recorded no step

#### Scenario: Capped at 100 steps
- **WHEN** the user makes 101 steps and then presses Ctrl+Z 101 times
- **THEN** the first 100 presses undo the last 100 steps and the 101st does nothing, so the first step stays done

#### Scenario: Not while running
- **WHEN** a batch is running, or a study's sweep is running, and the user presses Ctrl+Z outside any text input
- **THEN** the config does not change, the top bar shows "Undo is not available while studies are running.", and once the run ends Ctrl+Z undoes the most recent step

#### Scenario: Message goes away
- **WHEN** the top bar shows "Undid: remove source p12"
- **THEN** the message disappears by itself after about 4 seconds, and other controls stay usable meanwhile

#### Scenario: Selection kept
- **WHEN** study `A` is selected, the user removes one of its sweep axes and presses Ctrl+Z
- **THEN** `A` is still selected and its axis is back

#### Scenario: Workspace actions not undone
- **WHEN** the user closes a tile and presses Ctrl+Z
- **THEN** the tile is not brought back and, when there is an earlier undo step, that step is undone instead

#### Scenario: Cmd on macOS
- **WHEN** on macOS the user removes a probe, presses Cmd+Z, then Cmd+Shift+Z
- **THEN** the probe is brought back and then removed again

## MODIFIED Requirements

### Requirement: Reset parameters to netlist values
Each component entry and each model entry SHALL show a **reset** button while the netlist is available and the netlist information gives parameter values for the entry's current `ref` or model (matched case-insensitively). The button SHALL show the Material Symbols `restore_page` icon and no text, SHALL be the same height as the entry's delete button, and SHALL have the tooltip and accessible name "Restore params to netlist values". Activating it SHALL replace the entry's parameters with exactly the parameters the netlist information gives for that part: their names spelled, ordered and set as given. Any other parameter on the entry (for example one left over from a previous `ref` or model, or one the user added) SHALL be removed. The button SHALL be disabled when the reset would change nothing. A reset SHALL be an unsaved edit.

A reset SHALL be an undo step in the config's undo history (see "Undo and redo of config actions"), labelled `reset <target>`. Pressing Ctrl+Z (Cmd+Z on macOS) with focus outside any text field, when the reset is the most recent step not yet undone, SHALL undo it, restoring that entry's parameters exactly as they were before it (names, settings and order); repeated presses SHALL undo earlier steps, resets, other actions and edits alike, in reverse order. Ctrl+Z SHALL NOT act while focus is in a text input, text area or editable text, so text editing keeps its own undo.

#### Scenario: Reset restores netlist values
- **WHEN** on a study of `clk_pulse` an entry for `XRV1` has params `{"pos": "0.9", "tc1": "1m"}` and the user clicks the reset button
- **THEN** the entry's params are exactly `{"R": "100k", "POS": "0.2"}` (`tc1` removed) and the config is marked as having unsaved edits

#### Scenario: Reset on a model entry
- **WHEN** a model entry for `__RV1` has `position` set to `0.2` and the user clicks the reset button
- **THEN** the entry's params are exactly `{"r": "100k", "position": "0.5"}`

#### Scenario: Reset button appearance
- **WHEN** an entry for `XRV1` is shown with the netlist available
- **THEN** its reset button shows the `restore_page` icon without text, is as tall as its delete button, and its tooltip reads "Restore params to netlist values"

#### Scenario: Reset button availability
- **WHEN** an entry's ref is `R1` (no named parameters), the netlist is unavailable, or the entry for `XRV1` already has exactly `{"R": "100k", "POS": "0.2"}`
- **THEN** the button is not shown for the first two, and is shown disabled for the last

#### Scenario: Undo a reset
- **WHEN** the user resets an entry for `XRV1` whose params were `{"POS": "0.9", "R": "47k"}` and then presses Ctrl+Z with focus outside any text input
- **THEN** the entry's params are `{"POS": "0.9", "R": "47k"}` again, in that order

#### Scenario: Undo several resets in order
- **WHEN** the user resets entry A, then entry B, then presses Ctrl+Z twice
- **THEN** the first press restores entry B and the second restores entry A

#### Scenario: Text undo untouched
- **WHEN** the user resets an entry, then types in a param setting input and presses Ctrl+Z there
- **THEN** only the browser's text undo happens in that input and the reset is not undone

### Requirement: .param entry editing
A `.param` entry SHALL be saved as `{"param": <name>, "value": <value>}`, and component and model entries SHALL be unaffected. `.param` entries are added from the parameter grid's add row (see "Parameter grid") and shown in the grid with the kind badge `P` (see "Parameter entry kinds"). A `.param` entry in the grid SHALL have:
- A name picker as its target. When the netlist is available, it SHALL offer the netlist's top-level `.param` names, leaving out names chosen by the study's other `.param` entries (matched case-insensitively). It SHALL accept any text, so a study can add a variable the netlist does not define, and SHALL offer no suggestions while the netlist is unavailable.
- Exactly one line, holding the value input, whose setting-name cell is blank and which cannot be renamed or removed.
- The entry's remove control.

A `.param` entry SHALL NOT have `params`, `dc` or `ac`, and SHALL NOT show the "+ param" line. A `.param` entry loaded from a config SHALL be shown as a `.param` entry, and saving SHALL keep its `param` and `value` as they are.

When the user commits a name on a `.param` entry (by picking it or by typing it and leaving or confirming the input), the netlist is available, the netlist defines that name (matched case-insensitively), and the entry's value is empty, the UI SHALL set the entry's value to the netlist's value, as text unchanged, as an unsaved edit. A non-empty value SHALL NOT be overwritten. A commit that leaves the name unchanged (matched case-insensitively, ignoring surrounding spaces, against the name the input held when it gained focus) SHALL NOT change the entry. Nothing SHALL be set when a config is loaded.

A `.param` entry SHALL show the same **reset** button as component and model entries, with the tooltip and accessible name "Restore value to netlist value", while the netlist is available and defines the entry's name. Activating it SHALL set the entry's value to the netlist's value. The button SHALL be disabled when the value already equals it. Such a reset SHALL be an unsaved edit and an undo step (see "Undo and redo of config actions"), so Ctrl+Z (Cmd+Z on macOS) restores the entry's previous value under the same rules as other resets.

When the user adds a study, of any type, while the netlist is available, the new study's `parameters` SHALL start with one `.param` entry per top-level `.param` definition the netlist information gives, in that order, with the name spelled and the value written as given. A study added while the netlist is unavailable, or whose netlist has no top-level `.param`, SHALL start without them. Existing studies SHALL never get `.param` entries added automatically: loading a config, opening a project, or the netlist information becoming available SHALL NOT add any, and a `.param` entry the user removes SHALL stay removed.

#### Scenario: New study starts with the netlist's .param entries
- **WHEN** on `param_divider` the user adds a `tran` study
- **THEN** its `parameters` are `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]`, shown as `.param` entries, as an unsaved edit

#### Scenario: Existing studies not changed
- **WHEN** a `param_divider` config whose study has no `.param` entries is loaded, or the user removes a `.param` entry from a study and saves and reloads
- **THEN** no `.param` entry is added to that study and the config is not marked as having unsaved edits

#### Scenario: Add a .param entry
- **WHEN** on a study of `param_divider` the user picks `n` (labelled as a `.param`) in the parameter grid's add row, changes the filled-in value `2` to `3` and saves
- **THEN** the study's `parameters` in the file contains `{"param": "n", "value": "3"}`, and `kicadspice run` accepts the config

#### Scenario: Name suggestions
- **WHEN** a study of `param_divider` already has a `.param` entry for `n`, and the user opens the name picker of another `.param` entry, or the add row's picker
- **THEN** the picker offers `m` and `R_base` but not `n`

#### Scenario: New variable accepted
- **WHEN** the user types `k` (not defined in the netlist) in the add row, which creates a `.param` entry, enters `3` as its value and saves
- **THEN** the saved entry is `{"param": "k", "value": "3"}`

#### Scenario: Value filled from the netlist
- **WHEN** on a study of `param_divider` the user types `r_base` in the add row and presses Enter
- **THEN** the entry's value is `10k`

#### Scenario: Value not overwritten
- **WHEN** a `.param` entry has value `47k` and the user commits the name `R_base`
- **THEN** the entry's value stays `47k`

#### Scenario: Reset a .param entry
- **WHEN** a `.param` entry for `R_base` has value `47k` and the user clicks its reset button, then presses Ctrl+Z with focus outside any text input
- **THEN** the value becomes `10k` after the reset and `47k` again after the undo

#### Scenario: No .param suggestions or reset without netlist information
- **WHEN** the netlist is unavailable
- **THEN** a `.param` entry's name picker and the add row's picker offer no suggestions and accept typed text, and the entry shows no reset button

#### Scenario: Loaded .param entry kept
- **WHEN** a config whose study has `{"param": "n", "value": "3"}` is loaded, another field is edited, and the config is saved
- **THEN** the saved study still contains that entry unchanged, and loading did not mark the config as having unsaved edits

### Requirement: Reordering parameter entries
Each entry's first line SHALL have a drag handle showing `drag_indicator`, with the tooltip "Drag to reorder" and the accessible name "Move entry <target>" ("Move entry" while the target is empty). The user SHALL be able to move an entry, with all its settings, to another position in `parameters`. Settings within an entry SHALL NOT be reorderable.

Pressing the pointer on a handle and moving it SHALL start a drag. While dragging:
- the dragged entry SHALL be dimmed;
- a horizontal bar across the grid SHALL show at the boundary between entries nearest the pointer (above the first entry, between two entries, or below the last entry, but never inside an entry or below the add row), where the entry will go.

No bar SHALL show at the two boundaries next to the dragged entry, since dropping there would not move it. Releasing over a shown bar SHALL move the entry there as an unsaved edit. Releasing elsewhere, or pressing Escape, SHALL cancel the drag without changing the study.

With focus on a handle, ArrowUp and ArrowDown SHALL move the entry one place up or down as an unsaved edit, keeping focus on its handle. At the first or last position they SHALL do nothing.

Moving an entry SHALL change only its position. Its contents SHALL be unaffected. Each completed move (a drag released over a bar, or one ArrowUp or ArrowDown press that moves the entry) SHALL be one undo step labelled `move entry <target>` (see "Undo and redo of config actions"); a cancelled drag, or an arrow press at the first or last position, SHALL record none.

#### Scenario: Drag an entry up
- **WHEN** a study's entries are `R1`, `C1`, `XRV1`, and the user drags `XRV1`'s handle to the bar above `R1` and releases
- **THEN** the entries are `XRV1`, `R1`, `C1`, with `XRV1`'s settings unchanged, and the config has unsaved edits

#### Scenario: Insertion bar while dragging
- **WHEN** the user drags `R1`'s handle over the boundary between `C1` and `XRV1`
- **THEN** a bar shows across the grid at that boundary and `R1` is dimmed; over the boundaries just above and below `R1`, no bar shows

#### Scenario: Cancel a drag
- **WHEN** the user drags an entry and presses Escape before releasing
- **THEN** the entries keep their order, the config has no new unsaved edit, and no undo step is recorded

#### Scenario: Keyboard move
- **WHEN** focus is on `C1`'s handle and the user presses ArrowUp
- **THEN** the entries are `C1`, `R1`, `XRV1`, and focus stays on `C1`'s handle; pressing Ctrl+Z then gives `R1`, `C1`, `XRV1` and shows "Undid: move entry C1"

#### Scenario: Order saved
- **WHEN** the user moves `XRV1` above `R1` and saves
- **THEN** the study's `parameters` in the file list the `XRV1` entry before the `R1` entry

### Requirement: Changing a study's analysis type
For a study of type `op`, `tran` or `ac`, the first row of the Analysis section SHALL be a **Type** select offering `op`, `tran` and `ac`, showing the study's type. The select SHALL be disabled while the study is running or its sweep is running.

**Analysis.** Choosing another type SHALL set the study's `type` to it and replace its `analysis`:
- with the analysis the study last had with that type during this session, when there is one;
- otherwise with the new type's defaults: for `tran` `{"tstep": "1u", "tstop": "1m"}`, for `ac` `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`, the same as a new study of that type;
- for `op`, the study SHALL have no `analysis` key.

Before replacing it, the UI SHALL remember the study's current analysis (as it is, unsaved edits included) under the study and the type it is leaving. This memory SHALL be kept in the page only, per study and per type, and SHALL be lost when the page is reloaded or another project is opened. Only the study's current type's analysis SHALL be saved to the config. The study's name, description, sheet, probes, parameters, sweep and sources SHALL NOT be changed by a type change (apart from removing probes the user chooses to delete, see "Invalid AC current probes after a type change"). A type change SHALL be an unsaved edit.

**Results and tiles.** When the study has a result (from a single run or a sweep, whether it succeeded or failed), choosing another type SHALL first ask the user to confirm, saying that the study's result will be cleared and its tiles removed. If the user cancels, the select SHALL show the study's type again and nothing SHALL change. If the user confirms, or when the study has no result, the UI SHALL clear the study's result and run status (it shows that it has not run) and remove every tile from the study's tab, leaving the tab in place and empty, so that the next run adds the tiles for the new type (see "Values tile", "Waveform tile" and "AC waveform tiles"). Tiles SHALL NOT be converted to the new type. Other studies' results and tiles SHALL NOT change.

**Undo.** A type change that goes ahead SHALL be one undo step (see "Undo and redo of config actions"), labelled `change <name> to <type>`. Undoing it SHALL restore the study's type and analysis as they were before the change and, when the change cleared a result, the study's result, run status and tab tiles as they were; redoing it SHALL apply the change again, clearing them again, without asking for confirmation. A cancelled confirmation SHALL record no step. Undo and redo SHALL NOT change the analyses remembered for the session.

#### Scenario: Op to tran
- **WHEN** an `op` study with probes `/out` and `R1` is selected and the user chooses `tran` in the Type select
- **THEN** the study's type is `tran`, the Analysis section shows `tstep` `1u` and `tstop` `1m`, its summary reads `.tran 1u 1m`, its probes are unchanged, and the UI shows unsaved edits

#### Scenario: Tran to op removes the analysis
- **WHEN** the user changes a `tran` study to `op` and saves
- **THEN** the saved study has `"type": "op"` and no `analysis` key, and the Analysis summary reads `.op`

#### Scenario: Analysis remembered for the session
- **WHEN** a `tran` study has `tstep` `10u` and `tstop` `5m`, and the user changes it to `ac`, edits `fstop` to `10Meg`, then changes it back to `tran`
- **THEN** the study's analysis is `{"tstep": "10u", "tstop": "5m"}` again, and changing it to `ac` once more shows `fstop` `10Meg`

#### Scenario: Memory lost on reload
- **WHEN** the user changes a `tran` study with `tstop` `5m` to `ac`, saves, reloads the page and reopens the project, and changes the study back to `tran`
- **THEN** the study's analysis is `{"tstep": "1u", "tstop": "1m"}`

#### Scenario: Only the current analysis saved
- **WHEN** the user changes a `tran` study to `ac` and saves
- **THEN** the saved study's `analysis` is `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` with no transient fields

#### Scenario: Confirm clears the result and tiles
- **WHEN** `tran` study `s` has run and its tab holds two waveform tiles, and the user chooses `ac` and confirms
- **THEN** `s` shows that it has not run, its tab is still present and holds no tiles, and running it adds the AC waveform tiles for its probes

#### Scenario: Cancel changes nothing
- **WHEN** `tran` study `s` has run and the user chooses `ac` and cancels the confirmation
- **THEN** the Type select shows `tran`, the study's analysis, result and tiles are unchanged, and no unsaved edit is added

#### Scenario: No confirmation without a result
- **WHEN** study `s` has not run and its tab holds a waveform tile the user added, and the user changes its type
- **THEN** no confirmation is asked, the type changes, and the tab is emptied

#### Scenario: Sweep result cleared
- **WHEN** `op` study `s`'s sweep has finished and the user changes it to `tran` and confirms
- **THEN** its values tile and sweep plot tiles are removed and it shows that it has not run

#### Scenario: Disabled while running
- **WHEN** study `s` or its sweep is running
- **THEN** its Type select is disabled

#### Scenario: Other studies untouched
- **WHEN** studies `a` and `b` have both run and the user changes `a`'s type and confirms
- **THEN** `b`'s result and tiles are unchanged

#### Scenario: Undo a type change restores the result
- **WHEN** `tran` study `s` with `tstop` `5m` has run and its tab holds two waveform tiles, and the user changes it to `ac`, confirms, and presses Ctrl+Z with focus outside any text input
- **THEN** `s` is a `tran` study with `tstop` `5m`, it shows its result and status again, and its tab holds the same two tiles
