## Purpose

Let users create or load a simulation project, edit its `op` studies, run them and read the probed values from a browser, served by a local `kicadspice` process.

## Requirements

### Requirement: Local web server
The CLI SHALL provide a `serve` subcommand taking a required `--root <dir>` and an optional `--port <n>`. It SHALL start a web server that serves the browser UI and its API, listening on the loopback interface (`127.0.0.1`) only. There SHALL be no option to bind another interface. The command SHALL fail with a diagnostic on standard error and a nonzero exit status when `--root` is not an existing directory.

#### Scenario: Server starts on loopback
- **WHEN** a user runs `kicadspice serve --root <dir>` with an existing directory
- **THEN** the UI is reachable at `http://127.0.0.1:<port>/` and the command reports that URL

#### Scenario: Missing root
- **WHEN** a user runs `kicadspice serve --root <dir>` and `<dir>` does not exist
- **THEN** the command exits with a nonzero status and names the directory on standard error

### Requirement: Root confinement
Every file the server reads or writes on behalf of the UI SHALL lie inside the `--root` directory. The server SHALL reject a request naming a path that resolves outside the root (including via `..` segments or symbolic links) without reading or writing anything.

#### Scenario: Path escapes the root
- **WHEN** a request names a project path such as `../other/x.kicad_sch`
- **THEN** the server rejects the request with an error and no file outside the root is read or written

### Requirement: Project listing
The server SHALL list every `.kicad_sch` file under the root as a project, giving its root-relative path and, for each, whether a sibling `<name>.json` config exists and whether a sibling `<name>.cir` netlist exists.

#### Scenario: Schematic with config and netlist
- **WHEN** the root contains `basic_R_divider/basic_R_divider.kicad_sch`, `.json` and `.cir`
- **THEN** the listing includes that project marked as having a config and a netlist

#### Scenario: Schematic without config
- **WHEN** a schematic has no sibling `.json`
- **THEN** the listing includes it marked as having no config, so the UI can offer to create one

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL reference the schematic by its file name as `project` and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, so the file passes the same validation as the CLI. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written with `project` `b.kicad_sch` and a single `op` study, and `kicadspice run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with an identifier of the file's modification state. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis` and `sources`). A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's modification state differs from the identifier supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names and component designators. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout` and the components `R1`, `R2` and `V1`

#### Scenario: Netlist missing
- **WHEN** the project's `.cir` does not exist
- **THEN** the response reports the netlist as unavailable and the UI falls back to free-text entry with a notice

### Requirement: Study editing
The UI SHALL let the user add, edit and delete studies of type `op`, setting each study's `id`, `name`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC"). Probes SHALL be chosen from the netlist's nets when available, and any text SHALL also be accepted. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a non-`op` study, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study with id `dc2`, a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op`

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

#### Scenario: Non-op study is read-only
- **WHEN** the config contains a `tran` study
- **THEN** the study is listed with its type, cannot be edited or run in the UI, and is unchanged by saving other edits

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

### Requirement: Run studies
The UI SHALL let the user run one selected study, all selected studies, or all runnable (`op`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one request per study, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes. Each run SHALL use the same execution as `kicadspice run --study <id>` and SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running. The server SHALL reject a request to run a study whose type is not `op`.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with two `op` studies, one of which fails
- **THEN** both are attempted, the successful study shows `ok` and its values, and the failed study shows `error` with its message

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a `tran` study
- **THEN** the server rejects it with an error that names the unsupported type

### Requirement: Results display
After a study runs, the UI SHALL show a results table for it with one row per probed net and its recorded value in volts; for a failed study it SHALL show the error message instead. Results SHALL remain visible while the user selects other studies, and are not persisted across page reloads.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the results table shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status and the error message in place of the table
