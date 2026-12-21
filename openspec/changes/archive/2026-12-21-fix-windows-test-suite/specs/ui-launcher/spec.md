## MODIFIED Requirements

### Requirement: Server registry
Every running kicadspice web server SHALL be recorded in a registry file in the user's cache directory. This includes servers started by `kicadspice serve` as well as by `kicadspice ui`. Each record SHALL hold:
- the server's resolved root;
- its port;
- its process id;
- a random stop token.

A server SHALL add its record once it is accepting connections, and SHALL remove it when it exits normally. Being stopped by SIGTERM, or on Windows by Ctrl+Break (SIGBREAK), counts as a normal exit. The registry file SHALL be readable and writable only by the user, where the operating system supports that. Concurrent updates SHALL NOT lose another server's record. A record whose server does not answer, or whose server reports a different root, SHALL be treated as stale and removed when it is next read.

#### Scenario: Serve registers itself
- **WHEN** a user starts `kicadspice serve --root <dir> --port 8123`
- **THEN** the registry holds a record for `<dir>` on port 8123 until that server exits

#### Scenario: Stopped with SIGTERM
- **WHEN** a running `kicadspice serve` receives SIGTERM
- **THEN** the server shuts down and its record is removed from the registry

#### Scenario: Stopped with Ctrl+Break on Windows
- **WHEN** a running `kicadspice serve` on Windows receives Ctrl+Break (SIGBREAK)
- **THEN** the server shuts down and its record is removed from the registry

#### Scenario: Stale record
- **WHEN** the registry holds a record for a root whose server was killed
- **THEN** the next `kicadspice ui` for that root removes the record and starts a new server
