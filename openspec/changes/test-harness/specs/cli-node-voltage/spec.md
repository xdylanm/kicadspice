## ADDED Requirements

### Requirement: Study sources config validation
The command SHALL fail before running any study, exit with a nonzero status, and write an actionable diagnostic to standard error when a study's `sources` field is present but is not a list; an entry is not an object; an entry lacks a non-empty `name`, a `type` of `"V"`, or a `nets` list of exactly two names; an entry's `stimulus` has an unsupported `type` or lacks a required parameter for its type; or two sources in one study share a `name`.

#### Scenario: Malformed source entry
- **WHEN** a study's source has a `nets` list with one element
- **THEN** the command fails before running any study and identifies the study and source on standard error

#### Scenario: Unsupported stimulus type
- **WHEN** a source's `stimulus.type` is `"SAW"`
- **THEN** the command fails before running any study and identifies the unsupported stimulus type on standard error

#### Scenario: Missing stimulus parameter
- **WHEN** a `SIN` stimulus lacks `f`
- **THEN** the command fails before running any study and identifies the missing parameter on standard error
