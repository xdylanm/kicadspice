## MODIFIED Requirements

### Requirement: Server registry
Every running kicadspice web server SHALL be recorded in a registry file in the user's cache directory. This includes servers started by `kicadspice serve` as well as by `kicadspice ui`. Each record SHALL hold:
- the server's resolved root;
- its port;
- its process id;
- a random stop token.

A server SHALL add its record once it is accepting connections, and SHALL remove it when it exits normally. The registry file SHALL be readable and writable only by the user, where the operating system supports that. Concurrent updates SHALL NOT lose another server's record. A record whose server does not answer, or whose server reports a different root, SHALL be treated as stale and removed when it is next read.

Concurrent updates SHALL be safe on Windows as well as POSIX. An update SHALL wait for the registry lock rather than fail when the lock file is being released by another process, and SHALL retry briefly when the registry file is transiently in use by another process. An update SHALL fail, without writing, when it cannot read an existing registry file; it SHALL NOT treat an unreadable file as empty and overwrite the records in it. A missing registry file SHALL be treated as empty. A registry file that does not hold valid registry JSON SHALL be treated as empty and replaced by the next update. When the lock cannot be taken in time, the error SHALL name the lock file and, where there was one, the underlying operating system error.

#### Scenario: Serve registers itself
- **WHEN** a user starts `kicadspice serve --root <dir> --port 8123`
- **THEN** the registry holds a record for `<dir>` on port 8123 until that server exits

#### Scenario: Stale record
- **WHEN** the registry holds a record for a root whose server was killed
- **THEN** the next `kicadspice ui` for that root removes the record and starts a new server

#### Scenario: Simultaneous registrations on Windows
- **WHEN** twelve servers register at the same moment on Windows
- **THEN** the registry holds all twelve records and no registration raises an error

#### Scenario: Lock released while another update waits
- **WHEN** creating the lock file fails on Windows with a permission error because another holder is deleting it
- **THEN** the update waits and retries, and completes once the lock is free

#### Scenario: Registry briefly in use
- **WHEN** replacing or reading the registry file fails on Windows with a permission error that clears within a moment
- **THEN** the update retries and completes, and no temporary file is left behind

#### Scenario: Unreadable registry is not overwritten
- **WHEN** an update cannot read the existing registry file
- **THEN** the update fails and the file still holds every record it held before

#### Scenario: Corrupt registry is replaced
- **WHEN** the registry file holds invalid JSON and a server registers
- **THEN** the registry is rewritten holding that server's record
