## MODIFIED Requirements

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with an identifier of the file's modification state. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis`, `sources` and `sweep`). When the loaded config has a study whose `probes` is in the older list form, the server SHALL return that study's `probes` as `{"voltage": <the list>, "current": []}`. The UI SHALL NOT mark that as an unsaved edit, and the file SHALL NOT be rewritten until the user next saves, which then writes every study's `probes` in the object form. A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's modification state differs from the identifier supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Round-trip preserves a sweep
- **WHEN** a config whose study has a `sweep` is loaded, that study's parameters are edited in the UI, and the config is saved
- **THEN** the written file has the study's `sweep` exactly as it was

#### Scenario: Invalid sweep is not written
- **WHEN** a save supplies a study whose `sweep` axis has `"step": 0`
- **THEN** the save is rejected with the sweep validation message and the file on disk is unchanged

#### Scenario: Old probes list migrated on save
- **WHEN** a config whose studies have `"probes": ["/Vout"]` is loaded, the file is not changed by loading, and the user renames a study and saves
- **THEN** the written file has `"probes": {"voltage": ["/Vout"], "current": []}` for each such study, and `kicadspice run` accepts it

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

### Requirement: Run studies
The UI SHALL let the user run one selected study, all selected studies, or all runnable (`op`, `tran` and `ac`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one request per study, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes. Each run SHALL use the same execution as `kicadspice run --study <id>` (without `--sweep`), except that a `tran` or `ac` run SHALL write no CSV files and SHALL return a run summary instead (see "Tran run resource" and "AC run resource"), and SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running. The server SHALL reject a request to run a study whose type is not `op`, `tran` or `ac`. A study that has a `sweep` SHALL run once with its `parameters`, as it does from the command line without `--sweep`. Its run response SHALL carry a `notice` saying that the UI does not run sweeps yet and that `kicadspice run --sweep` does, and the UI SHALL show that notice with the study's result.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with an `op` study that fails and a `tran` study that succeeds
- **THEN** both are attempted, the failed study shows `error` with its message, and the `tran` study shows `ok` and its waveforms

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a study whose type is not `op`, `tran` or `ac`
- **THEN** the server rejects it with an error that names the unsupported type

#### Scenario: Sweep study runs its nominal configuration
- **WHEN** the user runs an `op` study that has a `sweep`
- **THEN** the study runs once with its `parameters`, shows `ok` with its probe values, and shows a notice that the UI does not run sweeps yet and that `kicadspice run --sweep` does
