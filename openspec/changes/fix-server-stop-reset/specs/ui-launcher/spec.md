## MODIFIED Requirements

### Requirement: List and stop servers
`kicadspice ui --list` SHALL print each live server's root and URL, one per line, and SHALL print nothing when none are running.

`kicadspice ui --stop [PATH]` SHALL stop the live server whose root is the one resolved from `PATH` (the current directory by default). `kicadspice ui --stop --all` SHALL stop every live server.

Stopping SHALL ask the server to shut down using its stop token, so the server ends normally and removes its scratch directory and its registry record.

A server SHALL be reported as stopped only once it no longer listens on its port, so that a new request to the port is refused, or once something other than a server for the same root answers there. A request that is reset, dropped or times out SHALL NOT count as proof that the server stopped. When the server has not stopped within 15 seconds, the command SHALL say so on standard error and exit with a nonzero status.

Stopping a root with no live server SHALL report that nothing was running and exit with status 0.

#### Scenario: List running servers
- **WHEN** servers are running for `boards/amp` and `boards/filter` and a user runs `kicadspice ui --list`
- **THEN** the output has one line for each, giving its root and URL

#### Scenario: Stop a server
- **WHEN** a user runs `kicadspice ui --stop boards/amp` while a server serves `boards/amp`
- **THEN** that server exits, its URL stops answering, and it no longer appears in `kicadspice ui --list`

#### Scenario: Nothing to stop
- **WHEN** a user runs `kicadspice ui --stop` in a folder with no running server
- **THEN** the command says no server is running for that folder and exits with status 0

#### Scenario: Port still resetting connections
- **WHEN** a user runs `kicadspice ui --stop` and the server's port, while closing, accepts connections and resets them
- **THEN** the command keeps waiting, and reports the server as stopped only once the port is closed

#### Scenario: Another server took the port
- **WHEN** a server that is being stopped closes its port and a server for another root starts on that port
- **THEN** the command reports the first server as stopped and leaves the other running
