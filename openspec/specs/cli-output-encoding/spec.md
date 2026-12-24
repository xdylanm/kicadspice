# cli-output-encoding Specification

## Purpose
TBD - created by archiving change fix-utf8-output. Update Purpose after archive.
## Requirements
### Requirement: Redirected output is UTF-8
When the `spiceanalyst` command's standard output or standard error is not a console (it goes to a file or a pipe), the command SHALL write that stream as UTF-8, whatever the platform's default encoding and without the user setting `PYTHONIOENCODING` or `PYTHONUTF8`. This SHALL apply to every subcommand, including the web server that `spiceanalyst ui` starts in the background with its output sent to a log file. The command SHALL NOT fail because of the characters in a path, name or message it prints. A stream that is a console SHALL be left as it is.

`spiceanalyst mcp` SHALL keep writing only protocol messages to standard output, encoded as UTF-8.

#### Scenario: Captured run output with a non-ANSI path
- **WHEN** on Windows a user runs `spiceanalyst run <config>` with standard output redirected to a file, for a project in a folder named `10μ`
- **THEN** the command exits with status 0 and the file holds the report, with the folder name, as valid UTF-8

#### Scenario: Background server for a folder with a non-ANSI name
- **WHEN** a user runs `spiceanalyst ui --no-browser` for a folder named `μ test`
- **THEN** the server starts and keeps running, the command prints its URL, and the server's log holds its start line as UTF-8

#### Scenario: Stopping a server with captured output
- **WHEN** a user runs `spiceanalyst ui --stop` with its output captured, for a running server whose root is named `μ test`
- **THEN** the server stops, the command exits with status 0, and its output names the root in UTF-8

#### Scenario: Console output unchanged
- **WHEN** a user runs a `spiceanalyst` command in a console
- **THEN** the command writes to the console as before

