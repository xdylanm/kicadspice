## MODIFIED Requirements

### Requirement: Start a detached server
When no live server serves the resolved root, `kicadspice ui` SHALL start one listening on the loopback interface only.

It SHALL detach the server from the launching process. The server SHALL keep running after the command exits or its terminal closes, and SHALL open no console window on Windows, including when kicadspice runs from a virtual environment (such as a venv, pipx or uv tool install). The server's output SHALL still go to its log file.

It SHALL choose the port in this order, using the first that is free:
1. the port last recorded for that root;
2. 8000;
3. the next free port above 8000.

It SHALL wait until the server answers before opening the browser. When the server does not answer within 30 seconds, or exits first, the command SHALL fail with a nonzero status and name a log file holding the server's output.

#### Scenario: Server outlives the command
- **WHEN** `kicadspice ui` starts a server and exits
- **THEN** the UI stays reachable at the printed URL

#### Scenario: No console window on Windows
- **WHEN** a user on Windows, with kicadspice installed in a virtual environment, runs `kicadspice ui` and it starts a server
- **THEN** no console window appears while the server runs, the server answers at the printed URL, its output goes to its log file, and `kicadspice ui --stop` stops it

#### Scenario: Port stays the same for a root
- **WHEN** a server for `boards/amp` ran on port 8001, was stopped, and the user runs `kicadspice ui boards/amp` while 8001 is free
- **THEN** the new server listens on port 8001

#### Scenario: Server fails to start
- **WHEN** the server started by `kicadspice ui` exits before answering
- **THEN** the command exits with a nonzero status and names the log file with the server's output
