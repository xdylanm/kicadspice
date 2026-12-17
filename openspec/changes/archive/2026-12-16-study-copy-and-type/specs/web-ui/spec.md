## ADDED Requirements

### Requirement: Copy a study
Each study list entry SHALL have a copy button immediately before its delete button, showing the `content_copy` icon, with the tooltip and accessible name "Copy <study name>". Every study SHALL have one, whatever its type; a copy of a study the UI cannot edit is likewise read-only. The button SHALL stay enabled while studies are running or sweeping, including the copied study, since copying changes no result. Activating it SHALL NOT run the study and SHALL NOT need a confirmation.

Copying SHALL insert a new study directly after the original in the study list and select it. The new study SHALL be a deep copy of the original's config (its type, analysis, description, sheet, probes, parameters, sweep, sources and any fields the UI does not edit), so that editing either study afterwards SHALL NOT change the other, except that:
- it SHALL get a new `id`, generated as for an added study (see "Editing and running op and tran studies");
- its `name` SHALL be `<base> (copy)`, or, when a study already has that name, `<base> (copy N)` with the lowest whole number N from 2 up that no study's name uses. `<base>` SHALL be the original's name with a trailing ` (copy)` or ` (copy N)` removed, so that copying `X (copy)` gives `X (copy 2)` (or the next free number) and never `X (copy) (copy)`. A study with no name SHALL use `Untitled` as its base. Names SHALL be compared exactly as written.

The copy SHALL NOT take the original's result, run status, sweep progress or checked state: it SHALL show that it has not run and SHALL be unchecked. Its tab SHALL be added empty, as for a new study, and SHALL NOT copy the original's tiles or layout. Copying SHALL be an unsaved edit.

#### Scenario: Copy a study
- **WHEN** the list holds studies `A`, `B` and `C`, `B` is a `tran` study with probes, parameters, sources and a sweep, and the user activates "Copy B"
- **THEN** the list shows `A`, `B`, `B (copy)`, `C`, `B (copy)` is selected and has `B`'s type, analysis, probes, parameters, sources and sweep and a different id, and the UI shows unsaved edits

#### Scenario: Copy is independent
- **WHEN** the user copies study `B` and then adds a probe to `B (copy)`
- **THEN** `B`'s probes are unchanged

#### Scenario: Next free copy number
- **WHEN** studies `B` and `B (copy)` exist and the user copies `B`
- **THEN** the new study is named `B (copy 2)`, and copying `B` again gives `B (copy 3)`

#### Scenario: Lowest free number
- **WHEN** studies `B`, `B (copy)` and `B (copy 3)` exist and the user copies `B`
- **THEN** the new study is named `B (copy 2)`

#### Scenario: Copy of a copy
- **WHEN** studies `B` and `B (copy)` exist and the user copies `B (copy)`
- **THEN** the new study is named `B (copy 2)`

#### Scenario: Copy without an existing copy
- **WHEN** study `B (copy 4)` exists, no study is named `B (copy)`, and the user copies `B (copy 4)`
- **THEN** the new study is named `B (copy)`

#### Scenario: Results and tiles not copied
- **WHEN** study `B` has run, its tab holds waveform tiles and it is checked, and the user copies it
- **THEN** `B (copy)` shows that it has not run, is unchecked, and its tab is empty, while `B` keeps its result, tiles and checked state

#### Scenario: Copy while running
- **WHEN** study `B`'s sweep is running and the user activates "Copy B"
- **THEN** `B (copy)` is added and selected, and `B`'s sweep keeps running

#### Scenario: Saved copy runs
- **WHEN** the user copies an `op` study and saves
- **THEN** the config on disk holds both studies with different ids, and `kicadspice run` accepts it

### Requirement: Changing a study's analysis type
For a study of type `op`, `tran` or `ac`, the first row of the Analysis section SHALL be a **Type** select offering `op`, `tran` and `ac`, showing the study's type. The select SHALL be disabled while the study is running or its sweep is running.

**Analysis.** Choosing another type SHALL set the study's `type` to it and replace its `analysis`:
- with the analysis the study last had with that type during this session, when there is one;
- otherwise with the new type's defaults: for `tran` `{"tstep": "1u", "tstop": "1m"}`, for `ac` `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`, the same as a new study of that type;
- for `op`, the study SHALL have no `analysis` key.

Before replacing it, the UI SHALL remember the study's current analysis (as it is, unsaved edits included) under the study and the type it is leaving. This memory SHALL be kept in the page only, per study and per type, and SHALL be lost when the page is reloaded or another project is opened. Only the study's current type's analysis SHALL be saved to the config. The study's name, description, sheet, probes, parameters, sweep and sources SHALL NOT be changed by a type change (apart from removing probes the user chooses to delete, see "Invalid AC current probes after a type change"). A type change SHALL be an unsaved edit.

**Results and tiles.** When the study has a result (from a single run or a sweep, whether it succeeded or failed), choosing another type SHALL first ask the user to confirm, saying that the study's result will be cleared and its tiles removed. If the user cancels, the select SHALL show the study's type again and nothing SHALL change. If the user confirms, or when the study has no result, the UI SHALL clear the study's result and run status (it shows that it has not run) and remove every tile from the study's tab, leaving the tab in place and empty, so that the next run adds the tiles for the new type (see "Values tile", "Waveform tile" and "AC waveform tiles"). Tiles SHALL NOT be converted to the new type. Other studies' results and tiles SHALL NOT change.

Undoing a type change is not provided; the user can choose the previous type again.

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

### Requirement: Invalid AC current probes after a type change
When the user changes a study's type to `ac` (and the change goes ahead), the UI SHALL check the study's current probes against the netlist information for the study (see "Netlist introspection for pickers" and "Pickers follow the study's sheet"). A current probe SHALL be invalid for AC when it matches, case-insensitively, one of the netlist's current probe entries that is not a branch-current entry, and is not one of the study's harness sources written as `V<name>`. A probe that matches no entry SHALL NOT be reported, and when the netlist information is unavailable no check SHALL be made; such probes are still refused when the study runs (see the `cli-node-voltage` capability's AC current rule).

When at least one probe is invalid, the Analysis section SHALL show a warning banner below the Type row listing the invalid probes as `I(<entry>)`, saying that an AC study can probe only branch currents (a voltage source, a harness source, an inductor, or an E or H source), with two actions:
- **Delete invalid probes** SHALL remove exactly those entries from the study's current probes, as an unsaved edit, and close the banner.
- **Dismiss** SHALL close the banner and change nothing.

The check SHALL run only at the moment of the type change; editing probes afterwards SHALL NOT show or update the banner. The banner SHALL also close when the study's type is changed again, when another study is selected, or when another project is opened.

#### Scenario: Device currents reported
- **WHEN** a `tran` study of a netlist with `V1`, `R1` and `Q1` probes currents `V1`, `R1` and `Q1:c`, and the user changes it to `ac`
- **THEN** a banner lists `I(R1)` and `I(Q1:c)`, and not `I(V1)`

#### Scenario: Delete invalid probes
- **WHEN** the banner lists `I(R1)` and `I(Q1:c)` and the user activates **Delete invalid probes**
- **THEN** the study's current probes are `["V1"]`, the banner closes, and the UI shows unsaved edits

#### Scenario: Dismiss
- **WHEN** the banner is shown and the user activates **Dismiss**
- **THEN** the banner closes and the study's probes are unchanged

#### Scenario: Harness source is a branch
- **WHEN** a study with harness source `in` probes current `Vin` and the user changes it to `ac`
- **THEN** no banner is shown

#### Scenario: No banner without the netlist
- **WHEN** the study's netlist is unavailable and it probes current `R1`, and the user changes it to `ac`
- **THEN** no banner is shown, and running the study reports the AC current error naming `I(R1)`

#### Scenario: No banner for other types
- **WHEN** an `ac` study probing `V1` is changed to `tran`, or a study probing `R1` is changed to `op`
- **THEN** no banner is shown

### Requirement: AC source hint after a type change
When the user changes a study's type to `ac` (and the change goes ahead) and no source in the study has an AC magnitude, the Analysis section SHALL show a note saying that the study sets no AC value on any source, so unless a source in the schematic already has one the AC response will be zero, and that an AC value can be set on a test harness source or as a source part's `ac` setting. The UI cannot see AC values written in the schematic, so the note SHALL be worded as a reminder, not as an error. A source SHALL have an AC magnitude when it is a harness source whose `AC` (key matched in any case) holds a non-empty value, or a parameter entry whose `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive) and whose `ac` setting (key matched in any case) holds a non-empty magnitude, as text, as a number, or as the `mag` of an object (see "AC values on parts and sources"). The note SHALL NOT block saving or running. It SHALL go away when a source of the study gains an AC magnitude, when the study's type is changed again, when another study is selected, or when another project is opened. It SHALL NOT be shown for a study that was loaded or added as an `ac` study.

#### Scenario: Hint without AC sources
- **WHEN** a `tran` study whose harness source `in` has no `AC` and whose parameters set no `ac` is changed to `ac`
- **THEN** the Analysis section shows the note that the study sets no AC value on any source, and the study can be saved and run

#### Scenario: No hint with a harness AC
- **WHEN** a `tran` study whose harness source `in` has `"AC": "1"` is changed to `ac`
- **THEN** no note is shown

#### Scenario: No hint with a part AC
- **WHEN** a study with the parameter entry `{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}` is changed to `ac`
- **THEN** no note is shown

#### Scenario: Hint goes away
- **WHEN** the note is shown and the user enters AC `1` on a harness source
- **THEN** the note is no longer shown

## MODIFIED Requirements

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. It SHALL also return the branch-current entries: the current probe entries whose element is a branch, as the `cli-node-voltage` capability's AC current rule defines it (a voltage source, an inductor, or an E or H source), in the same order and spelling as the current probe entries, so that they are a subset of them. Harness sources are not in the netlist and SHALL NOT be listed; the UI SHALL treat a study's harness sources (as `V<name>`) as branch currents too. It SHALL also return the parameter values as written in the netlist: for each component that has named parameters on its element line (for example `XRV1 … POT_OJ R=100k POS=0.2`), those parameters, and for each model it lists, the parameters on its card, each as name to setting text in card order. A setting SHALL be returned exactly as written, without reinterpreting it (`100k` stays `100k`, `0.5u` stays `0.5u`), and a brace expression SHALL keep its braces (`{2*rr}`). A parameter written more than once on the same element or model SHALL be returned once, with its first spelling and its first setting. Components without named parameters SHALL be left out of the values. It SHALL also return the netlist's top-level `.param` definitions, each as name, spelled as written, to value text, in netlist order. The value SHALL be the one that takes effect (the last assignment when a name is assigned more than once, matched case-insensitively), returned as written by the same rule as parameter settings (a brace expression keeps its braces). `.param` definitions inside subcircuits or in included libraries SHALL be left out. A netlist without top-level `.param` definitions SHALL return none. It SHALL also return each component's value as written on its element line (the `10k` of `R1 a b 10k`, a brace expression keeping its braces), keyed by designator, for the components that have one; components without a value on their line (for example sources, diodes and subcircuit instances) SHALL be left out. The netlist SHALL be the project's `_spice` netlist; a netlist beside the schematic SHALL NOT be read. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request. When it is absent and an old netlist of the same name exists beside the schematic, the reason SHALL name that file and say netlists now live in `_spice/` (export again or move it), as the `netlist-export` capability's "Netlists from before the _spice folder" requires.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout`, the components `R1`, `R2` and `V1`, and the current probe entries `R1`, `R2` and `V1`

#### Scenario: Transistor terminals listed
- **WHEN** the UI requests the netlist information for a netlist containing bipolar transistor `Q1` and subcircuit instance `XU1`
- **THEN** the current probe entries include `Q1:c`, `Q1:b` and `Q1:e`, and no entry for `XU1`

#### Scenario: Branch currents listed
- **WHEN** the UI requests the netlist information for a netlist containing voltage source `V1`, inductor `L1`, resistor `R1`, capacitor `C1` and bipolar transistor `Q1`
- **THEN** the branch-current entries are `V1` and `L1`, and include no entry for `R1`, `C1`, `Q1:c`, `Q1:b` or `Q1:e`

#### Scenario: Divider branch currents
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the branch-current entries are `V1` only

#### Scenario: Netlist missing
- **WHEN** the project's `_spice/<name>.cir` does not exist
- **THEN** the response reports the netlist as unavailable and the UI falls back to free-text entry with a notice

#### Scenario: Netlist missing with an old netlist beside the schematic
- **WHEN** `_spice/basic_R_divider.cir` does not exist and `basic_R_divider.cir` exists beside the schematic
- **THEN** the response reports the netlist as unavailable, its reason names `basic_R_divider.cir` and the `_spice` folder, and the old file's nets are not offered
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
The UI SHALL let the user add, edit and delete studies of type `op`, `tran` or `ac`, setting each study's `name`, `description`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, edited as the settings `dc` and `ac`, the AC with an optional phase (see "AC values on parts and sources")). When adding a study the user SHALL choose its type, `op`, `tran` or `ac`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes, and a new `ac` study SHALL start with `"analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` and no probes. The type of an existing `op`, `tran` or `ac` study SHALL be editable from its Analysis section (see "Changing a study's analysis type"); a study can also be copied (see "Copy a study"). The config panel SHALL NOT show a separate Type field or type badge above the Name field.

A study's `id` SHALL NOT be shown or editable anywhere in the UI. A study added in the UI SHALL get an `id` of 8 characters, each drawn at random from `0`–`9` and `a`–`z` using the browser's cryptographic random source, and drawn again until it differs from every other study `id` in the loaded config. A loaded study's `id` SHALL be kept unchanged, whatever its form. The UI SHALL NOT require study names to be unique and SHALL NOT warn about repeated names.

The editor SHALL show the study's `description` above the probes, as text, not as an input:
- With a non-empty description, the text SHALL be shown in the same colour and contrast as other field values, followed by the hint "(click to edit)" in lower-contrast text.
- With no description (absent or empty), only the hint "Add a description..." SHALL be shown, in lower-contrast text.
- Clicking the text or hint SHALL replace it with a multi-line text area holding the description, focused. Enter SHALL insert a line break. Leaving the text area SHALL commit its content as the description (an unsaved edit when it changed). Escape SHALL discard the text area's changes. Either way the text is shown again.
- Line breaks in the description SHALL be shown as line breaks.
- A description committed as empty, or containing only whitespace, SHALL remove the `description` key from the study, and a committed description SHALL otherwise be saved as written.

The probes editor SHALL show two tables, **Voltage** and **Current** (see "Probe tables"). Voltage probes SHALL be chosen from the netlist's nets when available. Current probes SHALL be chosen from the netlist's current probe entries and the study's harness sources (as `V<name>`) when available. Both tables' cells SHALL also accept any text. A probe entered in a table SHALL be saved in that kind's list of `probes`. Parameter entries SHALL be edited in the parameter grid (see "Parameter grid"). A part entry's `ref` picker SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. On a part entry, the setting names `dc` and `ac` SHALL be suggested only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and `[value]` (the part's own `value`) only while it does not. A non-empty `value` already stored on a source entry SHALL still be shown as a setting line, highlighted as a warning, so it can be seen and removed; a `dc` or `ac` (key matched in any case) already stored on an entry whose ref is not a source SHALL likewise still be shown, highlighted as a warning, so no stored value is hidden; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. A `value`, `dc` or `ac` whose text is empty SHALL be omitted from the saved entry. The UI SHALL NOT validate `dc` or `ac` values.

Each study list entry SHALL show the study's name and a badge with its type, for every study, and SHALL NOT show its `id`. Studies of type `op`, `tran` and `ac` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. When such a study is selected, the config panel SHALL show only the note "Read-only: this is a <type> study; only op, tran and ac studies can be edited here.", with the study's type in place of `<type>`, and no Analysis section. Labels, tooltips and confirmation messages that name a study SHALL use its name, not its `id`. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge), and a copy button immediately before the delete button (see "Copy a study"). Activating the delete button SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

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

#### Scenario: Read-only note names the type
- **WHEN** a study of type `noise` is selected
- **THEN** the config panel shows "Read-only: this is a noise study; only op, tran and ac studies can be edited here." and no Analysis section

#### Scenario: No type field above the name
- **WHEN** a `tran` study is selected
- **THEN** the config panel shows no Type label or type badge above the Name field, and its type is shown in the Analysis section's Type select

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

### Requirement: Transient analysis editing
For a study of type `tran`, the config panel's **Analysis** section SHALL show, below its Type select (see "Changing a study's analysis type"), inputs for `tstep`, `tstop` and `tstart` and a checkbox for `uic`. The `tstep`, `tstop` and `tstart` inputs SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `1u` are valid). A value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered. Clearing `tstart` SHALL remove that key; clearing `tstep` or `tstop` SHALL leave the key absent, so the save is rejected by validation with its message. Checking `uic` SHALL save `"uic": true`; unchecking it SHALL save `"uic": false` when the key was present and SHALL NOT add the key otherwise. Fields of `analysis` that the UI does not edit SHALL be preserved on save. These transient fields SHALL NOT be shown for other study types (an `ac` study has its own fields, see "AC analysis editing", and an `op` study has none).

#### Scenario: Edit timing with SPICE values
- **WHEN** the user sets a `tran` study's `tstep` to `10u` and `tstop` to `5m` and saves
- **THEN** the study's `analysis` in the file contains `"tstep": "10u"` and `"tstop": "5m"`, and `kicadspice run` accepts the config

#### Scenario: Untouched numbers stay numbers
- **WHEN** a loaded `tran` study has `"analysis": {"tstep": 1e-6, "tstop": 0.02}` and the user edits only `tstop` to `10m`
- **THEN** the saved `analysis` has `tstep` as the number `1e-06` and `tstop` as `"10m"`

#### Scenario: Clearing tstart removes it
- **WHEN** a `tran` study has `"tstart": "1m"` and the user clears the input and saves
- **THEN** the saved `analysis` has no `tstart` key

#### Scenario: Clearing tstop is rejected on save
- **WHEN** the user clears a `tran` study's `tstop` input and saves
- **THEN** the save is rejected with the missing-`analysis.tstop` message and the file is unchanged

#### Scenario: UIC checkbox
- **WHEN** a `tran` study has no `uic` key and the user checks UIC and saves
- **THEN** the saved `analysis` contains `"uic": true`, and unchecking it and saving gives `"uic": false`

#### Scenario: Unknown analysis fields preserved
- **WHEN** a loaded `tran` study's `analysis` has an extra field the UI does not edit and the user changes `tstep`
- **THEN** the saved `analysis` still contains the extra field unchanged

#### Scenario: No analysis for op studies
- **WHEN** an `op` study is selected
- **THEN** the Analysis section shows its Type select and the operating-point note, and no `tstep`, `tstop`, `tstart` or UIC input

#### Scenario: No transient fields for ac studies
- **WHEN** an `ac` study is selected
- **THEN** no `tstep`, `tstop`, `tstart` or UIC input is shown

### Requirement: AC analysis editing
For a study of type `ac`, the config panel's **Analysis** section SHALL show, below its Type select (see "Changing a study's analysis type"), a choice of `variation` (**Decade** `dec`, **Octave** `oct`, **Linear** `lin`) and inputs for `points`, `fstart` and `fstop`. `fstart` and `fstop` SHALL accept any text, including SPICE values such as `1Meg`. `points` SHALL accept any text and SHALL be saved as a JSON integer when the text is a whole number, and as the text entered otherwise, so that validation rejects it with its message. The `points` input SHALL be labelled "points/dec" for `dec`, "points/oct" for `oct` and "points" for `lin`. A value the user did not edit SHALL be saved exactly as loaded. Clearing `points`, `fstart` or `fstop` SHALL leave the key absent, so the save is rejected by validation with its message. Fields of `analysis` that the UI does not edit SHALL be preserved on save. These AC fields SHALL NOT be shown for other study types.

#### Scenario: Edit the sweep
- **WHEN** the user sets an `ac` study's variation to Octave, `points` to `12`, `fstart` to `100` and `fstop` to `10Meg` and saves
- **THEN** the study's `analysis` in the file is `{"variation": "oct", "points": 12, "fstart": "100", "fstop": "10Meg"}`, and `kicadspice run` accepts the config

#### Scenario: Points label follows the variation
- **WHEN** an `ac` study's variation is changed from Decade to Linear
- **THEN** the `points` input's label changes from "points/dec" to "points"

#### Scenario: Invalid points rejected on save
- **WHEN** the user enters `2.5` for `points` and saves
- **THEN** the save is rejected with the `analysis.points` message and the file is unchanged

#### Scenario: Untouched numbers stay numbers
- **WHEN** a loaded `ac` study has `"fstart": 10` and the user edits only `fstop`
- **THEN** the saved `analysis` still has `fstart` as the number `10`

#### Scenario: No AC analysis for other types
- **WHEN** an `op` or `tran` study is selected
- **THEN** no variation, `points`, `fstart` or `fstop` input is shown

### Requirement: Config panel sections
For a study of type `op`, `tran` or `ac`, the config panel SHALL show the Name and Description fields first, followed by the Sheet field when it applies (see "Study sheet picker"). It SHALL then show these sections, each only when it applies, in this order: **Analysis** (every `op`, `tran` and `ac` study), **Probes**, **Parameters**, **Sweep** and **Test harness sources**.

Each section SHALL start with a title bar holding, from left to right:
- an expand/collapse toggle;
- the section title;
- a short summary of the section's contents, in muted text at the same size as the title;
- the section's actions, right-aligned.

The only section actions SHALL be the copy-from actions (see "Copy from menu"). A title bar SHALL NOT hold a control that adds an item. When the summary does not fit, it SHALL be cut short with an ellipsis, and its full text SHALL be its tooltip. The title and actions SHALL stay visible.

The summaries SHALL be:
- **Analysis**: the analysis line the run would use. For `op` that is `.op`. For `tran` that is `.tran <tstep> <tstop>`, followed by ` <tstart>` when `tstart` is set and ` uic` when `uic` is true, e.g. `.tran 1u 100m`. For `ac` it is `.ac <variation> <points> <fstart> <fstop>`, e.g. `.ac dec 20 10 1Meg`.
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
- **THEN** the panel shows the Analysis, Probes, Parameters, Sweep and Test harness sources sections in that order, and the Analysis title bar shows `.op`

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

### Requirement: Compact analysis inputs
The Analysis section's first row SHALL hold only the Type select, captioned "Type" (see "Changing a study's analysis type"). Below it, the inputs of the study's type SHALL be laid out in a single row, each with its caption above it, in this order:
- `tran`: `tstep`, `tstop`, `tstart`, then the UIC checkbox with its label beside it.
- `ac`: the variation choice captioned "sweep", the points input with its variation-dependent caption, `fstart`, `fstop`.
- `op`: no inputs; the note "The operating point uses the stimulus value at t = 0." is shown in their place.

When the panel is too narrow for one row, the inputs SHALL wrap onto further rows and SHALL keep their order and captions. Each input SHALL be sized for short SPICE values rather than stretched to the panel's width. The captions, placeholders, accessible names and saving behavior SHALL stay as specified in "Transient analysis editing" and "AC analysis editing".

#### Scenario: Tran inputs in one row
- **WHEN** a `tran` study is selected and the panel is at its default width
- **THEN** the Type select is on the first row, and `tstep`, `tstop`, `tstart` and UIC appear side by side in one row below it, each caption above its input

#### Scenario: AC inputs wrap when narrow
- **WHEN** an `ac` study is selected and the panel is narrowed to its minimum width
- **THEN** the sweep, points, `fstart` and `fstop` inputs wrap onto more rows in that order, each still captioned above

### Requirement: Restoring results on open
When the UI opens a project or loads its config, it SHALL request the project's latest results and show each one for its study as if the study had just run, for the studies that are in the loaded config:
- the study's status SHALL be set from the result;
- its values tile SHALL show its values, its error, or its sweep's points table and progress;
- its waveform tiles SHALL plot the run, or the sweep's selected point;
- a sweep that is still running SHALL be followed as one started from this page: its progress updates and its Cancel action works.

Restoring SHALL add a tile only where running would. It SHALL NOT change the layout the user has saved, apart from adding the tiles a run adds when the study's tab has none. A result for a study id that is not in the config SHALL be ignored, and so SHALL a result whose study, as it ran, has a different type from the study in the loaded config (it ran before the study's type was changed). When the request fails, the UI SHALL show the project without results and SHALL NOT report an error beyond the message area.

#### Scenario: Reload keeps a finished sweep
- **WHEN** study `s`'s 9-point sweep has finished and the user reloads the page and reopens the project
- **THEN** `s` shows `ok`, its values tile shows all nine points without a progress bar, and its downloads work

#### Scenario: Reload reattaches to a running sweep
- **WHEN** study `s`'s sweep is at point 3 of 9 and the user reloads the page and reopens the project
- **THEN** `s` shows running, its values tile shows `Point 3 of 9` or later and keeps updating, and "Cancel s" stops the sweep

#### Scenario: Reload keeps a tran run
- **WHEN** `tran` study `tr` has run and its tab has waveform tiles for `/in` and `/out`, and the user reloads the page and reopens the project
- **THEN** the tiles plot `/in` and `/out` from that run without running it again

#### Scenario: Deleted study ignored
- **WHEN** study `a` has run, its entry is removed from the config file outside the UI, and the user reopens the project
- **THEN** no tab or result for `a` is shown and the other studies' results are

#### Scenario: Result of another type ignored
- **WHEN** `tran` study `s` has run, the user changes its type to `ac` and saves, then reloads the page and reopens the project
- **THEN** `s` shows that it has not run, no tile is added to its tab, and the other studies' results are restored
