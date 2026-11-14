## Context

The proposal covers the motivation. When the change was proposed, the user chose three things: overwrite the netlist as KiCad does (no `.bak`), flag a stale netlist and export only on click, and add the CLI command and flag.

What exists today:
- **Netlist resolution.** `cli.resolve_netlist(config_path, project)` maps the config's `project` schematic to its sibling `.cir`. `projects._netlist_path(schematic)` does the same for the UI, using the config's `project` when a config exists and the selected schematic otherwise.
- **Netlist in the UI.** `projects.netlist_info` returns `{available, nets, components}` or `{available: false, reason}`. The UI loads it once with the config and shows an info banner when it is unavailable (`app.js` banner at "No netlist yet").
- **Server routes.** Every project route resolves paths with `resolve_inside(root, relative)`, so nothing outside `--root` is read or written.
- **kicad-cli 9.0.9 on this machine,** checked by hand while planning:
  - `kicad-cli sch export netlist --format spice -o OUT IN.kicad_sch` takes about 0.4–0.55 s.
  - On `maths`, `binaryclockdiv`, `clk_pulse`, `basic_R_divider` and `bjt_inverter` the output matches the GUI export line for line once sorted. The only other difference is `clk_pulse`'s hand-edited relative `.include`, where kicad-cli writes the absolute path, as the GUI does.
  - The `-o` file can have any name; `.x.cir.tmp` works.
  - A missing or unloadable schematic exits with status 3 and prints "Schematic file does not exist or is not accessible" or "Failed to load schematic".
  - It reads the saved file, so an open editor and its lock file don't interfere.
  - Sub-sheets are referenced in the parent schematic as `(property "Sheetfile" "pp_driver_8x.kicad_sch" …)`, relative to the parent's directory (KiCad demos).

## Goals / Non-Goals

**Goals:**
- One module owns everything about KiCad (finding kicad-cli, exporting, staleness), shared by the CLI and the server.
- An export can never leave a truncated or half-written netlist.
- Status checks are cheap enough to poll: they compare modification times only, and never run kicad-cli.

**Non-Goals:**
- Automatic export on save, or server-side file watching with inotify or a watchdog dependency.
- Editing or post-processing the exported netlist, such as making `.include` paths relative. KiCad's output is used as is. netlistmod remains the only netlist editor, and it is used only on simulated copies.
- Exporting formats other than SPICE, or KiCad export options such as the current sheet as root or saving all voltages.
- Detecting netlist changes caused by symbol or model library edits. Only schematic files count.

## Decisions

### D1. New `kicad.py` module
It contains:
- `find_kicad_cli()`: `KICAD_CLI`, then `shutil.which("kicad-cli")`, else `KicadCliError("kicad-cli was not found; install KiCad 8 or later, or set KICAD_CLI to its path.")`.
- `kicad_cli_info()`: `{"available": True, "version": "9.0.9"}` from `kicad-cli version` (5 s timeout), or `{"available": False, "reason": …}`. The server caches it for 60 s, so polling doesn't start a process every 5 s.
- `export_netlist(schematic, netlist=None, timeout=60)`:
  - the target defaults to `schematic.with_suffix(".cir")`;
  - runs kicad-cli with `-o <dir>/.<name>.cir.kicadspice-tmp`;
  - on exit 0, and when the temporary file exists and isn't empty, calls `os.replace` onto the target;
  - in every other case removes the temporary file and raises `NetlistExportError` with the exit status and the last 20 lines of output.
- `netlist_status(schematic, netlist)`: `missing`, `stale` or `current`.

**Alternative:** add this to `ngspice.py` or `cli.py`. Rejected: KiCad isn't the simulator, and the server would end up importing CLI internals.

### D2. Atomic replace in the same directory
Writing to a dot-prefixed temporary file beside the target and calling `os.replace` gives an atomic swap on the same filesystem. A crash leaves at most the hidden temporary file, which the next export overwrites.

**Alternative:** let kicad-cli write the target directly. Rejected: a failure part-way through, or a timeout, would truncate the working netlist.

### D3. Staleness by modification time over the sheet tree
`schematic_files(schematic)` reads each file, collects the `(property "Sheetfile" "…")` values with a regex, resolves each relative to that file's directory, and recurses, using a visited set so loops and repeated sheets are read once. A missing file is skipped. The netlist is `stale` when any of these files has `st_mtime_ns` greater than the netlist's.

Reading schematic files this way isn't netlist parsing, so the rule that netlistmod is the only netlist boundary still holds. Only the single `Sheetfile` property is read.

- **Alternative:** every `*.kicad_sch` in the directory. Rejected: a folder with several projects would flag each one whenever another is saved.
- **Alternative:** a content hash stored at export time. Rejected: it needs a sidecar file, and a GUI export by the user would not update it.

### D4. Which schematic a project exports
The export uses the schematic that the netlist is resolved from:
- the config's `project`, when a config exists (`resolve_netlist` already maps it to `.cir`);
- otherwise the selected schematic.

The server refuses the export (HTTP 400) when that schematic or its `.cir` is outside the root.

### D5. Server routes
- `GET /api/projects/netlist/status?path=` returns `{"status": "missing"|"stale"|"current", "netlist": "<relative path>", "kicad_cli": {"available", "version"|"reason"}}`.
- `POST /api/projects/netlist/export` with `{"path"}` returns the same object after a successful export. A failure returns `422 {"error"}`, and kicad-cli not being found returns `503 {"error"}`.

The export depends on `netlistmod_ready` only through the follow-up `GET /api/projects/netlist` that the UI makes.

### D6. UI
- `netlistStatus` ref. `checkNetlist()` fetches the status. A 5 s `setInterval` runs only while `document.visibilityState === "visible"`, and `visibilitychange` and `focus` trigger an immediate check.
- The header gets an **Export netlist** button, with an `attention` class when the status is `missing` or `stale` and disabled while kicad-cli is unavailable or an export is running.
- The existing "No netlist yet" banner becomes a status banner with an Export button.
- After an export the UI calls `loadNetlist()` again, the netlist part of `loadConfig`, now split out so the config isn't reloaded.

### D7. CLI
- An `export-netlist` subparser with a `schematic` argument.
- `run --export-netlist` calls `export_netlist(resolved schematic, resolved netlist)` after `validate_config` and `resolve_netlist`, and before the studies run. `resolve_netlist` currently requires the `.cir` to exist, so with `--export-netlist` it is resolved without the existence check, allowing a first export.

## Risks / Trade-offs

- **[Risk]** Older KiCad (7.x) lacks `--format spice` or prints different messages. → The docs say KiCad 8 or later, and the error includes kicad-cli's own output.
- **[Risk]** Modification-time comparisons can mislead: copying a project may reset times, and a coarse-grained filesystem may tie a save and an export in the same tick. → Only strictly newer schematic files count as stale. In the worst case the banner shows when it shouldn't, and one click clears it.
- **[Trade-off]** The netlist is overwritten with no backup (the user's choice), so a hand-edited netlist, like `clk_pulse`'s relative `.include` in the test assets, is replaced by KiCad's version. The docs say so.
- **[Risk]** Polling cost. → A status check is a few `stat` calls plus reading the schematic files to follow sheet references, which is fast for typical projects. kicad-cli availability is cached (D1), and polling stops while the page is hidden.

## Migration Plan

Nothing to migrate. kicad-cli is optional: without it, everything except the export works as before.

## Implementation Notes

- **The UI's schematic choice:** the server's `_export_paths` resolves the config's `project` the way `kicadspice run` does, through a new `cli.resolve_schematic`. `resolve_netlist` gained `must_exist=False` so `run --export-netlist` can do a first export.
- **`KICAD_CLI` pointing at a missing file** is reported as unavailable ("KICAD_CLI is set to …, which is not an executable file") instead of falling back to `PATH`, so a typo isn't silently ignored.
- **The server re-checks kicad-cli at once** after an export fails with kicad-cli not found (503), so installing KiCad doesn't wait for the 60 s cache.
- **Hidden-page polling** was checked by overriding `document.visibilityState`, because the browser pane keeps background tabs visible: no status requests went out in 11 s while hidden, and one went out immediately on becoming visible.
- **Timeout test:** the fake kicad-cli uses `exec sleep` so the timeout kill reaches the process holding the output pipe. A child `sleep` kept the pipe open, and `subprocess.run` waited for it.
- **A failed status check is shown in the button's tooltip** when no status has loaded yet, since the button stays disabled until one arrives. A 404 points at restarting `kicadspice serve`, the usual cause being a server started before these routes existed.
