## MODIFIED Requirements

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op`, `tran` or `ac`, setting each study's `name`, `description`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC", the AC with an optional phase (see "AC values on parts and sources")). When adding a study the user SHALL choose its type, `op`, `tran` or `ac`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes, and a new `ac` study SHALL start with `"analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable.

A study's `id` SHALL NOT be shown or editable anywhere in the UI. A study added in the UI SHALL get an `id` of 8 characters, each drawn at random from `0`–`9` and `a`–`z` using the browser's cryptographic random source, and drawn again until it differs from every other study `id` in the loaded config. A loaded study's `id` SHALL be kept unchanged, whatever its form. The UI SHALL NOT require study names to be unique and SHALL NOT warn about repeated names.

The editor SHALL show the study's `description` above the probes, as text, not as an input:
- With a non-empty description, the text SHALL be shown in the same colour and contrast as other field values, followed by the hint "(click to edit)" in lower-contrast text.
- With no description (absent or empty), only the hint "Add a description..." SHALL be shown, in lower-contrast text.
- Clicking the text or hint SHALL replace it with a multi-line text area holding the description, focused. Enter SHALL insert a line break. Leaving the text area SHALL commit its content as the description (an unsaved edit when it changed). Escape SHALL discard the text area's changes. Either way the text is shown again.
- Line breaks in the description SHALL be shown as line breaks.
- A description committed as empty, or containing only whitespace, SHALL remove the `description` key from the study, and a committed description SHALL otherwise be saved as written.

The probes editor SHALL show two tables, **Voltage** and **Current** (see "Probe tables"). Voltage probes SHALL be chosen from the netlist's nets when available. Current probes SHALL be chosen from the netlist's current probe entries and the study's harness sources (as `V<name>`) when available. Both tables' cells SHALL also accept any text. A probe entered in a table SHALL be saved in that kind's list of `probes`. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values.

Each study list entry SHALL show the study's name and a badge with its type, for every study, and SHALL NOT show its `id`. Studies of type `op`, `tran` and `ac` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. Labels, tooltips and confirmation messages that name a study SHALL use its name, not its `id`. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op`, gives it a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op` and an `id` of 8 characters from `0`–`9` and `a`–`z`, and `kicadspice run` accepts the config

#### Scenario: Generated id avoids existing ids
- **WHEN** the user adds several studies to a config whose studies already have ids `op`, `tran` and `k7q2m9xd`
- **THEN** every study in the saved config has a different `id`, and `op`, `tran` and `k7q2m9xd` are unchanged

#### Scenario: No id in the editor or list
- **WHEN** a study with `id` `dc1`, name `Bias` and type `op` is selected
- **THEN** its list entry shows `Bias` and an `op` badge, the editor has no ID field, and `dc1` is not shown in the list, the editor or the study's tiles

#### Scenario: Existing ids kept
- **WHEN** a config with study ids `dc1` and `tran` is loaded, a study is renamed and the config is saved
- **THEN** the saved studies still have ids `dc1` and `tran`

#### Scenario: Duplicate names allowed
- **WHEN** the user gives two studies the name `Check` and saves
- **THEN** the save succeeds without a warning, and both entries are listed as `Check` with their type badges

#### Scenario: Add a description
- **WHEN** the selected study has no description and the user clicks "Add a description...", types two lines and clicks elsewhere
- **THEN** the editor shows the two lines followed by "(click to edit)", the UI shows unsaved edits, and saving writes them as the study's `description`

#### Scenario: Description hints are low contrast
- **WHEN** one study has a description and another has none
- **THEN** the description text is drawn like other field values, while "(click to edit)" and "Add a description..." are drawn in lower-contrast text

#### Scenario: Enter adds a line
- **WHEN** the user presses Enter while editing a description
- **THEN** a line break is inserted and the text area stays open

#### Scenario: Escape discards the edit
- **WHEN** the user edits a study's description and presses Escape
- **THEN** the text area closes, the earlier description is shown, and no unsaved edit is added

#### Scenario: Clearing the description removes it
- **WHEN** the user clears a study's description, clicks elsewhere and saves
- **THEN** the saved study has no `description` key

#### Scenario: Add a current probe
- **WHEN** the user enters `R1` in the blank row of the **Current** table of study `op`, whose probes are `{"voltage": ["/Vout"]}`, and saves
- **THEN** the config on disk has `"probes": {"voltage": ["/Vout"], "current": ["R1"]}` for `op`, and `kicadspice run` accepts the config

#### Scenario: Add a tran study
- **WHEN** the user adds a study of type `tran`, adds probe `/Vout`, and saves
- **THEN** the config on disk contains that study with `type` `tran`, probe `/Vout` and `analysis` `{"tstep": "1u", "tstop": "1m"}`, and `kicadspice run` accepts the config

#### Scenario: Edit parameters
- **WHEN** the user adds a parameter with ref `R1` and value `47k` to a study and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "R1", "value": "47k"}`

#### Scenario: Set DC and AC on a source
- **WHEN** the user adds a parameter with ref `V1`, enters DC `5` and AC `1`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC and AC offered only for V and I refs
- **WHEN** a parameter entry's ref is `R1`
- **THEN** no DC or AC input is shown, and changing the ref to `I2` makes them appear

#### Scenario: No value input for V and I refs
- **WHEN** a parameter entry's ref is `V1` or `I2` and it has no stored `value`
- **THEN** no value input is shown (and a newly added row gains one only when its ref is changed to a non-source ref), while for `R1` it is shown

#### Scenario: Stored value on a source is highlighted
- **WHEN** a loaded config has `{"ref": "V1", "value": "5"}`
- **THEN** the value input is shown with `5`, highlighted as a warning, and is removed from the saved config when cleared

#### Scenario: Stored dc/ac on a non-source ref are highlighted
- **WHEN** a loaded config has `{"ref": "R1", "dc": "5"}`, or the user changes the ref of a source entry with DC `5` to `R1`
- **THEN** the DC input remains shown with `5`, highlighted as a warning, until cleared; the config is saved with that value if left alone, and the key is removed when the input is cleared

#### Scenario: Any key case loads
- **WHEN** a loaded config has `{"ref": "V1", "Dc": "5"}`
- **THEN** the DC input shows `5`, and editing it keeps the `Dc` key

#### Scenario: Tran study is editable and runnable
- **WHEN** the config contains a `tran` study and the user selects it
- **THEN** its name, description, probes, parameters, sources and analysis can be edited, its list entry shows a `tran` badge, a run control and an enabled checkbox, and **Run all** runs it

#### Scenario: Other study types are read-only
- **WHEN** a loaded config contains a study of a type other than `op`, `tran` or `ac`
- **THEN** the study is listed with its name and type and cannot be edited or run in the UI

#### Scenario: Panel has no study actions
- **WHEN** a study is selected for editing
- **THEN** the configuration panel shows no "Study" group and no Run or Delete button

#### Scenario: Delete confirmed from the list
- **WHEN** the user clicks the delete button on the list entry of study `Bias` and confirms
- **THEN** the confirmation named `Bias`, not the study's id, and the study is removed from the list and the UI shows unsaved edits

#### Scenario: Delete declined
- **WHEN** the user clicks the delete button on a study's list entry and cancels the confirmation
- **THEN** the study remains in the list and nothing changes

#### Scenario: Delete does not select or run
- **WHEN** the user clicks the delete button or the run arrow on a list entry other than the selected one
- **THEN** the click performs only that action and does not change the selected study

#### Scenario: Add an ac study
- **WHEN** the user adds a study of type `ac`, adds probe `/out`, and saves
- **THEN** the config on disk contains that study with `type` `ac`, probe `/out` and `analysis` `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`, and `kicadspice run` accepts the config

#### Scenario: Ac study is editable and runnable
- **WHEN** the config contains an `ac` study and the user selects it
- **THEN** its name, description, probes, parameters, sources and analysis can be edited, its list entry shows an `ac` badge, a run control and an enabled checkbox, and **Run all** runs it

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
| Every control that deletes or removes an item: study delete, simulator option, component or model parameter entry, PWL point, source | `delete` |
| Voltage or current probe table row: remove | `close` |
| Voltage or current probe table: insert a row (the bubble on the insertion bar) | `add_circle` |
| Parameter row (one named param inside a component or model entry): remove | `remove` |
| Study list entry: run | `play_circle` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Waveform tile side bar: Fit | `fit_screen` |
| Waveform tile side bar: X cursors toggle / Y cursors toggle | `width` / `height` |
| Waveform tile side bar: export menu | `download` |
| Tile side bar: overflow menu of folded controls | `more_horiz` |
| Tile side bar: drag grip | `drag_indicator` |
| Waveform tile side bar: Add trace | `vital_signs` |
| Waveform tile side bar: tile settings | `tune` |
| Trace chip: show or hide the trace | `visibility` while shown, `visibility_off` while hidden |
| Trace chip: remove the trace | `close` |
| Plot label: position field, in the selected trace's colour | `trip_origin` |
| Workspace pane strip: split menu | `splitscreen_right` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |

Text-labelled buttons (for example **Save**, **Run selected**, **+ Add parameter**) SHALL keep their text. The X-group badge in a waveform tile's side bar is text-labelled and SHALL show its group's label as text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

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
- **THEN** the `POS` row's remove button shows `remove` with the accessible name "Remove param POS", and the entry's own remove button shows `delete`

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
- **THEN** the `/in` chip's toggle shows `visibility`, the `/out` chip's toggle shows `visibility_off`, each chip's remove button shows `close`, and the side bar's Add trace button shows `vital_signs`, each with a tooltip and an accessible name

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


## ADDED Requirements

### Requirement: Probe tables
The Probes section SHALL show a **Voltage** table and a **Current** table side by side, each taking half of the section's width, at every config panel width. Each table SHALL have a header row with its title. Below the header there SHALL be one row per probe of that kind, in the study's order, and then one blank row.

An occupied row SHALL hold an editable cell showing the probe's name and, at the right, a remove button. Cell text, including the blank rows' placeholders, SHALL be 12 px, smaller than the 14 px of other editable fields, and the remove icon SHALL be sized to match. A current probe's cell SHALL have the tooltip `I(<name>)`. Names too long for the cell SHALL be cut short with an ellipsis while the cell is not being edited. Each cell SHALL offer the same suggestions as the blank row of its table, excluding names already used by the table's other probes. A cell's accessible name SHALL say the kind and the probe, e.g. "Voltage probe /out".

The blank row SHALL hold an empty cell, with the placeholder "+ net" in the Voltage table and "+ element" in the Current table, and no remove button. Committing a name in the blank row SHALL append it to that kind's probes. The blank row SHALL then be empty again and keep focus, so several probes can be entered one after another.

A cell's edit SHALL be committed by Enter, by picking a suggestion or by leaving the cell. On commit, after trimming surrounding whitespace:
- an unchanged name SHALL change nothing;
- a new name SHALL replace the probe in place, keeping its position;
- an empty name SHALL remove the probe (in the blank row, it SHALL change nothing);
- a name that matches, case-insensitively, another probe of the same kind SHALL be refused. The cell SHALL revert to its previous text, or to empty in the blank row, and a message under the table SHALL say that the name is already a probe of that kind, e.g. "/out is already a voltage probe". The message SHALL clear on the next edit in that table.

Escape in a cell SHALL discard its uncommitted text and show the stored name again, or empty text in the blank row. The remove button SHALL remove its row's probe. Probes SHALL NOT be reorderable.

Each table SHALL offer row insertion by mouse. When the pointer is over the boundary between two occupied rows, or between the header and the first occupied row, a horizontal bar SHALL show across the table at that boundary, with a round + bubble at its left end. Clicking the bubble SHALL open a blank, focused row at that position, without changing the study. Committing a name in that row SHALL insert the probe at that position. A duplicate committed with Enter SHALL be refused as above, and the row SHALL stay open for another try; a duplicate committed by leaving the row SHALL be refused, with the message, and SHALL close the row. After a name is inserted with Enter or a pick, focus SHALL move to the blank row. Leaving the row empty, or pressing Escape in it, SHALL close it without changing the study. At most one inserted row SHALL be open at a time. No bar SHALL show at the boundary above the blank row at the end, since entering a name there already appends. The bubble SHALL have a tooltip and an accessible name saying where it inserts, e.g. "Insert voltage probe above /out". The bubble SHALL NOT be a tab stop: appending through the blank row is the keyboard route.

Every edit made in the tables SHALL be an unsaved edit of the config, like any other config panel edit, and the Probes summary SHALL follow it.

#### Scenario: Tables side by side
- **WHEN** a study has voltage probes `/in` and `/out` and current probe `R1`, and the config panel is 280 px wide
- **THEN** the Probes section shows the Voltage table, with rows `/in`, `/out` and a blank "+ net" row, beside the Current table, with row `R1` and a blank "+ element" row

#### Scenario: Append from the blank row
- **WHEN** the user types `/mid` in the Voltage table's blank row and presses Enter
- **THEN** the study's voltage probes are `/in`, `/out`, `/mid`, the blank row is empty and focused, and the summary shows `(3V, 1I)`

#### Scenario: Rename in place
- **WHEN** the user changes the `/in` cell to `/src` and leaves the cell
- **THEN** the study's voltage probes are `/src`, `/out`

#### Scenario: Duplicate refused
- **WHEN** the user changes the `/in` cell to `/OUT` and presses Enter
- **THEN** the cell shows `/in` again, the voltage probes are unchanged, and the message "/OUT is already a voltage probe" shows under the Voltage table

#### Scenario: Duplicate in the blank row refused
- **WHEN** the user types `r1` in the Current table's blank row and presses Enter
- **THEN** the current probes are unchanged, the blank row is empty, and the message "r1 is already a current probe" shows under the Current table

#### Scenario: Clearing a cell removes the probe
- **WHEN** the user deletes all the text in the `/in` cell and presses Enter
- **THEN** the study's voltage probes are `/out`

#### Scenario: Escape reverts
- **WHEN** the user types `/x` over the `/in` cell and presses Escape
- **THEN** the cell shows `/in` and the probes are unchanged

#### Scenario: Remove button
- **WHEN** the user activates the remove button of the `R1` row
- **THEN** the study has no current probes and the Current table shows only its blank row

#### Scenario: Insert between rows
- **WHEN** the user hovers between the `/in` and `/out` rows, clicks the bubble, types `/mid` and presses Enter
- **THEN** the study's voltage probes are `/in`, `/mid`, `/out`

#### Scenario: Insert above the first row
- **WHEN** the user hovers between the Voltage header and the `/in` row, clicks the bubble, types `/top` and presses Enter
- **THEN** the study's voltage probes are `/top`, `/in`, `/out`

#### Scenario: Abandoned insertion
- **WHEN** the user opens an inserted row between `/in` and `/out` and then clicks elsewhere without typing
- **THEN** the row closes and the study has no unsaved edits

#### Scenario: No bar above the blank row
- **WHEN** the pointer is over the boundary between the `/out` row and the blank row
- **THEN** no insertion bar or bubble shows

#### Scenario: Suggestions exclude used names
- **WHEN** the netlist has nets `/in`, `/mid` and `/out`, and the user focuses the `/in` cell
- **THEN** the suggestions are `/in` and `/mid`, and not `/out`
