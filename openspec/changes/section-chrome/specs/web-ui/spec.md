## ADDED Requirements

### Requirement: Config panel sections
For a study of type `op`, `tran` or `ac`, the config panel SHALL show the Name and Description fields first. It SHALL then show these sections, each only when it applies, in this order: **Analysis** (`tran` and `ac` studies only), **Probes**, **Parameters** and **Test harness sources**.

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
- **Test harness sources**: `(<n>)`, counting sources.

A summary SHALL follow the study's current, unsaved contents. An analysis value that is missing SHALL be shown as `?`.

Activating the toggle SHALL collapse an expanded section so that only its title bar shows, or expand a collapsed one. The toggle SHALL be a button with an accessible name that says which it does (e.g. "Collapse Probes", "Expand Probes") and SHALL report its state through `aria-expanded`. Collapsing SHALL NOT change the study. Whether each section is collapsed SHALL be remembered by the browser per section, not per study or per project. It SHALL apply to every study and SHALL persist across reloads. All sections SHALL start expanded in a browser with nothing remembered.

#### Scenario: Analysis comes first
- **WHEN** a `tran` study is selected
- **THEN** the panel shows Name, Description, then the Analysis, Probes, Parameters and Test harness sources sections in that order

#### Scenario: No Analysis section for op
- **WHEN** an `op` study is selected
- **THEN** the panel shows the Probes, Parameters and Test harness sources sections and no Analysis section

#### Scenario: Summaries follow the study
- **WHEN** a `tran` study has `tstep` `1u` and `tstop` `5m`, voltage probes `/IN` and `/OUT`, current probe `R1`, one parameter entry and no sources
- **THEN** the title bars show `.tran 1u 5m`, `(2V, 1I)`, `(1)` and `(0)`, and adding a voltage probe changes the Probes summary to `(3V, 1I)` before saving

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

### Requirement: Copy from menu
Each copy-from action ("Copy probes from…", "Copy parameters from…", "Copy sources from…") SHALL be an icon-only button at the right end of its section's title bar: Probes, Parameters and Test harness sources respectively. Its tooltip and accessible name SHALL be the action's name, e.g. "Copy probes from…". Activating it SHALL open a menu below the button. The menu SHALL list the action's candidate studies, each with its name and the count of items it would copy, as "<name> (<count>)". Choosing an entry SHALL close the menu and start that copy, under the same rules as before (see "Copy probes between studies", "Copy parameters between studies", "Copy sources between studies" and "Copy clash prompt").

The menu SHALL be operable by keyboard: arrow keys move between entries, Enter chooses, and Escape closes the menu and returns focus to the button. Clicking outside the menu SHALL close it without copying. The button SHALL NOT be shown when the action has no candidate studies. Starting a copy into a collapsed section SHALL expand that section, so the result or the clash choice is visible.

#### Scenario: Copy probes from the title bar
- **WHEN** another study `Nominal` has 2 probes and the user activates the Probes copy button and chooses "Nominal (2)"
- **THEN** the menu closes and the current study gains the probes it lacked, as an unsaved edit

#### Scenario: Keyboard use
- **WHEN** the user focuses the Parameters copy button, presses Enter, moves with the arrow keys and presses Enter on an entry
- **THEN** that study's parameters are copied; pressing Escape instead would have closed the menu with nothing copied and focus back on the button

#### Scenario: Nothing to copy from
- **WHEN** no other study has sources
- **THEN** the Test harness sources title bar shows no copy button

#### Scenario: Copy into a collapsed section
- **WHEN** Parameters is collapsed and the user copies parameters from a study whose entries clash with the current ones
- **THEN** Parameters expands and shows the Skip / Overwrite / Cancel choice

### Requirement: Compact analysis inputs
The inputs of an Analysis section SHALL be laid out in a single row, each with its caption above it, in this order:
- `tran`: `tstep`, `tstop`, `tstart`, then the UIC checkbox with its label beside it.
- `ac`: the variation choice captioned "sweep", the points input with its variation-dependent caption, `fstart`, `fstop`.

When the panel is too narrow for one row, the inputs SHALL wrap onto further rows and SHALL keep their order and captions. Each input SHALL be sized for short SPICE values rather than stretched to the panel's width. The captions, placeholders, accessible names and saving behavior SHALL stay as specified in "Transient analysis editing" and "AC analysis editing".

#### Scenario: Tran inputs in one row
- **WHEN** a `tran` study is selected and the panel is at its default width
- **THEN** `tstep`, `tstop`, `tstart` and UIC appear side by side in one row, each caption above its input

#### Scenario: AC inputs wrap when narrow
- **WHEN** an `ac` study is selected and the panel is narrowed to its minimum width
- **THEN** the sweep, points, `fstart` and `fstop` inputs wrap onto more rows in that order, each still captioned above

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
| Every control that deletes or removes an item: study delete, simulator option, component or model parameter entry, PWL point, source | `delete` |
| Voltage or current probe chip: remove | `close` |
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
- **THEN** each chip's remove button shows `close`, not `delete`, and keeps its accessible name ("Remove out", "Remove current probe R1")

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
