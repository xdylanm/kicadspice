## ADDED Requirements

### Requirement: CI runs on changes proposed to main
The repository SHALL define a CI workflow that runs automatically for every pull request targeting `main` and for every push to `main`. The workflow SHALL install the package with its dev extras and run the full `pytest` suite on the project's supported Python version.

#### Scenario: Pull request opened for a new feature
- **WHEN** a pull request from a `feat/*` branch targeting `main` is opened or updated
- **THEN** the CI workflow runs the test suite and reports a pass or fail status on the pull request

#### Scenario: Test failure
- **WHEN** any test in the suite fails
- **THEN** the CI check reports failure

### Requirement: CI environment provides required tools
The package SHALL declare `netlistmod` (at least version 0.5.0, from PyPI) as a dependency, and the CI workflow SHALL install `ngspice`, so both are available to the test run without relying on local sibling checkouts or absolute paths to a developer's machine. Tests that depend on resources unavailable in CI (such as the external model library) SHALL be skipped rather than fail.

#### Scenario: Clean runner
- **WHEN** CI runs on a fresh runner with no local sibling checkouts
- **THEN** installing the package with its dev extras resolves `netlistmod` from PyPI, the package imports successfully, and the tests that do not need external model libraries run

### Requirement: Merging to main requires passing CI
The `main` branch SHALL be protected so that changes can be merged only through a pull request whose CI check has passed, and direct pushes to `main` are disallowed. The branch SHALL be required to be up to date with `main` before merging.

#### Scenario: Merge blocked by failing CI
- **WHEN** a pull request's CI check has failed or is still running
- **THEN** the merge to `main` is blocked

#### Scenario: Merge allowed after passing CI
- **WHEN** a pull request's CI check has passed and the branch is up to date with `main`
- **THEN** the pull request can be merged to `main`

#### Scenario: Direct push rejected
- **WHEN** a contributor pushes a commit directly to `main`
- **THEN** the push is rejected
