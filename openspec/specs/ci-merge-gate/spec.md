## Purpose

Run the test suite automatically for every change proposed to `main` on a reproducible CI environment, so a failing check is visible before a feature is merged. Enforcing the gate through branch protection is deferred until the repository is public.

## Requirements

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
