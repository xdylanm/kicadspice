## Purpose

What a built kicadspice distribution contains and declares (its version, metadata, license, third-party notices and changelog), and the CI check that a built wheel installs and runs outside the repository, so a release to PyPI works for a new user.

## ADDED Requirements

### Requirement: One package version

The package version SHALL be defined in exactly one place in the source. The built distribution's version, the installed package metadata, and the output of `kicadspice --version` SHALL all report that version. The first release's version SHALL be `0.1.0`.

#### Scenario: Version reported by the CLI
- **WHEN** a user runs `kicadspice --version` from an installed wheel
- **THEN** it prints `kicadspice 0.1.0`, the same version as the wheel's file name and `importlib.metadata.version("kicadspice")`

#### Scenario: Version changed in the source
- **WHEN** a maintainer changes the version in its one place and rebuilds
- **THEN** the wheel, the metadata and `kicadspice --version` all report the new version, with no other file edited

### Requirement: Package metadata

The distribution metadata SHALL declare:
- the license as the SPDX expression `MIT`, with the repository's `LICENSE` file (MIT, copyright 2026 xdylanm) included as a license file;
- the author as `xdylanm`, with no email address;
- project URLs for the homepage, source, issue tracker, documentation and changelog, all on the project's GitHub repository;
- a description of what kicadspice does, the supported Python versions, and a beta development status.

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
- the wheel, installed into a fresh virtual environment with no access to the repository's source, fails to run `kicadspice --version` with the expected version;
- `kicadspice serve`, started from that environment, fails to return the UI page and a vendored asset.

The same check SHALL be runnable locally by one command.

#### Scenario: A static file is left out of the wheel
- **WHEN** a change stops a static UI file from being packaged
- **THEN** the CI package check fails and names the missing file

#### Scenario: The installed wheel serves the UI
- **WHEN** the CI package check installs the wheel into a fresh environment and starts `kicadspice serve`
- **THEN** the page and a vendored asset are served, and the check passes
