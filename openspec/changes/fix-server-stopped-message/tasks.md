## 1. Server

- [ ] 1.1 Send a `stopped` event on every open stream when the server shuts down normally (the stream loop ends because the server is stopping or the hub closed), and none when the client disconnects; verify with a test in `tests/test_web_events.py` that stops a running server with `/api/shutdown` while a stream is open and reads `stopped` before the stream ends.

## 2. Page

- [ ] 2.1 Add pure helpers in `sync.js` for the banner text from the server state and unsaved edits, and for comparing roots; verify with tests in `tests/test_web_sync.py` covering stopped (with and without unsaved edits), lost and moved.
- [ ] 2.2 Make `api()` turn a network failure into an error with the lost-connection explanation and a `network` flag; verify through the sync/template tests that no browser network text reaches the banner, and by reading the changed calls.
- [ ] 2.3 Handle `stopped`, the 5 s lost-connection timer, network errors, and a different root after `hello` in `app.js`, with the banners; check in the browser that stopping with `kicadspice ui --stop`, killing the server, restarting it on the same root, and starting another root on the same port each give the specified result, and that the template compile test passes.
- [ ] 2.4 Update `docs/usage.md` with a short note on what the page shows when the server stops or the connection is lost; verify it matches the behaviour.

## 3. Browser output

- [ ] 3.1 On Linux with a display and no `BROWSER`, open the browser with `xdg-open` detached from the terminal, falling back to `webbrowser` when `xdg-open` is missing; verify with tests in `tests/test_launcher.py` using fake openers (display set, `BROWSER` set, `xdg-open` missing, other platforms), and by running `kicadspice ui` from a terminal and seeing no GTK message.

## 4. Check

- [ ] 4.1 Run the full test suite and verify it passes, including `tests/test_workflows.py` (which opens the UI with a fake `BROWSER`).
