## Context

`find_kicad_cli` compares `kicad-cli version` only with the KiCad version that saved the schematic, and not at all when `KICAD_CLI` is set or the saved version is unknown. Versions are cached per executable, except a check that times out. Nothing in `src/` asks ngspice for its version; `tests/support.py` does, to skip tests. On Windows, `ngspice.exe -v` (the GUI build) opens a window and never exits; `ngspice_con.exe -v` takes about 0.1 s.

## Goals / Non-Goals

**Goals:** detect both minimums everywhere a netlist is exported or a study runs, with one definition of each minimum.

**Non-Goals:** blocking runs on an old ngspice, warning in the stimulus preview, maximum versions.

## Decisions

1. **Choosing and checking are separate steps.** `find_kicad_cli` prefers candidates that meet the minimum but still returns one when all are too old; `export_netlist` then checks the chosen one. So `KICAD_CLI` and "every candidate is too old" give the same error from one place. An unreadable version counts as usable, so a slow or broken `version` never blocks an export.
2. **At most one version check per candidate and export.** The check that times out isn't cached, so the export shares one lookup between choosing and checking; otherwise a slow AppImage could cost 20 s twice. The check comes after the sheet path is resolved, so a wrong path is still reported without running kicad-cli, and before anything is written.
3. **The error is a `KicadCliError`,** like "not found": no usable kicad-cli. The web endpoint then answers 503 and records kicad-cli as unavailable, and the background check (`kicad_cli_info`) reports the same reason, so the Export button and the MCP hint don't offer an export that must fail.
4. **ngspice's version is a separate call, not read from each run's log.** A failed run may leave no banner in its log, and the failing case is the one that matters. It is cached under a lock held during the check, so parallel callers run it once. A timeout is remembered too, unlike kicad-cli's: it only costs a warning, and the likely cause (the Windows GUI build) would repeat it on every run.
5. **The warning belongs to a run, not to `run_ngspice`.** `report_run` prints it once before the studies, and the web server adds it to the run response. Raising it from `run_ngspice` would repeat it for each sweep point. It isn't added to the `--json` document, whose shape stays as it is.
6. **One page banner, not a note in each tile.** A study can have many tiles and the cause is the machine, not the study. The banner is derived from the results shown, so it stays with a failed result; the existing message banner is cleared by the next save.

## Risks / Trade-offs

- [The first export with `KICAD_CLI` set takes about 0.5 s longer, or up to 20 s when `version` hangs] → once per process, except after a timeout.
- [On Windows, an `ngspice.exe` with no `ngspice_con.exe` beside it opens a window for 10 s on the first run] → once per process; every run with it opens a window anyway.
