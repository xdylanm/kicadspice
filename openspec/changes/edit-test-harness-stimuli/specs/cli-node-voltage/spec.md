## MODIFIED Requirements

### Requirement: Study sources config validation
The command SHALL fail before running any study when a study's `sources` field is invalid. It SHALL exit with a nonzero status and write an actionable diagnostic to standard error. The field is invalid when any of the following holds:

- `sources` is present but is not a list.
- An entry is not an object.
- An entry lacks a non-empty `name`.
- An entry lacks a `type` of `"V"`.
- An entry lacks a `nets` list of exactly two names.
- Two sources in one study share a `name`.
- An entry's `stimulus` has an unsupported `type`.
- An entry's `stimulus` lacks a required parameter for its type.
- An entry's `stimulus` has a parameter its type does not define.
- A stimulus parameter value is neither a number nor a single SPICE value.
- An earlier optional parameter that has no default value is left unset while a later one is given.
- A `PWL` stimulus lacks a `points` list of at least one `[time, value]` pair.
- A `PWL` point coordinate is neither a number nor a single SPICE value.

#### Scenario: Malformed source entry
- **WHEN** a study's source has a `nets` list with one element
- **THEN** the command fails before running any study and identifies the study and source on standard error

#### Scenario: Unsupported stimulus type
- **WHEN** a source's `stimulus.type` is `"SAW"`
- **THEN** the command fails before running any study and identifies the unsupported stimulus type on standard error

#### Scenario: Missing stimulus parameter
- **WHEN** a `SIN` stimulus lacks `va`
- **THEN** the command fails before running any study and identifies the missing parameter on standard error

#### Scenario: Invalid stimulus parameter value
- **WHEN** a `PULSE` stimulus declares `v2` as `"5 AC 1"`
- **THEN** the command fails before running any study and identifies the source, the parameter `v2` and its value on standard error

#### Scenario: Malformed PWL points
- **WHEN** a `PWL` stimulus has `points` `[]`, or a point `[1]`
- **THEN** the command fails before running any study and identifies the source and its `points` on standard error
