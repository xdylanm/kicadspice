## MODIFIED Requirements

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. It SHALL also return the parameter values as written in the netlist: for each component that has named parameters on its element line (for example `XRV1 … POT_OJ R=100k POS=0.2`), those parameters, and for each model it lists, the parameters on its card, each as name to setting text in card order. A setting SHALL be returned exactly as written, without reinterpreting it (`100k` stays `100k`, `0.5u` stays `0.5u`), and a brace expression SHALL keep its braces (`{2*rr}`). A parameter written more than once on the same element or model SHALL be returned once, with its first spelling and its first setting. Components without named parameters SHALL be left out of the values. It SHALL also return the netlist's top-level `.param` definitions, each as name, spelled as written, to value text, in netlist order. The value SHALL be the one that takes effect (the last assignment when a name is assigned more than once, matched case-insensitively), returned as written by the same rule as parameter settings (a brace expression keeps its braces). `.param` definitions inside subcircuits or in included libraries SHALL be left out. A netlist without top-level `.param` definitions SHALL return none. It SHALL also return each component's value as written on its element line (the `10k` of `R1 a b 10k`, a brace expression keeping its braces), keyed by designator, for the components that have one; components without a value on their line (for example sources, diodes and subcircuit instances) SHALL be left out. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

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

#### Scenario: .param definitions listed
- **WHEN** the UI requests the netlist information for `param_divider`
- **THEN** the response gives the `.param` definitions `{"n": "2", "m": "2", "R_base": "10k"}`, in that order

#### Scenario: Netlist without .param definitions
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response gives no `.param` definitions

#### Scenario: .param defined twice
- **WHEN** the netlist contains `.param n=2` followed later by `.param N={2*m}`
- **THEN** the response gives `n` once, spelled `n`, with the value `{2*m}`

#### Scenario: Component values listed
- **WHEN** the UI requests the netlist information for `param_divider`
- **THEN** the response gives the component values `{"R1": "{n*R_base}", "R2": "{m*R_base}"}`, and no value for `V1`

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op`, `tran` or `ac`, setting each study's `name`, `description`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, edited as the settings `dc` and `ac`, the AC with an optional phase (see "AC values on parts and sources")). When adding a study the user SHALL choose its type, `op`, `tran` or `ac`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes, and a new `ac` study SHALL start with `"analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable.

A study's `id` SHALL NOT be shown or editable anywhere in the UI. A study added in the UI SHALL get an `id` of 8 characters, each drawn at random from `0`–`9` and `a`–`z` using the browser's cryptographic random source, and drawn again until it differs from every other study `id` in the loaded config. A loaded study's `id` SHALL be kept unchanged, whatever its form. The UI SHALL NOT require study names to be unique and SHALL NOT warn about repeated names.

The editor SHALL show the study's `description` above the probes, as text, not as an input:
- With a non-empty description, the text SHALL be shown in the same colour and contrast as other field values, followed by the hint "(click to edit)" in lower-contrast text.
- With no description (absent or empty), only the hint "Add a description..." SHALL be shown, in lower-contrast text.
- Clicking the text or hint SHALL replace it with a multi-line text area holding the description, focused. Enter SHALL insert a line break. Leaving the text area SHALL commit its content as the description (an unsaved edit when it changed). Escape SHALL discard the text area's changes. Either way the text is shown again.
- Line breaks in the description SHALL be shown as line breaks.
- A description committed as empty, or containing only whitespace, SHALL remove the `description` key from the study, and a committed description SHALL otherwise be saved as written.

The probes editor SHALL show two tables, **Voltage** and **Current** (see "Probe tables"). Voltage probes SHALL be chosen from the netlist's nets when available. Current probes SHALL be chosen from the netlist's current probe entries and the study's harness sources (as `V<name>`) when available. Both tables' cells SHALL also accept any text. A probe entered in a table SHALL be saved in that kind's list of `probes`. Parameter entries SHALL be edited in the parameter grid (see "Parameter grid"). A part entry's `ref` picker SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. On a part entry, the setting names `dc` and `ac` SHALL be suggested only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and `[value]` (the part's own `value`) only while it does not. A non-empty `value` already stored on a source entry SHALL still be shown as a setting line, highlighted as a warning, so it can be seen and removed; a `dc` or `ac` (key matched in any case) already stored on an entry whose ref is not a source SHALL likewise still be shown, highlighted as a warning, so no stored value is hidden; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. A `value`, `dc` or `ac` whose text is empty SHALL be omitted from the saved entry. The UI SHALL NOT validate `dc` or `ac` values.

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
- **WHEN** the user enters `R1` in the parameter grid's add row, adds the setting `[value]` = `47k` and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "R1", "value": "47k"}`

#### Scenario: Set DC and AC on a source
- **WHEN** the user enters `V1` in the add row, adds the settings `dc` = `5` and `ac` = `1`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC and AC offered only for V and I refs
- **WHEN** a part entry's ref is `R1`
- **THEN** its setting pickers suggest `[value]` but not `dc` or `ac`, and after changing the ref to `I2` they suggest `dc` and `ac` but not `[value]`

#### Scenario: No value input for V and I refs
- **WHEN** a part entry's ref is `V1` or `I2` and it has no stored `value`
- **THEN** the entry shows no `[value]` line and its setting pickers do not suggest `[value]`, while for `R1` they do

#### Scenario: Stored value on a source is highlighted
- **WHEN** a loaded config has `{"ref": "V1", "value": "5"}`
- **THEN** a `[value]` line is shown with `5`, highlighted as a warning, and clearing its text or removing the line removes `value` from the saved config

#### Scenario: Stored dc/ac on a non-source ref are highlighted
- **WHEN** a loaded config has `{"ref": "R1", "dc": "5"}`, or the user changes the ref of a source entry with DC `5` to `R1`
- **THEN** the `dc` line remains shown with `5`, highlighted as a warning; the config is saved with that value if left alone, and the key is removed from the saved config when its text is cleared or the line is removed

#### Scenario: Any key case loads
- **WHEN** a loaded config has `{"ref": "V1", "Dc": "5"}`
- **THEN** the entry's `dc` line shows `5`, and editing it keeps the `Dc` key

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

### Requirement: Model parameter editing
A model entry SHALL be saved as `{"model": <name>, "params": {...}}`, and component entries SHALL be unaffected. Model entries are added from the parameter grid's add row (see "Parameter grid") and shown in the grid with the kind badge `M` (see "Parameter entry kinds"). A model entry in the grid SHALL have:
- A model picker as its target. When the netlist is available, it SHALL offer the netlist's model names, leaving out models chosen by the study's other model entries.
- One setting line per param, each of which can be renamed, set and removed, and the "+ param" line for adding a param.
- In each setting line and the "+ param" line, a name picker. When the netlist is available, it SHALL offer the parameter names of the entry's model (matched case-insensitively), leaving out names already set on the entry.
- The entry's remove control.

The model picker and the name pickers SHALL accept any text, and SHALL offer no suggestions while the netlist is unavailable. On a model entry every setting is a param: the names `value`, `dc` and `ac` SHALL NOT be suggested and, if typed, SHALL be saved as params. A model entry loaded from a config SHALL be shown as a model entry, and saving SHALL keep its `model` and `params` as they are.

#### Scenario: Add a model parameter
- **WHEN** on a study of `attenuverters` the user picks `__RV1` (labelled as a model) in the parameter grid's add row, changes its `position` setting to `0.2` and saves
- **THEN** the study's `parameters` in the file contains a model entry for `__RV1` whose `params` include `"position": "0.2"`, and `kicadspice run` accepts the config

#### Scenario: Model and parameter suggestions
- **WHEN** a study of `attenuverters` already has a model entry for `__RV2`, and the user opens the target picker of another model entry, chooses `__RV1`, removes its `r` setting, and opens the name picker of its "+ param" line
- **THEN** the model picker offers `__RV1` and `__RV3` but not `__RV2`, and the name picker offers `r` but not `position`

#### Scenario: Any parameter name accepted
- **WHEN** the user types `tc1`, which `__RV1`'s card does not list, as a parameter name on a model entry and saves
- **THEN** the saved entry's `params` contains `tc1`

#### Scenario: No value or source inputs on a model entry
- **WHEN** a study has a model entry and the user opens the name picker of its "+ param" line
- **THEN** the picker does not suggest `value`, `dc` or `ac`

#### Scenario: Loaded model entry kept
- **WHEN** a config whose study has `{"model": "__RV1", "params": {"position": "0.2"}}` is loaded, another field is edited, and the config is saved
- **THEN** the saved study still contains that entry unchanged

### Requirement: Parameter autopopulation
When the user commits a `ref` on a component entry (by picking it or by typing it and leaving or confirming the input, including creating the entry from the parameter grid's add row) and the netlist is available, the UI SHALL add to the entry's `params` every parameter value the netlist information gives for that component (designator matched case-insensitively), in the order given. When the user commits a model name on a model entry, the UI SHALL do the same with that model's parameter values (model name matched case-insensitively). Added names SHALL be spelled as in the netlist and added settings SHALL be the text as given, unchanged. A commit that leaves the part unchanged, because the committed `ref` or model matches (case-insensitively, ignoring surrounding spaces) the one the input held when it gained focus, SHALL NOT change the entry's parameters at all; for example, tabbing through a loaded entry's `ref` SHALL add nothing.

A parameter the entry already has, with its name matched case-insensitively, SHALL NOT be overwritten or duplicated; only missing parameters SHALL be added. Committing a different `ref` or model SHALL add that one's missing parameters and SHALL NOT remove any parameter. The added parameters SHALL be an unsaved edit and SHALL be saved like parameters the user entered. Nothing SHALL be added while the netlist is unavailable, when the committed `ref` or model is not in the netlist information or has no parameter values, or when a config is loaded. Autopopulation SHALL NOT set `value`, `dc` or `ac`.

#### Scenario: Component params autopopulated
- **WHEN** on a study of `clk_pulse` the user picks `XRV1` in the parameter grid's add row and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "XRV1", "params": {"R": "100k", "POS": "0.2"}}`, and `kicadspice run` accepts the config

#### Scenario: Model params autopopulated
- **WHEN** on a study of `attenuverters` the user picks `__RV1` in the parameter grid's add row and saves
- **THEN** the study's `parameters` in the file contains `{"model": "__RV1", "params": {"r": "100k", "position": "0.5"}}`

#### Scenario: Typed ref matched case-insensitively
- **WHEN** on a study of `clk_pulse` the user types `xrv1` in the add row and presses Enter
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

### Requirement: .param entry editing
A `.param` entry SHALL be saved as `{"param": <name>, "value": <value>}`, and component and model entries SHALL be unaffected. `.param` entries are added from the parameter grid's add row (see "Parameter grid") and shown in the grid with the kind badge `P` (see "Parameter entry kinds"). A `.param` entry in the grid SHALL have:
- A name picker as its target. When the netlist is available, it SHALL offer the netlist's top-level `.param` names, leaving out names chosen by the study's other `.param` entries (matched case-insensitively). It SHALL accept any text, so a study can add a variable the netlist does not define, and SHALL offer no suggestions while the netlist is unavailable.
- Exactly one line, holding the value input, whose setting-name cell is blank and which cannot be renamed or removed.
- The entry's remove control.

A `.param` entry SHALL NOT have `params`, `dc` or `ac`, and SHALL NOT show the "+ param" line. A `.param` entry loaded from a config SHALL be shown as a `.param` entry, and saving SHALL keep its `param` and `value` as they are.

When the user commits a name on a `.param` entry (by picking it or by typing it and leaving or confirming the input), the netlist is available, the netlist defines that name (matched case-insensitively), and the entry's value is empty, the UI SHALL set the entry's value to the netlist's value, as text unchanged, as an unsaved edit. A non-empty value SHALL NOT be overwritten. A commit that leaves the name unchanged (matched case-insensitively, ignoring surrounding spaces, against the name the input held when it gained focus) SHALL NOT change the entry. Nothing SHALL be set when a config is loaded.

A `.param` entry SHALL show the same **reset** button as component and model entries, with the tooltip and accessible name "Restore value to netlist value", while the netlist is available and defines the entry's name. Activating it SHALL set the entry's value to the netlist's value. The button SHALL be disabled when the value already equals it. Such a reset SHALL be an unsaved edit and SHALL join the reset undo history, so Ctrl+Z (Cmd+Z on macOS) restores the entry's previous value under the same rules as other resets.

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

### Requirement: AC values on parts and sources
**Parts.** A part entry's `ac` setting line SHALL hold a magnitude input and, after it, a phase input marked `∠`, with the accessible name "AC phase" and the tooltip "AC phase in degrees". The phase input SHALL be enabled only while the magnitude has a value. With a phase, the entry's `ac` SHALL be saved as `{"mag": <AC text>, "phase": <phase text>}`; with no phase, as the AC text alone, as before. A loaded `ac` object SHALL show its `mag` in the magnitude input and its `phase` in the phase input. Clearing the magnitude SHALL clear the phase too and leave the `ac` line empty, so that `ac` is omitted from the saved entry; removing the line SHALL remove the `ac` key. A loaded `ac` that is a string SHALL be saved unchanged while the user does not edit it. A part's `ac` loaded in a form the UI cannot show SHALL be shown in its line as a read-only badge, highlighted as a warning, and preserved on save.

**Harness sources.** Each source row SHALL show an AC input and a phase input after its DC input. They SHALL follow the same rules as a part's AC magnitude and phase inputs, saving the key `AC` (an existing key spelling preserved), except that clearing the AC input SHALL remove the key, phase included. An AC value the user did not edit SHALL be saved exactly as loaded, so a JSON number stays a number. An `AC` loaded in a form the UI cannot show (for example an object with other keys) SHALL be shown as a read-only badge, highlighted as a warning, and preserved on save.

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
| Parameter grid entry: drag handle | `drag_indicator` |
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

## ADDED Requirements

### Requirement: Parameter grid
The Parameters section SHALL show the study's `parameters` as one grid, in the study's order, followed by an add row. The grid SHALL have these columns: a drag handle, a kind badge (see "Parameter entry kinds"), the target, the setting name, `=`, the setting's value, and a remove button. Every setting of an entry SHALL take one line. The handle, badge and target SHALL show only on the entry's first line, and the entry's other lines SHALL leave those cells empty, so all targets, names and values line up. Entries SHALL be separated by thin lines, not drawn as boxes. Grid text SHALL be 12 px, as in the probe tables.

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

### Requirement: Parameter entry kinds
Every entry in the parameter grid SHALL show a kind badge of fixed width: `E` for a part entry (`ref`), `M` for a model entry (`model`) and `P` for a `.param` entry (`param`). Their tooltips SHALL be "Part (element) entry", "Model entry" and ".param entry". The badge SHALL be a picker of the three kinds, reachable by keyboard, with the accessible name "Kind of <target>" ("Kind" while the target is empty).

Choosing another kind SHALL convert the entry as an unsaved edit. The target name SHALL be kept, moved to the new kind's key (`ref`, `model` or `param`), and the entry's settings SHALL be carried over:
- between part and model entries, `params` are kept;
- between part and `.param` entries, a non-empty `value` is kept; a `.param` entry made from a part with no `value` gets an empty one, and an empty `value` is not carried to a part.

A kind SHALL be offered disabled, with a tooltip saying which setting prevents it, when converting to it would drop a setting. That is: a part entry with `dc`, `ac` or `params` cannot become a `.param`, and one with `value`, `dc` or `ac` cannot become a model; a model entry with `params` cannot become a `.param`; a `.param` entry with a non-empty `value` cannot become a model.

A name *resolves to* a kind when the netlist information lists it, case-insensitively, as a component (part), a top-level model, or a top-level `.param` definition. It can resolve to several kinds, or to none. While the netlist is available and the entry's target is not empty, an entry whose name resolves to one or more kinds, none of which is the entry's own kind, SHALL be highlighted as a warning on its badge and target. The tooltip SHALL say what the name is, e.g. "R1 is a part in the netlist, not a .param". A name that resolves to no kind SHALL NOT be highlighted.

#### Scenario: Badges
- **WHEN** a study has a part, a model and a `.param` entry
- **THEN** their badges show `E`, `M` and `P`, each the same width, with their tooltips

#### Scenario: Change a new entry's kind
- **WHEN** the netlist is unavailable, the user types `R1` in the add row (creating a `.param` entry with an empty value) and changes its badge to `E`
- **THEN** the entry is `{"ref": "R1"}`, shown as a part entry; had the `.param` a value `5`, the part would show it as its `[value]` line

#### Scenario: Lossy kinds disabled
- **WHEN** a part entry for `XRV1` has params `R` and `POS`
- **THEN** its badge picker offers `M` but shows `P` disabled, with a tooltip naming the params

#### Scenario: Mismatch highlighted
- **WHEN** on a study of `param_divider` a `.param` entry's name is `R1`, which the netlist lists as a component
- **THEN** the entry's badge and target are highlighted as a warning with the tooltip "R1 is a part in the netlist, not a .param", and changing the badge to `E` clears it

#### Scenario: Unknown name not highlighted
- **WHEN** a `.param` entry's name is `gain`, which the netlist does not list
- **THEN** the entry is not highlighted

### Requirement: Reordering parameter entries
Each entry's first line SHALL have a drag handle showing `drag_indicator`, with the tooltip "Drag to reorder" and the accessible name "Move entry <target>" ("Move entry" while the target is empty). The user SHALL be able to move an entry, with all its settings, to another position in `parameters`. Settings within an entry SHALL NOT be reorderable.

Pressing the pointer on a handle and moving it SHALL start a drag. While dragging:
- the dragged entry SHALL be dimmed;
- a horizontal bar across the grid SHALL show at the boundary between entries nearest the pointer (above the first entry, between two entries, or below the last entry, but never inside an entry or below the add row), where the entry will go.

No bar SHALL show at the two boundaries next to the dragged entry, since dropping there would not move it. Releasing over a shown bar SHALL move the entry there as an unsaved edit. Releasing elsewhere, or pressing Escape, SHALL cancel the drag without changing the study.

With focus on a handle, ArrowUp and ArrowDown SHALL move the entry one place up or down as an unsaved edit, keeping focus on its handle. At the first or last position they SHALL do nothing.

Moving an entry SHALL change only its position. Its contents, and the reset undo history, SHALL be unaffected.

#### Scenario: Drag an entry up
- **WHEN** a study's entries are `R1`, `C1`, `XRV1`, and the user drags `XRV1`'s handle to the bar above `R1` and releases
- **THEN** the entries are `XRV1`, `R1`, `C1`, with `XRV1`'s settings unchanged, and the config has unsaved edits

#### Scenario: Insertion bar while dragging
- **WHEN** the user drags `R1`'s handle over the boundary between `C1` and `XRV1`
- **THEN** a bar shows across the grid at that boundary and `R1` is dimmed; over the boundaries just above and below `R1`, no bar shows

#### Scenario: Cancel a drag
- **WHEN** the user drags an entry and presses Escape before releasing
- **THEN** the entries keep their order and the config has no new unsaved edit

#### Scenario: Keyboard move
- **WHEN** focus is on `C1`'s handle and the user presses ArrowUp
- **THEN** the entries are `C1`, `R1`, `XRV1`, and focus stays on `C1`'s handle

#### Scenario: Order saved
- **WHEN** the user moves `XRV1` above `R1` and saves
- **THEN** the study's `parameters` in the file list the `XRV1` entry before the `R1` entry
