## 1. kicad-cli selection

- [ ] 1.1 Add `installed_kicad_clis(environ, platform, applications)` for Windows (`%ProgramFiles%`, `%LOCALAPPDATA%\Programs`) and macOS (`/Applications/KiCad*/KiCad.app`) in `src/kicadspice/kicad.py`
- [ ] 1.2 Add the per-executable `kicad-cli version` cache (path, mtime, size; timeouts not cached)
- [ ] 1.3 Extend `find_kicad_cli(schematic=None)`: `KICAD_CLI` override, then `KICADSPICE_KICAD_CLI`, PATH, standard installs; choose by the schematic's saved version; update `NOT_FOUND`
- [ ] 1.4 Pass the schematic from `export_netlist` (whole design and sheets)
- [ ] 1.5 List the other candidates checked in the newer-schematic note; use the cache there

## 2. KiCad plugin

- [ ] 2.1 Ask kipy for `get_kicad_binary_path("kicad-cli")` (failures tolerated), pass it to the launcher as `KICADSPICE_KICAD_CLI`, record it in the log

## 3. Tests

- [ ] 3.1 Autouse fixture: no standard installs, no `KICADSPICE_KICAD_CLI`, empty version cache
- [ ] 3.2 Unit tests: standard locations (Windows via env vars, macOS via a tmp Applications folder, Linux none), selection order and fallbacks, unknown version, not found, cache, mismatch note with checked installs
- [ ] 3.3 Plugin tests: hint passed to the launcher environment and logged; query raising
- [ ] 3.4 End-to-end Windows test: only KiCad 9.0 on PATH, KiCad 10.0 asset exports with 10.0 from `%LOCALAPPDATA%\Programs\KiCad`

## 4. Docs and checks

- [ ] 4.1 Document the selection order in `docs/usage.md` and `kicad_plugin/README.md`
- [ ] 4.2 Run the full test suite and `openspec validate --strict`
