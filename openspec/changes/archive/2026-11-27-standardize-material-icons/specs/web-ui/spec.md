## ADDED Requirements

### Requirement: Material Symbols icons for icon-only controls
Every icon-only control in the web UI SHALL show a Material Symbols (Outlined) icon and no Unicode glyph or text, as listed below. Each icon SHALL take the color of its control's text and be sized to the control's text line. Each icon-only button SHALL have a tooltip and an accessible name that say what it does, and the icon itself SHALL be hidden from assistive technology. Icons SHALL be served with the UI and SHALL NOT need network access.

| Control | Icon |
|---|---|
| Studies or Config panel: collapse button in the panel header | `left_panel_close` |
| Studies or Config panel: collapsed rail (expand) | `left_panel_open` |
| Simulator settings entry | `settings`, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open |
| Source row: stimulus editor toggle | `expand_content` while the editor is collapsed, `collapse_content` while it is expanded |
| Every control that deletes or removes an item: study delete, simulator option, component or model parameter entry, PWL point, source | `delete` |
| Voltage or current probe chip: remove | `close` |
| Parameter row (one named param inside a component or model entry): remove | `remove` |
| Study list entry: run | `play_circle` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |

Text-labelled buttons (for example **Save**, **Run selected**, **Fit**, **+ Add parameter**) SHALL keep their text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

While a study is running, its `progress_activity` status icon, in the study list and in any tile header, SHALL rotate continuously. It SHALL stop when the run ends. When the user's system asks for reduced motion, the icon SHALL be shown without rotating.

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

## MODIFIED Requirements

### Requirement: Reset parameters to netlist values
Each component entry and each model entry SHALL show a **reset** button while the netlist is available and the netlist information gives parameter values for the entry's current `ref` or model (matched case-insensitively). The button SHALL show the Material Symbols `restore_page` icon and no text, SHALL be the same height as the entry's delete button, and SHALL have the tooltip and accessible name "Restore params to netlist values". Activating it SHALL replace the entry's parameters with exactly the parameters the netlist information gives for that part: their names spelled, ordered and set as given. Any other parameter on the entry (for example one left over from a previous `ref` or model, or one the user added) SHALL be removed. The button SHALL be disabled when the reset would change nothing. A reset SHALL be an unsaved edit.

Pressing Ctrl+Z (Cmd+Z on macOS) SHALL undo the most recent reset not yet undone, restoring that entry's parameters exactly as they were before it (names, settings and order) as an unsaved edit; repeated presses SHALL undo earlier resets in reverse order. Ctrl+Z SHALL NOT act while focus is in a text input or text area, so text editing keeps its own undo. Only resets SHALL be undoable. The undo history SHALL be cleared when a config is loaded or another project is opened, and a reset whose entry has since been removed SHALL be dropped from it.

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
