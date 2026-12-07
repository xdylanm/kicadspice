## ADDED Requirements

### Requirement: Sweep axis assignment
Each setting line of the parameter grid SHALL *match* at most one sweep target, compared case-insensitively:
- a `.param` entry's line matches `{"param": <name>}`;
- a model entry's line for param `<p>` matches `{"model": <model>, "param": <p>}`;
- a part entry's `value`, `dc` or `ac` line matches `{"ref": <ref>, "field": "value" | "dc" | "ac"}`;
- a part entry's line for param `<p>` matches `{"ref": <ref>, "param": <p>}`.

A line is *swept* when a target of one of the study's sweep axes matches it. The axes SHALL be numbered from 1 in their order in `sweep`. A swept line's axis cell SHALL show its axis number, dimmed when that axis is disabled. A line that is not swept SHALL show an empty axis cell, meaning the setting is fixed at its value. An empty axis cell SHALL still be visible, drawn with a solid grey border and a light grey fill.

The axis cell SHALL be a button with the accessible name "Sweep axis of <target> <setting>" that opens a menu offering each axis, as "Axis <n>" followed by its targets' column names, then "New axis", then "Fixed". The menu SHALL be operable by keyboard as the copy-from menu is. Choosing:
- **New axis** SHALL append an enabled axis whose only target matches the line, with `values` holding the line's value as its only item, saved as a list item the user has edited is (see "Sweep section");
- **Axis <n>** SHALL add a target matching the line to that axis (see "Sweep section" for how its values change);
- **Fixed** SHALL remove the line's target from its axis.

A line moved from one axis to another SHALL leave its old axis. When a line leaves an axis that then has no targets, that axis SHALL be removed and the other axes SHALL keep their order. Every choice SHALL be an unsaved edit.

When a line is put on an axis and its value is empty, its value SHALL be filled from the netlist information when that has a value for the setting. A swept line whose value is empty SHALL be highlighted as missing a setting, and saving SHALL fail with an error that names the entry and the setting and says that a swept setting needs a nominal value.

Changing a swept line's entry kind, target or setting name SHALL change its sweep target to match the line again, keeping the target's `name`. Removing a swept line with its "Remove setting" button, or removing its entry, SHALL remove its target from its axis. Any other change that leaves a target matching no line (for example a copy that overwrites an entry) SHALL leave the target in the sweep, unlinked (see "Unlinked sweep targets"). Copying parameters from another study SHALL NOT change the current study's sweep.

#### Scenario: Put a line on a new axis
- **WHEN** a study with no sweep has `P vin = 1`, and the user opens the line's axis cell and chooses New axis
- **THEN** the study's sweep is `[{"targets": [{"param": "vin"}], "values": [1]}]`, the axis cell shows `1`, the summary is `1 point`, and the config has unsaved edits

#### Scenario: Fixed lines show nothing
- **WHEN** a study has `P vin = 1` on axis 1 and `P gain = 2` on no axis
- **THEN** `vin`'s axis cell shows `1` and `gain`'s is empty

#### Scenario: Settings of one entry on different axes
- **WHEN** a model entry for `__RV1` has lines `position` and `tol`, and the user puts `position` on a new axis and `tol` on another new axis
- **THEN** the sweep has two axes, on `{"model": "__RV1", "param": "position"}` and `{"model": "__RV1", "param": "tol"}`

#### Scenario: Nominal filled from the netlist
- **WHEN** on a study of `attenuverters` a part entry for `Rnb1` has an empty `[value]` line and the user puts it on a new axis
- **THEN** the line's value becomes `100k`, as in the netlist, and the axis's only value is `100k`

#### Scenario: Swept line needs a nominal value
- **WHEN** a swept `.param` line `vin` has its value cleared and the user saves
- **THEN** the line is highlighted as missing a setting, the save fails with an error naming `vin`, and the file is unchanged

#### Scenario: Back to fixed removes an emptied axis
- **WHEN** the sweep has axes 1 (`vin`), 2 (`pos`) and 3 (`R5`), and the user sets `pos` to Fixed
- **THEN** the sweep has two axes, `vin` then `R5`, and `R5`'s axis cell shows `2`

#### Scenario: Renaming follows the line
- **WHEN** a part entry's ref `R5` is swept by `{"ref": "R5", "field": "value", "name": "Rtop"}` and the user changes the entry's target to `R7`
- **THEN** the sweep target becomes `{"ref": "R7", "field": "value", "name": "Rtop"}`

#### Scenario: Removing the entry removes its targets
- **WHEN** a model entry for `__RV1` has `position` on axis 1 and `tol` on axis 2 with `vin`, and the user removes the entry
- **THEN** axis 1 is removed and the remaining axis has only `vin`

### Requirement: Sweep section
The Sweep section SHALL be shown for `op`, `tran` and `ac` studies. When the study has no sweep, it SHALL show only the hint "Choose an axis in a parameter's axis cell to sweep it." Otherwise it SHALL list the axes in order, one block per axis. An axis block's first row SHALL hold:
- a drag handle, reordering axes with the same pointer and keyboard behaviour as parameter entries (see "Reordering parameter entries");
- an enabled checkbox with the accessible name "Enable axis <n>";
- the axis number;
- for an axis with one target, the target's column name input; for an axis with several targets, their column names;
- while the axis is folded, a one-line summary of its values (see below);
- a fold toggle, icon only, with the accessible name "Edit axis <n>" while folded and "Fold axis <n>" while open, reporting its state through `aria-expanded`;
- a remove button showing `delete`, with the accessible name and tooltip "Remove axis <n>", which removes the axis, leaving its lines fixed.

The first row SHALL NOT show a separate point count. The column name input SHALL keep a usable width when the panel is narrow; the summary SHALL shrink first, ending in an ellipsis.

**Folding.** An axis SHALL start folded when a config is loaded. An axis made with "New axis" SHALL start open. Toggling SHALL show or hide the axis's value editing, below the first row; it SHALL NOT change the study, and SHALL NOT be remembered across reloads. The summary SHALL read `<mode>: <start>..<stop> <n>pts` for `lin` and `log` (e.g. `lin: 100m..2 7pts`), `step: <start>..<stop> by <step> <n>pts` for `step`, and `list: <v1>, <v2>, <v3>[, …] <n>pts` for a one-target list, showing at most its first 3 values. An axis with several targets SHALL show `<n>pts`. One point SHALL read `1pt`, and a count that cannot be worked out `?pts`.

A disabled axis SHALL be shown dimmed, keep its targets, values and position, and be saved with `"enabled": false`. Enabling it SHALL save it without `enabled` or with `"enabled": true`. Every edit in the section SHALL be an unsaved edit.

**Values.** An axis with one target SHALL offer the modes `lin`, `log`, `step` and `list`. `lin` and `log` SHALL show `start`, `stop` and `num` inputs, and save as `start`, `stop`, `num` and, for `log`, `"scale": "log"`. `step` SHALL show `start`, `stop` and `step` inputs. The mode picker and these inputs SHALL be on the second row of an open axis. `list` SHALL show the values on that row as one text input of comma-separated values, after the mode picker; committing it SHALL drop empty items. An axis with several targets SHALL always use a list, shown when open as a table with one column per target, headed by the target's column name input, and one row per point, with a "+ point" row at its end. Each table row SHALL have a remove button.

On an open axis's second row, the mode picker SHALL be as tall as the inputs, and the range inputs SHALL share the row's width so that the rightmost ends where a list input would. A focused input or picker in the section SHALL be marked inside its own box, as in the dense tables (see the parameter grid), with no outer focus ring.

A range input SHALL be highlighted as an error once committed when it cannot be used: a `start`, `stop` or `step` that does not read as a SPICE number, or a `num` that is not a whole number of at least 2. An empty list SHALL be highlighted the same way.

**Number display.** A value saved as a JSON number SHALL be shown as JSON writes it, except that a nonzero number smaller than 1e-2 in size SHALL be shown in scientific notation (e.g. `0.0001` as `1e-4`). Text values SHALL be shown as given. This applies to the range inputs, list inputs, table cells and summaries.

A list item the user has not edited SHALL be saved as it was loaded; in a comma-separated list, an item whose text is unchanged counts as not edited, even when the items around it change. An edited item SHALL be saved as a JSON number when its text is a plain decimal number, and as text otherwise.

**Changing mode.** Changing a range (`lin`, `log` or `step`) to `list` SHALL write out the range's values as the list. Changing between range modes SHALL keep `start` and `stop`. Changing `list` to a range mode SHALL keep the first and last values as `start` and `stop` when they read as SPICE numbers, and leave the inputs empty otherwise.

**Adding a target.** When a line is put on an existing axis (see "Sweep axis assignment"), a range axis SHALL first become a list of its values. The new target's column SHALL then be filled with the line's value on every row. When an axis is left with one target, its table SHALL become that target's list.

**Column names.** Each target's column name input SHALL show the generated column name (see "Sweep targets") as its placeholder while the target has no `name`. Typing a name SHALL set the target's `name`; clearing it SHALL remove `name`. A column name that equals another target's column name in any axis, `point`, `time`, `frequency`, or a probe's column SHALL be highlighted as an error, with a tooltip saying what it clashes with.

**Point count.** The section summary SHALL be the point count of the enabled axes: `<n> points` for one enabled axis (e.g. `11 points`, or `1 point`), and `<n1> × <n2> × … = <N> points` for several. An axis whose count cannot be worked out from its inputs SHALL count as `?`, and the total SHALL then be `?`. With no axes the summary SHALL be `(none)`, and with every axis disabled it SHALL be `off`. When the total is more than 100, the summary SHALL be highlighted as a warning, with a tooltip saying that a sweep of more than 100 points needs `--force-sweep` to run.

#### Scenario: Axis blocks in order
- **WHEN** a study's sweep has an axis on `vin` with `"values": [-5, 0, 5]` and an axis on `__RV1.position` with `"start": 0, "stop": 1, "num": 11`
- **THEN** the section shows axis 1 folded as `vin` `list: -5, 0, 5 3pts`, then axis 2 folded as `__RV1.position` `lin: 0..1 11pts`, and the summary is `3 × 11 = 33 points`

#### Scenario: Open an axis
- **WHEN** the user activates "Edit axis 2" on that study
- **THEN** axis 2's summary is hidden and its second row shows the mode `lin` with start `0`, stop `1` and num `11`

#### Scenario: Comma-separated list
- **WHEN** axis 1 is a `list` and the user types `1, 2.2, 4.7k` in its values input and commits it
- **THEN** the saved `values` are `[1, 2.2, "4.7k"]`

#### Scenario: Whole number required for num
- **WHEN** the user types `2.5` in a `lin` axis's num input and leaves it
- **THEN** the num input is highlighted as an error

#### Scenario: Small numbers in scientific notation
- **WHEN** an axis has `lin` start `100u`, stop `300u`, num `3`, and the user changes its mode to `list`
- **THEN** its saved `values` are `[0.0001, 0.0002, 0.0003]` and its values input shows `1e-4, 2e-4, 3e-4`

#### Scenario: Disable an axis
- **WHEN** the user unchecks "Enable axis 1" on that study and saves
- **THEN** axis 1 is dimmed, its values and position are kept, the summary is `11 points`, and the saved axis has `"enabled": false`

#### Scenario: Reorder axes
- **WHEN** the user drags axis 2's handle above axis 1
- **THEN** `__RV1.position` is axis 1 and `vin` is axis 2, in the section and in the parameter grid's axis cells

#### Scenario: Range written out as a list
- **WHEN** an axis has `lin` start `0`, stop `1`, num `3`, and the user changes its mode to `list`
- **THEN** its list is `0`, `0.5`, `1`

#### Scenario: Zipping turns a range into a table
- **WHEN** axis 1 is on `R5` with `step` start `1k`, stop `3k`, step `1k`, and the user puts the line `E R6 [value] = 10k` on axis 1
- **THEN** axis 1 shows a table with columns `R5` and `R6` and rows (`1000`, `10k`), (`2000`, `10k`), (`3000`, `10k`)

#### Scenario: Unedited values keep their type
- **WHEN** a sweep loaded with `"values": [0, "10k"]` is saved after the user edits only its column name
- **THEN** the saved `values` are `[0, "10k"]`

#### Scenario: Column name clash
- **WHEN** a sweep has `{"model": "__RV1", "param": "position", "name": "pos"}` and the user types `pos` as the name of `{"model": "__RV2", "param": "position"}`
- **THEN** both name inputs are highlighted as errors with a tooltip saying `pos` is used twice

#### Scenario: Large sweep warned
- **WHEN** the enabled axes have 11 and 11 points
- **THEN** the summary is `11 × 11 = 121 points`, highlighted as a warning

### Requirement: Unlinked sweep targets
A sweep target that matches no setting line of the parameter grid SHALL be shown in the Sweep section highlighted as a warning, with the tooltip "No parameter sets <column name>; add one so its nominal value is shown." and an "Add parameter" action. That action SHALL add a setting line that matches the target, to the study's existing entry for that target when there is one and otherwise to a new entry at the end of `parameters`, with its value filled from the netlist information when that has one. Loading a config SHALL NOT add lines or change its sweep, and saving SHALL keep unlinked targets as they are.

#### Scenario: Hand-written sweep shown unlinked
- **WHEN** a config whose study has no `parameters` and a sweep axis on `{"ref": "R5", "field": "value"}` is loaded
- **THEN** the target is highlighted as unlinked in the Sweep section, and the config has no unsaved edits

#### Scenario: Add the missing parameter
- **WHEN** the user activates "Add parameter" on that target in a study of a netlist where `R5` is `10k`
- **THEN** the grid gains `E R5 [value] = 10k` with axis cell `1`, and the target is no longer highlighted

## MODIFIED Requirements

### Requirement: Config panel sections
For a study of type `op`, `tran` or `ac`, the config panel SHALL show the Name and Description fields first, followed by the Sheet field when it applies (see "Study sheet picker"). It SHALL then show these sections, each only when it applies, in this order: **Analysis** (`tran` and `ac` studies only), **Probes**, **Parameters**, **Sweep** and **Test harness sources**.

Each section SHALL start with a title bar holding, from left to right:
- an expand/collapse toggle;
- the section title;
- a short summary of the section's contents, in muted text at the same size as the title;
- the section's actions, right-aligned.

The only section actions SHALL be the copy-from actions (see "Copy from menu"). A title bar SHALL NOT hold a control that adds an item. When the summary does not fit, it SHALL be cut short with an ellipsis, and its full text SHALL be its tooltip. The title and actions SHALL stay visible.

The summaries SHALL be:
- **Analysis**: the analysis line the run would use. For `tran` that is `.tran <tstep> <tstop>`, followed by ` <tstart>` when `tstart` is set and ` uic` when `uic` is true, e.g. `.tran 1u 100m`. For `ac` it is `.ac <variation> <points> <fstart> <fstop>`, e.g. `.ac dec 20 10 1Meg`.
- **Probes**: `(<n>V, <m>I)`, counting voltage and current probes, e.g. `(4V, 2I)` or `(0V, 0I)`.
- **Parameters**: `(<n>)`, counting entries that name a `ref`, `model` or `param`, e.g. `(4)` or `(0)`.
- **Sweep**: the point count (see "Sweep section"), e.g. `3 × 11 × 2 = 66 points`, `11 points`, `off` or `(none)`.
- **Test harness sources**: `(<n>)`, counting sources.

A summary SHALL follow the study's current, unsaved contents. An analysis value that is missing SHALL be shown as `?`.

Activating the toggle SHALL collapse an expanded section so that only its title bar shows, or expand a collapsed one. The toggle SHALL be a button with an accessible name that says which it does (e.g. "Collapse Probes", "Expand Probes") and SHALL report its state through `aria-expanded`. Collapsing SHALL NOT change the study. Whether each section is collapsed SHALL be remembered by the browser per section, not per study or per project. It SHALL apply to every study and SHALL persist across reloads. All sections SHALL start expanded in a browser with nothing remembered.

#### Scenario: Analysis comes first
- **WHEN** a `tran` study is selected
- **THEN** the panel shows Name, Description, then the Analysis, Probes, Parameters, Sweep and Test harness sources sections in that order

#### Scenario: Sheet field before the sections
- **WHEN** a `tran` study of a hierarchical project is selected
- **THEN** the panel shows Name, Description, Sheet, then the Analysis, Probes, Parameters, Sweep and Test harness sources sections in that order

#### Scenario: No Analysis section for op
- **WHEN** an `op` study is selected
- **THEN** the panel shows the Probes, Parameters, Sweep and Test harness sources sections and no Analysis section

#### Scenario: Summaries follow the study
- **WHEN** a `tran` study has `tstep` `1u` and `tstop` `5m`, voltage probes `/IN` and `/OUT`, current probe `R1`, one parameter entry and no sources
- **THEN** the title bars show `.tran 1u 5m`, `(2V, 1I)`, `(1)`, `(none)` and `(0)`, and adding a voltage probe changes the Probes summary to `(3V, 1I)` before saving

#### Scenario: AC analysis summary
- **WHEN** an `ac` study has variation `dec`, points `20`, `fstart` `10` and `fstop` `1Meg`
- **THEN** the Analysis title bar shows `.ac dec 20 10 1Meg`

#### Scenario: Collapse a section
- **WHEN** the user activates the Parameters toggle
- **THEN** only the Parameters title bar remains, its summary still shows, the toggle's accessible name becomes "Expand Parameters", and the config has no unsaved edits

#### Scenario: Collapsed state is remembered per section
- **WHEN** the user collapses Test harness sources, selects another study, opens another project and reloads the page
- **THEN** Test harness sources is collapsed each time, and the other sections are expanded

#### Scenario: Long summary is cut short
- **WHEN** the panel is at its minimum width and a `tran` study's Analysis summary does not fit
- **THEN** the summary ends with an ellipsis, its tooltip shows the whole summary, and the toggle and title are fully shown

### Requirement: Parameter grid
The Parameters section SHALL show the study's `parameters` as one grid, in the study's order, followed by an add row. The grid SHALL have these columns: a drag handle, a kind badge (see "Parameter entry kinds"), the target, the setting name, `=`, the setting's value, an axis cell (see "Sweep axis assignment"), and a remove button. The "+ param" line and the add row SHALL leave the axis cell empty. Every setting of an entry SHALL take one line. The handle, badge and target SHALL show only on the entry's first line, and the entry's other lines SHALL leave those cells empty, so all targets, names and values line up. Entries SHALL be separated by thin lines, not drawn as boxes. Grid text SHALL be 12 px, as in the probe tables.

An entry's lines SHALL be, in this order:
- **Part entry (`E`)**: `value`, `dc` and `ac` when present, then one line per `params` key in its order. This is the order in which they apply.
- **Model entry (`M`)**: one line per `params` key in its order.
- **`.param` entry (`P`)**: one line holding its value, with a blank setting-name cell (e.g. `P m = 2`).

A part or model entry with no settings SHALL show its "+ param" line as its first line. On a part entry, the setting names `value`, `dc` and `ac` (in any case) SHALL refer to the entry's own keys, not to `params`. The `value` line's name SHALL be shown, and suggested, as `[value]`, so it is not mistaken for a param named `value`; committing `[value]` or `value` (in any case) as a name SHALL mean the part's `value`. When a `.param` entry becomes a part entry, its value SHALL show as the `[value]` line. A `params` key spelled like one of them SHALL be shown as its own line, highlighted as a warning with the tooltip "A param named <name> is ambiguous here; rename it.", and kept on save.

**Target.** The target cell SHALL hold the entry's `ref`, `model` or `param` picker, with the suggestions and commit behaviour that kind already has (see "Model parameter editing", "Parameter autopopulation" and ".param entry editing").

**Setting names.** Each setting line of a part or model entry SHALL hold a name picker. It SHALL accept any text and suggest the names allowed for that kind (see "Editing and running op and tran studies" and "Model parameter editing"), leaving out names the entry already has. Committing a new name SHALL rename the setting. Renaming to a name the entry already has (case-insensitively) SHALL be refused: the picker reverts, and a message under the grid says, e.g., "XRV1 already has POS". On a part entry, renaming a setting to `value`, `dc` or `ac` SHALL move its text to that key. Renaming `value`, `dc` or `ac` to another name SHALL move its text into `params`, at the end. Committing an empty name on a param SHALL leave a line with a blank name, highlighted as missing a name. Committing an empty name on `value`, `dc` or `ac` SHALL be refused like a duplicate.

**Values.** Each line's value input SHALL edit that setting's text. An empty `value`, `dc` or `ac` line SHALL stay shown while the entry is edited, highlighted as missing a setting, and SHALL be omitted from the saved entry. A param with an empty setting SHALL be highlighted as missing a setting, as before.

**Removing a setting.** Each setting line of a part or model entry SHALL have a remove button showing `remove`, with the accessible name and tooltip "Remove setting <name>". It SHALL remove that setting. A `.param` entry's line SHALL have no remove button.

**Adding a setting.** While focus is inside a part or model entry, a "+ param" line SHALL show as its last line: a name picker with the placeholder "+ param" and the same suggestions as the entry's setting names. Committing a name there SHALL add that setting with empty text, in the position its kind takes (`value`, `dc` and `ac` in their places, params at the end), and SHALL move focus to the new line's value input. A name the entry already has SHALL be refused, with the message. An empty commit SHALL change nothing. The line SHALL hide when focus leaves the entry.

**Entry actions.** The entry's reset button (see "Reset parameters to netlist values") and its remove button SHALL show inside the right end of its target cell while the pointer is over the entry or focus is inside it, and SHALL otherwise be hidden but stay in the tab order, after the target. They SHALL show whenever one of them has focus. The remove button SHALL show `delete`, with the accessible name and tooltip "Remove entry <target>" ("Remove entry" while the target is empty), and SHALL remove the entry.

**Add row.** The last row of the grid SHALL have an empty badge cell and a target picker with the placeholder "+ new". When the netlist is available, the picker SHALL offer, in one list, the part refs, models and `.param` names that the target pickers of new entries of each kind would offer. Each suggestion SHALL be labelled with its kind ("part", "model" or ".param") in muted text. Committing a name SHALL create an entry and add it at the end of `parameters`, as an unsaved edit:
- A picked suggestion SHALL create an entry of the suggestion's kind.
- Typed text SHALL create an entry of the kind the netlist resolves the name to (see "Parameter entry kinds"), preferring part, then model, then `.param` when it resolves to several. A name that resolves to none, including every name while the netlist is unavailable, SHALL create a `.param` entry.
- The new entry SHALL be autopopulated, or have its value filled in, as committing its target would. A new part entry whose ref is not a voltage or current source SHALL also start with its `value` set to the component's value from the netlist information, when it has one, so that it shows as its `[value]` line.

The add row SHALL then be empty again, and focus SHALL move to the new entry's first setting value input, or to its "+ param" line when it has no settings. An empty commit SHALL change nothing.

The grid SHALL replace the separate **+ Add parameter**, **+ Add model parameter**, **+ Add .param** and **+ param** buttons, which SHALL NOT be shown.

#### Scenario: One line per setting
- **WHEN** a study has entries `{"ref": "XRV1", "params": {"pos": "0"}}`, `{"ref": "V1", "dc": "5", "ac": {"mag": "1", "phase": "90"}}`, `{"model": "__RV1", "params": {"position": "0.2"}}` and `{"param": "R_base", "value": "10k"}`
- **THEN** the grid shows `E XRV1 pos = 0` on one line; `E V1 dc = 5`, then a line with an empty target cell and `ac = 1 ∠ 90`; `M __RV1 position = 0.2`; `P R_base = 10k` with a blank setting-name cell; then the add row

#### Scenario: Settings in applied order
- **WHEN** a part entry is loaded as `{"ref": "R1", "params": {"tc1": "1m"}, "value": "47k"}`
- **THEN** its lines are `[value] = 47k` then `tc1 = 1m`, and saving without edits keeps the entry unchanged

#### Scenario: Add a part from the add row
- **WHEN** on a study of `clk_pulse` the user types `D3` (a diode, with no value on its line) in the add row and presses Enter
- **THEN** a part entry for `D3` (badge `E`) is added at the end, the add row is empty, and focus is in the entry's "+ param" line

#### Scenario: New part starts with its netlist value
- **WHEN** on a study of `attenuverters` the user picks `Rnb1` (written `Rnb1 … 100k` in the netlist) in the add row
- **THEN** the new entry is `{"ref": "Rnb1", "value": "100k"}`, shown as `E Rnb1 [value] = 100k`, and focus is in that value input

#### Scenario: Combined suggestions
- **WHEN** on a study of `attenuverters` the user focuses the add row
- **THEN** the list offers the netlist's part refs labelled "part", its models labelled "model" and its `.param` names labelled ".param", without the targets the study's entries of that kind already use

#### Scenario: Unknown name becomes a .param
- **WHEN** the user types `gain` (not in the netlist) in the add row and presses Enter
- **THEN** a `.param` entry `{"param": "gain", "value": ""}` is added, with badge `P`, and focus is in its value input

#### Scenario: Add a setting
- **WHEN** a loaded entry `{"ref": "R1"}` has focus, and the user picks `[value]` in its "+ param" line, then types `47k`
- **THEN** the entry has a `[value]` line with `47k` (saved as `"value": "47k"`), and the "+ param" line hides when focus leaves the entry

#### Scenario: Duplicate setting name refused
- **WHEN** an entry for `XRV1` has `R` and `POS`, and the user renames `R` to `pos`
- **THEN** the name reverts to `R`, the settings are unchanged, and the message "XRV1 already has pos" shows under the grid

#### Scenario: Renaming into a key
- **WHEN** a part entry for `V1` has a param `DC2` = `5` and the user renames it to `dc`
- **THEN** the entry has `"dc": "5"` and no `DC2` param, and the `dc` line shows before the params

#### Scenario: Empty dc omitted on save
- **WHEN** an entry `{"ref": "V1", "dc": "5"}` has its `dc` text cleared, focus leaves the entry, and the user saves
- **THEN** the `dc` line is still shown, highlighted as missing a setting, and the saved entry has no `dc` key

#### Scenario: Remove a setting
- **WHEN** the user activates "Remove setting POS" on an entry for `XRV1` with params `R` and `POS`
- **THEN** the entry's params are `{"R": "100k"}`

#### Scenario: Entry actions on hover and focus
- **WHEN** the pointer is not over an entry for `XRV1` and focus is elsewhere
- **THEN** its reset and remove buttons are hidden; they show while the pointer is over the entry, and when the user tabs from its target onto them

#### Scenario: No add buttons
- **WHEN** the Parameters section is shown
- **THEN** it has no **+ Add parameter**, **+ Add model parameter**, **+ Add .param** or **+ param** button
