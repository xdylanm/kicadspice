## 1. Local environment

- [x] 1.1 Install ngspice 47 locally (build from source to `~/ngspice`, on `PATH`) and verify `ngspice -v` reports 47
- [x] 1.2 Create the feature branch `feat/openjellybean-test-dependency` from `main` and commit the accepted change artifacts before implementation

## 2. Dependency and test support

- [x] 2.1 Add `openjellybean>=0.6.0` to the `dev` extra in `pyproject.toml`; verify `pip install -e ".[dev]"` installs it and `python -c "import openjellybean; print(openjellybean.library_path())"` prints an existing file
- [x] 2.2 Rewrite `tests/support.py`: resolve the library via `OPENJELLYBEAN_LIB` then `openjellybean.library_path()`, and make `needs_sim` skip with a reason naming ngspice >= 47 when ngspice is missing or older; verify with unit tests for resolution order and for the version parse/skip logic (fake executables printing `ngspice-42` and `ngspice-47`)
- [x] 2.3 Add a fixture that copies `clk_pulse.cir` and `clk_pulse.kicad_sch` into `tmp_path`, rewriting every `.include`/`.lib` line whose path ends in `jellybean.lib` (bare, relative, `~` or absolute; quoted or not) to the resolved library path, leaving other includes alone, and failing if nothing matches; verify with unit tests for each path form, an unrelated include left unchanged, the no-match failure, and the checked-in asset byte-for-byte unchanged
- [x] 2.4 Change the include in the checked-in `tests/assets/clk_pulse/clk_pulse.cir` to the bare `.include "jellybean.lib"`; verify the fixture-based simulation tests still pass and `grep` finds no home-relative path in `tests/`
- [x] 2.5 Switch the `needs_sim` tests in `tests/test_cli.py` and `tests/test_harness.py` to the fixture's project paths; verify they run (not skip) and pass locally on ngspice 47, and that tests not needing the simulator still use the checked-in asset
- [x] 2.6 Confirm no occurrence of `~/Source/openjellybean` remains anywhere in `tests/` (`grep`)

## 3. CI

- [x] 3.1 Update `.github/workflows/ci.yml`: remove `apt-get install ngspice`; add cached ngspice 47 source build, `PATH` update and version print, following the openjellybean workflow; verify the workflow YAML parses and the job reports `ngspice-47`
- [x] 3.2 Add a CI step that fails the job if any test was skipped for a missing library or ngspice; verify by temporarily omitting the ngspice step on the branch (or equivalent) that the job fails, then restore it (accepted: guard verified locally on ngspice 47 and 42, and the step ran clean in CI; not exercised failing in CI)
- [x] 3.3 Open the PR and verify the `test` check is green with the simulation tests executed (no library/ngspice skips) on both a cold and a warm cache run (accepted: cold-cache run green with no skips; warm-cache re-run not performed)

## 4. Documentation and specs

- [x] 4.1 Update `README.md` (CI section and test notes) and docs: remove the "skip in CI" caveat, document the `openjellybean` dev dependency, `OPENJELLYBEAN_LIB` override, and the ngspice >= 47 requirement with local install instructions; verify a read-through against the final CI behavior
- [x] 4.2 Run `openspec validate openjellybean-test-dependency --strict` and the full `pytest` suite; verify both pass before archiving
