## Context

`find_kicad_cli()` returns `KICAD_CLI` or `shutil.which("kicad-cli")`, once per export, with no regard for the schematic. kicadspice already reads a schematic's saved version (`schematic_generator_version`, over `schematic_files`) and a kicad-cli's version (`kicad_cli_major_minor`), but only to explain a failure. A web-UI server serves every project under its root, and those may be saved by different KiCad versions. The KiCad plugin runs inside a specific KiCad, which knows where its own kicad-cli is.

## Goals / Non-Goals

**Goals:**
- Pick, per export, a kicad-cli that can read the schematic, from the plugin's hint, PATH and standard install folders.
- Keep `KICAD_CLI` an absolute override, with no version checks.
- Make KiCad usable when it is installed in a standard folder but not on PATH.
- Keep version checks cheap for a long-running server.

**Non-Goals:**
- Reading the test suite's `KICAD_CLI_<X>_<Y>` variables (test-only).
- Searching Linux install locations (distribution packages put kicad-cli on PATH; AppImages are wrappers the user configures).
- Making the web UI's kicad-cli status per project: it keeps reporting the kicad-cli chosen without a schematic.

## Decisions

- **`find_kicad_cli(schematic=None)`.** One entry point, optional schematic. Every export path (`export_netlist`, used by the CLI, web UI and MCP server, for whole designs and sheets) passes the root schematic; `kicad_cli_info` passes none. Signatures of `_run_export` / `_export_patched` are unchanged to limit conflicts with parallel work.
- **Candidate order:** `KICADSPICE_KICAD_CLI` (if an executable file), PATH, then standard installs. Duplicates (same `normcase(realpath)`, which also folds Windows 8.3 short names into long ones) are dropped. The plugin variable is not `KICAD_CLI` so it remains a preference.
- **Choosing among standard installs: the oldest new-enough one.** For a known saved version `S`, a qualifying install has version ≥ `S`; the one of major.minor `S` is by definition the oldest qualifying, so "prefer the matching major.minor, else the oldest new enough" is one rule: minimum qualifying version. The standard installs are listed oldest version folder first (ties: `%ProgramFiles%` before `%LOCALAPPDATA%`), and the first new-enough one is taken, so newer installs are not run at all. Rationale: the closest KiCad to the one that saved the file is the least likely to differ in netlist output. Hint and PATH candidates, in contrast, are taken in order if new enough (they express user/plugin intent).
- **Unknown saved version:** no version calls; hint, then PATH, then the standard install whose version *folder* name is newest (the newest can read the most). This keeps today's zero-cost behaviour.
- **No candidate new enough:** use the first candidate, so the export fails with the existing mismatch note; the note then lists the other candidates checked ("Also checked: …") with their versions or "version unknown". The versions usually come from the cache; a check that timed out during selection is not cached, so the note runs it again.
- **Version cache:** module-level dict keyed by `(normcase(realpath), st_mtime_ns, st_size)` → `(major, minor) | None`, guarded by a lock. Timeouts are not cached (an AppImage's first start may be slow). `kicad_cli_major_minor` stays uncached; the cached wrapper is used for selection and the note. `kicad_cli_info` keeps running `version` itself, because it is the server's periodic availability check.
- **Standard locations are a module function** (`installed_kicad_clis(environ, platform, applications)`), pure over its inputs so tests can simulate Windows/macOS layouts with tmp dirs. The test suite's autouse fixture replaces the hook that supplies them with an empty list (and deletes `KICADSPICE_KICAD_CLI`, clears the cache), so tests that empty PATH still see "not found" on a developer machine with KiCad installed; tests of the search opt back in.
- **Plugin:** `kicad_cli_path(kicad)` wraps `kicad.get_kicad_binary_path("kicad-cli")` in `try/except Exception` and returns `None` on failure or empty result; `with_kicad_cli(environ, kicad_cli)` returns a copy of the environment with `KICADSPICE_KICAD_CLI` set when KiCad gave a path, and `main()` passes that to `run_launcher` (whose signature is unchanged); the log entry gains a `kicad-cli:` line.

## Risks / Trade-offs

- [A successful export now runs `kicad-cli version` once per candidate per process when `KICAD_CLI` is unset] → cached by path/mtime/size; only when the schematic's version is known.
- [A running server keeps the environment it started with, so a new plugin hint is not seen] → the per-schematic search over PATH and standard folders covers it; documented.
- [Folder names in `KiCad\<ver>` could be misleading] → only used for ordering when the saved version is unknown; selection for a known version uses `kicad-cli version`.
- [Existing tests could pick a real KiCad by accident] → autouse fixture stubs standard installs and the plugin variable.

## Migration Plan

None; behaviour with `KICAD_CLI` set is unchanged.
