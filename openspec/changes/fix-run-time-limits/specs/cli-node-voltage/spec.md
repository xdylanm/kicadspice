## ADDED Requirements

### Requirement: Simulation time limit
An ngspice run of a study, or of one point of a sweep, SHALL be stopped after 300 seconds, together with the programs it started, also when ngspice is run through a wrapper script. The study or point SHALL then fail promptly with an error that says the simulation timed out and gives the limit, with the simulator's output where available. Files that the stopped programs still hold open for a moment SHALL NOT replace this error with another. This SHALL apply to runs from the command line, the web UI and the MCP server.

#### Scenario: ngspice runs too long behind a wrapper script
- **WHEN** `NGSPICE_EXE` names a script that starts a program which is still running after 300 seconds
- **THEN** both are stopped, and the study fails with an error saying that ngspice timed out after 300 s

#### Scenario: Interrupted from the keyboard
- **WHEN** the user presses Ctrl+C while `kicadspice run` waits for ngspice, running one simulation at a time
- **THEN** ngspice and the programs it started are stopped and the command ends, without waiting for the simulation to finish; on Linux and macOS, where Ctrl+C reaches those programs too, one that ignores it can keep running when the wrapper script that started it has already ended
