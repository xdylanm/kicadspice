## ADDED Requirements

### Requirement: Model parameter editing
The study editor's Parameters section SHALL have a **+ Add model parameter** button next to **+ Add parameter**. Activating it SHALL add a model entry to the study's `parameters` as an unsaved edit. A model entry SHALL be saved as `{"model": <name>, "params": {...}}`, and component entries SHALL be unaffected. A model entry in the editor SHALL show:
- A model picker. When the netlist is available, it SHALL offer the netlist's model names, leaving out models chosen by the study's other model entries.
- A **+ param** control that adds a parameter row, and parameter rows that can be renamed, set and removed as in component entries.
- In each parameter row, a name picker. When the netlist is available, it SHALL offer the parameter names of the entry's model (matched case-insensitively), leaving out names already set on the entry.
- A Remove control that removes the entry.

The model picker and the name pickers SHALL accept any text, and SHALL offer no suggestions while the netlist is unavailable. A model entry SHALL NOT show `value`, DC or AC inputs. A model entry loaded from a config SHALL be shown as a model entry, and saving SHALL keep its `model` and `params` as they are.

#### Scenario: Add a model parameter
- **WHEN** the user clicks **+ Add model parameter** on a study of `attenuverters`, picks `__RV1`, adds a parameter, picks `position`, enters `0.2` and saves
- **THEN** the study's `parameters` in the file contains `{"model": "__RV1", "params": {"position": "0.2"}}`, and `kicadspice run` accepts the config

#### Scenario: Model and parameter suggestions
- **WHEN** a study of `attenuverters` already has a model entry for `__RV2`, and the user opens the picker of another model entry, chooses `__RV1`, sets `position` on it, and opens the name picker of a new parameter row
- **THEN** the model picker offers `__RV1` and `__RV3` but not `__RV2`, and the name picker offers `r` but not `position`

#### Scenario: Any parameter name accepted
- **WHEN** the user types `tc1`, which `__RV1`'s card does not list, as a parameter name on a model entry and saves
- **THEN** the saved entry's `params` contains `tc1`

#### Scenario: No value or source inputs on a model entry
- **WHEN** a study has a model entry
- **THEN** that entry shows no `value`, DC or AC inputs

#### Scenario: Loaded model entry kept
- **WHEN** a config whose study has `{"model": "__RV1", "params": {"position": "0.2"}}` is loaded, another field is edited, and the config is saved
- **THEN** the saved study still contains that entry unchanged

## MODIFIED Requirements

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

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
