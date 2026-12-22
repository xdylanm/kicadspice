## ADDED Requirements

### Requirement: CI runs the suite on Windows
The CI workflow SHALL also run the tests that the Linux test job runs (every test not marked `kicad`) on a Windows runner, for every pull request targeting `main` and every push to `main`. The Windows run SHALL use the project's supported Python version, Node.js for the web tests, and ngspice 47 or later from the official Windows distribution, with its console executable `ngspice_con` on the path. A test skipped because ngspice or the model library is unavailable SHALL fail the Windows check, as on Linux.

#### Scenario: Pull request runs on Windows
- **WHEN** a pull request targeting `main` is opened or updated
- **THEN** a Windows check runs the tests not marked `kicad` and reports a pass or fail status on the pull request

#### Scenario: Windows ngspice is the console build
- **WHEN** the Windows check runs the simulation tests
- **THEN** they run with the Windows distribution's `ngspice_con`, found on the path, and none is skipped for a missing or too-old ngspice

## MODIFIED Requirements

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
