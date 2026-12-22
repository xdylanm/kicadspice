## ADDED Requirements

### Requirement: Output folder and file errors name the path and cause
When `kicadspice run` cannot create the effective output directory, it SHALL print one line to stderr that names the directory and the likely cause, SHALL exit with status 1, SHALL run no study, and SHALL NOT print a traceback. The cause SHALL say, where it can be told from the error: that the drive or a parent folder does not exist; that the path is too long; that a file is in the way of a folder (naming that file); that the name is not a valid Windows path (and, when the name contains a `"`, that a backslash just before a closing quote passes the quote as part of the path, so the trailing backslash should be left off); or that permission is denied.

When a study cannot write one of its output files (a probe CSV, or a sweep's Parquet, CSV or sidecar file), that study SHALL fail with an error that names the file and the likely cause, SHALL NOT print a traceback, and the other selected studies SHALL still run. A folder where the output file goes SHALL be reported as a folder. On Windows, a file that another program holds open without sharing (as Excel does) SHALL be reported as open in another program (such as Excel), with a hint to close it there and run again; a file whose writing is refused by its permissions SHALL be reported as permission denied; when kicadspice cannot tell which of the two it is, it SHALL say the file is probably open in another program. A read-only file SHALL be reported as read-only. A write that fails part way through a sweep SHALL fail that study in the same way.

#### Scenario: Output folder on a drive that does not exist
- **WHEN** a user runs `kicadspice run --output-dir Q:\x config.json` on Windows and drive `Q:` does not exist
- **THEN** stderr has one line naming `Q:\x` and saying `Q:\` does not exist, the exit status is 1, no study runs, and no traceback is printed

#### Scenario: Quote in the output folder name
- **WHEN** the output directory arrives as `C:\out dir"` (typed as `--output-dir "C:\out dir\"`)
- **THEN** stderr has one line naming `C:\out dir"`, saying it is not a valid Windows path and to leave off the backslash before the closing quote, and the exit status is 1 with no traceback

#### Scenario: A file is in the way of the output folder
- **WHEN** `--output-dir` names a path below a regular file
- **THEN** stderr has one line naming the output directory and the regular file, saying that file is not a folder, and the exit status is 1 with no traceback

#### Scenario: Output CSV open in another program
- **WHEN** a `"tran"` study's CSV file in the output directory is open in a program that locks it, on Windows
- **THEN** that study's error names the CSV file and says it is open in another program and to close it there, the other studies still run and write their output, and the exit status is 1 with no traceback

#### Scenario: Output file writable only by others
- **WHEN** a study's CSV file exists on Windows, is not read-only, is not open in another program, and its permissions refuse writing
- **THEN** that study's error names the CSV file and says permission is denied

### Requirement: ngspice working folder too long on Windows
When ngspice cannot be started on Windows because its working directory (the directory of the resolved netlist, the project's `_spice` folder) is longer than Windows allows for a program's working folder (258 characters), the study SHALL fail with an error that names the folder, gives its length and the limit, says the project path is too long for ngspice on Windows, and says to move the project to a shorter path. This SHALL apply to every op, tran and ac study run, from `kicadspice run` and from the web UI, and the error SHALL reach the web UI and the MCP server as the study's error. Relative `.include` and `.lib` paths SHALL still resolve against the netlist's directory (see "Relative library paths resolve against the netlist directory").

#### Scenario: Project folder at 279 characters
- **WHEN** a study runs on Windows for a project whose `_spice` folder path is longer than 258 characters
- **THEN** the study's error says the project path is too long for ngspice on Windows, names the `_spice` folder with its length and the 258-character limit, and says to move the project to a shorter path, instead of "[WinError 267] The directory name is invalid"
