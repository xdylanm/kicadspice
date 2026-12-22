## Why

Configs are now written by hand, by the web UI, and by AI agents through MCP. Nothing in a config says which format it follows, and kicadspice silently ignores keys it doesn't know. So a typo such as `"analysys"` or `"sweeps"` is dropped without a word, and the study fails later or runs without the setting. There is also no published description of the format for editors or other tools to check a config against. #151 asks for a versioned schema to validate externally generated configs and give more instructive errors. Making the format versioned before the 0.1.0 release means every published config can be read by later releases.

## What Changes

- A config gains an optional top-level `format_version` (an integer; the format this change describes is `1`). A config without it is read as format 1, so every existing config keeps working. A config whose `format_version` is newer than kicadspice supports is refused with a message saying to update kicadspice. One that is not a positive whole number is refused as invalid.
- A config may carry a top-level `$schema` string. kicadspice accepts it and does not otherwise use it. Editors such as VS Code use it to check the config and offer completions.
- **BREAKING (for hand-made configs only)**: keys kicadspice does not know are rejected at every level of the config (top level, study, `analysis`, `parameters` entries, `sources` entries, `sweep`), instead of being ignored, and an `op` study may no longer carry an `analysis`. The message names the study and the key, and suggests the closest known key when there is one ("did you mean 'analysis'?"). Levels that already reject unknown keys (`simulator`, `probes`, the `ac` object) keep doing so. `description` stays accepted at the top level and on a study, whatever its value. No config in this repository carries an unknown key.
- kicadspice ships a JSON Schema (draft 2020-12) for format 1, `config-v1.schema.json`, inside the package. Its `$id` is the file's URL on GitHub's `main` branch. A new `kicadspice schema` command prints it.
- The schema checks structure: required fields, types, allowed keys, the study types and AC variations. Value checks that need kicadspice (whether a SPICE value parses, frequency order, sweep point rules, netlist lookups) stay in kicadspice only. A test keeps the schema and kicadspice's validation in step: every config kicadspice accepts, the schema accepts, and a table of structural errors is rejected by both.
- A config the server creates (the web UI's Create config, and MCP's `create_config` and `upsert_study` without a config) starts with `"$schema"` and `"format_version": 1`. A save writes `format_version` as the current format. A save keeps an existing `$schema`, updating it only when it is one of kicadspice's own schema URLs for another format, and does not add one to a config that has none.
- The usage guide's General structure section documents `format_version`, `$schema`, the unknown-key rule and `kicadspice schema`. The changelog lists the format version and schema.

## Non-goals

- Replacing kicadspice's hand-written validation with schema validation: its messages name the study and are more instructive than generic schema errors.
- Migrating configs between format versions. There is only format 1.
- Giving MCP tools the schema as their input schema (a possible follow-up for agents).

## Capabilities

### New Capabilities
- `config-schema`: the config format version, the accepted `$schema` key, rejection of unknown keys with a suggestion, the published JSON Schema and the `kicadspice schema` command, and how the schema is kept in step with validation.

### Modified Capabilities
- `web-ui`: "Create a project config" writes `$schema` and `format_version`; "Load and save a project config" writes `format_version` on save, keeps or updates `$schema`, and refuses to load a config of a newer format.

## Impact

- Code: `src/kicadspice/cli.py` (`load_config`, `validate_config`, a new `schema` subcommand), `harness.py` and `sweep.py` (unknown keys in sources and sweep), `web/projects.py` (create and save), a new `src/kicadspice/schemas/config-v1.schema.json`.
- MCP: no code change; `get_config`, `upsert_study` and `create_config` go through the server and get the new behavior.
- Tests: new `tests/test_config_schema.py`; existing tests that build configs with ad hoc keys may need those keys removed.
- Dependencies: none new (`jsonschema` is already a dependency; it is used only by the tests for this change).
- Packaging: the schema file must be in the wheel; `scripts/check_dist.py` checks it is.
- Docs: `docs/usage.md`, `CHANGELOG.md`.
