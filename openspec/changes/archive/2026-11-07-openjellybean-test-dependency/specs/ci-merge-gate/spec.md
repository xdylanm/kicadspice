## MODIFIED Requirements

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
