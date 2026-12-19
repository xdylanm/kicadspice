## 1. Middleware

- [ ] 1.1 Add `ALLOWED_HOSTS` and an ASGI middleware in `src/kicadspice/web/server.py`, installed in `create_app`, implementing design decision 1: a loopback `Host` check on every HTTP request, and a same-origin check on requests other than `GET`, `HEAD` and `OPTIONS` that carry `Origin`. A refusal returns 403 `{"error"}`. Verify with the tests in 2.2.

## 2. Tests

- [ ] 2.1 Add an autouse fixture in `tests/conftest.py` that adds `"testserver"` to `server.ALLOWED_HOSTS`. Verify that the existing suite passes unchanged.
- [ ] 2.2 Add `tests/test_web_host.py` covering:
  - each spec scenario: loopback hosts with and without a port and in mixed case, `[::1]`, a rebound host on an API path, a write and `/`, a missing `Host`, a cross-site write and a `null` origin (with no config written and no run started), a same-origin write, a write without `Origin`, and a cross-site `GET` that is not refused;
  - one test that does not use the fixture, against a real `kicadspice serve` subprocess (or uvicorn on an ephemeral port), showing that `Host: evil.example` gets 403 while `127.0.0.1` works and the launcher's liveness check and `--stop` still succeed.

  Verify that the new tests pass.

## 3. Docs

- [ ] 3.1 Document both rules in `docs/api.md`, in its opening paragraph and the error list. Verify by reading.

## 4. Check

- [ ] 4.1 Run the full suite with ngspice 47: all tests pass and none are skipped.
- [ ] 4.2 Run `openspec validate host-check --strict`: the change is valid.
- [ ] 4.3 In the browser UI on a real server, open a project, save a config and run a study with no errors. Then confirm with curl that `-H 'Host: evil.example'` gets 403.
