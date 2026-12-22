## ADDED Requirements

### Requirement: Unsaved data file names the path and cause
When the MCP server cannot save a run's or sweep's data file in the project's `_spice/data/` folder because of a file system error, the summary's note SHALL name the file or folder and the likely cause, in the same terms as `kicadspice run` (see the `cli-node-voltage` capability's "Output folder and file errors name the path and cause"), and the run SHALL still be reported with its results.

#### Scenario: Data file open in another program
- **WHEN** an agent's `tran` run finishes on Windows and its data file in `_spice/data/` is open in a program that locks it
- **THEN** the run's summary has no data file and a note naming the file and saying it is probably open in another program and to close it there
