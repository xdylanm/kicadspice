## ADDED Requirements

### Requirement: Transient analysis editing
For a study of type `tran`, the config panel SHALL show an **Analysis** section with inputs for `tstep`, `tstop` and `tstart` and a checkbox for `uic`. The `tstep`, `tstop` and `tstart` inputs SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `1u` are valid). A value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered. Clearing `tstart` SHALL remove that key; clearing `tstep` or `tstop` SHALL leave the key absent, so the save is rejected by validation with its message. Checking `uic` SHALL save `"uic": true`; unchecking it SHALL save `"uic": false` when the key was present and SHALL NOT add the key otherwise. Fields of `analysis` that the UI does not edit SHALL be preserved on save. The Analysis section SHALL NOT be shown for other study types.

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
- **THEN** no Analysis section is shown


### Requirement: Op and tran study editing
The UI SHALL let the user add, edit and delete studies of type `op` or `tran`, setting each study's `id`, `name`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC"). When adding a study the user SHALL choose its type, `op` or `tran`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable. Probes SHALL be chosen from the netlist's nets when available, and any text SHALL also be accepted. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values. Only `op` studies SHALL be runnable from the UI: a `tran` study's list entry SHALL show its type badge in place of a run control, and it SHALL NOT be selectable for **Run selected** or included in **Run all**. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op` with id `dc2`, a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op`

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

#### Scenario: Tran study is editable but not runnable
- **WHEN** the config contains a `tran` study and the user selects it
- **THEN** its id, name, probes, parameters, sources and analysis can be edited, its list entry shows a `tran` badge with no run control and a disabled checkbox, and **Run all** does not run it

#### Scenario: Other study types are read-only
- **WHEN** a loaded config contains a study of a type other than `op` or `tran`
- **THEN** the study is listed with its type and cannot be edited or run in the UI

#### Scenario: Panel has no study actions
- **WHEN** a study is selected for editing
- **THEN** the configuration panel shows no "Study" group and no Run or Delete button

#### Scenario: Delete confirmed from the list
- **WHEN** the user clicks the delete button on a study's list entry and confirms
- **THEN** the study is removed from the list and the UI shows unsaved edits

#### Scenario: Delete declined
- **WHEN** the user clicks the delete button on a study's list entry and cancels the confirmation
- **THEN** the study remains in the list and nothing changes

#### Scenario: Delete does not select or run
- **WHEN** the user clicks the delete button or the run arrow on a list entry other than the selected one
- **THEN** the click performs only that action and does not change the selected study

## MODIFIED Requirements

### Requirement: Test harness sources editing
For a study of type `op` or `tran`, the UI SHALL let the user add, edit and remove entries of the study's `sources`, each with a non-empty `name`, a positive net, a negative net (new entries default to `GND`) and a `DC` value. Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted. The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved. Removing every source SHALL remove the study's `sources` key. A source entry carrying a `stimulus` SHALL show a read-only badge naming its type; its `stimulus` SHALL be preserved on save and the UI SHALL NOT offer to edit it. Fields of a source that the UI does not edit SHALL be preserved on save. Studies of other types SHALL continue to display their sources, if any, read-only.

#### Scenario: Add rails to an op study
- **WHEN** the user adds three sources named `p12`, `n12` and `p5` to an `op` study, with positive nets `/VBUS_+12`, `/VBUS_-12` and `+5V`, negative net `GND` and `DC` `12`, `-12` and `5`, and saves
- **THEN** the study's `sources` in the file contains three `V` entries with those names, `nets` and `DC` values, and `kicadspice run` accepts the config

#### Scenario: SPICE value accepted
- **WHEN** the user enters `450m` as a source's DC and saves
- **THEN** the file contains `"DC": "450m"` and the save is not rejected by the UI

#### Scenario: Numeric DC untouched
- **WHEN** a loaded config has a source with `"DC": 12` and the user edits only its name
- **THEN** the saved source still has `"DC": 12` as a number

#### Scenario: Stimulus preserved and read-only
- **WHEN** a source with a `SIN` stimulus is loaded into an `op` or `tran` study and the user changes its DC and saves
- **THEN** the row shows a `SIN` badge with no stimulus inputs, and the saved source retains the original `stimulus` unchanged

#### Scenario: Removing the last source
- **WHEN** the user removes the only source of an `op` or `tran` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Edit sources of a tran study
- **WHEN** the user adds a source with DC `5` to a `tran` study that already has a `SIN` source, and saves
- **THEN** the study's `sources` in the file contains both, with the `SIN` stimulus unchanged

#### Scenario: Other study types read-only
- **WHEN** a study of a type other than `op` or `tran` with sources is selected
- **THEN** its sources are shown without edit, add, remove or copy controls

### Requirement: Copy sources between studies
The UI SHALL offer a "Copy sources from…" action on an `op` or `tran` study, listing the other studies that have at least one source. Choosing one SHALL merge copies of its sources into the current study as an unsaved edit: sources whose names are not already in the current study SHALL be appended, copied by value (including any `stimulus`), with no link to the source study afterwards. When one or more copied names clash with names already in the current study (compared exactly), the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing source, do not copy the clashing one), **Overwrite** (replace the existing source in place with the copy) or **Keep both** (append the copy under the name with the suffix `_copy1`, or the lowest `_copyN` not already in use in the current study). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has sources.

#### Scenario: Copy into an empty study
- **WHEN** study `a` has three sources, study `b` has none, and the user copies from `a` into `b`
- **THEN** `b` lists the same three sources and the UI shows unsaved edits; editing them does not change `a`

#### Scenario: Copy rails from an op study into a tran study
- **WHEN** an `op` study has rail sources and the user copies them into a `tran` study
- **THEN** the `tran` study lists copies of those sources after its own, as an unsaved edit

#### Scenario: Merge without clashes
- **WHEN** the current study has source `x` and the user copies from a study with sources `p12` and `p5`
- **THEN** the current study has `x`, `p12` and `p5` and no choice is asked

#### Scenario: Clash skipped
- **WHEN** both studies have a source `p12` with different DC values and the user chooses Skip
- **THEN** the current study keeps its own `p12` and receives the other copied sources

#### Scenario: Clash overwritten
- **WHEN** both studies have a source `p12` with different DC values and the user chooses Overwrite
- **THEN** the current study's `p12` takes the copied nets and DC, at its original position

#### Scenario: Clash kept both
- **WHEN** both studies have a source `p12` and the user chooses Keep both
- **THEN** the current study has its own `p12` and a copied `p12_copy1`; copying again and choosing Keep both adds `p12_copy2`

#### Scenario: Cancel
- **WHEN** the user cancels the clash choice
- **THEN** the current study is unchanged

## REMOVED Requirements

### Requirement: Study editing
**Reason**: Replaced by "Op and tran study editing", which extends editing from `op` to `tran` studies. The old requirement's "Non-op study is read-only" scenario no longer holds once `tran` studies are editable, and a modified requirement cannot drop a scenario.
**Migration**: None for users. Every other behaviour and scenario of "Study editing" carries over unchanged into "Op and tran study editing".
