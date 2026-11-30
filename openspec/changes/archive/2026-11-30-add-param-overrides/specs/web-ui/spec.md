## ADDED Requirements

### Requirement: .param entry editing
The study editor's Parameters section SHALL have a **+ Add .param** button next to **+ Add parameter** and **+ Add model parameter**. Activating it SHALL add a `.param` entry to the study's `parameters` as an unsaved edit. A `.param` entry SHALL be saved as `{"param": <name>, "value": <value>}`, and component and model entries SHALL be unaffected. A `.param` entry in the editor SHALL show:
- A name picker. When the netlist is available, it SHALL offer the netlist's top-level `.param` names, leaving out names chosen by the study's other `.param` entries (matched case-insensitively). It SHALL accept any text, so a study can add a variable the netlist does not define, and SHALL offer no suggestions while the netlist is unavailable.
- A value input.
- A Remove control that removes the entry.

A `.param` entry SHALL NOT show `params`, DC or AC inputs. A `.param` entry loaded from a config SHALL be shown as a `.param` entry, and saving SHALL keep its `param` and `value` as they are.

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
- **WHEN** the user clicks **+ Add .param** on a study of `param_divider`, picks `n`, changes the filled-in value `2` to `3` and saves
- **THEN** the study's `parameters` in the file contains `{"param": "n", "value": "3"}`, and `kicadspice run` accepts the config

#### Scenario: Name suggestions
- **WHEN** a study of `param_divider` already has a `.param` entry for `n`, and the user opens the name picker of another `.param` entry
- **THEN** the picker offers `m` and `R_base` but not `n`

#### Scenario: New variable accepted
- **WHEN** the user types `k` (not defined in the netlist) as a `.param` entry's name, enters `3` and saves
- **THEN** the saved entry is `{"param": "k", "value": "3"}`

#### Scenario: Value filled from the netlist
- **WHEN** on a study of `param_divider` the user adds a `.param` entry and types `r_base` as its name, then leaves the input
- **THEN** the entry's value is `10k`

#### Scenario: Value not overwritten
- **WHEN** a `.param` entry has value `47k` and the user commits the name `R_base`
- **THEN** the entry's value stays `47k`

#### Scenario: Reset a .param entry
- **WHEN** a `.param` entry for `R_base` has value `47k` and the user clicks its reset button, then presses Ctrl+Z with focus outside any text input
- **THEN** the value becomes `10k` after the reset and `47k` again after the undo

#### Scenario: No .param suggestions or reset without netlist information
- **WHEN** the netlist is unavailable
- **THEN** a `.param` entry's name picker offers no suggestions, accepts typed text, and shows no reset button

#### Scenario: Loaded .param entry kept
- **WHEN** a config whose study has `{"param": "n", "value": "3"}` is loaded, another field is edited, and the config is saved
- **THEN** the saved study still contains that entry unchanged, and loading did not mark the config as having unsaved edits

## MODIFIED Requirements

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL reference the schematic by its file name as `project` and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, written as `"probes": {"voltage": [], "current": []}`, so the file passes the same validation as the CLI. When the project's netlist resolves and can be read, that study SHALL also have `parameters` holding one `{"param": <name>, "value": <value>}` entry per top-level `.param` definition the netlist information gives, in the same order, with the same spelling and value text. When the netlist has no top-level `.param`, is absent, or cannot be read, the study SHALL have no `parameters`, and creating the config SHALL still succeed. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written with `project` `b.kicad_sch` and a single `op` study, and `kicadspice run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

#### Scenario: Starter study gets the netlist's .param entries
- **WHEN** a user creates a project for the `param_divider` schematic and its config does not exist
- **THEN** the starter `op` study has `parameters` `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]`, and `kicadspice run` accepts the config

#### Scenario: Starter study without .param entries
- **WHEN** a user creates a project for a schematic whose netlist has no top-level `.param`, or has no netlist
- **THEN** the config is written with a starter `op` study that has no `parameters`

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. It SHALL also return the parameter values as written in the netlist: for each component that has named parameters on its element line (for example `XRV1 … POT_OJ R=100k POS=0.2`), those parameters, and for each model it lists, the parameters on its card, each as name to setting text in card order. A setting SHALL be returned exactly as written, without reinterpreting it (`100k` stays `100k`, `0.5u` stays `0.5u`), and a brace expression SHALL keep its braces (`{2*rr}`). A parameter written more than once on the same element or model SHALL be returned once, with its first spelling and its first setting. Components without named parameters SHALL be left out of the values. It SHALL also return the netlist's top-level `.param` definitions, each as name, spelled as written, to value text, in netlist order. The value SHALL be the one that takes effect (the last assignment when a name is assigned more than once, matched case-insensitively), returned as written by the same rule as parameter settings (a brace expression keeps its braces). `.param` definitions inside subcircuits or in included libraries SHALL be left out. A netlist without top-level `.param` definitions SHALL return none. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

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
