## Purpose

The study configuration's format version, the `$schema` reference, the rejection of unknown keys with a suggestion, and the published JSON Schema (printed by `spiceanalyst schema`) that editors and other tools check configs against, kept in step with spiceanalyst's own validation.

## Requirements

### Requirement: Config format version
A config MAY carry a top-level `format_version`. The format this capability describes SHALL be format `1`, and spiceanalyst SHALL support exactly that format. A config without `format_version` SHALL be read as format 1. Every place spiceanalyst reads a config (`spiceanalyst run`, the server's load and save, and through the server the MCP tools) SHALL refuse a config:
- whose `format_version` is a whole number greater than the newest format spiceanalyst supports, with a message that names the file's format and the newest supported one and says to update spiceanalyst;
- whose `format_version` is not a whole number of at least 1 (a string, a fraction, `true`, `0` or a negative number), with a message naming the field and its value.

The `format_version` check SHALL come before every other check of the config, so that a config of a newer format, which may use keys this spiceanalyst does not know, gets the message to update spiceanalyst and not an unknown-key message.

A refused config SHALL fail before any study runs, as the other config-level validation failures do (see the `cli-node-voltage` capability's "Config-level validation failures").

#### Scenario: Config without a format version
- **WHEN** `spiceanalyst run` is given a valid config with no `format_version`
- **THEN** it runs as it did before this change

#### Scenario: Config of the current format
- **WHEN** `spiceanalyst run` is given a valid config with `"format_version": 1`
- **THEN** it runs

#### Scenario: Config of a newer format
- **WHEN** `spiceanalyst run` is given a config with `"format_version": 2`
- **THEN** it exits with a nonzero status before running any study, and the message names format 2, says this spiceanalyst supports format 1, and says to update spiceanalyst

#### Scenario: Newer format with a newer key
- **WHEN** a config has `"format_version": 2` and a study key this spiceanalyst does not know
- **THEN** it is refused with the message to update spiceanalyst, not an unknown-key message

#### Scenario: Invalid format version
- **WHEN** a config has `"format_version": "1"`
- **THEN** it is refused with a message naming `format_version` and the value `"1"`

#### Scenario: Newer format in the web UI
- **WHEN** the UI loads a project whose config has `"format_version": 2`
- **THEN** the load fails with the same message, and the file is unchanged

### Requirement: Schema reference in a config
A config MAY carry a top-level `$schema` whose value is a string. spiceanalyst SHALL accept it and SHALL NOT use it otherwise. A `$schema` that is not a string SHALL be refused with a message naming the field.

#### Scenario: Config with a schema reference
- **WHEN** `spiceanalyst run` is given a valid config whose `$schema` is the URL of spiceanalyst's format 1 schema
- **THEN** it runs as it would without the `$schema`

#### Scenario: Schema reference that is not a string
- **WHEN** a config has `"$schema": 1`
- **THEN** it is refused with a message naming `$schema`

### Requirement: Unknown config keys are rejected
spiceanalyst SHALL refuse a config that has a key it does not know, wherever the key is, so that a misspelled key is never silently ignored. The known keys SHALL be:
- top level: `$schema`, `format_version`, `project`, `description`, `simulator`, `studies`;
- a study: `id`, `name`, `type`, `description`, `sheet`, `probes`, `analysis`, `parameters`, `sources`, `sweep`;
- a `tran` study's `analysis`: `tstep`, `tstop`, `tstart`, `uic`;
- an `ac` study's `analysis`: `variation`, `points`, `fstart`, `fstop`;
- `parameters` entries, `sources` entries and `sweep`: the keys spiceanalyst already reads there (for a part entry, `ref`, `value`, `params`, and `dc` and `ac` in any case);
- `simulator`, `probes` and an `ac` object: as already specified in the `simulator-settings`, `current-probing` and `study-test-harness` capabilities.

The message SHALL name the study (by its `name`, for a key inside a study), the place of the key (for example `analysis`), and the key. When a known key at that place is close in spelling to the unknown one, the message SHALL suggest it ("did you mean 'analysis'?"); otherwise it SHALL list the known keys at that place. `description` SHALL stay accepted at the top level and on a study whatever its value. An `op` study takes no `analysis`: one that has an `analysis` SHALL be refused with a message naming the study and saying an `op` study has no analysis.

#### Scenario: Misspelled study key
- **WHEN** a `tran` study named "Step" has `"analysys"` and `"analysis"`
- **THEN** the config is refused with a message naming study "Step" and the key `analysys` and suggesting `analysis`

#### Scenario: Misspelled top-level key
- **WHEN** a config has `"study": [...]` and no `studies`
- **THEN** the config is refused, and the message names `study` and suggests `studies`

#### Scenario: Unknown key with no close match
- **WHEN** a study has a key `"plots"`
- **THEN** the config is refused, and the message names `plots` and lists the keys a study accepts

#### Scenario: Unknown analysis key
- **WHEN** an `ac` study has an `analysis` with `"fstep"`
- **THEN** the config is refused, and the message names the study, `analysis` and `fstep`

#### Scenario: Analysis on an op study
- **WHEN** an `op` study named "Bias" has `"analysis": {"tstep": "1u", "tstop": "1m"}`
- **THEN** the config is refused with a message naming study "Bias" and saying an `op` study has no analysis

#### Scenario: Descriptions accepted
- **WHEN** a config has a top-level `description` and a study with a `description`
- **THEN** both are accepted

#### Scenario: Every config in the repository is accepted
- **WHEN** each config in the repository's tests and examples is validated
- **THEN** none is refused for an unknown key

### Requirement: Published config schema
spiceanalyst SHALL ship a JSON Schema (draft 2020-12) for config format 1 in the installed package, as `config-v1.schema.json`. Its `$id` SHALL be the file's URL on the repository's `main` branch, and a config created by spiceanalyst SHALL use that URL as its `$schema`. A later format SHALL get its own schema file, so the format 1 file only ever describes format 1. The command `spiceanalyst schema` SHALL print the schema to standard output as JSON and exit with status 0.

The schema SHALL describe the structure spiceanalyst validates: required fields, the types of values, the known keys at every level (rejecting others), the study types `op`, `tran` and `ac`, the fields an `analysis` needs for each type, the AC variations, and `format_version` as a whole number of at least 1 and at most 1. Checks that need spiceanalyst (whether a SPICE value is one value, frequency order, sweep point rules, unique study ids, and anything about the netlist) SHALL NOT be required of the schema. The schema SHALL accept every config spiceanalyst accepts.

#### Scenario: Print the schema
- **WHEN** the user runs `spiceanalyst schema`
- **THEN** standard output is the schema as JSON, which is a valid draft 2020-12 schema, and the exit status is 0

#### Scenario: Schema accepts what spiceanalyst accepts
- **WHEN** each config in the repository's tests and examples that spiceanalyst accepts is checked against the schema
- **THEN** the schema accepts it

#### Scenario: Schema rejects structural errors
- **WHEN** configs with a structural error (a missing `project`, a study without `id`, an unknown study `type`, an unknown key, a `tran` study without `analysis.tstop`, an `ac` variation of `"log"`, `"format_version": 2`) are checked against the schema
- **THEN** the schema rejects each, and spiceanalyst rejects each too

#### Scenario: Schema in the wheel
- **WHEN** the wheel is built
- **THEN** it contains `config-v1.schema.json`, and `spiceanalyst schema` run from a fresh install prints it

### Requirement: Schema kept in step with validation
A test SHALL fail when the schema and spiceanalyst's validation disagree about the keys known at each level, or when a config that spiceanalyst accepts is rejected by the schema, or when a config in the test's table of structural errors is accepted by either.

#### Scenario: A key added to validation only
- **WHEN** a developer adds a known study key to spiceanalyst's validation without adding it to the schema
- **THEN** the test fails and names the key
