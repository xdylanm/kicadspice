## MODIFIED Requirements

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

### Requirement: CI runs the suite on Windows
The CI workflow SHALL also run the tests that the Linux test job runs (every test not marked `kicad`) on a Windows runner, for every pull request targeting `main` and every push to `main`. The Windows run SHALL use each supported Python version (3.13 and 3.14), as on Linux, with Node.js for the web tests, and ngspice 47 or later from the official Windows distribution, with its console executable `ngspice_con` on the path. A test skipped because ngspice or the model library is unavailable SHALL fail the Windows check, as on Linux.

#### Scenario: Pull request runs on Windows
- **WHEN** a pull request targeting `main` is opened or updated
- **THEN** a Windows check runs the tests not marked `kicad` and reports a pass or fail status on the pull request

#### Scenario: Windows ngspice is the console build
- **WHEN** the Windows check runs the simulation tests
- **THEN** they run with the Windows distribution's `ngspice_con`, found on the path, and none is skipped for a missing or too-old ngspice
