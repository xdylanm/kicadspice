## Why

Studies are defined in a JSON file and run with `kicadspice run`. Authoring means hand-editing JSON, remembering exact net names (`/Vout`) and component refs, and reading results as terminal text. A small browser UI makes creating a project, editing studies, and running them direct, and a local server with a JSON API is also the foundation for running kicadspice remotely later.

## What Changes

- Add a `kicadspice serve --root DIR [--port N]` subcommand that starts a local web server bound to `127.0.0.1` only (no auth, no remote binding) and serves a browser UI.
- UI layout follows the Vitest UI / VS Code pattern: study list and run controls in a left panel; the selected study's editor and results in the middle panel.
- Project create/load, confined to `--root`: list schematics under the root; "create" writes `<name>.json` beside an existing `.kicad_sch`; "load" opens an existing `<name>.json`.
- Add/edit/delete studies of type `op` (id, name, probes, parameters with `ref` / `value` / `params`). Studies of any other type are shown read-only and preserved unchanged on save, as are unrecognized fields (`description`, `sources`, `analysis`, ...).
- Probe entry with autocomplete from the netlist's nets, and parameter `ref` autocomplete from its components; free text is always accepted, and a missing `.cir` degrades to free text with a notice.
- Run selected / run all `op` studies, one request per study, with live per-study status; results shown as a table of probed nets and their voltages.
- Saves refuse to overwrite a config that changed on disk since it was loaded (offering Reload or Overwrite) and validate with the existing config validation.
- New dependencies: FastAPI and uvicorn (runtime), httpx (dev, for API tests). The Vue 3 browser build is vendored in the package; no Node toolchain.

## Capabilities

### New Capabilities
- `web-ui`: local web server and browser UI for creating/loading a project config, editing `op` studies, running studies, and viewing probe results.

### Modified Capabilities

None. Config format, validation and study execution (`cli-node-voltage`) are reused unchanged.

## Impact

- New package `src/kicadspice/web/` (server, API, static UI assets); `serve` subcommand added to `src/kicadspice/cli.py`.
- `pyproject.toml`: new runtime and dev dependencies; static assets included in the wheel.
- Tests: API tests against the existing `tests/assets` projects (CI already provides ngspice); docs in `docs/usage.md` and `docs/api.md`.
- Non-goals: remote access/auth, `tran` study editing or running, plotting, persisting results, watching the netlist or config for changes, project deletion/renaming.
