## 1. Config loading and validation

- [x] 1.1 Implement JSON config loading (`json.load`) with a config-level diagnostic on unreadable file or malformed JSON, and verify with a unit test that feeds an invalid/missing file
- [x] 1.2 Implement config structure validation (`project`, `studies` present; each study has `id`, `name`, `type`, `probes`) and verify with unit tests for each missing-field case
- [x] 1.3 Implement duplicate-`id` detection across studies and verify with a unit test using two studies sharing an `id`
- [x] 1.4 Reject any study `type` other than `"op"` with a config-level diagnostic and verify with a unit test

## 2. Netlist resolution

- [x] 2.1 Implement `project` -> sibling `.cir` resolution (same directory, swapped extension) and verify with a unit test against `tests/assets/basic_R_divider`
- [x] 2.2 Report a config-level diagnostic when the resolved `.cir` file does not exist and verify with a unit test

## 3. Study selection and execution

- [x] 3.1 Implement `--study <id>` lookup against the config's studies, with a config-level diagnostic when no study matches, and verify with a unit test
- [x] 3.2 Generalize `run_operating_point` to accept a list of probe node names and return a `dict[str, float]` from a single simulation run, and verify with a unit test requesting multiple nodes from the divider fixture
- [x] 3.3 Implement per-study execution that catches simulation failures and missing-probe lookups at the study boundary and produces a per-study `status`/`probes`/`error` result, and verify with a unit test where one study fails and another in the same run succeeds

## 4. CLI wiring

- [x] 4.1 Remove the `op` subparser and `report_operating_point` CLI plumbing from `main`, and verify existing `op`-specific tests are removed/replaced
- [x] 4.2 Add the `run` subparser (positional config path, `--study`, `--json`) and wire it to the config-load -> resolve -> select -> execute pipeline, and verify with an end-to-end test running `kicadspice run` against a generated config for the divider fixture
- [x] 4.3 Ensure the command exits nonzero when any executed study's result is an error, and verify with a unit test

## 5. Output rendering

- [x] 5.1 Implement grouped human-readable text rendering (per-study header, `node: voltage V` lines, or error message) and verify with a unit test asserting captured stdout
- [x] 5.2 Implement `--json` rendering producing one JSON document with `id`, `name`, `status`, and `probes`/`error` per study, and verify with a unit test asserting the parsed JSON structure for a mixed success/failure run

## 6. Documentation

- [x] 6.1 Update README's operating-point section to document `kicadspice run`, the config file format, and `--study`/`--json`, replacing the `op` usage example

