## Context

`reportState` in `app.js` reports `pageState({project: selectedPath, version})` whenever the selected path, the loaded version or the unsaved flag changes. `openProject` sets `config` to null and then awaits `loadConfig`. Between the two, the page reports the project with version `null`, which since mcp-polish means "this project has no config" and makes the page a target for UI actions, answering `not_found`. The server's `wait_for_page` delivers to the first page whose record shows the project, so an agent-opened tab gets the action during that gap.

## Goals / Non-Goals

**Goals:** an agent's action waiting for a page reaches a page that has loaded the project; a page never answers "no config yet" for a project whose config it is about to load.

**Non-Goals:** changing the server's routing or the meaning of version `null`; handling a config created elsewhere while a load is in flight (already covered by the `config` event path).

## Decisions

- **Report no project while loading** (in `pageState`, a pure function in `sync.js`, so it is unit-tested): `loading: true` gives `{project: null, version: null, unsaved: false}`. The page counts as showing nothing, so the server keeps waiting; when the load ends the watch reports the project. Alternative considered: a server-side "loading" flag in the page record — rejected as an API change for a page-local state.
- **Await an in-flight load before answering** an `action` or `state` event. Covers an action already routed to the page (e.g. the user switches project in a page that was showing it). The server already waits for replies with a timeout, and a load is one config request.
- `openProject` keeps a `projectLoad` promise for the current load; only the latest load clears it.

## Risks / Trade-offs

- A page whose config request hangs reports no project until it fails; the action then times out as `no_answer` rather than `not_found`. Acceptable: the request fails within the normal fetch errors.
