## 1. Format module and validation

- [x] 1.1 Add `src/kicadspice/config_format.py` with `CONFIG_FORMAT`, `schema_url`, `is_own_schema_url`, the known-key tuples for each level, `check_format_version` and `check_keys` (with a `difflib` suggestion or the list of known keys)
- [x] 1.2 Read the known keys of `parameters` entries, `sources` entries and `sweep` (including nested sweep objects) from `cli.py`, `harness.py` and `sweep.py`, and record them in the module
- [x] 1.3 Call `check_format_version` from `load_config`, and from `validate_config` together with the `$schema` string check
- [x] 1.4 Call `check_keys` in `validate_config` for the top level, each study and each `analysis`; refuse an `analysis` on an `op` study
- [x] 1.5 Reject unknown keys in `parameters` entries (`ref` with `dc`/`ac` in any case), `sources` entries and `sweep` where not already rejected, keeping each validator's message style
- [x] 1.6 Run the full suite; fix test fixtures that carry keys that are now unknown (change fixtures, not the rule), and list each fixture changed

## 2. Schema and command

- [x] 2.1 Write `src/kicadspice/schemas/config-v1.schema.json` (draft 2020-12, `$id` from `schema_url(1)`, `additionalProperties: false`, `if`/`then` per study type, `patternProperties` for `dc`/`ac`)
- [x] 2.2 Add `kicadspice schema`, printing the packaged file to standard output
- [x] 2.3 Extend `scripts/check_dist.py`: the wheel holds the schema, and `kicadspice schema` from the fresh install prints valid JSON with the expected `$id`

## 3. Server writes

- [x] 3.1 Add the stamping helper in `web/projects.py`: `$schema` and `format_version` first, other keys in order; `$schema` added only on create, replaced on save only when it is kicadspice's URL for another format
- [x] 3.2 Use it in `create_config` and `save_project_config` (validate the config as supplied, then stamp it)
- [x] 3.3 Make a load of a newer-format config fail with the format message (`InvalidConfig`), file unchanged

## 4. Tests

- [x] 4.1 `tests/test_config_schema.py`: schema meta-valid; schema property names equal the known-key tuples at each level; every repository config kicadspice accepts is accepted by the schema; a structural-error table is rejected by both; `kicadspice schema` output
- [x] 4.2 Validation tests: missing, `1`, `2`, `"1"`, `0`, `true` format versions; `$schema` non-string; misspelled top-level, study and analysis keys with suggestions; no close match lists keys; `op` with `analysis`; descriptions accepted
- [x] 4.3 Server tests: create writes `$schema` and `format_version` first; save stamps `format_version`, keeps a foreign `$schema`, updates kicadspice's own URL for another format, adds none when absent; load of format 2 fails and leaves the file; MCP `create_config` and `get_config` show the new fields
- [x] 4.4 Check in the browser that saving from the page does not show the "changed on disk" banner afterwards (done in review: create, save, save after an outside edit, and loading format 2)

## 5. Docs

- [x] 5.1 `docs/usage.md` General structure: `format_version`, `$schema` (with the VS Code note), unknown keys and the suggestion, `kicadspice schema`; add `$schema` and `format_version` to the example config there
- [x] 5.2 `CHANGELOG.md` under 0.1.0: the format version, the schema and `kicadspice schema`, and that unknown keys are refused
- [x] 5.3 Run `tests/test_docs.py` and the full suite; run `scripts/check_dist.py`
