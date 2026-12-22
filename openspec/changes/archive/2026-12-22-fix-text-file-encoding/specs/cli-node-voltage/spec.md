## ADDED Requirements

### Requirement: Configuration file encoding
The command SHALL read a configuration file as UTF-8 on every platform, whatever the system's code page, and SHALL accept a configuration that begins with a UTF-8 byte order mark, ignoring the mark. A configuration file that is not valid UTF-8 SHALL be a config-level validation failure: the command SHALL fail before running any study, exit with a nonzero status and report on standard error that the file is not UTF-8 text.

#### Scenario: Non-ASCII study name
- **WHEN** a configuration saved as UTF-8 has a study named `Sum µ Ω`
- **THEN** the study is reported with the name `Sum µ Ω` on every platform

#### Scenario: Configuration with a byte order mark
- **WHEN** a configuration file begins with the UTF-8 byte order mark `EF BB BF` followed by valid JSON
- **THEN** the configuration is accepted exactly as it would be without the mark

#### Scenario: Configuration that is not UTF-8
- **WHEN** a configuration file contains the byte `0xB5` on its own (a `µ` saved in a Windows code page)
- **THEN** the command fails before running any study and reports on standard error that the config file is not UTF-8 text
