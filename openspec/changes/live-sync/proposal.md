## Why

An open kicadspice page learns of an outside change to its config only when the user presses Save ("The config changed on disk since it was loaded"), and sees results of runs it did not start only after a reload. With the MCP server (#101) an agent will change configs and run studies through the running server while the user watches the page, so the page has to follow those changes live. This is part B of #59; part C (#103) builds on its page-state reporting.

## What Changes

- A server-sent events stream, `GET /api/events?page=<id>`, that each open page subscribes to. It carries:
  - `hello` once the stream is open;
  - `config` (project, new version) when a config shown by the page changed: saved through the server by another page or by the MCP server, or written by any other process (an editor, `git checkout`, a script);
  - `result` (project, study, run id) when a study of the page's project gets a new latest result from a run through the server (another page, the MCP server).
- Page-state reporting: each page has a page id and reports the project it shows, the config version it holds and whether it has unsaved edits (`PUT /api/pages/{page_id}`), and says goodbye when it closes. The server keeps these page records; #101 uses them for `unsaved_pages` and #103 will use them to find the pages showing a project.
- The server detects outside config edits by checking the modification state of the configs that open pages show, about once a second (no new dependency).
- `PUT /api/projects/config` accepts an optional `X-Kicadspice-Page` header naming the saving page, and its response gains `"unsaved_pages": <int>`: the number of other open pages showing that project that had unsaved edits and were notified of this save. `POST /api/projects/run` accepts the same header, so a page is not sent its own result.
- Page behavior:
  - config changed, no unsaved edits: the page reloads the config quietly, keeping the selected study, the tab layout, and the results and runs of studies still in the config; the undo history is cleared, as on Reload, and a short status note says the config was reloaded;
  - config changed, unsaved edits: the page keeps its edits and shows the existing "changed on disk" banner (Reload / Overwrite) at once, instead of at Save;
  - result ready: the page shows the new result for that study as it does for latest results when a project opens (a running sweep is followed);
  - the page's own saves and runs never trigger a reload, banner or duplicate result on itself;
  - after the stream drops (server restart) the page reconnects and re-checks the config version and latest results; a hidden tab closes its stream and re-checks when shown again, so many open tabs do not exhaust the browser's connection limit.
- Shutdown (`kicadspice ui --stop`, Ctrl+C) still exits promptly with event streams open.
- Docs: `docs/api.md` (events, page state, `unsaved_pages`), `docs/usage.md` (live updates).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: new requirements for the events stream, page-state reporting, outside-change detection and the page's live reactions; "Load and save a project config" gains the `unsaved_pages` field and the immediate conflict banner; "Local web server" requires prompt shutdown with open streams.

## Impact

- Code: new `src/kicadspice/web/events.py` (event hub, page registry, config watcher); `web/server.py` (events and page routes, save/run hooks, lifespan watcher task); `web/runs.py` (an id for every kept result); `cli.py` (uvicorn graceful-shutdown timeout backstop); `static/app.js` and a new pure `static/sync.js` (event handling, quiet reload, page-state reports).
- API: one new streaming endpoint, two page endpoints, one optional request header, one additive response field (`unsaved_pages`) and one additive field (`run_id`) in latest-results entries. No breaking change.
- Dependencies: none new (SSE through Starlette's `StreamingResponse`, polling with `os.stat`).
- Tests: Python unit tests for the hub, registry and watcher; FastAPI `TestClient` tests of the stream; Node tests of `sync.js`.
- Out of scope: UI actions sent to pages (#103); results of `kicadspice run` on the command line, which the server never holds (see design Open Questions).
