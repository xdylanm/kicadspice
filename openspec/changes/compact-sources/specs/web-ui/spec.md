## ADDED Requirements

### Requirement: Source table
For a study of type `op`, `tran` or `ac`, the Test harness sources section SHALL show the study's `sources` as one table, in the study's order, followed by an add row. The table SHALL have a header row, shown once, naming its columns: a first column for the drag handle (see "Reordering sources"), **name**, **+ net**, **− net**, **DC**, **AC**, **∠** and a last column for the remove button. Sources SHALL be separated by thin lines, not drawn as boxes. Table text, including placeholders, SHALL be 12 px, as in the probe tables and the parameter grid. The columns SHALL line up across sources at every config panel width from 280 px, with the name and net columns sharing the width left after the handle, DC, AC, ∠ and remove columns.

**Field line.** Each source's first line SHALL hold its drag handle, its name, positive net, negative net, DC, AC magnitude and AC phase inputs in those columns, and its remove button, without per-field captions. Each input SHALL keep its tooltip and an accessible name that says the field and the source, e.g. "DC of p12". The remove button SHALL show `delete`, with the accessible name and tooltip "Remove source <name>". The AC and ∠ cells SHALL be shown for every study type the UI edits. An `AC` the UI cannot show SHALL be a read-only warning badge across the AC and ∠ cells (see "AC values on parts and sources").

**Stimulus line.** A source with a `stimulus` SHALL have a second line, starting under the name column, holding its function picker, its one-line summary, its sparkline and its stimulus editor toggle (see "Test harness sources editing" and "Stimulus preview"). A stimulus whose type the UI does not support SHALL show its read-only badge in place of the picker, with no summary, sparkline or toggle. A source without a `stimulus` SHALL take only its field line, except that while focus is inside that source, a stimulus line SHALL show with its function picker set to "DC only", so a function can be chosen. That line SHALL hide when focus leaves the source while it is still "DC only". Choosing a function SHALL keep the line and open the source's editor.

**Expanded editor.** A source's stimulus editor SHALL open below its lines, across the table's full width. The open source SHALL be marked with an accent bar at its left edge. At most one source SHALL be open at a time.

**Add row.** The last row of the table SHALL hold an empty name input with the placeholder "+ source" and no other inputs. Committing a non-empty name (by Enter or by leaving the input, after trimming) SHALL append a source with that name, the negative net `GND`, an empty positive net and no `DC`, as an unsaved edit, and SHALL move focus to the new source's positive net. The add row SHALL then be empty again. An empty commit SHALL change nothing, and Escape SHALL clear the row. The table SHALL replace the **+ Add source** button, which SHALL NOT be shown.

**Warnings.** The warnings of "Test harness source warnings" SHALL highlight the affected name or net cell.

#### Scenario: One line for a DC rail
- **WHEN** an `op` study has sources `p12` (`/VBUS_+12`, `GND`, DC `12`) and `n12` (`/VBUS_-12`, `GND`, DC `-12`) and the config panel is 380 px wide
- **THEN** the section shows one header row `name | + net | − net | DC | AC | ∠` (after an unlabelled handle column), then one line per source with its values in those columns, separated by a thin line, then the "+ source" add row

#### Scenario: Stimulus on a second line
- **WHEN** a `tran` study has a source `clk` with a `PULSE` stimulus
- **THEN** `clk` takes two lines: its fields, then a line under the name column with the `PULSE` picker, the summary `PULSE(0 3.3 1u …)`, a sparkline and the `expand_content` toggle

#### Scenario: Choosing a stimulus for a DC source
- **WHEN** the user focuses the DC cell of a source with no stimulus
- **THEN** a stimulus line appears under it with "DC only" selected, and choosing `SIN` sets the stimulus and opens the editor below the source

#### Scenario: DC line hides on blur
- **WHEN** focus leaves a source whose stimulus line still shows "DC only"
- **THEN** the source shows only its field line again, and the config is unchanged

#### Scenario: Add a source from the add row
- **WHEN** the user types `in` in the "+ source" row and presses Enter
- **THEN** the table shows a new last source `in` with negative net `GND`, focus is in its positive net, the add row is empty, and the config has an unsaved edit

#### Scenario: Narrow panel keeps columns aligned
- **WHEN** the config panel is 280 px wide and the study has three sources, one with an `AC` of `1` and phase `90`
- **THEN** every source's DC, AC and ∠ inputs line up under their headers, and no field line wraps

#### Scenario: Open source marked
- **WHEN** the user expands the stimulus editor of `clk`
- **THEN** the editor shows below `clk`'s lines across the table's width, and `clk` has an accent bar at its left edge

### Requirement: Reordering sources
Each source's field line SHALL start with a drag handle showing `drag_indicator`, with the tooltip "Drag to reorder" and the accessible name "Move source <name>" ("Move source" while the name is empty). Sources SHALL be reorderable exactly as parameter entries are (see "Reordering parameter entries"):
- A pointer drag on a handle SHALL dim the dragged source, with its stimulus line and open editor.
- While dragging, a bar across the table SHALL show at the boundary between sources nearest the pointer, never inside a source or below the add row, and not at the two boundaries next to the dragged source.
- Releasing over a bar SHALL move the source there as an unsaved edit. Releasing elsewhere, or pressing Escape, SHALL cancel.
- With focus on a handle, ArrowUp and ArrowDown SHALL move the source one place, keeping focus on its handle, and SHALL do nothing at the ends.

Moving a source SHALL change only its position in `sources`. Its fields, and whether its editor is open, SHALL be unaffected.

#### Scenario: Drag a source down
- **WHEN** a study's sources are `p12`, `n12`, `in`, and the user drags `p12`'s handle to the bar below `in` and releases
- **THEN** the sources are `n12`, `in`, `p12`, with `p12`'s fields unchanged, and the config has unsaved edits

#### Scenario: Keyboard move of a source
- **WHEN** focus is on `in`'s handle and the user presses ArrowUp
- **THEN** the sources are `p12`, `in`, `n12`, and focus stays on `in`'s handle

#### Scenario: Open editor moves with its source
- **WHEN** `clk`'s stimulus editor is open and the user moves `clk` up one place
- **THEN** the editor stays open under `clk` at its new position

#### Scenario: Cancel a source drag
- **WHEN** the user drags a source and presses Escape before releasing
- **THEN** the sources keep their order and the config has no new unsaved edit

### Requirement: Focused cell in dense tables
In the probe tables, the parameter grid and the source table, the input or picker that has focus SHALL be marked inside its own box: an accent-coloured border 2 px wide and a faint accent tint over its background. It SHALL NOT draw a focus ring outside the cell, so the marking never overlaps a neighbouring row or cell and is never covered by one, and the tables' rows SHALL NOT grow to make room for it. A cell shown in a warning state SHALL keep its warning background while focused. Other inputs in the UI SHALL keep the standard focus ring.

#### Scenario: Focus stays inside the cell
- **WHEN** the user focuses the name cell of a source whose stimulus line shows below it
- **THEN** the cell shows an accent border and tint within its own bounds, the row above and the stimulus picker below are not overlapped, and the row height is unchanged

#### Scenario: Warning kept while focused
- **WHEN** the user focuses a source net cell that is highlighted as an unknown net
- **THEN** it keeps the warning background and shows the accent border

#### Scenario: Other fields unchanged
- **WHEN** the user focuses the study's Name field
- **THEN** it shows the standard focus ring

## MODIFIED Requirements

### Requirement: Test harness sources editing
For a study of type `op`, `tran` or `ac`, the UI SHALL let the user add, edit and remove entries of the study's `sources`, laid out as the source table (see "Source table"). Each entry has a non-empty `name`, a positive net, a negative net (new entries default to `GND`), a `DC` value, an optional `AC` magnitude and phase (see "AC values on parts and sources") and an optional `stimulus`.

**Nets.** Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted.

**DC.** The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number). An edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved.

**Stimulus function.** Each source SHALL offer a function choice of None (shown as "DC only") or one of the stimulus types the harness supports, on its stimulus line. Choosing None SHALL remove the `stimulus` key.

**Collapsed row.** While collapsed, a source SHALL take no more than two lines of the source table: its field line, and its stimulus line when it has one. The stimulus line SHALL show the chosen function as a one-line summary in SPICE form, with long argument lists abbreviated, and a sparkline preview.

**Expanded editor.**
- Expanding a source SHALL show, below its lines, that source's stimulus parameters as a labelled grid, in SPICE order, with the required ones marked. Each empty optional input SHALL show the parameter's default as its placeholder, such as `0`, `TSTEP` or `TSTOP`.
- At most one source SHALL be expanded at a time.
- A `PWL` stimulus SHALL be edited as a list of time/value point rows that can be added and removed, plus its `r` and `td` options.
- The PWL editor SHALL offer an import of the points from a local text file. The file is read in the browser and the server SHALL NOT receive it. The import follows these rules:
  - Each line holds a time and a value, separated by whitespace, a comma or a semicolon.
  - Blank lines are skipped, as are lines starting with `*`, `#` or `;`.
  - A first line whose fields are not both plain numbers is skipped as a header.
  - The imported fields SHALL be stored as text, exactly as written in the file.
  - A file with any other line that does not have exactly two fields, a file with no points, or a file with more than 10,000 points SHALL be refused with a message naming the problem (and the line, where there is one), leaving the points unchanged.
  - A successful import SHALL replace the existing points. When the stimulus already has more than one point, the UI SHALL ask the user to confirm first.
  - The config SHALL NOT keep any reference to the file.
- An empty optional parameter that must be set because a later one is set SHALL be highlighted as a warning, naming the later parameter.

**Stimulus values.** Stimulus inputs SHALL accept any text and SHALL NOT validate values. A parameter the user did not edit SHALL be saved exactly as loaded. An edited one SHALL be saved as the text entered, and an emptied one SHALL remove its key.

**Changing the function.** Changing the function of a source SHALL start the new function with no parameters (and, for `PWL`, one point `[0, 0]`). Switching back to a function used earlier in the same editing session SHALL restore the values entered for it.

**Unknown stimulus.** A loaded `stimulus` whose type the UI does not support SHALL be shown as a read-only badge and preserved on save.

**Op studies.** For an `op` study, the expanded editor SHALL note that the operating point uses the stimulus's value at time zero.

**Preservation.** Removing every source SHALL remove the study's `sources` key. Fields of a source that the UI does not edit SHALL be preserved on save. Studies of other types SHALL continue to display their sources read-only, if they have any, including each stimulus's one-line summary.

#### Scenario: Add rails to an op study
- **WHEN** the user adds three sources named `p12`, `n12` and `p5` to an `op` study, with positive nets `/VBUS_+12`, `/VBUS_-12` and `+5V`, negative net `GND` and `DC` `12`, `-12` and `5`, and saves
- **THEN** the study's `sources` in the file contains three `V` entries with those names, `nets` and `DC` values, and `kicadspice run` accepts the config

#### Scenario: SPICE value accepted
- **WHEN** the user enters `450m` as a source's DC and saves
- **THEN** the file contains `"DC": "450m"` and the save is not rejected by the UI

#### Scenario: Numeric DC untouched
- **WHEN** a loaded config has a source with `"DC": 12` and the user edits only its name
- **THEN** the saved source still has `"DC": 12` as a number

#### Scenario: Set a pulse stimulus
- **WHEN** the user chooses `PULSE` for a source of a `tran` study and enters `v1` `0`, `v2` `3.3`, `td` `1u`, `pw` `2u` and `per` `5u`, leaving `tr` and `tf` empty, and saves
- **THEN** the file contains a `PULSE` stimulus with exactly those five parameters as strings, and the collapsed row shows `PULSE(0 3.3 1u …)` with a sparkline

#### Scenario: Loaded stimulus untouched
- **WHEN** a source with a `SIN` stimulus with numeric `vo` -4.5, `va` 4 and `f` 8 is loaded, and the user changes only its DC and saves
- **THEN** the saved source retains the original `stimulus` unchanged, with numeric values

#### Scenario: Stimulus preserved and read-only
- **WHEN** a loaded source has a `stimulus` whose type the UI does not support, and the user changes its DC and saves
- **THEN** the row shows a badge naming that type with no stimulus inputs, and the saved source keeps the original `stimulus` unchanged

#### Scenario: Remove a stimulus
- **WHEN** the user sets the function of a source with a `SIN` stimulus to None and saves
- **THEN** the saved source has no `stimulus` key and keeps its `DC`

#### Scenario: Edit PWL points
- **WHEN** the user chooses `PWL`, adds points so that the list is `0 0`, `1u 5`, `3u 5`, `4u 0`, removes the `3u 5` row, and saves
- **THEN** the file's stimulus has `points` `[["0", "0"], ["1u", "5"], ["4u", "0"]]`, except that the initial `[0, 0]` point stays numeric if it was not edited

#### Scenario: Import PWL points from a file
- **WHEN** the user imports a file containing the header `time,v` followed by the lines `0,0`, `1e-6,5` and `4e-6,0` into a PWL stimulus that has only its initial point, and saves
- **THEN** the file's stimulus has `points` `[["0", "0"], ["1e-6", "5"], ["4e-6", "0"]]` and no reference to the imported file

#### Scenario: Malformed import refused
- **WHEN** the user imports a file whose third line is `2e-6 5 7`
- **THEN** the UI reports that line 3 does not have two fields, and the points are unchanged

#### Scenario: Function switch restores earlier values
- **WHEN** the user enters `PULSE` parameters, switches the source to `SIN`, then back to `PULSE`
- **THEN** the `PULSE` parameters entered earlier are shown again, and the saved stimulus contains only the `PULSE` parameters

#### Scenario: Gap highlighted
- **WHEN** a `PULSE` stimulus has `per` set and `pw` empty
- **THEN** the `pw` input is highlighted as a warning that names `per`

#### Scenario: One editor expanded
- **WHEN** a study has two sources with stimuli and the user expands the second while the first is expanded
- **THEN** the first collapses to its summary row

#### Scenario: Removing the last source
- **WHEN** the user removes the only source of an `op`, `tran` or `ac` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Edit sources of a tran study
- **WHEN** the user adds a source with DC `5` to a `tran` study that already has a `SIN` source, and saves
- **THEN** the study's `sources` in the file contains both, with the `SIN` stimulus unchanged

#### Scenario: Other study types read-only
- **WHEN** a study of a type other than `op`, `tran` or `ac` with sources is selected
- **THEN** its sources are shown with their stimulus summaries, without edit, add, remove or copy controls

### Requirement: Editable field typography
A text input placed inside a captioned field label (the transient `tstep`/`tstop`/`tstart` fields and the AC analysis `points`/`fstart`/`fstop` fields) SHALL render its value in the same font family, font size and text color as
the standard editable inputs (for example net name pickers and parameter value fields), in both light and dark
themes. Such an input SHALL NOT take on the caption's muted color or smaller size; the caption text itself MAY
remain muted and smaller. An input inside a field shown in a warning state SHALL keep the warning colors. The
expanded stimulus editor (its parameter grid and PWL point rows) is not a captioned field label in this sense
and MAY keep its compact sizing. A source's `DC`, AC magnitude and phase are cells of the source table, not captioned fields: they SHALL use the table's
12 px text, the same font family, size and text color as that table's name and net inputs, in both themes.

#### Scenario: Source DC value matches other editable fields
- **WHEN** a harness source shows its DC cell with a value such as `12`
- **THEN** the DC value is drawn in the same font family, size and color as that source's net name inputs
- **AND** the `DC` column header, not a per-row caption, names the column

#### Scenario: Part DC/AC and analysis fields match
- **WHEN** a study shows a V or I part with DC/AC fields, or a tran study shows its `tstep`, `tstop` and `tstart` fields
- **THEN** each of those input values is drawn in the same font family, size and color as a parameter value input

#### Scenario: Warning state is kept
- **WHEN** a part that is not a V or I element has a DC or AC value, so its field is shown in the warning state
- **THEN** the field keeps the warning background and text color

#### Scenario: Dark theme
- **WHEN** the UI uses the dark theme
- **THEN** the input values above use the dark theme's normal text color, not its muted color

#### Scenario: AC fields match
- **WHEN** a source shows its AC magnitude and phase cells, or an `ac` study shows its `points`, `fstart` and `fstop` fields
- **THEN** the source's AC values are drawn like its net name inputs, and the analysis values are drawn in the same font family, size and color as a parameter value input

### Requirement: AC values on parts and sources
**Parts.** A part entry's `ac` setting line SHALL hold a magnitude input and, after it, a phase input marked `∠`, with the accessible name "AC phase" and the tooltip "AC phase in degrees". The phase input SHALL be enabled only while the magnitude has a value. With a phase, the entry's `ac` SHALL be saved as `{"mag": <AC text>, "phase": <phase text>}`; with no phase, as the AC text alone, as before. A loaded `ac` object SHALL show its `mag` in the magnitude input and its `phase` in the phase input. Clearing the magnitude SHALL clear the phase too and leave the `ac` line empty, so that `ac` is omitted from the saved entry; removing the line SHALL remove the `ac` key. A loaded `ac` that is a string SHALL be saved unchanged while the user does not edit it. A part's `ac` loaded in a form the UI cannot show SHALL be shown in its line as a read-only badge, highlighted as a warning, and preserved on save.

**Harness sources.** Each source SHALL show an AC input and a phase input in the source table's AC and ∠ columns, after its DC input. They SHALL follow the same rules as a part's AC magnitude and phase inputs, saving the key `AC` (an existing key spelling preserved), except that clearing the AC input SHALL remove the key, phase included. An AC value the user did not edit SHALL be saved exactly as loaded, so a JSON number stays a number. An `AC` loaded in a form the UI cannot show (for example an object with other keys) SHALL be shown as a read-only badge across the AC and ∠ cells, highlighted as a warning, and preserved on save.

The UI SHALL NOT validate AC or phase values. The inputs SHALL be shown for studies of every type that the UI edits.

#### Scenario: AC with phase on a part
- **WHEN** the user adds the setting `ac` to an entry for `V1`, enters magnitude `1` and phase `90`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}`

#### Scenario: Clearing the phase
- **WHEN** a part entry has `"ac": {"mag": "1", "phase": "90"}` and the user clears the phase and saves
- **THEN** the saved entry has `"ac": "1"`

#### Scenario: AC on a harness source
- **WHEN** the user enters AC `1` on source `in` of an `ac` study and leaves the phase empty, and saves
- **THEN** the saved source has `"AC": "1"` and no phase

#### Scenario: Numeric AC untouched
- **WHEN** a loaded source has `"AC": 1` and the user edits only its name
- **THEN** the saved source still has `"AC": 1` as a number

#### Scenario: Phase disabled without a magnitude
- **WHEN** a source's AC input is empty
- **THEN** its phase input is disabled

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
