## Purpose

What a built spiceanalyst distribution contains and declares (its version, metadata, license, third-party notices and changelog), and the CI check that a built wheel installs and runs outside the repository, so a release to PyPI works for a new user.

## Requirements

### Requirement: One package version

The package version SHALL be defined in exactly one place in the source. The built distribution's version, the installed package metadata, and the output of `spiceanalyst --version` SHALL all report that version. The first release under the name `spiceanalyst` SHALL be `0.2.0`, following `kicadspice` `0.1.0`.

#### Scenario: Version reported by the CLI
- **WHEN** a user runs `spiceanalyst --version` from an installed wheel of version 0.2.0
- **THEN** it prints `spiceanalyst 0.2.0`, the same version as the wheel's file name and `importlib.metadata.version("spiceanalyst")`

#### Scenario: Version changed in the source
- **WHEN** a maintainer changes the version in its one place and rebuilds
- **THEN** the wheel, the metadata and `spiceanalyst --version` all report the new version, with no other file edited

### Requirement: Package metadata

The distribution metadata SHALL declare:
- the license as the SPDX expression `MIT`, with the repository's `LICENSE` file (MIT, copyright 2026 xdylanm) included as a license file;
- the author as `xdylanm`, with no email address;
- project URLs for the homepage, source, issue tracker, documentation and changelog, all on the project's GitHub repository;
- a description of what spiceanalyst does, the supported Python versions, and a beta development status.

#### Scenario: Metadata of a built wheel
- **WHEN** the wheel's metadata is read
- **THEN** it has `License-Expression: MIT`, a `LICENSE` license file, an `Author` of `xdylanm` with no `Author-email`, and `Project-URL` entries for Homepage, Source, Issues, Documentation and Changelog

#### Scenario: Metadata passes the PyPI checks
- **WHEN** `twine check` runs on the built sdist and wheel
- **THEN** it passes, including the rendering of the long description

### Requirement: Third-party notices

The distribution SHALL include the full license text of every vendored third-party asset that the web UI ships: Vue and uPlot (MIT) and Material Symbols (Apache-2.0). The texts SHALL sit beside the vendored files, and the wheel SHALL also declare them as license files. The vendored files' manifest SHALL name each asset's license file.

#### Scenario: Notices in the wheel
- **WHEN** the wheel's contents are listed
- **THEN** they include the license text of Vue, uPlot and Material Symbols, both beside the vendored files and among the wheel's license files

#### Scenario: A vendored asset without a notice
- **WHEN** a vendored asset is listed in the manifest but has no license file
- **THEN** the distribution check fails and names the asset

### Requirement: Distribution contents

The wheel SHALL contain the package with all of the web UI's static files and vendored assets. The sdist SHALL contain only the package source, the tests and their assets, the docs, `README.md`, `LICENSE`, `CHANGELOG.md` and `pyproject.toml`; local tool folders and files ignored by git SHALL NOT be included.

#### Scenario: sdist built from a working checkout
- **WHEN** a maintainer builds the sdist in a checkout that has local folders such as `.claude/` or `.venv/`
- **THEN** the sdist contains none of them

### Requirement: Changelog

The repository SHALL keep a `CHANGELOG.md` in the Keep a Changelog format, newest release first. It SHALL start with a 0.1.0 entry that summarizes what the first release offers. The entry's date SHALL be set when the release is tagged; until then it is marked unreleased.

#### Scenario: Changelog for the first release
- **WHEN** a user opens the changelog from the package's Changelog URL
- **THEN** they see a 0.1.0 entry listing the main features of the first release

### Requirement: Clean-install check

CI SHALL build the sdist and wheel for every pull request to `main` and every push to `main`, and SHALL fail when any of the following goes wrong:
- `twine check` fails;
- the wheel lacks a static UI file, vendored asset or license file;
- the wheel, installed into a fresh virtual environment with no access to the repository's source, fails to run `spiceanalyst --version` with the expected version;
- `spiceanalyst serve`, started from that environment, fails to return the UI page and a vendored asset.

The same check SHALL be runnable locally by one command.

#### Scenario: A static file is left out of the wheel
- **WHEN** a change stops a static UI file from being packaged
- **THEN** the CI package check fails and names the missing file

#### Scenario: The installed wheel serves the UI
- **WHEN** the CI package check installs the wheel into a fresh environment and starts `spiceanalyst serve`
- **THEN** the page and a vendored asset are served, and the check passes

### Requirement: Release from a tag

Pushing a tag of the form `vX.Y.Z` SHALL release that version, with no other manual step. Before anything is published, the release SHALL stop with a message naming the problem when:
- the tag's version differs from the package version;
- `CHANGELOG.md` has no entry for that version with a release date (`## [X.Y.Z] - YYYY-MM-DD`);
- the tagged commit is not on `main`;
- the CI workflow has not passed for the tagged commit.

The release SHALL build the sdist and wheel once and run the distribution check (see "Clean-install check") on those files. It SHALL publish exactly the files it checked. Publishing to PyPI SHALL use trusted publishing, with no stored token. After publishing, it SHALL create a GitHub release named for the tag, with that version's changelog section as its notes and the sdist and wheel attached. A failure at any step SHALL stop the steps after it.

#### Scenario: A tag for the current version
- **WHEN** the maintainer pushes `v0.1.0` on a `main` commit whose CI passed, with `__version__` `0.1.0` and a changelog entry `## [0.1.0] - 2027-01-15`
- **THEN** the wheel and sdist that passed the distribution check are published to PyPI, and a GitHub release `v0.1.0` shows the 0.1.0 changelog section with both files attached

#### Scenario: Tag and version disagree
- **WHEN** the tag `v0.1.1` is pushed while `__version__` is `0.1.0`
- **THEN** the release stops before building and says the tag's version 0.1.1 differs from the package version 0.1.0, and nothing is published

#### Scenario: Changelog not dated
- **WHEN** the tag `v0.1.0` is pushed while the changelog entry still reads `## [0.1.0] - Unreleased`
- **THEN** the release stops and says the 0.1.0 changelog entry needs a release date, and nothing is published

#### Scenario: Distribution check fails
- **WHEN** the built wheel is missing a static UI file
- **THEN** the release stops after the distribution check names the file, and nothing is published to PyPI or GitHub

### Requirement: Release rehearsal

A run started by hand SHALL build the chosen branch as a development version of the package version (`X.Y.Z.devN`, with N unique to the run). It SHALL run the distribution check on those files and publish them to TestPyPI through trusted publishing. It SHALL NOT change any file in the repository, publish to PyPI, or create a GitHub release.

#### Scenario: Rehearsing before the first release
- **WHEN** the maintainer starts the rehearsal on `main` with `__version__` `0.1.0`
- **THEN** a `0.1.0.devN` sdist and wheel pass the distribution check and appear on TestPyPI, and the repository, PyPI and GitHub releases are unchanged

#### Scenario: Rehearsing twice
- **WHEN** the rehearsal is run a second time without a version change
- **THEN** it publishes a different `0.1.0.devN` version, so TestPyPI accepts it

### Requirement: Check pre-built files

The distribution check SHALL accept a folder of already-built files (one sdist and one wheel) and check those instead of building its own. Its checks and their results SHALL be the same as when it builds. A folder without exactly one sdist and one wheel SHALL fail the check with a message saying what it found.

#### Scenario: Checking the files a release will upload
- **WHEN** the check is given the folder the release built
- **THEN** it runs every check on those files and builds nothing

#### Scenario: Folder with two wheels
- **WHEN** the given folder holds two wheels
- **THEN** the check fails and says it found two wheels where it needs one

### Requirement: Project name

The distribution, its import package and its command SHALL be named `spiceanalyst`. The project's own environment variables SHALL start with `SPICEANALYST_`, and its cache folder, MCP server and KiCad plugin SHALL carry the name `spiceanalyst`. The distribution SHALL NOT install a `kicadspice` command or import package, and SHALL NOT read `KICADSPICE_*` variables. The package description and keywords SHALL name KiCad and ngspice, so users searching for either can find it.

#### Scenario: Clean install
- **WHEN** the wheel is installed into a fresh environment
- **THEN** the `spiceanalyst` command runs, and there is no `kicadspice` command or import package

#### Scenario: Former variable set
- **WHEN** `KICADSPICE_CACHE_DIR` is set and `SPICEANALYST_CACHE_DIR` is not
- **THEN** the default `spiceanalyst` cache folder is used

### Requirement: Upgrade notes

The 0.2.0 changelog entry and the usage guide SHALL tell a user of `kicadspice` 0.1.0 how to switch: stop a running server, replace the package, replace the KiCad plugin folder, rename environment variables, register the MCP server again, and change a config's `$schema` line to the new URL. They SHALL say that saved browser layouts are not carried over.

#### Scenario: Upgrading from 0.1.0
- **WHEN** a user of 0.1.0 follows the upgrade notes
- **THEN** the command, the KiCad button and the MCP server work under the new name, and their configs run unchanged
