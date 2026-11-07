## Context

See proposal.md for motivation. Current state:

- `tests/support.py` defines `needs_sim`, which skips unless `~/Source/openjellybean/jellybean.lib` exists and `ngspice` is on `PATH`. It is used by 3 tests in `tests/test_cli.py` and 3 in `tests/test_harness.py`, all on the `clk_pulse` asset.
- `tests/assets/clk_pulse/clk_pulse.cir` is a KiCad export containing `.include "~/Source/openjellybean/jellybean.lib"`. The CLI resolves a study config's `project` schematic to the sibling `.cir` (`resolve_netlist`), so the netlist sits next to the schematic.
- Library includes are resolved in place as written; the command does not expand variables or copy libraries (`study-test-harness`). The harness netlist lives in a temp directory, so a relative include in the DUT netlist would not resolve.
- openjellybean 0.6.0 is on PyPI, exposes `openjellybean.library_path()`, requires Python >= 3.13 (same as this project) and ngspice >= 47 (VDMOS models). Its CI builds ngspice 47 from source with an `actions/cache` step and puts it on `PATH` / `NGSPICE`.
- This project finds ngspice via `NGSPICE_EXE`, else `PATH`. `ubuntu-latest` packages an older ngspice (the dev machine has 42).

## Goals / Non-Goals

**Goals:**
- `pip install -e ".[dev]"` plus an ngspice >= 47 is all a clean machine needs to run every test.
- No absolute or home-relative path to the model library anywhere in tests or CI.
- CI runs the simulation tests.

**Non-Goals:**
- Changing how the CLI resolves includes in user netlists, or adding library search paths to the CLI.
- Editing or regenerating the checked-in `clk_pulse` KiCad files.
- Making `openjellybean` a runtime dependency.

## Decisions

**1. `openjellybean>=0.6.0` in the `dev` extra, not a runtime dependency.** Only tests use it; users reference libraries from their own projects. Alternatives: git submodule, vendored copy, CI-only checkout. Rejected: they either duplicate the file, need submodule handling, or leave local and CI setups different.

**2. Library resolution order: `OPENJELLYBEAN_LIB` env var, then `openjellybean.library_path()`.** The env var lets a developer test against a working copy of openjellybean without reinstalling; an editable install of the sibling checkout also works. The old `~/Source/openjellybean` fallback is dropped, since the pip dependency makes it unnecessary and it is the hardcoded path we are removing.

**3. Rewrite the library include in a per-test copy of the `clk_pulse` netlist, matching on the library's filename, rather than editing the asset or changing the CLI.** A pytest fixture copies `clk_pulse.cir` and `clk_pulse.kicad_sch` into `tmp_path` (the CLI needs the sibling pair) and rewrites every `.include`/`.lib` line whose path ends in `jellybean.lib` (any directory prefix, quoted or not: bare `jellybean.lib`, `spice/jellybean.lib`, `~/...`, absolute) so it points at the resolved library. Other includes are left alone. Tests use the copied paths. The fixture fails loudly if no line matches, so a netlist that does not include the library is noticed; multiple matches are all rewritten, since a hierarchical sheet can repeat the include.

Matching by basename, not by a placeholder token or an exact line, because KiCad expands variables at export time (a `${VAR}` in `Sim.Library` would be expanded in the `.cir`) and a re-export can change the form of the path. It also means any new test asset that includes `jellybean.lib` works with the same fixture however its netlist spells the path. The committed `clk_pulse.cir` should use the neutral bare form `.include "jellybean.lib"`, which carries no machine path; that is a convention, not something the fixture requires.

Alternatives: (a) make the `.cir` include relative and rely on it resolving: breaks because the harness netlist is in another directory; (b) make the CLI expand env vars or add library search paths: contradicts the existing "referenced, not copied / not expanded" requirement and is a behavior change out of scope; (c) re-export the `.cir` from KiCad with a variable: not reproducible on CI without KiCad. The rewrite is test-only and never copies the library file. Tests that never run ngspice keep using the checked-in asset directly; the rewrite is needed only where the simulator runs.

**4. `needs_sim` also checks the ngspice version.** The check runs `<ngspice> -v` (honouring `NGSPICE_EXE`), parses `ngspice-NN`, and skips with a reason naming "ngspice >= 47" when older or missing. Without this, a developer on Ubuntu's packaged ngspice would see confusing model errors from VDMOS devices instead of a skip. Tests that use fake executables (`test_ngspice.py`) are unaffected. In CI the skip must not trigger silently: CI asserts the version separately (decision 5) so a misconfigured runner fails instead of skipping.

**5. CI builds ngspice 47 from source and caches the install, following openjellybean.** Steps: cache `~/ngspice` keyed on version and OS; on a miss download the SourceForge `ngspice-47` tarball, `./configure --prefix=$HOME/ngspice --disable-debug --with-x=no --without-readline`, `make`, `make install`; add `bin` to `GITHUB_PATH`; print `ngspice -v`. The `apt-get install ngspice` step is removed. A final check runs `pytest -rs` output through a guard that fails the job if any test was skipped for a missing library or ngspice (e.g. `pytest -rs` plus a step that greps the skip reasons), satisfying "no skips in CI". Alternatives: Docker image with ngspice 47 (adds a registry to maintain), PPA or conda (unreliable pinning). Trade-off: cold-cache runs take a few minutes longer.

## Risks / Trade-offs

- [Cold-cache CI is slower] → Cache keyed on `NGSPICE_VERSION`; the build runs only when the key changes.
- [SourceForge download is occasionally flaky] → Retry flags on `curl`; the cache hides it on most runs.
- [Existing assertions in the simulation tests were written against ngspice 42] → The first apply step runs the suite locally on ngspice 47 and fixes or loosens numeric tolerances only if results legitimately differ.
- [Fixture's include rewrite is coupled to the library's filename] → It matches only on the basename `jellybean.lib` and fails with a clear message if nothing matches.
- [openjellybean 0.6.0 requires Python >= 3.13] → Identical to this project's constraint; no change.
