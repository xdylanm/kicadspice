## Context

Each page holds an `EventSource` on `/api/events` (`app.js`, `connectEvents`). The server's stream loop ends when `stopping()` is true (uvicorn's `should_exit`, set by Ctrl+C, SIGTERM and `/api/shutdown`) or the hub is closed; uvicorn then waits up to 3 s for responses to finish. Today a page never learns why the stream ended. It keeps reconnecting; failing `fetch` calls surface the browser's `TypeError` text through `fail()`. After reconnecting, `recheck()` loads the config and treats a 404 as "removed", which is how a server for another root on the same port produces "no longer exists on disk". The page fetches `/api/info` (the server's root) once at start. The launcher opens the browser with `webbrowser.open`, whose browser process inherits the terminal's stderr; `_xdg_open` already runs `xdg-open` detached with its stdio on `DEVNULL`.

## Goals / Non-Goals

**Goals:** tell an intentional stop from a lost connection and say what to do next; never show raw network errors; keep browser output out of the terminal.

**Non-Goals:** keeping run results across restarts (#91); keeping unsaved edits across a stop; a page that was hidden (stream closed) when the server stopped gets `stopped` (it will see "connection lost" when shown, which is still accurate and actionable).

## Decisions

- **`stopped` frame from the stream loop.** When the loop ends because `stopping()` became true or the hub closed, yield `stopped` before returning. Ending on a client disconnect sends nothing. Alternative: a separate broadcast in `hub.close()`. The loop already observes both conditions, and `hub.close()` runs after uvicorn has stopped waiting on streams, so the loop is the reliable place.
- **Page state.** One reactive `serverState`: `"ok"`, `"stopped"`, `"lost"` or `"moved"` (another root), with a banner per state placed with the existing banners. `stopped` and `moved` close the stream and cancel the reconnect timer; `lost` keeps the existing reconnect behaviour.
- **When to show "lost".** Start a 5 s timer on a stream `error`; `hello` cancels it. A request that fails with a network error (`fetch` rejects, as opposed to an HTTP error status) sets `lost` immediately. `api()` turns such a rejection into an error with the lost-connection explanation and a `network` flag, so every existing `fail()` call shows the explanation without change. In `stopped` or `moved`, the same errors show that state's text instead.
- **Detecting another root.** On `hello`, fetch `/api/info` before `recheck()`. If its root differs from the one the page loaded with, set `moved` and skip `recheck()`, so no "removed" message appears. When the page started without a known root (the first `/api/info` failed), take the root from the first successful one.
- **Wording.** The page knows the project path, so the restart hint names it: `kicadspice ui <project path>` (root-relative), or the "Open in kicadspice" button in KiCad. The exact text is decided in implementation and kept short.
- **Pure logic in `sync.js`.** The choice of banner text from (state, unsaved edits) and the root comparison go in `sync.js` as pure functions, so `tests/test_web_sync.py` can test them under Node as for the existing sync helpers.
- **Browser on Linux.** In `open_in_browser`, when on Linux with `DISPLAY` or `WAYLAND_DISPLAY` set and no `BROWSER`, call `_xdg_open` with the current environment. If it raises `BrowserUnavailable` because `xdg-open` is not installed, fall back to `webbrowser`; any other failure is reported as today. Alternative: redirect file descriptor 2 around `webbrowser.open`. That is process-wide and races with other threads (the MCP server), so it was rejected.

## Risks / Trade-offs

- [uvicorn ends a stream before `stopped` is flushed] → the loop checks `stopping()` every 0.5 s and the graceful timeout is 3 s; a test stops a real server with `/api/shutdown` and checks that the open stream received `stopped`.
- [`xdg-open` behaves differently from `webbrowser` on some desktops] → it is already the path used when the session variables are recovered; the fallback covers a missing `xdg-open`.
- [A page that was hidden while the server stopped shows "lost" instead of "stopped"] → accepted (Non-Goals); its message still says how to start the server.
