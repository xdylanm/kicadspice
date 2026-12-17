## MODIFIED Requirements

### Requirement: Sweep section
The Sweep section SHALL be shown for `op`, `tran` and `ac` studies. When the study has no sweep, it SHALL show only the hint "Choose an axis in a parameter's axis cell to sweep it." Otherwise it SHALL list the axes in order, one block per axis. An axis block's first row SHALL hold:
- a drag handle, reordering axes with the same pointer and keyboard behaviour as parameter entries (see "Reordering parameter entries");
- an enable toggle (see "Enable toggle");
- the axis number;
- for an axis with one target, the target's label input followed by its column name as read-only text (see "Labels and column names"); for an axis with several targets, each target's display name, joined with `, `, as read-only text;
- a remove button showing `delete`, with the accessible name and tooltip "Remove axis <n>", which removes the axis, leaving its lines fixed.

The first row SHALL NOT show a separate point count. The label input SHALL keep a usable width when the panel is narrow; the column name text SHALL shrink first, ending in an ellipsis, with the full name in its tooltip.

**Enable toggle.** The toggle SHALL be icon only, showing `check_box` while the axis is enabled and `check_box_outline_blank` while it is disabled, styled like the section's other icon controls. It SHALL be reachable with Tab, SHALL toggle on a click, Space or Enter, and SHALL expose the checkbox role with its state as checked or unchecked, the accessible name "Enable axis <n>", and a tooltip saying what toggling it does. The section SHALL NOT show a native checkbox.

**Second row.** An axis with one target (`lin`, `log`, `step` or `list`) SHALL always show its value editing on its second row, aligned under the label input, and SHALL have no fold toggle. An axis with several targets (a zipped axis) SHALL have a fold toggle at the start of its second row, under the enable toggle. The fold toggle SHALL be icon only, with the accessible name "Edit axis <n>" while folded and "Fold axis <n>" while open, and SHALL report its state through `aria-expanded`. While a zipped axis is folded, its second row SHALL show a one-line summary of its table after the fold toggle. While it is open, its table SHALL follow the toggle.

**Folding.** A zipped axis SHALL start folded when a config is loaded. An axis that becomes zipped during the session, when a line is put on it, SHALL start open. Toggling SHALL NOT change the study, and SHALL NOT be remembered across reloads. A zipped axis's summary SHALL read `list: (<a1>, <b1>, …), (<a2>, <b2>, …), (<a3>, <b3>, …)[, …] <n>pts`. That is its first 3 rows, each holding one value per target in target order, followed by `, …` when there are more rows. It SHALL shrink first when the panel is narrow, ending in an ellipsis, with the full summary in its tooltip. One point SHALL read `1pt`, and a count that cannot be worked out `?pts`.

A disabled axis SHALL be shown dimmed, except for its drag handle, enable toggle, fold toggle and remove button. It SHALL keep its targets, values and position, and be saved with `"enabled": false`. Enabling it SHALL save it without `enabled` or with `"enabled": true`. Every edit in the section SHALL be an unsaved edit.

**Values.** An axis with one target SHALL offer the modes `lin`, `log`, `step` and `list`. `lin` and `log` SHALL show `start`, `stop` and `num` inputs, and save as `start`, `stop`, `num` and, for `log`, `"scale": "log"`. `step` SHALL show `start`, `stop` and `step` inputs. The mode picker and these inputs SHALL be on the axis's second row. `list` SHALL show the values on that row as one text input of comma-separated values, after the mode picker; committing it SHALL drop empty items. Only a comma outside any `{…}` expression and outside any `(…)` SHALL separate items, so a comma inside an expression such as `{max(n,m)*1k}` SHALL stay part of its item, and committing the text the input shows SHALL give back the same items. An axis with several targets SHALL always use a list, shown when open as a table with one column per target, and one row per point, with a "+ point" row at its end. Each column SHALL be headed by the target's label input above its column name as read-only text. Each table row SHALL have a remove button.

On an axis's second row, the mode picker SHALL be as tall as the inputs, and the range inputs SHALL share the row's width so that the rightmost ends where a list input would. A focused input or picker in the section SHALL be marked inside its own box, as in the dense tables (see the parameter grid), with no outer focus ring.

A range input SHALL be highlighted as an error once committed when it cannot be used: a `start`, `stop` or `step` that does not read as a SPICE number, or a `num` that is not a whole number of at least 2. An empty list SHALL be highlighted the same way.

**Number display.** A value saved as a JSON number SHALL be shown as JSON writes it, except that a nonzero number smaller than 1e-2 in size SHALL be shown in scientific notation (e.g. `0.0001` as `1e-4`). Text values SHALL be shown as given. This applies to the range inputs, list inputs, table cells and summaries.

A list item the user has not edited SHALL be saved as it was loaded; in a comma-separated list, an item whose text is unchanged counts as not edited, even when the items around it change. An edited item SHALL be saved as a JSON number when its text is a plain decimal number, and as text otherwise.

**Changing mode.** Changing a range (`lin`, `log` or `step`) to `list` SHALL write out the range's values as the list. Changing between range modes SHALL keep `start` and `stop`. Changing `list` to a range mode SHALL keep the first and last values as `start` and `stop` when they read as SPICE numbers, and leave the inputs empty otherwise.

**Adding a target.** When a line is put on an existing axis (see "Sweep axis assignment"), a range axis SHALL first become a list of its values. The new target's column SHALL then be filled with the line's value on every row. When an axis is left with one target, its table SHALL become that target's list, shown on its second row.

**Labels and column names.** Each target's label input SHALL show its `label`, with the placeholder `label` while it has none. The input's accessible name SHALL be "Label of <column name>". Committing text SHALL save it, with leading and trailing whitespace removed, as the target's `label`. Committing empty or whitespace-only text SHALL remove `label`. The target's column name (its `name` when it has one, otherwise the generated name, see "Sweep targets") SHALL be shown next to the label input as read-only text that cannot be focused for editing. The section SHALL NOT edit a target's `name`. A `name` loaded from the config SHALL be shown as the column name and saved unchanged. When a target has a `name`, the column name's tooltip SHALL also give the generated name. A column name that equals another target's column name in any axis, `point`, `time`, `frequency`, or a probe's column SHALL be highlighted as an error, with a tooltip saying what it clashes with and that the target's `name` can be changed in the config file.

**Point count.** The section summary SHALL be the point count of the enabled axes: `<n> points` for one enabled axis (e.g. `11 points`, or `1 point`), and `<n1> × <n2> × … = <N> points` for several. An axis whose count cannot be worked out from its inputs SHALL count as `?`, and the total SHALL then be `?`. With no axes the summary SHALL be `(none)`, and with every axis disabled it SHALL be `off`. When the total is more than 100, the summary SHALL be highlighted as a warning, with a tooltip saying that a sweep of more than 100 points needs `--force-sweep` to run.

#### Scenario: Axis blocks in order
- **WHEN** a study's sweep has an axis on `vin` with `"values": [-5, 0, 5]` and an axis on `__RV1.position` with `"start": 0, "stop": 1, "num": 11`, and the config has just loaded
- **THEN** the section shows axis 1 as an empty label input and `vin`, with the mode `list` and the values `-5, 0, 5` on its second row. Axis 2 shows an empty label input and `__RV1.position`, with the mode `lin`, start `0`, stop `1` and num `11` on its second row. Neither axis has a fold toggle, and the summary is `3 × 11 = 33 points`

#### Scenario: Set a label
- **WHEN** the user types `  Gain pot ` in the label input of the axis on `{"model": "__RV8", "param": "position"}` and commits it
- **THEN** the target is saved as `{"model": "__RV8", "param": "position", "label": "Gain pot"}`, and `__RV8.position` is still shown, read-only, next to the input

#### Scenario: Clear a label
- **WHEN** a target has `"label": "Gain pot"` and the user clears its label input and commits it
- **THEN** the target is saved without `label`

#### Scenario: Column name is not editable
- **WHEN** a sweep has the target `{"param": "vin", "name": "Vin"}`
- **THEN** the section shows `Vin` as read-only text with a tooltip that also gives `vin`, offers no input for it, and saving keeps `"name": "Vin"`

#### Scenario: Zipped axis folded on load
- **WHEN** a config loads with an axis on `R5` and `R6` with `"values": [[1000, "10k"], [2000, "10k"], [3000, "10k"], [4000, "10k"]]`
- **THEN** axis 1's first row shows `R5, R6`, and its second row shows the "Edit axis 1" toggle under the enable toggle, followed by `list: (1000, 10k), (2000, 10k), (3000, 10k), … 4pts`

#### Scenario: Open an axis
- **WHEN** the user activates "Edit axis 1" on that study
- **THEN** the summary is hidden, the toggle becomes "Fold axis 1" with `aria-expanded` true, and the table shows columns headed by a label input over `R5` and a label input over `R6`, with 4 rows and a "+ point" row

#### Scenario: Enable toggle by keyboard
- **WHEN** the user tabs to "Enable axis 1", which shows `check_box` and is announced as checked, and presses Space
- **THEN** it shows `check_box_outline_blank`, is announced as unchecked, and axis 1 is dimmed

#### Scenario: Comma-separated list
- **WHEN** axis 1 is a `list` and the user types `1, 2.2, 4.7k` in its values input and commits it
- **THEN** the saved `values` are `[1, 2.2, "4.7k"]`

#### Scenario: Comma inside an expression
- **WHEN** axis 1 is a `list` and the user types `1k, {max(n,m)*1k}, 4k` in its values input and commits it
- **THEN** the saved `values` are `["1k", "{max(n,m)*1k}", "4k"]`, and the input shows `1k, {max(n,m)*1k}, 4k`

#### Scenario: Whole number required for num
- **WHEN** the user types `2.5` in a `lin` axis's num input and leaves it
- **THEN** the num input is highlighted as an error

#### Scenario: Small numbers in scientific notation
- **WHEN** an axis has `lin` start `100u`, stop `300u`, num `3`, and the user changes its mode to `list`
- **THEN** its saved `values` are `[0.0001, 0.0002, 0.0003]` and its values input shows `1e-4, 2e-4, 3e-4`

#### Scenario: Disable an axis
- **WHEN** the user turns off "Enable axis 1" on that study and saves
- **THEN** axis 1 is dimmed, its values and position are kept, the summary is `11 points`, and the saved axis has `"enabled": false`

#### Scenario: Reorder axes
- **WHEN** the user drags axis 2's handle above axis 1
- **THEN** `__RV1.position` is axis 1 and `vin` is axis 2, in the section and in the parameter grid's axis cells

#### Scenario: Range written out as a list
- **WHEN** an axis has `lin` start `0`, stop `1`, num `3`, and the user changes its mode to `list`
- **THEN** its list is `0`, `0.5`, `1`

#### Scenario: Zipping turns a range into a table
- **WHEN** axis 1 is on `R5` with `step` start `1k`, stop `3k`, step `1k`, and the user puts the line `E R6 [value] = 10k` on axis 1
- **THEN** axis 1 is open, with a fold toggle, and shows a table with columns `R5` and `R6` and rows (`1000`, `10k`), (`2000`, `10k`), (`3000`, `10k`)

#### Scenario: Unedited values keep their type
- **WHEN** a sweep loaded with `"values": [0, "10k"]` is saved after the user edits only its label
- **THEN** the saved `values` are `[0, "10k"]`

#### Scenario: Column name clash
- **WHEN** a config has a sweep with `{"model": "__RV1", "param": "position", "name": "pos"}` and `{"model": "__RV2", "param": "position", "name": "pos"}`
- **THEN** both column names are highlighted as errors with a tooltip saying `pos` is used twice and that `name` can be changed in the config file

#### Scenario: Large sweep warned
- **WHEN** the enabled axes have 11 and 11 points
- **THEN** the summary is `11 × 11 = 121 points`, highlighted as a warning
