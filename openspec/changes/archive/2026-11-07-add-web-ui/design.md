## Context

Study configs are plain JSON read by `load_config` / `validate_config` / `resolve_netlist` and executed by `run_study(netlist_path, study, output_dir)` in `src/kicadspice/cli.py`, which already returns `{id, name, status, probes|error}`. There is no write path, and nothing lists nets or components. netlistmod exposes `Netlist.nets()` (each net has `name` and `spellings`) and `Netlist.elements()` (each element has a `designator`). Existing configs carry fields the UI does not edit (`description`, `tran` studies, `sources`). See proposal.md for motivation.

```
 Browser (Vue, no build)  <--JSON/HTTP-->  FastAPI (127.0.0.1) --> load/validate/run_study
   left: study list + run                       |                        |
   middle: editor + results                     +--> --root dir          +--> ngspice (batch)
```

## Goals / Non-Goals

**Goals:**
- A thin JSON API over existing functions; no duplicated config validation or netlist parsing.
- The UI edits the parsed JSON, so unknown content round-trips.
- API shaped so a later remote/async version is additive.

**Non-Goals:**
- Auth, remote binding, TLS.
- Async job queue, streaming progress, or persisted results.
- `tran`/`sources` editing; plotting.
- Frontend build tooling or TypeScript.

## Decisions

**1. FastAPI + uvicorn serve a JSON API and static files from one process.** `kicadspice serve` starts uvicorn programmatically, bound to `127.0.0.1` with no host option. Alternatives: Flask (lighter, but FastAPI's generated OpenAPI schema helps the remote step); NiceGUI/Streamlit (weak fit for file browsing and nested JSON editing while preserving unknown fields).

**2. Vue 3 browser build, vendored, no bundler.** The ES-module build lives in `src/kicadspice/web/static/vendor/` and is imported from the page, so the UI works offline and CI/packaging need no Node. The layout holds substantial cross-pane client state (selection, per-row run status, dirty flag, conflict state, nested editable rows), where htmx fragment swaps would be awkward. Alternatives: Alpine (clumsy for nested rows), SPA with Vite/TypeScript (toolchain cost for four views; the API is unchanged if adopted later).

**3. Paths are root-relative; every one is resolved and checked.** The API identifies a project by its root-relative schematic path (POSIX separators). A single helper resolves `root / path`, calls `resolve()` and requires `is_relative_to(root.resolve())`, rejecting `..` and symlink escapes with 400. This follows the "resolve relative to a configurable root, never hardcode absolute paths" rule.

**4. API surface** (all under `/api`):
- `GET /projects` → `[{path, has_config, has_netlist}]` (recursive scan for `*.kicad_sch`; sibling `.json` / `.cir` by stem).
- `POST /projects` `{path}` → creates `<stem>.json` (decision 6); 409 if it exists, 404 if no schematic.
- `GET /projects/config?path=` → `{config, version}`.
- `PUT /projects/config?path=` `{config, version, overwrite?}` → `{version}`; 422 `{error}` on validation failure, 409 on version mismatch unless `overwrite`.
- `GET /projects/netlist?path=` → `{available, nets, components}` or `{available: false, reason}`.
- `POST /projects/run` `{path, study_id}` → one `run_study` result; 400 for non-`op`.
Paths travel as query/body values (not URL path segments) to avoid slash/encoding ambiguity. Endpoint handlers are plain `def` so FastAPI runs ngspice in its thread pool and the event loop stays free.

**5. Version token = file mtime in nanoseconds (`st_mtime_ns`) as a string.** Cheap and sufficient for "did it change since I loaded it". Save compares it to the current value before writing, then returns the new one. Alternative: content hash — more robust against touch/no-op rewrites but needs the content read each save; mtime is enough and the explicit-overwrite escape hatch covers false positives. The check-then-write window is not atomic; acceptable for a single local user.

**6. Create seeds one `op` study.** `validate_config` requires a non-empty `studies` list, so an empty new config would be rejected by the CLI. The new file is `{"project": "<stem>.kicad_sch", "studies": [{"id": "op", "name": "Operating point", "type": "op", "probes": []}]}`. Alternative: relax validation to allow zero studies — rejected as a change to the existing `cli-node-voltage` contract.

**7. Save writes the validated config with `validate_config`, atomically.** The server calls the existing `validate_config` (no copy of its rules), then writes to a temp file in the same directory and `os.replace`s it, formatted with 4-space indent like the existing assets. Key order is preserved (the client sends the object it received, edited in place). Hand formatting beyond that is not preserved.

**8. Run reads the saved file; the UI saves first.** `POST /projects/run` loads the config from disk, validates, resolves the netlist with `resolve_netlist` and calls `run_study` for the named study, with `output_dir` = the config's directory (unused for `op`). Run therefore always reproduces what `kicadspice run` would do on that file. If the UI has unsaved edits it saves before running (hitting the conflict flow if the file changed). Alternative: post the in-memory study and run it unsaved — rejected because the results would not correspond to any file on disk.

**9. Client-side run orchestration.** Run selected / all is a client loop issuing `POST /projects/run` sequentially, updating each row's status (`idle → running → ok|error`) and its results as responses return. A failed or errored study does not stop the loop. Results live in client state only.

**10. Netlist introspection reuses netlistmod.** The nets endpoint loads the resolved `.cir` through `Netlist.load(..., dialect=Dialect.NGSPICE)` and returns one entry per net, spelled as written (`Net.name` is netlistmod's case-folded canonical name and `spellings` lists every case variant, so listing them all would show a net several times; SPICE names are case-insensitive, so either form probes the same node), and element designators. The UI offers these in its own anchored dropdown rather than a native `<datalist>` (whose popup placement the page cannot control) and hides suggestions already in use: probes already added, and component refs already used by another `parameters` entry (compared case-insensitively). No netlist text is parsed in kicadspice. Load or resolve failures return `available: false` with the reason; they never fail the request.

**11. New package layout.** `src/kicadspice/web/` holds `server.py` (app factory taking a root), `projects.py` (path confinement, listing, create, load/save, netlist info; pure functions over `Path`s so they test without HTTP), and `static/` (`index.html`, `app.js`, `app.css`, `vendor/`). `cli.py` gains the `serve` subparser, importing the web package lazily so `kicadspice run` does not require the web dependencies at import time.

## Risks / Trade-offs

- [Unauthenticated server can run ngspice and write files under the root] → loopback-only binding with no host option; root confinement; document that remote use needs auth first.
- [Config rewritten on save loses hand formatting/comments (JSON has none)] → preserve key order and unknown fields; accept reformatting to 4-space indent.
- [Check-then-write race on the mtime token] → single local user; atomic replace prevents torn files.
- [`.kicad_sch` scan of a large root is slow] → recursive glob on request; fine for project-sized trees, revisit if needed.
- [Seeded default study surprises users] → clearly named `op`/`Operating point` and deletable from the UI as long as another study remains (validation requires at least one study).
- [Vendored Vue ages] → pin and record the version in `static/vendor/`; replace deliberately.
- [No JS unit tests in v1] → keep logic thin on the client, test the API thoroughly, and verify the UI manually in a browser.

## Open Questions

- Default port (proposal assumes `8000`; any free port works so long as `--port` overrides it).
- Whether `serve` should open the browser automatically (default: no, just print the URL).
