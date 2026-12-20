## ADDED Requirements

### Requirement: Create a config
The server SHALL provide `create_config(project?)`, which creates the project's config as `POST /api/projects` does. Because a config must hold at least one study, the new config SHALL hold the server's starter `op` study, and the answer SHALL say the config was created and list every study it holds with its id, name and type. When the project already has a config, the tool SHALL change nothing and SHALL succeed, saying the config already existed and listing its studies.

#### Scenario: Create a config
- **WHEN** the agent calls `create_config` for a project without a config
- **THEN** the config file is created, and the answer says `created: true` and lists one study with id `op`, name `Operating point` and type `op`

#### Scenario: Config already exists
- **WHEN** the agent calls `create_config` for a project whose config has studies `op` and `bode`
- **THEN** the file is unchanged, and the answer says `created: false` and lists `op` and `bode`

## MODIFIED Requirements

### Requirement: Study-level config writes
The server SHALL change a project's config only through these tools, and SHALL NOT offer a tool that writes a whole config:
- `upsert_study(study, project?)`: `study` is one study object with a string `id`. It SHALL replace the study with that `id`, keeping its position, or append it when no study has that `id`. When the project has no config yet, it SHALL first create one as `POST /api/projects` does, and SHALL then remove the starter study that creation added, unless it was changed before the save, so the config holds only the requested study. Its answer SHALL then say the config was created and list the ids of every study the saved config holds. When the save is refused after the config was created, the error SHALL say that the config was created and list the studies it holds.
- `delete_study(study_id, project?)`: removes the study with that `id`. An unknown `id` SHALL fail with a message listing the config's study ids.
- `set_simulator(simulator, project?)`: replaces the config's `simulator` object; `null` or an empty object removes it.

Each write SHALL change only its own study (or the `simulator` object) and keep the rest of the config as it is on disk at the time of the write. It SHALL be saved through `PUT /api/projects/config` with the version just read, so the server validates it with the CLI's rules before writing. When the file changed between the read and the save, the write SHALL be applied again to the current file, up to three attempts in all, and then fail saying the file kept changing. A config the server refuses as invalid SHALL fail the tool with the server's validation message, which names the study and the field, and the file SHALL be left unchanged.

The answer SHALL say what was done (study added, replaced or deleted, or simulator settings set or removed).

#### Scenario: Add a study
- **WHEN** the agent calls `upsert_study` with `{"id": "bode", "name": "Bode", "type": "ac", "probes": {"voltage": ["/out"], "current": []}, "analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}}` on a config without a `bode` study
- **THEN** the config file gains the study after the existing ones, and the answer says the study was added

#### Scenario: Add a study to a project without a config
- **WHEN** the agent calls `upsert_study` with a `bode` study for a project that has no config
- **THEN** the config is created holding only `bode`, and the answer says `created_config: true` and lists the studies `["bode"]`

#### Scenario: Refused study on a new config
- **WHEN** the agent calls `upsert_study` with an invalid study for a project that has no config
- **THEN** the tool fails with the server's validation message and says the config was created holding the study `op`

#### Scenario: Replace a study in place
- **WHEN** the config has studies `op`, `step` and `bode` and the agent calls `upsert_study` with a changed `step`
- **THEN** the file holds `op`, the new `step` and `bode`, in that order

#### Scenario: Invalid study names the field
- **WHEN** the agent calls `upsert_study` with a `tran` study that has no `analysis.tstop`
- **THEN** the tool fails with a message naming the study and `analysis.tstop`, and the file is unchanged

#### Scenario: File changed during the write
- **WHEN** the user saves the config from the UI between the tool's read and its save
- **THEN** the tool applies its change to the newly saved file and succeeds, and the user's saved edits are kept

#### Scenario: Delete an unknown study
- **WHEN** the agent calls `delete_study` with `study_id` `nope` on a config with studies `op` and `bode`
- **THEN** the tool fails and the message lists `op` and `bode`

#### Scenario: Set simulator settings
- **WHEN** the agent calls `set_simulator` with `{"compatibility": "lt"}`
- **THEN** the config's `simulator` becomes that object and every study is unchanged

### Requirement: Measure a run
`measure(run_id, probe, kind?, point?, times?, gate?, frequencies?, scale?, magnitude?)` SHALL measure a finished `tran` or `ac` run as `POST /api/runs/{run_id}/measure` does: for a `tran` run, values at up to 16 `times` and, with `gate` `{t0, t1}`, the gate's min, max, peak-to-peak, mean and rms; for an `ac` run, magnitude and phase at up to 16 `frequencies`. For a sweep, `point` SHALL select the point to measure, and SHALL be required. The answer SHALL give the unit of each value. Nothing is written.

For an `ac` run, `scale` SHALL select how values are interpolated between the run's frequency points: `log` (linearly in log10 of the frequency, the default) or `lin` (linearly in the frequency). `magnitude` SHALL select the magnitude's form: `abs` (the default, in `V` or `A`) or `db` (20·log10 of the magnitude, in `dBV` or `dBA`; a zero magnitude is given as `null`). The phase SHALL be in degrees either way. The tool description SHALL list these values, and a value outside them SHALL fail with a message listing the valid ones. `magnitude` on a `tran` run SHALL fail saying it applies only to `ac` runs.

A request the server refuses (a time field on an `ac` run, an unknown probe, too many times) SHALL fail the tool with the server's message. When the study has been run again since, so the run is no longer held, the tool SHALL fail saying the result was replaced by a newer run of the study.

#### Scenario: Measure a transient run
- **WHEN** the agent calls `measure` on a finished `tran` run with `probe` `/out`, `times` `[1e-3]` and `gate` `{"t0": 0, "t1": 2e-3}`
- **THEN** the answer gives the value at 1 ms and the gate statistics, in volts

#### Scenario: Measure an ac run in dB
- **WHEN** the agent calls `measure` on a finished `ac` run of an RC low-pass with `probe` `/out`, `frequencies` at its corner frequency and `magnitude` `db`
- **THEN** the answer gives a magnitude of about -3 in `dBV` and the phase in degrees

#### Scenario: Unknown scale
- **WHEN** the agent calls `measure` on an `ac` run with `scale` `db`
- **THEN** the tool fails with a message listing `log` and `lin`, and mentioning `magnitude` for dB

#### Scenario: Run replaced
- **WHEN** the user re-runs the study in the UI and the agent then calls `measure` with the earlier `run_id`
- **THEN** the tool fails saying the result was replaced by a newer run of the study
