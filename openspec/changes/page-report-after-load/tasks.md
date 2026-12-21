## 1. Page

- [ ] 1.1 Add `loading` to `pageState` in `src/kicadspice/web/static/sync.js`: while loading, report `project: null`, `version: null`, `unsaved: false`; verify with `tests/test_web_sync.py`
- [ ] 1.2 In `src/kicadspice/web/static/app.js`, keep the in-flight `openProject` load as `projectLoad`, include it in `reportState` and its watch, and await it in `onAction` and `onState` before answering; verify with source checks in `tests/test_web.py`

## 2. Check

- [ ] 2.1 Run the full suite with ngspice 47
- [ ] 2.2 End to end: a real MCP client with the Claude app's environment calls `ui_action select_study` on a project with a config and no page open; the opened page answers `applied`
