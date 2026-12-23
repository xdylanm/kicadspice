## ADDED Requirements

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
