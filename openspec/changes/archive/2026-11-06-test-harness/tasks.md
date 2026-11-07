## 1. Preparation

- [x] 1.1 Add `.env` to `.gitignore` and verify `git status` no longer lists `.env`
- [x] 1.2 Stage only intended `clk_pulse` files (no `.lck`, backups, or library files); verify with `git status`

## 2. Source rendering and validation

- [x] 2.1 Add `src/kicadspice/harness.py` with a pure `render_source` for `V` + `SIN`/`PULSE`; verify unit tests cover the `clk_pulse` example (`VIN`-equivalent line), DC-only, optional params
- [x] 2.2 Add `sources` validation to `validate_config` (shape, names unique, nets pair, stimulus type/params); verify tests for each scenario in the cli-node-voltage delta fail before running any study

## 3. Harness run path

- [x] 3.1 Write the harness file from kicadspice (include DUT copy, sources, analysis; no netlistmod changes) in the study temp dir and route studies with `sources` through it; verify a unit test with a stubbed ngspice sees the harness file contents and the user's netlist unchanged
- [x] 3.2 Validate source nets against the DUT's nets, reporting a per-study error naming the net; verify a test that another study still runs
- [x] 3.3 Ensure no library or DUT file is written to the output directory or repo; verify a test asserting the output directory contents

## 4. Integration and docs

- [x] 4.1 Add an ngspice integration test on `tests/assets/clk_pulse` (`tran` study with the `/IN` sine source probing `/SHIFTED`), skipped with a reason when ngspice or the included library file is unavailable; verify it passes locally
- [x] 4.2 Delete `tests/assets/clk_pulse/example_harness.cir` after 4.1 passes; verify the file is gone and the suite still passes
- [x] 4.3 Document `sources` and library handling in `docs/usage.md` with the clk_pulse example; verify the example config in the doc parses via `validate_config`
- [x] 4.4 Run the full pytest suite and `openspec validate test-harness`; verify both pass
