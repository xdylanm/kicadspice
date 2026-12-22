## Purpose

Run the test suite automatically for every change proposed to `main` on a reproducible CI environment, so a failing check is visible before a feature is merged. Enforcing the gate through branch protection is deferred until the repository is public.
## Requirements
### Requirement: CI runs on changes proposed to main
The repository SHALL define a CI workflow that runs automatically for every pull request targeting `main` and for every push to `main`. The workflow SHALL install the package with its dev extras and run the full `pytest` suite. The tests that don't need KiCad (every test not marked `kicad`) SHALL run once on each supported Python version (3.13 and 3.14), each reporting its own check, and one version's failure SHALL NOT stop the other. The tests that need KiCad SHALL run on the minimum supported version (3.13).

#### Scenario: Pull request opened for a new feature
- **WHEN** a pull request from a `feat/*` branch targeting `main` is opened or updated
- **THEN** the CI workflow runs the test suite and reports a pass or fail status on the pull request

#### Scenario: Test failure
- **WHEN** any test in the suite fails
- **THEN** the CI check reports failure

#### Scenario: Every supported Python version is tested
- **WHEN** CI runs for a pull request or a push to `main`
- **THEN** separate checks for Python 3.13 and 3.14 run the tests not marked `kicad`, on Linux and on Windows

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
The CI workflow SHALL run the tests that use the real `kicad-cli`, including the end-to-end workflow tests, once for each supported KiCad version (9.0, 10.0 and 11.0) with that version installed: on Linux for every pull request and push to `main`, and on Windows for every push to `main`. For a pull request, Windows SHALL run at least the latest stable version (10.0). Each version on each platform SHALL report its own check, and one check's failure SHALL NOT stop the others.

#### Scenario: Every version is tested
- **WHEN** CI runs for a push to `main`
- **THEN** a check for each of KiCad 9.0, 10.0 and 11.0, on Linux and on Windows, exports with that version's `kicad-cli` and runs the workflow tests on the project saved by that version on that platform

#### Scenario: Pull request
- **WHEN** CI runs for a pull request
- **THEN** checks for KiCad 9.0, 10.0 and 11.0 run on Linux, and a check for KiCad 10.0 runs on Windows

#### Scenario: Wrong or missing KiCad
- **WHEN** the installed `kicad-cli` is missing or reports a different X.Y version than the check is for, or any of its tests is skipped
- **THEN** that version's check fails

### Requirement: CI runs the suite on Windows
The CI workflow SHALL also run the tests that the Linux test job runs (every test not marked `kicad`) on a Windows runner, for every pull request targeting `main` and every push to `main`. The Windows run SHALL use each supported Python version (3.13 and 3.14), as on Linux, with Node.js for the web tests, and ngspice 47 or later from the official Windows distribution, with its console executable `ngspice_con` on the path. A test skipped because ngspice or the model library is unavailable SHALL fail the Windows check, as on Linux.

#### Scenario: Pull request runs on Windows
- **WHEN** a pull request targeting `main` is opened or updated
- **THEN** a Windows check runs the tests not marked `kicad` and reports a pass or fail status on the pull request

#### Scenario: Windows ngspice is the console build
- **WHEN** the Windows check runs the simulation tests
- **THEN** they run with the Windows distribution's `ngspice_con`, found on the path, and none is skipped for a missing or too-old ngspice

