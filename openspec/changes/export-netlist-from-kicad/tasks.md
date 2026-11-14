## 1. KiCad module

- [ ] 1.1 Add `src/kicadspice/kicad.py` with `find_kicad_cli`, `kicad_cli_info` and `export_netlist` (D1, D2). Verify with unit tests in a new `tests/test_kicad.py`, using a fake kicad-cli script as `tests/test_ngspice.py` does:
  - `KICAD_CLI` wins over `PATH`;
  - a missing kicad-cli gives the message naming `KICAD_CLI`;
  - a successful export replaces the target;
  - a non-zero exit, an empty output file and a timeout each leave the old netlist byte-for-byte unchanged, with no `.kicadspice-tmp` file left and the exit status and output in the error;
  - `kicad_cli_info` reports the version, or unavailable with a reason.
- [ ] 1.2 Add `schematic_files` and `netlist_status` (D3). Verify with unit tests that:
  - a missing netlist is `missing`;
  - a schematic newer than its netlist is `stale`;
  - after an export the netlist is `current`;
  - a newer sub-sheet (one level and two levels deep, in a subdirectory) gives `stale`;
  - a missing sheet file is ignored;
  - a sheet loop and a sheet referenced twice are each read once.

  Use `os.utime` to set times rather than sleeping.
- [ ] 1.3 Add integration tests against the real kicad-cli, skipped when it isn't found. Verify that:
  - exporting a copy of `basic_R_divider` gives a netlist netlistmod loads, with `R1`, `R2` and `V1` and the net `/Vout`;
  - after the export the status is `current`;
  - an unloadable schematic fails with kicad-cli's message and leaves the old file.

## 2. Command line

- [ ] 2.1 Add the `kicadspice export-netlist <schematic>` subcommand (D7). Verify with `tests/test_cli.py` cases using the fake kicad-cli: the path is printed with exit 0, and a failure goes to stderr with a non-zero exit.
- [ ] 2.2 Add `kicadspice run --export-netlist` (D7), including a first export when the `.cir` doesn't exist yet. Verify with tests that:
  - the export runs before the studies, which see the new netlist;
  - a failed export runs no study and exits non-zero;
  - without the flag nothing is exported (the fake kicad-cli is never called).

## 3. Server

- [ ] 3.1 Add `projects.netlist_status_info` and `projects.export_project_netlist`, with root confinement and the D4 schematic choice, plus the `GET /api/projects/netlist/status` and `POST /api/projects/netlist/export` routes, with kicad-cli info cached for 60 s (D5). Verify with `tests/test_web.py` cases for:
  - the status JSON shape for `missing`, `stale` and `current`;
  - an export through the fake kicad-cli;
  - a 422 carrying the message on failure, with the old netlist unchanged;
  - a 503 when kicad-cli is missing;
  - a config `project` pointing outside the root being refused, with nothing written.

## 4. Web UI

- [ ] 4.1 Add the header Export netlist button, the status banner, and visibility-aware polling with a check on focus, and split `loadNetlist` out of `loadConfig` (D6). Style the attention and disabled states in `app.css`. Verify by hand in the browser pane, using a scratch copy of a project:
  - touching or saving the schematic shows the stale banner within about 5 s;
  - Export rewrites the `.cir`, clears the banner and reloads the pickers;
  - a project with no `.cir` exports from the banner;
  - with `KICAD_CLI` pointing at a missing file the button is disabled with a tooltip;
  - a failing export shows the error and keeps unsaved edits;
  - the network log shows no polling while the tab is hidden;
  - light and dark themes, and a narrow window.

## 5. Docs and final checks

- [ ] 5.1 Update `docs/usage.md` (export command, `run --export-netlist`, `KICAD_CLI`, KiCad 8 or later, the out-of-date rule, overwrite behaviour, the UI button and banner) and `docs/api.md` (the two routes with `curl` examples). Verify by running the examples against `kicadspice serve` and the CLI on a scratch copy.
- [ ] 5.2 Run the full suite with ngspice 47 on `PATH` and `openspec validate export-netlist-from-kicad --strict`. Verify that both pass.
