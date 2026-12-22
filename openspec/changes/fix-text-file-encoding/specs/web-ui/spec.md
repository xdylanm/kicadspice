## ADDED Requirements

### Requirement: Saved config file encoding
A config written by the server (a save, or a new project config) SHALL be encoded as UTF-8 and SHALL use LF (`\n`) line endings on every platform, so that the same config saved on Windows and on Linux has the same bytes. A config loaded by the server SHALL be read as described in "Configuration file encoding" in the `cli-node-voltage` capability.

#### Scenario: Save on Windows
- **WHEN** a config is saved through the UI on Windows
- **THEN** the written file contains no `\r\n` and decodes as UTF-8

#### Scenario: Load a config with a byte order mark
- **WHEN** a project's config begins with a UTF-8 byte order mark
- **THEN** the server loads it as it would the same config without the mark
