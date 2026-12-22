## Context

Config validation is hand-written in `cli.validate_config`, which calls `simulator.validate_simulator`, `cli._validate_probes`, `harness.validate_sources` and `sweep.validate_sweep`. `simulator`, `probes` and the source `ac` object already reject unknown keys; the top level, studies, `analysis`, `parameters` entries and (to be checked) `sources` entries and `sweep` do not. `cli.load_config` only parses.

Only the server writes configs: `web/projects.py` (`create_config`, `save_project_config`, both through `_write_config`). The MCP tools read and write through the server's HTTP API, and the CLI never writes a config. So the writing rules go in one place. `jsonschema` is already a runtime dependency (`ui_actions.py` uses it for `actions.json`).

## Goals / Non-Goals

**Goals:**
- One module owns the format: the current format number, the schema URL, and the known keys at each level, so the validators and the schema test read the same lists.
- kicadspice's own messages stay the user-facing errors; the schema is for editors and outside tools.

**Non-Goals:**
- Validating configs with `jsonschema` at run time.
- Writing a config in an older format, or migrating between formats.

## Decisions

### A `config_format` module
New `src/kicadspice/config_format.py` holds:
- `CONFIG_FORMAT = 1`;
- `schema_url(fmt)`, giving `https://raw.githubusercontent.com/xdylanm/kicadspice/main/src/kicadspice/schemas/config-v{fmt}.schema.json`, and `is_own_schema_url(url)`;
- the known-key tuples: `TOP_LEVEL_KEYS`, `STUDY_KEYS`, `TRAN_ANALYSIS_KEYS`, `AC_ANALYSIS_KEYS`, and those for `parameters` entries, `sources` entries and `sweep` (their values taken from what `harness.py` and `sweep.py` read today);
- `check_format_version(data)`, which raises `ConfigError` for a newer or invalid `format_version`;
- `check_keys(where, obj, known, study=None)`, which raises `ConfigError` for the first unknown key. The suggestion comes from `difflib.get_close_matches(key, known, n=1, cutoff=0.6)`; with no match the message lists the known keys.

Existing constants that already list keys (`SIMULATOR_KEYS`, the probe kinds) stay where they are; the module imports them where that avoids an import cycle, or the test checks them directly.

*Alternative:* derive the known keys from the schema file at run time. Rejected: it would make the schema the source of truth for the messages, which the non-goals rule out, and it would make the package's behavior depend on a data file.

### Format policy
Every change to the format (a new key, or a changed meaning) raises `CONFIG_FORMAT`, and kicadspice always writes its own format. A kicadspice reads every format up to its own, upgrading older ones as it loads them (there is nothing to upgrade while format 1 is the only one). Writing the lowest format a config needs was considered and rejected: the format a project saves in would change from save to save for no reason the user can see. Minor versions, and ignoring unknown keys, were rejected because they conflict with refusing unknown keys. Tools that want to store their own data can wrap a kicadspice config inside their own file.

### Where the checks run
- `load_config` calls `check_format_version` after parsing, so every reader refuses a newer format, including the server's load (which does not run full validation).
- `validate_config` calls `check_format_version` first, before any other check, (the server's save validates a dict that was never a file), checks `$schema` is a string, and calls `check_keys` at the top level, on each study, and on each `analysis`. It refuses an `analysis` on an `op` study.
- `harness.validate_sources` and `sweep.validate_sweep` call `check_keys` for their own objects where they do not already reject unknown keys, so each message keeps its existing wording style.
- Key order in the message: the first unknown key in the object's order, so the message is stable.

### The schema file
`src/kicadspice/schemas/config-v1.schema.json`, draft 2020-12, written by hand and formatted with two-space indents. It uses `$defs` for a study, each analysis, a part, model and `.param` entry, a source, and a sweep. It sets `additionalProperties: false` on every object with fixed keys, and uses `if`/`then` on `type` to require the right `analysis`. Case-insensitive `dc`/`ac` keys on part entries are expressed with `patternProperties` (`^[dD][cC]$`, `^[aA][cC]$`). `format_version` is `{"type": "integer", "minimum": 1, "maximum": 1}`. SPICE values are `string` or `number` without pattern checks.

The wheel already includes everything under `src/kicadspice`; `scripts/check_dist.py` gains a check that the schema is in the wheel and that `kicadspice schema` prints it from the fresh install.

### `kicadspice schema`
A new subcommand that reads the file with `importlib.resources.files("kicadspice") / "schemas" / "config-v1.schema.json"` and writes it to standard output unchanged.

### Writing
`projects._write_config` stays a byte writer. A new helper `stamp(config, created)` returns a new dict with `$schema` (when `created`, or when the existing one is one of kicadspice's URLs: set to the current format's URL) and `format_version` first, followed by the other keys in their existing order. `create_config` and `save_project_config` call it before writing; the save validates the config as supplied and stamps it afterwards, so a supplied `"format_version": 2` is refused rather than overwritten with 1.

### Keeping the schema in step
`tests/test_config_schema.py`:
- the schema is a valid draft 2020-12 schema (`Draft202012Validator.check_schema`);
- for each level, the property names in the schema equal the known-key tuple in `config_format` (and `SIMULATOR_KEYS`, the probe kinds);
- every JSON config in `tests/` and the repository's examples that `validate_config` accepts is accepted by the schema;
- a table of structurally invalid configs is rejected by both `validate_config` and the schema;
- `kicadspice schema` prints the file.

## Risks / Trade-offs

- [A hand-made config with an extra key stops working] → The message names the key and suggests a fix. No config in the repository has one; the changelog says so under 0.1.0.
- [The page keeps a config object without `format_version` after its own save, and treats the stamped file as changed on disk] → The page's change detection uses the version token (a hash of the bytes the save returns), not the content. The implementer checks this with the existing round-trip and "changed on disk" tests and with a browser save.
- [Test fixtures build configs with keys that are now unknown] → Run the full suite; remove such keys from fixtures, not from the rule.
- [The `$id` URL depends on the file's path on `main`] → The file name carries the format number, and the path is part of the spec, so moving it is a spec change.
- [A later kicadspice writes format 2, which this release refuses] → That is the intended behavior: the message says to update kicadspice.
