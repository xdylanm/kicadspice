## Why

Since mcp-polish (#113), a page showing a project without a config reports that project (version `null`) and answers a UI action with `not_found`. But a page also reports its project the moment the user (or a `?project=` link) selects it, before its config has loaded. When `ui_action` opens a new tab and waits for a page, the server delivers the action to that page during the gap, and the page answers "not found … which has no config yet" for a project that does have a config. A second attempt works. Found while checking #112 end to end.

## What Changes

- A page reports `project: null` while it is loading the project it opened, and reports the project once the load ends (with its version, or with version `null` when the project has no config). A server waiting for a page (`wait_for_page`) therefore waits until the page is ready.
- As a backstop, a page that receives a UI action or a state request while a load is in progress finishes the load before answering.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "Page state reporting" — a page does not report a project it is still loading.

## Impact

- `src/kicadspice/web/static/sync.js` (`pageState` gains `loading`), `src/kicadspice/web/static/app.js` (track the in-flight project load; report and answer after it).
- Tests: `tests/test_web_sync.py`, `tests/test_web.py`.
