## ADDED Requirements

### Requirement: Test harness sources editing
For a study of type `op`, the UI SHALL let the user add, edit and remove entries of the study's `sources`, each with a non-empty `name`, a positive net, a negative net (new entries default to `GND`) and a `DC` value. Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted. The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved. Removing every source SHALL remove the study's `sources` key. A source entry carrying a `stimulus` SHALL show a read-only badge naming its type; its `stimulus` SHALL be preserved on save and the UI SHALL NOT offer to edit it. Fields of a source that the UI does not edit SHALL be preserved on save. Studies of other types SHALL continue to display their sources, if any, read-only.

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
- **WHEN** a source with a `SIN` stimulus is loaded into an `op` study and the user changes its DC and saves
- **THEN** the row shows a `SIN` badge with no stimulus inputs, and the saved source retains the original `stimulus` unchanged

#### Scenario: Removing the last source
- **WHEN** the user removes the only source of an `op` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Other study types read-only
- **WHEN** a `tran` study with sources is selected
- **THEN** its sources are shown without edit, add, remove or copy controls

### Requirement: Copy sources between studies
The UI SHALL offer a "Copy sources from…" action on an `op` study, listing the other studies that have at least one source. Choosing one SHALL merge copies of its sources into the current study as an unsaved edit: sources whose names are not already in the current study SHALL be appended, copied by value (including any `stimulus`), with no link to the source study afterwards. When one or more copied names clash with names already in the current study (compared exactly), the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing source, do not copy the clashing one), **Overwrite** (replace the existing source in place with the copy) or **Keep both** (append the copy under the name with the suffix `_copy1`, or the lowest `_copyN` not already in use in the current study). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has sources.

#### Scenario: Copy into an empty study
- **WHEN** study `a` has three sources, study `b` has none, and the user copies from `a` into `b`
- **THEN** `b` lists the same three sources and the UI shows unsaved edits; editing them does not change `a`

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

### Requirement: Test harness source warnings
The UI SHALL highlight, with an explanatory tooltip and without blocking save or run, (a) a source net that is not among the netlist's net names, with `GND` and `0` exempt and the comparison case-insensitive, and (b) a source whose name prefixed with `V` equals a netlist component designator, compared case-insensitively. When the netlist is unavailable, neither warning SHALL be shown.

#### Scenario: Unknown net highlighted
- **WHEN** a source's positive net is `/NOPE`, which is not in the netlist
- **THEN** that net input is highlighted with a tooltip, and the config can still be saved

#### Scenario: Ground not flagged
- **WHEN** a source's negative net is `GND` or `0`
- **THEN** no warning is shown for it

#### Scenario: Name clash highlighted
- **WHEN** the netlist contains `V1` and a source is named `1`
- **THEN** the name input is highlighted with a tooltip stating that it clashes with `V1`

#### Scenario: No netlist, no warnings
- **WHEN** the project's netlist is unavailable
- **THEN** no source warnings are shown
