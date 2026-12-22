## Why

When a UI server stops while its browser tab is still open, the page shows confusing messages ([#136](https://github.com/xdylanm/kicadspice/issues/136)): the browser's own text, "NetworkError when attempting to fetch resource.", or, when another kicadspice server has since started on the same port for a different folder, that the project's config "no longer exists on disk". The page can't tell an intentional stop from a lost connection, so it can't say what happened or what to do next. Running `kicadspice ui` from a terminal also prints the browser's GTK message there.

Source: https://github.com/xdylanm/kicadspice/issues/136

## What Changes

- The server sends a `stopped` event on every open page stream when it shuts down normally (Ctrl+C, a terminate signal, `kicadspice ui --stop`, the KiCad plugin).
- On `stopped`, the page stops reconnecting and says the server has stopped and the tab can be closed. It says saved configs are kept and run results are not (results live only in the server until #91), or, with unsaved edits, that those edits will be lost.
- When the connection breaks without `stopped`, the page says the connection was lost, that it keeps retrying, and how to start the server again. Failed requests show that explanation instead of the browser's network error text. The banner goes away when the same server root is back.
- When the stream reopens on a server for a different root, the page says the address now serves a different folder and to reload, instead of reporting the config as missing from disk.
- On Linux with a display, `kicadspice ui` opens the browser with `xdg-open`, its output kept out of the terminal, so the GTK message no longer appears. `BROWSER` and other platforms behave as before.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `web-ui`: "Live update stream" gains the `stopped` event; a new requirement, "Server stopped and connection lost notices", covers what the page shows.
- `ui-launcher`: a new requirement, "Browser output stays out of the terminal".

## Impact

- `src/kicadspice/web/server.py` (event stream), `src/kicadspice/web/events.py` if the frame is built there.
- `src/kicadspice/web/static/app.js` (stream handling, request errors, banner), `src/kicadspice/web/static/sync.js` for any pure helpers, `app.css` if the banner needs a style.
- `src/kicadspice/launcher.py` (`open_in_browser`).
- Tests: `tests/test_web_events.py`, `tests/test_web_sync.py`, `tests/test_launcher.py`, and the template compile test.
- `docs/usage.md`: a short note on what the page shows when the server stops.
