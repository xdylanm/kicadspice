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
The package SHALL declare `netlistmod` (at least version 0.5.0, from PyPI) as a dependency and `openjellybean` (at least version 0.6.0, from PyPI) as a test dependency in its dev extras. The CI workflow SHALL provide ngspice version 47 or later, so that `netlistmod`, the `openjellybean` model library and ngspice are all available to the test run without relying on local sibling checkouts or absolute paths to a developer's machine. Tests that need the model library and ngspice SHALL run in CI rather than being skipped. Locally, such tests SHALL be skipped with an explanatory reason when ngspice is missing or older than version 47.

#### Scenario: Clean runner
- **WHEN** CI runs on a fresh runner with no local sibling checkouts
- **THEN** installing the package with its dev extras resolves `netlistmod` and `openjellybean` from PyPI, ngspice 47 or later is on the path, the package imports successfully, and the simulation tests that use the model library run and pass

#### Scenario: Simulation tests are not skipped in CI
- **WHEN** the CI test run completes
- **THEN** no test is skipped because the model library or ngspice is unavailable

#### Scenario: Local ngspice too old
- **WHEN** the tests run on a machine whose ngspice is older than version 47
- **THEN** the simulation tests are skipped with a reason naming the required ngspice version, and the remaining tests run

#### Scenario: Library location override
- **WHEN** the `OPENJELLYBEAN_LIB` environment variable names an existing library file
- **THEN** simulation tests use that file instead of the one from the installed `openjellybean` package

### Requirement: CI tests each supported KiCad version
The CI workflow SHALL run the tests that use the real `kicad-cli`, including the end-to-end workflow tests, on Linux once for each supported KiCad version (9.0, 10.0 and 11.0), each with that version installed. Each version SHALL report its own check, and one version's failure SHALL NOT stop the others.

#### Scenario: Every version is tested
- **WHEN** CI runs for a pull request
- **THEN** a check for each of KiCad 9.0, 10.0 and 11.0 exports with that version's `kicad-cli` and runs the workflow tests

#### Scenario: Wrong or missing KiCad
- **WHEN** the installed `kicad-cli` is missing or reports a different X.Y version than the check is for, or any of its tests is skipped
- **THEN** that version's check fails
