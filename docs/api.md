# HTTP API

Served by `kicadspice serve` under `/api` (interactive docs at `/api/docs`).
A project is identified by the root-relative POSIX path of its `.kicad_sch`
(`path`); its config is the sibling `<name>.json`. Errors are
`{"error": "<message>"}`: `400` for a path outside the root or a non-`op`
run, `404` for a missing schematic/config/study, `409` for an existing config
or a save conflict, `422` for an invalid config.

| Request | Response |
|---|---|
| `GET /api/info` | `{"root"}`: the resolved `--root` (the UI keys its stored layouts by it) |
| `GET /api/projects` | `[{"path", "has_config", "has_netlist"}]` |
| `POST /api/projects` `{"path"}` | `201 {"config", "version"}`: creates `<name>.json` with one empty `op` study |
| `GET /api/projects/config?path=` | `{"config", "version"}` |
| `PUT /api/projects/config?path=` `{"config", "version", "overwrite"?}` | `{"version"}`; validates first; `409` when `version` is stale unless `overwrite` |
| `GET /api/projects/netlist?path=` | `{"available": true, "nets", "components"}` or `{"available": false, "reason"}` |
| `POST /api/projects/run` `{"path", "study_id"}` | one study result as printed by `kicadspice run --json`: `{"id", "name", "status", "probes" \| "error"}` |

`version` is an opaque token (the config file's mtime in nanoseconds); send
back the one you last received. `run` executes the study as saved on disk.

```bash
curl -s 'http://127.0.0.1:8000/api/projects/config?path=basic_R_divider/basic_R_divider.kicad_sch'
curl -s -X POST http://127.0.0.1:8000/api/projects/run \
  -H 'Content-Type: application/json' \
  -d '{"path": "basic_R_divider/basic_R_divider.kicad_sch", "study_id": "op"}'
```
