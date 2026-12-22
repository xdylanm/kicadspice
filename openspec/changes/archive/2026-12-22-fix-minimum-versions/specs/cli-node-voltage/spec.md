## ADDED Requirements

### Requirement: Minimum ngspice version
When `kicadspice run` runs studies with an ngspice older than 47, it SHALL print one warning line to standard error, naming the version found, the executable's path and the 47 minimum, and SHALL run the studies as usual. The warning SHALL be printed once per command, before the studies run, however many studies and sweep points there are, and SHALL NOT change the results on standard output (including `--json`) or the exit status. The version SHALL be read from the `** ngspice-<version>` line that `ngspice -v` prints, whatever its exit status, and remembered per executable, by its path, modification time and size, for as long as the kicadspice process runs. When the version can't be read (`ngspice -v` can't be run, does not answer within 10 seconds or prints no such line), there SHALL be no warning and the studies SHALL run as usual. A check that doesn't answer in time SHALL be stopped together with the programs it started, also when ngspice is run through a wrapper script. On Windows, where `ngspice.exe` is a GUI program that opens a window and doesn't answer `-v`, the version SHALL be read from an `ngspice_con.exe` in the same folder; when there is none, `ngspice.exe` SHALL NOT be run for its version, which then can't be read.

When ngspice can't be found, the error SHALL name 47 as the minimum version.

#### Scenario: Old ngspice, study succeeds
- **WHEN** ngspice is version 44 and `kicadspice run --json study.json` runs a study that works with it
- **THEN** stderr has one warning naming 44 and 47, standard output is the same JSON document as without the warning, and the exit status is 0

#### Scenario: Old ngspice, study fails
- **WHEN** ngspice is version 44 and a study fails because it needs 47
- **THEN** stderr has the warning, and the study's error is reported as usual

#### Scenario: One warning for a sweep
- **WHEN** ngspice is version 44 and a sweep of several points runs with several jobs
- **THEN** the warning is printed once and `ngspice -v` is run once

#### Scenario: Version can't be read
- **WHEN** `ngspice -v` can't be run or prints no version
- **THEN** there is no warning and the study runs as usual

#### Scenario: Wrapper script that hangs
- **WHEN** `NGSPICE_EXE` names a script that starts a program which never answers `-v`
- **THEN** after about 10 seconds both are stopped, there is no warning, and the study runs

#### Scenario: Only the Windows GUI build
- **WHEN** ngspice is `ngspice.exe` on Windows with no `ngspice_con.exe` beside it
- **THEN** it is not run for its version, and there is no warning

#### Scenario: ngspice not found
- **WHEN** no ngspice is on `PATH` and `NGSPICE_EXE` is unset
- **THEN** each study's error says that ngspice 47 or later is needed and how to point to it
