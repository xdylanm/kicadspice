## MODIFIED Requirements

### Requirement: Material Symbols icons for icon-only controls
Every icon-only control in the web UI SHALL show a Material Symbols (Outlined) icon and no Unicode glyph or text, as listed below. Each icon SHALL take the color of its control's text and be sized to the control's text line. Each icon-only button SHALL have a tooltip and an accessible name that say what it does, and the icon itself SHALL be hidden from assistive technology. Icons SHALL be served with the UI and SHALL NOT need network access.

| Control | Icon |
|---|---|
| Studies or Config panel: collapse button in the panel header | `left_panel_close` |
| Studies or Config panel: collapsed rail (expand) | `left_panel_open` |
| Simulator settings entry | `settings`, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open |
| Source row: stimulus editor toggle | `expand_content` while the editor is collapsed, `collapse_content` while it is expanded |
| Config panel section title bar: expand/collapse toggle | `expand_circle_down` while the section is collapsed, `expand_circle_up` while it is expanded |
| Config panel section title bar: copy from another study | `content_copy` |
| Every control that deletes or removes an item: study delete, simulator option, parameter entry (any kind), PWL point, source | `delete` |
| Voltage or current probe table row: remove | `close` |
| Voltage or current probe table: insert a row (the bubble on the insertion bar) | `add_circle` |
| Parameter grid setting line (one setting of a part or model entry): remove | `remove` |
| Parameter grid entry or source table row: drag handle | `drag_indicator` |
| Study list entry: run | `play_circle` |
| Study list entry: run the study's sweep | `playlist_play` |
| Study list entry: cancel a running sweep | `stop_circle` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Waveform tile side bar: Fit | `fit_screen` |
| Waveform tile side bar: X cursors toggle / Y cursors toggle | `width` / `height` |
| Waveform tile side bar: export menu | `download` |
| Values tile side bar: sweep data download menu | `download` |
| Tile side bar: overflow menu of folded controls | `more_horiz` |
| Tile side bar: drag grip | `drag_indicator` |
| Waveform tile side bar: Traces | `vital_signs` |
| Traces menu: expand to the traces panel | `left_panel_open` |
| Traces panel: close | `close` |
| Waveform tile side bar: tile settings | `tune` |
| Trace chip: show or hide the trace | `visibility` while shown, `visibility_off` while hidden |
| Trace chip: remove the trace | `close` |
| Plot label: position field, in the selected trace's colour | `trip_origin` |
| Workspace pane strip: split menu | `splitscreen_right` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |
| Sweep section axis: enable toggle | `check_box` while enabled, `check_box_outline_blank` while disabled |
| Sweep section zipped axis: fold toggle | `expand_content` while folded, `collapse_content` while open |

Text-labelled buttons (for example **Save**, **Run selected**, **Export netlist**) SHALL keep their text. The X-group badge in a waveform tile's side bar is text-labelled and SHALL show its group's label as text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

While a study is running, its `progress_activity` status icon, in the study list and in any tile's side bar, SHALL rotate continuously. It SHALL stop when the run ends. When the user's system asks for reduced motion, the icon SHALL be shown without rotating.

The panel collapse control in the Studies and Config panel headers SHALL show only its icon, without a button border or background. Its icon SHALL be muted and SHALL change color on hover. The collapsed rail SHALL likewise show its icon and label with no button border or background around the icon. Both SHALL stay clickable and reachable by keyboard, and SHALL show the visible focus outline when focused.

#### Scenario: Panel collapse and expand icons
- **WHEN** the user collapses the studies panel
- **THEN** the header button they clicked showed `left_panel_close` with the tooltip "Hide studies", and the rail now shows `left_panel_open` with the label "Studies" and the tooltip "Show studies"

#### Scenario: Settings entry reflects open state
- **WHEN** the Simulator settings editor is closed and the user selects the entry
- **THEN** the entry shows the `settings` icon before and after, and its state icon changes from `bottom_panel_open` to `bottom_panel_close`

#### Scenario: Stimulus toggle icon
- **WHEN** a source row with a stimulus is collapsed and the user expands its editor
- **THEN** the toggle changes from `expand_content` to `collapse_content`, and its accessible name changes from "Edit stimulus of <name>" to "Collapse <name>"

#### Scenario: Removal uses the trash can
- **WHEN** a study with an option, a component entry, a source and a PWL stimulus is shown
- **THEN** the study's delete button in the list and the remove controls of the option, the entry, the source and each PWL point show the `delete` icon with no `×` or "Remove" text, and each has an accessible name

#### Scenario: Probe chips use close
- **WHEN** a study has voltage probe `out` and current probe `R1`
- **THEN** each probe row's remove button shows `close`, not `delete`, with the accessible names "Remove voltage probe out" and "Remove current probe R1"

#### Scenario: Insertion bubble icon
- **WHEN** the mouse is over the boundary between two rows of a probe table
- **THEN** the insertion bubble shows `add_circle`, with a tooltip and an accessible name such as "Insert voltage probe above out"

#### Scenario: Parameter rows use minus
- **WHEN** a component entry for `XRV1` has param `POS`
- **THEN** the `POS` line's remove button shows `remove` with the accessible name "Remove setting POS", the entry's own remove button shows `delete` with the accessible name "Remove entry XRV1", and its drag handle shows `drag_indicator`

#### Scenario: Close is not delete
- **WHEN** a workspace tile is shown
- **THEN** its close button shows `close` and not `delete`, and its move buttons show `arrow_upward` and `arrow_downward`

#### Scenario: Waveform side bar icons
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows Fit as `fit_screen`, the X and Y cursor toggles as `width` and `height`, and the export menu button as `download`, each with a tooltip and an accessible name and no text

#### Scenario: Drag grip icon
- **WHEN** any tile is shown
- **THEN** the top of its side bar shows `drag_indicator`, with a tooltip and an accessible name that say it moves the tile

#### Scenario: Trace chip icons
- **WHEN** a waveform tile has traces `/in`, shown, and `/out`, hidden
- **THEN** the `/in` chip's toggle shows `visibility`, the `/out` chip's toggle shows `visibility_off`, each chip's remove button shows `close`, and the side bar's Traces button shows `vital_signs`, each with a tooltip and an accessible name

#### Scenario: Run status icons
- **WHEN** a study is running, then finishes successfully
- **THEN** its list entry status shows a rotating `progress_activity` while running and a still `check_circle` afterwards, and a failed run shows `error`

#### Scenario: Reduced motion
- **WHEN** the system asks for reduced motion and a study is running
- **THEN** its status shows `progress_activity` without rotating

#### Scenario: Borderless panel toggles
- **WHEN** the studies panel is expanded
- **THEN** its header shows the `left_panel_close` icon with no button border or background, clicking it or pressing Enter or Space on it collapses the panel, and keyboard focus on it shows the focus outline

#### Scenario: Works offline
- **WHEN** the UI is loaded with no internet access
- **THEN** every icon listed above still renders

#### Scenario: Split menu icon
- **WHEN** the user looks at the end of a pane's tab strip
- **THEN** the split menu shows the `splitscreen_right` icon, with a tooltip and an accessible name saying it splits the pane

#### Scenario: Section title bar icons
- **WHEN** the Probes section is expanded and another study has probes
- **THEN** its title bar starts with a toggle showing `expand_circle_up` and ends with a button showing `content_copy`, each with a tooltip and an accessible name, and collapsing the section changes the toggle to `expand_circle_down`

#### Scenario: Tile settings icon
- **WHEN** a waveform tile is shown
- **THEN** its side bar's tile settings button shows `tune`, with a tooltip and an accessible name saying it opens the tile's settings

#### Scenario: Cancel icon on a running sweep
- **WHEN** study `a`'s sweep is running
- **THEN** its study list entry shows a `stop_circle` button named "Cancel a" in place of the `playlist_play` Run sweep button, and its Run button is disabled

#### Scenario: Traces menu and panel icons
- **WHEN** the user opens a tile's Traces menu and expands it to the traces panel
- **THEN** the menu's expand button showed `left_panel_open`, and the panel's close button shows `close`, each with a tooltip and an accessible name

#### Scenario: Sweep enable toggle icons
- **WHEN** a study's sweep has axis 1 enabled and axis 2 disabled
- **THEN** axis 1's enable toggle shows `check_box` and axis 2's shows `check_box_outline_blank`, and no native checkbox is shown in the Sweep section

### Requirement: Sweep axis assignment
Each setting line of the parameter grid SHALL *match* at most one sweep target, compared case-insensitively:
- a `.param` entry's line matches `{"param": <name>}`;
- a model entry's line for param `<p>` matches `{"model": <model>, "param": <p>}`;
- a part entry's `value`, `dc` or `ac` line matches `{"ref": <ref>, "field": "value" | "dc" | "ac"}`;
- a part entry's line for param `<p>` matches `{"ref": <ref>, "param": <p>}`.

A line is *swept* when a target of one of the study's sweep axes matches it. The axes SHALL be numbered from 1 in their order in `sweep`. A swept line's axis cell SHALL show its axis number, dimmed when that axis is disabled. A line that is not swept SHALL show an empty axis cell, meaning the setting is fixed at its value. An empty axis cell SHALL still be visible, drawn with a solid grey border and a light grey fill.

The axis cell SHALL be a button with the accessible name "Sweep axis of <target> <setting>" that opens a menu offering each axis, as "Axis <n>" followed by its targets' display names (see "Sweep axis display names"), then "New axis", then "Fixed". The menu SHALL be operable by keyboard as the copy-from menu is. Choosing:
- **New axis** SHALL append an enabled axis whose only target matches the line, with `values` holding the line's value as its only item, saved as a list item the user has edited is (see "Sweep section");
- **Axis <n>** SHALL add a target matching the line to that axis (see "Sweep section" for how its values change);
- **Fixed** SHALL remove the line's target from its axis.

A line moved from one axis to another SHALL leave its old axis. When a line leaves an axis that then has no targets, that axis SHALL be removed and the other axes SHALL keep their order. Every choice SHALL be an unsaved edit.

When a line is put on an axis and its value is empty, its value SHALL be filled from the netlist information when that has a value for the setting. A swept line whose value is empty SHALL be highlighted as missing a setting, and saving SHALL fail with an error that names the entry and the setting and says that a swept setting needs a nominal value.

Changing a swept line's entry kind, target or setting name SHALL change its sweep target to match the line again, keeping the target's `name` and `label`. Removing a swept line with its "Remove setting" button, or removing its entry, SHALL remove its target from its axis. Any other change that leaves a target matching no line (for example a copy that overwrites an entry) SHALL leave the target in the sweep, unlinked (see "Unlinked sweep targets"). Copying parameters from another study SHALL NOT change the current study's sweep.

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
- an enable toggle (see "Enable toggle");
- the axis number;
- for an axis with one target, the target's label input followed by its column name as read-only text (see "Labels and column names"); for an axis with several targets, each target's display name, joined with `, `, as read-only text;
- a remove button showing `delete`, with the accessible name and tooltip "Remove axis <n>", which removes the axis, leaving its lines fixed.

The first row SHALL NOT show a separate point count. The label input SHALL keep a usable width when the panel is narrow; the column name text SHALL shrink first, ending in an ellipsis, with the full name in its tooltip.

**Enable toggle.** The toggle SHALL be icon only, showing `check_box` while the axis is enabled and `check_box_outline_blank` while it is disabled, styled like the section's other icon controls. It SHALL be reachable with Tab, SHALL toggle on a click, Space or Enter, and SHALL expose the checkbox role with its state as checked or unchecked, the accessible name "Enable axis <n>", and a tooltip saying what toggling it does. The section SHALL NOT show a native checkbox.

**Second row.** An axis with one target (`lin`, `log`, `step` or `list`) SHALL always show its value editing on its second row, aligned under the label input, and SHALL have no fold toggle. An axis with several targets (a zipped axis) SHALL have a fold toggle at the start of its second row, under the enable toggle. The fold toggle SHALL be icon only, with the accessible name "Edit axis <n>" while folded and "Fold axis <n>" while open, and SHALL report its state through `aria-expanded`. While a zipped axis is folded, its second row SHALL show a one-line summary of its table after the fold toggle. While it is open, its table SHALL follow the toggle.

**Folding.** A zipped axis SHALL start folded when a config is loaded. An axis that becomes zipped during the session, when a line is put on it, SHALL start open. Toggling SHALL NOT change the study, and SHALL NOT be remembered across reloads. A zipped axis's summary SHALL read `list: (<a1>, <b1>, …), (<a2>, <b2>, …), (<a3>, <b3>, …)[, …] <n>pts`. That is its first 3 rows, each holding one value per target in target order, followed by `, …` when there are more rows. It SHALL shrink first when the panel is narrow, ending in an ellipsis, with the full summary in its tooltip. One point SHALL read `1pt`, and a count that cannot be worked out `?pts`.

A disabled axis SHALL be shown dimmed, except for its drag handle, enable toggle, fold toggle and remove button. It SHALL keep its targets, values and position, and be saved with `"enabled": false`. Enabling it SHALL save it without `enabled` or with `"enabled": true`. Every edit in the section SHALL be an unsaved edit.

**Values.** An axis with one target SHALL offer the modes `lin`, `log`, `step` and `list`. `lin` and `log` SHALL show `start`, `stop` and `num` inputs, and save as `start`, `stop`, `num` and, for `log`, `"scale": "log"`. `step` SHALL show `start`, `stop` and `step` inputs. The mode picker and these inputs SHALL be on the axis's second row. `list` SHALL show the values on that row as one text input of comma-separated values, after the mode picker; committing it SHALL drop empty items. An axis with several targets SHALL always use a list, shown when open as a table with one column per target, and one row per point, with a "+ point" row at its end. Each column SHALL be headed by the target's label input above its column name as read-only text. Each table row SHALL have a remove button.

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

### Requirement: Sweep points table
A swept study's values tile SHALL show a points table with one row per finished point, in point order:
- **Columns:** `point`, one column per swept target headed by its display name (see "Sweep axis display names"), with its column name in the header's tooltip, and a status column showing `ok` or the point's error.
- **`op` study:** the table SHALL also have one column per probe, labelled as in "Results display" (`<net>` in volts, `I(<entry>)` in amperes), filled for each `ok` point.
- **`tran` or `ac` study:** the table SHALL have no probe columns. Its rows SHALL NOT be selectable: clicking a row or pressing a key on it SHALL NOT change what any waveform tile plots (see "Sweep role bar").

A failed point's row SHALL be highlighted as an error, with the error message in its status cell. A run that ended in `error` before any point ran SHALL show its error in place of the table. When an `op`, `tran` or `ac` sweep study runs and its tab has no values tile, the UI SHALL add one, as it does for an `op` study (see "Values tile").

#### Scenario: op sweep table
- **WHEN** an `op` study probing `/out` sweeps `vin` over `1`, `2` and `3` and every point succeeds
- **THEN** its values tile shows rows for points 0, 1 and 2 with `vin` `1`, `2`, `3` and each point's `/out` voltage

#### Scenario: Failed point shown
- **WHEN** point 1 of that sweep fails with "ngspice exited with status 1"
- **THEN** its row is highlighted as an error with that message, and points 0 and 2 show their values

#### Scenario: tran sweep gets a values tile
- **WHEN** a `tran` sweep study runs and its tab has only waveform tiles
- **THEN** a values tile with the points table is added to the tab

#### Scenario: Rows do not pick a point
- **WHEN** a `tran` sweep has finished and the user clicks the row of point 2
- **THEN** no waveform tile of the study changes what it plots, and no row is shown as selected

#### Scenario: Labelled column header
- **WHEN** an `op` sweep ran with the target `{"param": "vin", "label": "Input"}`
- **THEN** that column's header reads `Input`, with the tooltip `vin`

### Requirement: Sweep role bar
A waveform tile of a `tran` or `ac` study whose latest result is a sweep with at least one finished point SHALL show a role bar above its plot.

**Axes.** The bar SHALL offer the sweep's enabled axes as it ran.
- Each axis SHALL be named by its display name (see "Sweep axis display names"). A zipped axis is one axis, named by its targets' display names joined with `, `.
- An axis's values SHALL be those that appear in the sweep's finished points, in point order.
- A zipped axis's values are tuples, shown joined with `, `. Values SHALL be shown as in the points table.

**Short values.** In the role bar, the head label, the legend and the readout, a value that is a plain decimal number with more than 3 decimal places SHALL be shown rounded to 3 decimal places, or to 3 significant digits when its magnitude is below 0.1 (`0.56234132519` as `0.562`, `0.000123456` as `0.000123`). Other values, such as `10`, `2k` or `1e-9`, SHALL be shown as they are. The full value SHALL be in the element's tooltip. Exports (CSV headers, the PNG, file names) SHALL use full values.

**Menus.** The bar's menus (probe, family, subset and slice axis) SHALL be drop-down lists styled like the UI's other drop-down lists.

**Probe.** While the family is an axis, the bar SHALL begin with the probe the family plots: the tile's selected trace, named and coloured as its chip. When the tile has more than one trace, it SHALL be a menu of the tile's traces, and choosing one SHALL make it the selected trace. Traces SHALL be added and removed through the tile's traces menu or panel (see "Chart traces" and "Family view"), not through this menu. With one trace left, the probe SHALL be shown as its name, not a menu. In an AC tile it SHALL be followed by the trace's magnitude and phase toggles (see "AC waveform tiles").

**Roles.** Every axis SHALL have one role:
- **Family:** at most one axis. The bar's `family` menu SHALL offer `none` and each axis.
- **Slice:** every axis that is not the family. Each slice SHALL be shown, in sweep order, as a menu naming its axis followed by a stepper: a previous button, its current value, and a next button.
  - The steppers SHALL NOT wrap: the previous button is disabled at the first value, and the next button at the last.
  - Their accessible names SHALL be "Previous <axis> value" and "Next <axis> value".
  - The current value SHALL be shown in a field of fixed width, so the stepper does not move as the value changes.

**Changing roles.** Choosing an axis that already has another role SHALL swap the two roles.
- An axis that leaves the family becomes a slice at the selected curve's value (see "Family highlight and readout").
- An axis that leaves a slice for the family makes its slice value the selected curve.
- Choosing `none` turns the family axis into a slice in the same way.

**Defaults.** Until the user changes them, a tile's family SHALL be the sweep's first enabled axis, and each slice SHALL be at its first value. These defaults also apply when the tile's saved roles name an axis the sweep does not have, or a slice value it does not have.

**Family `none`.** When the family is `none`, the tile SHALL plot the single point at its slice values as a single run of the study, including its traces, readout and exports.
- Its head label SHALL name the point, e.g. `point 4: R1=2k, C1=10n`.
- When that point failed, the tile SHALL show the point's error. When it has not finished, the tile SHALL say so.

**Head label.** With a family axis, the tile's head label SHALL name the slice values, e.g. `C1=10n`.

**x-groups.** Changing a slice value SHALL set the same value on every other tile in the tile's x-group that has the same axis as a slice. A tile that joins an x-group SHALL take that group's slice values for the axes they share. Family and subset SHALL NOT be shared.

**Other behaviour.**
- Changing roles or slice values SHALL keep the tile's x range, cursors and selected trace.
- A tile of a study whose latest result is not a sweep SHALL show no role bar.

#### Scenario: Default roles
- **WHEN** a `tran` sweep of `R1` over `1k`, `2k`, `3k` and `C1` over `1n`, `10n` has finished, and the study's tile has no saved roles
- **THEN** the tile's bar shows `family: R1` and `slice: C1` at `1n`, and the tile plots three curves, one per `R1` value, at `C1` = `1n`

#### Scenario: Step a slice
- **WHEN** the user activates "Next C1 value" on that tile
- **THEN** the slice shows `10n`, the curves are those of the points with `C1` = `10n`, and the next button is disabled

#### Scenario: Swap family and slice
- **WHEN** the selected curve is `R1` = `2k` and the user chooses `C1` in the family menu
- **THEN** the family is `C1`, `R1` becomes a slice at `2k`, and the tile plots two curves, one per `C1` value, at `R1` = `2k`

#### Scenario: Family none plots one point
- **WHEN** the user chooses `none` in the family menu while the selected curve is `R1` = `3k` and `C1` is at `10n`
- **THEN** the tile plots the single point with `R1` = `3k` and `C1` = `10n`, with its traces, and its head label names that point

#### Scenario: Slices shared by the x-group
- **WHEN** two tiles of the study, for `/in` and `/out`, are in one x-group with `C1` as a slice, and the user steps `C1` to `10n` on `/in`
- **THEN** the `/out` tile's `C1` slice also shows `10n`

#### Scenario: Zipped axis
- **WHEN** a sweep zips `R1` and `C1` over `(1k, 1n)` and `(2k, 2n)` and also sweeps `V1`, and the tile's family is `V1`
- **THEN** the bar has one slice named `R1, C1` whose stepper walks `1k, 1n` then `2k, 2n`

#### Scenario: Labelled axes in the bar
- **WHEN** a finished `tran` sweep has axes on `{"model": "__RV8", "param": "position", "label": "Gain pot"}` and `{"ref": "C1", "field": "value"}`
- **THEN** the family menu offers `none`, `Gain pot` and `C1`, the slice for `C1` is named `C1`, and with family `C1` the slice stepper's buttons are named "Previous Gain pot value" and "Next Gain pot value"

#### Scenario: Remove a trace from the probe menu
- **WHEN** a family tile has traces `/in`, `/out` and `I(R1)`, with `/out` selected, and the user opens the bar's probe menu
- **THEN** the menu lists `/in`, `/out` and `I(R1)` with no `Remove` entries, choosing `I(R1)` makes it the plotted probe, and traces are removed from the tile's traces menu instead

### Requirement: Op sweep plot export
A sweep plot tile that is plotting a sweep SHALL offer an export menu, as in "Waveform export".
- **File names:** `<kebab-name>_op_<sanitized-probe>_vs_<sanitized-column>.<ext>`, using the x axis's first column, followed by `_by_<sanitized-column>` for the family axis's first column while the family is an axis. With family `none` and several visible traces, their sanitized probes SHALL be joined with `_`.
- **PNG:** SHALL save the tile as shown, as in "Waveform export", with the markers. Its title SHALL name the study, its type, the probes or probe, the x axis, the family axis when there is one, and the slice values. It SHALL include the legend as shown (trace chips, family chips or colour bar) and the readout as shown, in light theme colours.
- **CSV:** the menu SHALL offer **CSV (visible range)**, **CSV (whole sweep)** and, while X1 and X2 are shown, **CSV (X1–X2)**.

**CSV content.** The file SHALL be built in the browser, writing nothing on the server or under the root.
- Its header SHALL hold one column per target of the x axis, named by its column name, then one column per drawn curve: with family `none`, each visible trace in trace order, named by its probe (`<net>` or `I(<entry>)`); with a family axis, each shown family value in family order, named `<probe> <family>=<value>`, with the family axis's column names joined with `, ` (not its labels) and the full value.
- It SHALL have one row per x value in the chosen range that has at least one point at the slice values, in x order (axis order on an ordinal scale). Each x column SHALL hold the point's value text for its target, as in the points table.
- Each curve's cell SHALL hold its value at that point, at full precision in volts or amperes without a unit, or be empty when that point failed or has not finished.
- Values SHALL NOT be interpolated.

#### Scenario: CSV with a family
- **WHEN** a sweep plot tile of study `Bias` for `/out` has x `R1` over `1k`, `2k` and family `C1` over `1n`, `10n`, and the user chooses **CSV (whole sweep)**
- **THEN** the browser saves `bias_op__out_vs_R1_by_C1.csv` with header `R1,/out C1=1n,/out C1=10n` and two rows, for `1k` and `2k`

#### Scenario: CSV with several traces
- **WHEN** the tile has family `none` and visible traces `/out` and `I(R1)`
- **THEN** the CSV's header is `R1,/out,I(R1)` and the file is named `bias_op__out_I_R1__vs_R1.csv`

#### Scenario: Failed point left empty
- **WHEN** the point with `R1` = `2k` and `C1` = `10n` failed
- **THEN** the `2k` row's `/out C1=10n` cell is empty

#### Scenario: CSV keeps column names when labelled
- **WHEN** that tile's sweep ran with `{"ref": "C1", "field": "value", "label": "Comp cap"}` as the family axis
- **THEN** the CSV header is still `R1,/out C1=1n,/out C1=10n`, and the PNG title names `Comp cap`

## ADDED Requirements

### Requirement: Sweep axis display names
Wherever the web UI names a swept target or axis for people, it SHALL use the target's display name (see "Sweep targets"): its `label` with leading and trailing whitespace removed, or its column name when it has no `label`. A zipped axis's name SHALL be its targets' display names joined with `, `. Labels are presentation only, so a display name SHALL be resolved by column name each time it is shown:
1. when the study in the config the UI currently holds, including unsaved edits, has a sweep target with that column name, use that target's current `label`, or the column name when it has none;
2. otherwise use the `label` recorded with the run (the study as it ran, which matches the sidecar's `columns[].label`);
3. otherwise use the column name.

A label edit SHALL therefore show at once on existing tiles and tables, without running the sweep again or saving. Which axes exist, their values, their roles and their keys SHALL still come from the sweep as it ran. This SHALL apply to:
- the sweep role bar's family, slice and `x` menus, the slice steppers' accessible names and tooltips, and the head label (e.g. `Gain pot=0.5`, `point 4: Gain pot=0.5, C1=10n`);
- the family legend's chips and colour bar label, the readout, and curve tooltips;
- PNG export titles of family and sweep plot tiles;
- the sweep points table's target column headers;
- the parameter grid's axis menu, which uses the current config's labels.

Where a display name differs from the column name, the element's tooltip SHALL also give the column name. Data SHALL stay keyed by column names. Display names SHALL NOT appear in CSV headers, download file names, the sweep CSV resources' `column` parameters or headers, stored tile roles, or the sweep's data files. Values SHALL still be matched to axes by column name. A sweep without labels SHALL look exactly as before.

#### Scenario: Labelled family legend
- **WHEN** a finished `tran` sweep of `{"ref": "R1", "field": "value", "label": "Load"}` over 12 values is shown as a gradient family
- **THEN** the colour bar is labelled `Load`, the readout names `Load=<value>`, and the family export's file name ends `_by_R1.png`

#### Scenario: Zipped labels
- **WHEN** an axis zips `{"ref": "R1", "field": "value", "label": "Rload"}` and `{"ref": "C1", "field": "value"}`
- **THEN** the role bar names the axis `Rload, C1`

#### Scenario: Label edited after the run
- **WHEN** a sweep ran with `{"ref": "R1", "field": "value", "label": "Load"}`, and the user then changes that target's label to `Rload` in the Sweep section, without saving or running the sweep again
- **THEN** the existing tiles' role bar, legend, readout and head label, and the points table header, name the axis `Rload` at once, and the tiles' roles, slices and CSV headers are unchanged

#### Scenario: Label edit does not mark results stale
- **WHEN** a sweep has finished, and the user changes, sets or clears only a sweep target's `label`
- **THEN** the "These results are from an earlier version of this study." notice is not shown, while any other edit to the study (a target's `name`, a value, a range) still shows it

#### Scenario: Label cleared after the run
- **WHEN** a sweep ran with `"label": "Load"` on `R1`, and the user clears that label
- **THEN** the tiles name the axis `R1`

#### Scenario: Column no longer in the config
- **WHEN** a sweep ran with `{"ref": "R1", "field": "value", "label": "Load"}`, and the user then sets that line to Fixed, so that no target in the current config has the column name `R1`
- **THEN** the existing tiles still name the axis `Load`, the label recorded with the run, and when the run recorded no label they name it `R1`

#### Scenario: Saved roles survive a label change
- **WHEN** a tile's family is the axis on `R1`, and the user adds `"label": "Load"` to that target and runs the sweep again
- **THEN** the tile's family is still that axis, now named `Load`

