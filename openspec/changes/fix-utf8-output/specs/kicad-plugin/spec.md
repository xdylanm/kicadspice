## ADDED Requirements

### Requirement: Launcher output is read as UTF-8
The plugin SHALL decode the standard output and standard error of `kicadspice ui` as UTF-8, replacing any bytes that are not valid UTF-8 rather than failing.

#### Scenario: Launcher error naming a non-ANSI path
- **WHEN** `kicadspice ui` exits with a nonzero status and its error output names a folder `10μ`
- **THEN** the error dialog shows the folder name as `10μ`
