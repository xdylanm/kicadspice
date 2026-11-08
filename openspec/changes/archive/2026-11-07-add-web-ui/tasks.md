## 1. Setup

- [x] 1.1 Add `fastapi` and `uvicorn` to runtime dependencies and `httpx` to the `dev` extra in `pyproject.toml`; verify `pip install -e ".[dev]"` succeeds
- [x] 1.2 Create `src/kicadspice/web/` (`__init__.py`, `projects.py`, `server.py`, `static/`) and confirm the static files are included in a built wheel (`python -m build` or hatch, then list the wheel contents)
- [x] 1.3 Vendor the Vue 3 ES-module browser build into `static/vendor/` with its version recorded in a short note; verify the file is committed and loads from the served page

## 2. Project operations (no HTTP)

- [x] 2.1 Implement root confinement helper (resolve + `is_relative_to`, rejecting `..` and symlink escapes) and verify unit tests cover both escape forms
- [x] 2.2 Implement project listing (recursive `.kicad_sch` scan with `has_config` / `has_netlist`) and verify tests against `tests/assets` and a schematic without a config
- [x] 2.3 Implement create-config (seeded `op` study, refuses overwrite, missing schematic error) and verify the written file passes `validate_config` and is accepted by `kicadspice run`
- [x] 2.4 Implement load/save with mtime-ns version token, `validate_config` on save, atomic replace and 4-space indent; verify tests for round-trip preservation (`tran`, `sources`, `description`), invalid config not written, conflict refused, explicit overwrite succeeds
- [x] 2.5 Implement netlist introspection via netlistmod (`nets()` names and spellings, element designators) returning `available: false` with a reason when missing or unreadable; verify against `basic_R_divider` (`/Vout`, `R1`, `R2`, `V1`) and a project with no `.cir`
- [x] 2.6 Implement single-study run (load, validate, `resolve_netlist`, `run_study`; reject non-`op`) and verify an `op` study returns the voltage and a `tran` study is rejected

## 3. HTTP API and `serve` command

- [x] 3.1 Implement the FastAPI app factory exposing the `/api` endpoints from design decision 4 with the status codes specified (400/404/409/422); verify TestClient tests for each endpoint including path escape rejection
- [x] 3.2 Serve `index.html` and static assets from `/`; verify `GET /` returns the page
- [x] 3.3 Add the `serve` subparser (`--root` required, `--port` optional, bound to `127.0.0.1` only, lazy import of the web package, URL printed); verify `kicadspice serve` with a missing root exits nonzero naming the directory, and that `kicadspice run` still works without importing the web dependencies

## 4. Browser UI

- [x] 4.1 Build the two-panel layout (left: project selector, study list with checkboxes and status icons, Run selected / Run all; middle: study editor and results) with a draggable splitter; verify in a browser at desktop width
- [x] 4.2 Implement project open/create flow from the listing (create offered when no config exists); verify by creating a config for a schematic in a scratch root and reloading it
- [x] 4.3 Implement the study editor for `op` studies: id, name, probe chips with netlist autocomplete plus free text, parameter rows (`ref` autocomplete, `value`, `params` key/value pairs), add/delete study, unsaved-changes indicator, validation message on rejected save, and the "no netlist yet" notice; verify against `basic_R_divider`
- [x] 4.4 Show non-`op` studies read-only with their type, unrunnable, and unchanged by saves; verify by loading a config that contains a `tran` study and saving an edit to another study
- [x] 4.5 Implement save with the conflict flow (Reload / Overwrite); verify by editing the file externally between load and save
- [x] 4.6 Implement Run selected / Run all as sequential per-study requests (save first when dirty, live status, failure does not stop the loop) and the results table (net, value in volts, or error message); verify with a config with one good study and one with a bad probe

## 5. Documentation and final checks

- [x] 5.1 Document `kicadspice serve` (flags, root, loopback-only, UI walkthrough) in `docs/usage.md` and the API in `docs/api.md`; verify the examples match the implemented behavior
- [ ] 5.2 Run the full test suite locally and confirm the CI workflow passes with the new dependencies (add nothing to CI unless the install step needs it)
- [x] 5.3 Manual end-to-end check in a browser on `tests/assets/basic_R_divider`: create/load, add an `op` study with a parameter override, run all, read the results table, edit externally and confirm the conflict prompt
