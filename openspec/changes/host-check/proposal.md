## Why

`kicadspice serve` listens on 127.0.0.1 only, but it accepts any `Host` header and any `Origin`. Two kinds of web page on another site can therefore reach the local API through the user's browser:

- **DNS rebinding.** A site can make its own domain resolve to 127.0.0.1, so its page talks to the local server as if it were same-origin. It can then read and write the whole API: configs, runs, results, and the page registry and event stream that the pending live-sync change adds. The `Host` header the server receives is the attacker's domain.
- **Cross-site requests.** Without any rebinding, a page on another site can still send a state-changing request, such as a form POST or a "simple" `fetch`, to `http://127.0.0.1:<port>/api/...`. The browser blocks it from reading the answer, but the request still runs. Its `Host` is legitimate, while its `Origin` names the other site.

The agent adapter (#101) makes the API the main way to drive kicadspice, so it should only answer kicadspice's own clients.

## What Changes

- The server answers a request only when its `Host` header names a loopback host: `127.0.0.1`, `localhost` or `[::1]`, with any port. Any other `Host`, or none, gets `403 {"error": ...}`. This applies to every path, the UI's static files included.
- A request that can change state (any method other than `GET`, `HEAD` and `OPTIONS`) and carries an `Origin` header is accepted only when that origin is the server's own, `http://` plus the request's `Host`. A request without `Origin` is accepted: the launcher, `kicadspice mcp`, curl and other local tools don't send one. Any other origin, including `null`, gets `403`.
- `docs/api.md` documents both rules.
- Unchanged: the browser UI, `kicadspice ui` and its liveness checks, `POST /api/shutdown` with its token, and the `kicadspice mcp` adapter. All of them send a loopback `Host`, and either their own origin or no origin.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: a new requirement, "Requests only from loopback hosts and the server's own origin". It sits beside "Local web server", which is left unchanged so as not to clash with the pending live-sync change, which modifies it.

## Impact

- `src/kicadspice/web/server.py`: a small ASGI middleware added in `create_app`.
- `tests/conftest.py`: tests add FastAPI `TestClient`'s default host `testserver` to the allowed hosts. Production never allows it.
- Tests: a new `tests/test_web_host.py`.
- `docs/api.md`.
- No new dependencies.
