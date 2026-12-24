# Developer guide

Install for development with `pip install -e ".[dev]"`. The sections below say how the tests and the continuous integration run. The user documentation is in the [usage guide](usage.md). How to report issues and send changes is in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Continuous integration

Every pull request to `main` runs the test suite via GitHub Actions (`.github/workflows/ci.yml`). The `test` job runs everything except the tests that need KiCad, once each on Python 3.13 and 3.14 (the other jobs use 3.13, the minimum); the `kicad` job runs those on Linux, once each for KiCad 9.0, 10.0 and 11.0 (see [Testing KiCad versions](#testing-kicad-versions)). The `package` job builds the sdist and wheel and checks that the wheel installs and runs outside the repository (see [Checking a distribution](#checking-a-distribution)). The checks marked `windows` run the `test` and `kicad` tests on Windows, with the official Windows builds of ngspice (`ngspice_con`) and KiCad. On Windows a pull request runs only KiCad 10.0, the latest stable; a push to `main` runs all three. The Windows KiCad builds are pinned in `ci.yml` (`KICAD_WINDOWS`) and bumped by hand, while Linux follows each version's latest release. By convention, changes merge to `main` only through a pull request whose checks have passed; this is not yet enforced by branch protection (planned once the repo is public). Reproduce locally with:

```bash
pip install -e ".[dev]" && pytest
```

The dev extra installs [`openjellybean`](https://pypi.org/project/openjellybean/) (>= 0.6.0), the SPICE model library used by the `clk_pulse` test asset. The simulation tests also need **ngspice 47 or later** (the library's VDMOS models require it; Ubuntu's packaged ngspice is older, so CI builds 47 from source on Linux and uses the official 47 build on Windows). With an older or missing ngspice, those tests are skipped with a reason; in CI a skip fails the job. The web tests also need **Node.js**, to run the page's JavaScript modules; CI uses Node 24.

Tests resolve the library from `OPENJELLYBEAN_LIB` if set (e.g. to test a working copy of openjellybean), otherwise from the installed package. Each simulation test runs on a temporary copy of the asset whose `jellybean.lib` include is rewritten to that path, so the checked-in netlist (in each asset's `_spice/` folder) needs no machine-specific path (any `.include` ending in `jellybean.lib` is substituted). To use a non-default ngspice, set `NGSPICE_EXE`. On Windows, spiceanalyst looks for `ngspice_con` on PATH before `ngspice`, because the Windows `ngspice.exe` is a GUI program that opens a window on every run; if you set `NGSPICE_EXE` there, point it at `ngspice_con.exe`.

### Testing KiCad versions

The tests marked `kicad` run the real `kicad-cli`, once per supported KiCad version (9.0, 10.0 and 11.0). Name each version's `kicad-cli` in its own environment variable:

| Variable | KiCad version |
|---|---|
| `KICAD_CLI_9_0` | 9.0 |
| `KICAD_CLI_10_0` | 10.0 |
| `KICAD_CLI_11_0` | 11.0 |

```bash
export KICAD_CLI_10_0=~/.local/bin/kicad-cli-k10
pytest -m kicad                    # every version that is available
pytest -m kicad -k kicad-10.0      # one version
pytest -m "not kicad"              # none
```

* The tests check the X.Y of the X.Y.Z that `kicad-cli version` prints. If a variable is set and its `kicad-cli` is missing, doesn't run or is another version, the tests **fail**.
* When a version's variable is unset, `KICAD_CLI` or the `kicad-cli` on PATH is used if it is that version. Otherwise that version is **skipped**, with a reason.
* A release candidate or nightly build can print the same version as the release (11.0.0-rc1 prints `11.0.0`), so check which build you installed.
* The tests set `OPENJELLYBEAN_DIR` to the model library's folder, so it needn't be defined in each KiCad version's settings.

**Workflow tests.** `tests/test_workflows.py` runs the standard workflow end to end in each mode: `spiceanalyst run`, `serve`, `ui` (started by the KiCad plugin's launcher code) and `mcp`. Each test copies the `opa_ckts` project saved by that KiCad version (`tests/assets/opa/<linux or windows>/<version>/`), exports its netlists, runs `op` at the root, `tran` on the Active Rectifier sheet and `ac` on the Inverting Sum sheet, and compares the results with the circuit's calculated values. Keep those projects as KiCad saves them, with no `_spice` folder or study config. On a platform with no saved project, that version is skipped.

```bash
pytest tests/test_workflows.py                  # every mode and available version
pytest tests/test_workflows.py -k "mcp and kicad-11.0"
```

They don't click the plugin's button in KiCad or use the page in a real browser, so check those by hand.

**AppImages.** An AppImage has no separate `kicad-cli` file, so give each version a wrapper script and make it executable (`chmod +x`). For example, `~/.local/bin/kicad-cli-k10`:

```sh
#!/bin/sh
exec "$HOME/.local/bin/kicad-10.0.9-x86_64.AppImage" kicad-cli "$@"
```

**CI.** Each `kicad` job installs its version from KiCad's Ubuntu package archive (`ppa:kicad/kicad-<version>-releases`), so it tests the latest release published there. A skipped test fails the job.

**Windows.** Point each variable at that version's `bin\kicad-cli.exe`, for example `%LOCALAPPDATA%\Programs\KiCad\10.0\bin\kicad-cli.exe`.

## Checking a distribution

`scripts/check_dist.py` builds the sdist and the wheel and checks them the way the CI `package` job does:

* `twine check --strict` on both;
* the wheel has every static UI file, the vendored assets and their license texts, and the expected metadata (version from `src/spiceanalyst/__init__.py`, license `MIT`, no author email, the project links);
* the sdist has no local folders such as `.claude/` or `openspec/`;
* the wheel installs into a fresh virtual environment, and from a folder outside the repository `spiceanalyst --version` prints the right version and `spiceanalyst serve` returns the page and a vendored asset.

```bash
pip install -e ".[dev]"          # provides build and twine
python scripts/check_dist.py     # one line per check; exits 1 if any failed
python scripts/check_dist.py --keep   # keep the built files and print where they are
python scripts/check_dist.py --dist dist   # check files built earlier (one sdist, one wheel) instead of building
```

It needs Python 3.13 or later and network access, to install the build backend and the wheel's dependencies. The version is set only in `src/spiceanalyst/__init__.py`; `pyproject.toml` reads it from there.

## Releasing

A release is one tag. `.github/workflows/release.yml` runs on a pushed tag `vX.Y.Z` and:

1. stops, naming the problem, unless the tag matches `__version__`, `CHANGELOG.md` has a dated `## [X.Y.Z] - YYYY-MM-DD` entry, the tagged commit is on `main`, and CI passed for that commit;
2. builds the sdist and the wheel once and runs `scripts/check_dist.py --dist` on those files;
3. publishes exactly those files to PyPI by trusted publishing (no token is stored);
4. creates the GitHub release `vX.Y.Z`, with that version's changelog section as notes and both files attached.

The version and tag checks are in `scripts/release.py`; try them locally with `python scripts/release.py check --tag v0.1.0` and `python scripts/release.py notes 0.1.0`.

**One-time setup.**

* On PyPI and on TestPyPI, add a trusted publisher for `spiceanalyst` (a "pending publisher" before the project exists): owner `xdylanm`, repository `spiceanalyst`, workflow `release.yml`, environment `pypi` on PyPI and `testpypi` on TestPyPI.
* In the GitHub repository settings, create the environments `pypi` and `testpypi`. Limit `pypi`'s deployment branches and tags to the tag pattern `v*`, so only a release tag can publish to PyPI, and `testpypi`'s to `main`, so rehearse from `main`. Once the repository is public, add yourself as a required reviewer of `pypi`: it is the last "approve" click before a real upload.
* If a ruleset protects the `v*` tags, let it block updates and force pushes but not deletions, or add yourself to its bypass list, so a wrong tag can be deleted before anything is published (see below).

**Rehearsal.** In the repository's Actions tab, run the Release workflow by hand (Run workflow) on `main`. It builds that branch as `X.Y.Z.devN` (N is the run number, so every rehearsal is a new version), checks it, and publishes it to TestPyPI. It changes no file, and never touches PyPI or the GitHub releases. Try the result:

```bash
pip install --pre --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ spiceanalyst
```

**Releasing.**

1. In a release-prep PR, date the `CHANGELOG.md` entry (`## [0.2.0] - 2027-01-15`). Merge it and wait for CI on `main`.
2. Tag the merged commit and push the tag:

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

   Publishing a release on GitHub's release page, with a new tag `vX.Y.Z` on `main`, starts the same workflow; it then fills in that release (title, notes and files) instead of creating one.

**When a run fails.** Nothing is published until the checks and the distribution check pass.

* *the tag's version differs from the package version*: fix `__version__` or tag the right version. Delete the wrong tag (`git push origin :refs/tags/v0.1.1`, `git tag -d v0.1.1`) and push it again on the right commit.
* *needs a release date*: date the changelog entry in a PR, merge, and tag again on the new commit.
* *not on `main`*: tag a commit that has been merged to `main`.
* *CI has not passed ... yet*: wait for CI on that commit, then re-run the failed workflow run.
* *a distribution check fails*: fix it in a PR; the checks run on every PR.
* *PyPI refuses the upload* (trusted publisher not set up or the environment name differs): fix the setup and re-run the failed job.

A published version can be yanked on PyPI but its number can never be used again, so a mistake after the upload needs a new version.

### The last kicadspice release

The project was called kicadspice until 0.2.0. `compat/kicadspice/` is a last release under that name, 0.1.1: a `kicadspice` command that only says what to install instead. Upload it once, by hand, after `spiceanalyst` 0.2.0 is on PyPI:

```bash
python -m build --outdir dist/kicadspice compat/kicadspice
twine check --strict dist/kicadspice/*
twine upload dist/kicadspice/*        # asks for a PyPI token for the kicadspice project
```
