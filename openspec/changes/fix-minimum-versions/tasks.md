## 1. KiCad minimum

- [ ] 1.1 `find_kicad_cli`: pass over candidates known to be older than 9.0, for a known and an unknown saved version
- [ ] 1.2 `export_netlist`: fail with a `KicadCliError` when the chosen kicad-cli is older than 9.0, before anything is written
- [ ] 1.3 `kicad_cli_info`: report a too-old kicad-cli as unavailable with the same reason
- [ ] 1.4 Tests: selection, `KICAD_CLI`, unreadable versions, one check per export, sheet export, CLI, web UI and MCP; update the tests that expected no version check

## 2. ngspice minimum

- [ ] 2.1 `ngspice.py`: minimum, cached version, warning text and the "not found" message
- [ ] 2.2 `report_run`: print the warning once to stderr
- [ ] 2.3 Web server: `warning` in run responses and sweeps' latest results; banner in the page
- [ ] 2.4 MCP: `warning` in result summaries
- [ ] 2.5 `tests/support.py` uses the minimum and version from `src/`
- [ ] 2.6 Tests: success, failure, `--json`, sweep with jobs, unreadable version, timeout, web UI and MCP

## 3. Docs and checks

- [ ] 3.1 `docs/usage.md`, `docs/api.md`, `CHANGELOG.md`
- [ ] 3.2 Full test suite with KiCad 9.0, 10.0 and 11.0, a check in the browser, and `openspec validate fix-minimum-versions --strict`
