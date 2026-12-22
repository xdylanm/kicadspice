## ADDED Requirements

### Requirement: Old ngspice warning in the result summary
When the server's response to a run carries a `warning` (an ngspice older than 47), the run's result summary SHALL include it as `warning`, whether the run succeeded or failed, and once for a sweep. The summary SHALL have no `warning` otherwise.

#### Scenario: Failed run with an old ngspice
- **WHEN** ngspice is version 44 and the agent runs a study that fails because it needs 47
- **THEN** the summary has `status` `error`, the study's error, and a `warning` naming 44 and 47

#### Scenario: Sweep with an old ngspice
- **WHEN** ngspice is version 44 and the agent runs a sweep
- **THEN** the summary has one `warning`
