## ADDED Requirements

### Requirement: Requests only from loopback hosts and the server's own origin
The web server SHALL answer a request only when its `Host` header names a loopback host: `127.0.0.1`, `localhost` or `[::1]`, matched without regard to case, with or without a port. A request with any other `Host`, or with none, SHALL be rejected with status 403 and `{"error": <message>}`, whatever its path, the browser UI's own files included, and SHALL have no effect.

A request whose method is not `GET`, `HEAD` or `OPTIONS` and that carries an `Origin` header SHALL be accepted only when that origin is the server's own: `http://` followed by the request's `Host`, matched without regard to case. Any other origin, including `null`, SHALL be rejected with status 403 and SHALL have no effect. A request without an `Origin` header SHALL NOT be rejected for its origin.

The browser UI served by the server, `kicadspice ui`, `POST /api/shutdown` with the stop token, and `kicadspice mcp` SHALL keep working.

#### Scenario: Loopback hosts are answered
- **WHEN** a client requests `GET /api/info` with `Host` `127.0.0.1:8000`, `localhost:8000` or `[::1]:8000`
- **THEN** the server answers it normally

#### Scenario: Rebound host is refused
- **WHEN** a request arrives with `Host` `evil.example:8000` for `GET /api/projects`, `PUT /api/projects/config` or `GET /`
- **THEN** the server answers 403 with an error message, and no config is written

#### Scenario: Missing host is refused
- **WHEN** a request arrives with no `Host` header
- **THEN** the server answers 403

#### Scenario: Cross-site write is refused
- **WHEN** a request `POST /api/projects/run` arrives with `Host` `127.0.0.1:8000` and `Origin` `https://evil.example`, or `Origin` `null`
- **THEN** the server answers 403 and no study runs

#### Scenario: The UI's own writes are accepted
- **WHEN** the browser UI served at `http://127.0.0.1:8000/` saves a config, so the request has `Host` `127.0.0.1:8000` and `Origin` `http://127.0.0.1:8000`
- **THEN** the save is accepted

#### Scenario: Local tools without an origin are accepted
- **WHEN** `kicadspice ui --stop` posts to `/api/shutdown` with the stop token, or `kicadspice mcp` saves a config, with `Host` `127.0.0.1:<port>` and no `Origin`
- **THEN** the request is accepted

#### Scenario: Cross-site reads are not blocked by origin
- **WHEN** a `GET` request has `Host` `127.0.0.1:8000` and `Origin` `https://evil.example`
- **THEN** the origin check does not reject it; the browser's same-origin policy keeps the other site from reading the answer
