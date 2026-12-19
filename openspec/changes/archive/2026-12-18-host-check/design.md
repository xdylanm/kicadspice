## Context

`create_app` builds the FastAPI app: the API under `/api`, plus the UI's static files mounted at `/`. It has no middleware today. Its clients:

- **The browser UI.** It is served by the app itself, so it sends `Host: 127.0.0.1:<port>` (or `localhost:<port>` if the user typed that) and, on writes, `Origin: http://<same host>`.
- **The launcher.** `launcher.serves_root` calls `GET /api/info`, and `_stop_one` calls `POST /api/shutdown`, both through urllib to `127.0.0.1`: a loopback `Host` and no `Origin`.
- **`kicadspice mcp`** (pending, #101): urllib to `127.0.0.1`, likewise.
- **Tests:** FastAPI `TestClient`, which sends `Host: testserver`, at 25 call sites, plus the pending branches' tests.

## Goals / Non-Goals

**Goals:**
- Block DNS rebinding: refuse any non-loopback `Host`.
- Block cross-site writes: refuse state-changing requests from another origin.

**Non-Goals:**
- Authentication between local processes. Any local process can still reach the API, as today. The stop token stays the only secret.
- CORS headers. None are added, so cross-site reads stay blocked by the browser, as today.

## Decisions

### 1. A small ASGI middleware, not Starlette's `TrustedHostMiddleware`

`TrustedHostMiddleware` covers only the `Host` half. It answers with a plain-text 400 and fixes its host list when the app is built. A dozen lines of our own middleware does both checks, answers with the API's usual `{"error"}` JSON and status 403, and reads the allowed hosts at request time, so tests can add `testserver` (decision 3).

- **Host:** taken from the request's `Host` header. The port is stripped, an IPv6 literal is kept in brackets, and the name is lower-cased. The result must be in `ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}`. Any port is accepted: a rebinding page's `Host` is its own domain, so the port adds nothing. A missing `Host` is refused, since no browser sends a request without one.
- **Origin:** checked only when the method is not `GET`, `HEAD` or `OPTIONS`. The request is refused when `Origin` is present and differs, case-insensitively, from `http://` plus the `Host` header. A missing `Origin` passes, because local tools don't send one. Browsers send `Origin` on every cross-origin POST, PUT and DELETE, and on same-origin ones too.
- The middleware applies to every HTTP request, the static UI included.

### 2. Why also check Origin

A Host check stops rebinding, but not an ordinary cross-site form POST or simple `fetch` to `http://127.0.0.1:<port>/...`. Its `Host` is genuinely `127.0.0.1`. The browser blocks that page from reading the response, but the request runs. Today that could start a run, or overwrite a config if the body parsed. A same-origin check on writes closes it at no cost to legitimate clients.

### 3. Tests: allow `testserver` through a conftest fixture

The middleware reads the module-level `ALLOWED_HOSTS` on each request. An autouse fixture in `tests/conftest.py` monkeypatches it to add `"testserver"`. Production code never contains that name, and the new tests send explicit `Host` headers to exercise refusal. Subprocess tests (launcher, `serve`) use real loopback hosts and are unaffected. The fixture also covers the pending live-sync and mcp-server branches once they merge, since their tests use `TestClient` too.

## Risks / Trade-offs

- **[A user who reaches the UI through another name (a hosts-file alias, or a LAN address through an SSH tunnel)]** is now refused. The server already binds loopback only, so a tunnel delivers `Host: localhost:<port>` or `127.0.0.1:<port>` when the URL uses those names. → The 403 message names the allowed hosts and the address to use.
- **[A browser extension or proxy that strips `Origin`]** makes the Origin check pass. That's acceptable, since the Host check still applies.
