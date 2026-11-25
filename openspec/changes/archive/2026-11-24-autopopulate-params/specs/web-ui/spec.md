## MODIFIED Requirements

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. It SHALL also return the parameter values as written in the netlist: for each component that has named parameters on its element line (for example `XRV1 … POT_OJ R=100k POS=0.2`), those parameters, and for each model it lists, the parameters on its card, each as name to setting text in card order. A setting SHALL be returned exactly as written, without reinterpreting it (`100k` stays `100k`, `0.5u` stays `0.5u`), and a brace expression SHALL keep its braces (`{2*rr}`). A parameter written more than once on the same element or model SHALL be returned once, with its first spelling and its first setting. Components without named parameters SHALL be left out of the values. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout`, the components `R1`, `R2` and `V1`, and the current probe entries `R1`, `R2` and `V1`

#### Scenario: Transistor terminals listed
- **WHEN** the UI requests the netlist information for a netlist containing bipolar transistor `Q1` and subcircuit instance `XU1`
- **THEN** the current probe entries include `Q1:c`, `Q1:b` and `Q1:e`, and no entry for `XU1`

#### Scenario: Netlist missing
- **WHEN** the project's `.cir` does not exist
- **THEN** the response reports the netlist as unavailable and the UI falls back to free-text entry with a notice

#### Scenario: Models and their parameters listed
- **WHEN** the UI requests the netlist information for `attenuverters`
- **THEN** the response lists the models `__RV1`, `__RV2` and `__RV3`, each with the parameter names `r` and `position`

#### Scenario: Netlist without models
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response lists no models

#### Scenario: Component parameter values listed
- **WHEN** the UI requests the netlist information for `clk_pulse`
- **THEN** the response gives `XRV1` the parameter values `{"R": "100k", "POS": "0.2"}`, in that order, and gives no parameter values for `R1`

#### Scenario: Model parameter values listed
- **WHEN** the UI requests the netlist information for `attenuverters`
- **THEN** the response gives `__RV1` the parameter values `{"r": "100k", "position": "0.5"}`, in that order

#### Scenario: Settings returned as written
- **WHEN** the netlist contains `XRV1 a b c POT R={2*rr} POS=0.5u`
- **THEN** the response gives `XRV1` the parameter values `{"R": "{2*rr}", "POS": "0.5u"}`

## ADDED Requirements

### Requirement: Parameter autopopulation
When the user commits a `ref` on a component entry (by picking it or by typing it and leaving or confirming the input) and the netlist is available, the UI SHALL add to the entry's `params` every parameter value the netlist information gives for that component (designator matched case-insensitively), in the order given. When the user commits a model name on a model entry, the UI SHALL do the same with that model's parameter values (model name matched case-insensitively). Added names SHALL be spelled as in the netlist and added settings SHALL be the text as given, unchanged. A commit that leaves the part unchanged, because the committed `ref` or model matches (case-insensitively, ignoring surrounding spaces) the one the input held when it gained focus, SHALL NOT change the entry's parameters at all; for example, tabbing through a loaded entry's `ref` SHALL add nothing.

A parameter the entry already has, with its name matched case-insensitively, SHALL NOT be overwritten or duplicated; only missing parameters SHALL be added. Committing a different `ref` or model SHALL add that one's missing parameters and SHALL NOT remove any parameter. The added parameters SHALL be an unsaved edit and SHALL be saved like parameters the user entered. Nothing SHALL be added while the netlist is unavailable, when the committed `ref` or model is not in the netlist information or has no parameter values, or when a config is loaded. Autopopulation SHALL NOT set `value`, `dc` or `ac`.

#### Scenario: Component params autopopulated
- **WHEN** on a study of `clk_pulse` the user adds a parameter, picks ref `XRV1` and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "XRV1", "params": {"R": "100k", "POS": "0.2"}}`, and `kicadspice run` accepts the config

#### Scenario: Model params autopopulated
- **WHEN** on a study of `attenuverters` the user clicks **+ Add model parameter**, picks `__RV1` and saves
- **THEN** the study's `parameters` in the file contains `{"model": "__RV1", "params": {"r": "100k", "position": "0.5"}}`

#### Scenario: Typed ref matched case-insensitively
- **WHEN** on a study of `clk_pulse` the user types `xrv1` as a parameter's ref and leaves the input
- **THEN** the entry shows params `R` = `100k` and `POS` = `0.2`

#### Scenario: Unchanged part adds nothing
- **WHEN** a loaded entry `{"ref": "XRV1", "value": "1"}` has its ref input focused and left without changing the part (left as is, or retyped as `xrv1`)
- **THEN** the entry still has no params and the config is not marked as having unsaved edits

#### Scenario: Existing params kept
- **WHEN** an entry has params `{"pos": "0.9"}` and the user commits ref `XRV1`
- **THEN** the entry's params are `{"pos": "0.9", "R": "100k"}`

#### Scenario: Changing the ref adds, never removes
- **WHEN** an entry autopopulated from `XRV1` has its ref changed to `R1`, which has no named parameters
- **THEN** the entry keeps params `R` and `POS` unchanged

#### Scenario: No autopopulation without netlist information
- **WHEN** the netlist is unavailable, or the user commits a ref such as `R9` that the netlist does not contain
- **THEN** the entry's params are unchanged

#### Scenario: Loading a config does not autopopulate
- **WHEN** a config whose study has `{"ref": "XRV1", "value": "1"}` is loaded
- **THEN** the entry shows no params and the config is not marked as having unsaved edits

### Requirement: Reset parameters to netlist values
Each component entry and each model entry SHALL show a **reset** button while the netlist is available and the netlist information gives parameter values for the entry's current `ref` or model (matched case-insensitively). The button SHALL show the Material Symbols `restore_page` icon and no text, SHALL be the same height as the entry's **Remove** button, and SHALL have the tooltip and accessible name "Restore params to netlist values". Activating it SHALL replace the entry's parameters with exactly the parameters the netlist information gives for that part: their names spelled, ordered and set as given. Any other parameter on the entry (for example one left over from a previous `ref` or model, or one the user added) SHALL be removed. The button SHALL be disabled when the reset would change nothing. A reset SHALL be an unsaved edit.

Pressing Ctrl+Z (Cmd+Z on macOS) SHALL undo the most recent reset not yet undone, restoring that entry's parameters exactly as they were before it (names, settings and order) as an unsaved edit; repeated presses SHALL undo earlier resets in reverse order. Ctrl+Z SHALL NOT act while focus is in a text input or text area, so text editing keeps its own undo. Only resets SHALL be undoable. The undo history SHALL be cleared when a config is loaded or another project is opened, and a reset whose entry has since been removed SHALL be dropped from it.

#### Scenario: Reset restores netlist values
- **WHEN** on a study of `clk_pulse` an entry for `XRV1` has params `{"pos": "0.9", "tc1": "1m"}` and the user clicks the reset button
- **THEN** the entry's params are exactly `{"R": "100k", "POS": "0.2"}` (`tc1` removed) and the config is marked as having unsaved edits

#### Scenario: Reset on a model entry
- **WHEN** a model entry for `__RV1` has `position` set to `0.2` and the user clicks the reset button
- **THEN** the entry's params are exactly `{"r": "100k", "position": "0.5"}`

#### Scenario: Reset button appearance
- **WHEN** an entry for `XRV1` is shown with the netlist available
- **THEN** its reset button shows the `restore_page` icon without text, is as tall as its **Remove** button, and its tooltip reads "Restore params to netlist values"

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

