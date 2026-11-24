## 1. Runner

- [x] 1.1 Add keyword-only `search_dir: Path | None = None` to `run_ngspice` in `src/kicadspice/ngspice.py`; use it as the subprocess `cwd` when given, keeping the run netlist, `-r`, `-o` and `.spiceinit` in the netlist's directory; update the docstring. Verify with a unit test using the existing fake ngspice that records its cwd.
- [x] 1.2 On failure, collect the distinct `Could not find include file <name>` names (case-insensitive) from the log or output, and prepend the missing-library message from design.md (names, resolution directory, fix hint) before the `Simulator output:` tail. Verify with a unit test on a fake ngspice that prints that line and exits nonzero.

## 2. Study runs

- [x] 2.1 Pass `search_dir=netlist_path.parent.resolve()` from `run_operating_point` and `simulate_transient` in `src/kicadspice/cli.py`; the web UI gets it through `simulate_transient`. Verify `grep -n run_ngspice src/kicadspice/cli.py` shows both call sites passing it; preview.py stays unchanged.

## 3. Tests

- [x] 3.1 Add the fixture `tests/assets/relative_include/` with a small netlist that does `.include "local.lib"`, a `local.lib` beside it, and `models/local.lib` for the subdirectory variant (no openjellybean needed). Verify the files exist and each netlist runs under ngspice 47 from its own folder.
- [x] 3.2 Add integration tests that copy the fixture to `tmp_path` and run it unmodified as an op study, a tran study, a study with harness `sources`, and the subdirectory include; each reports its probes, and the copied folder's file list is unchanged afterwards. Verify with pytest (NGSPICE_EXE set to ngspice 47).
- [x] 3.3 Add a test where the netlist includes `missing.lib`: the study's error names `missing.lib` and the netlist directory and contains the fix hint; in a multi-study config, the other study still reports. Verify with pytest.
- [x] 3.4 Run the full suite and confirm `test_simulator_settings`' project-`.spiceinit` isolation test and all existing tests pass: `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings`.

## 4. Docs

- [x] 4.1 Add a short "Library paths" note to `docs/usage.md` (near "Exporting the Netlist"): relative `.include`/`.lib` paths resolve against the netlist's folder, an example, what the missing-library error looks like, and how to fix it. Verify by reading the rendered section.
- [x] 4.2 Document the `run_ngspice` `search_dir` parameter in `docs/api.md` only if `run_ngspice` is documented there (it currently isn't); otherwise make no change. Verify with `grep -n run_ngspice docs/api.md`.
