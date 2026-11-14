## Why

Some vendor models only load when ngspice runs in a compatibility mode, for example `set ngbehavior=psa` for PSpice models (GitHub issue #23). ngspice reads that setting only from an init file (`spinit` or `.spiceinit`), never from the netlist. kicadspice runs ngspice on a copy of the netlist in a temporary directory, so a `.spiceinit` beside the schematic is never found (`tmp/binaryclockdiv` has one that is silently ignored). There is also no way to set solver options such as `reltol` or `method=gear` per project. Today the only workaround is a personal `~/.spiceinit`, which changes every project's results and isn't visible in the config or the UI.

## What Changes

- Add an optional top-level `simulator` object to the project config JSON. It applies to every study in the config:
  - `compatibility`: an ngspice compatibility mode such as `psa`, `ltpsa` or `hs`. It is validated against ngspice's documented flags (`a`, `ps`, `hs`, `spe`, `lt`, `s3`, `ki`, `eg`) because ngspice silently ignores a value it does not recognise.
  - `options`: solver options such as `reltol`, `abstol`, `gmin` or `method=gear`, written into the simulated copy of the netlist as an `.options` line through netlistmod. Values are SPICE text, so `1e-4` and `{tol}` are both accepted, and netlistmod checks the line.
- Every ngspice run kicadspice starts writes a `.spiceinit` into the run directory beside the netlist. It holds the compatibility mode when one is set and is otherwise empty. This covers op runs, tran runs and the stimulus preview. **BREAKING**: a personal `~/.spiceinit`, or one found through `SPICE_USERINIT_DIR`, no longer affects kicadspice runs. Results depend only on the config.
- A `.spiceinit` in the project directory is not read. The docs show how to move its setting into `simulator.compatibility`.
- `kicadspice run` and the web UI's save apply the same validation, and an invalid `simulator` object is a config-level error naming the bad field.
- Web UI: a "Simulator settings" entry pinned at the top of the study list opens an editor in the config panel. The editor has a compatibility-mode picker (dialect plus a "whole netlist (a)" checkbox) and a name/value list of options. Saving round-trips the object, and an untouched config is saved without a `simulator` key.

## Capabilities

### New Capabilities
- `simulator-settings`: the config's `simulator` object, its validation, and how every ngspice run applies it, through the run-directory `.spiceinit` and the netlist `.options` line.

### Modified Capabilities
- `web-ui`: adds the requirement for editing simulator settings from a pinned study-list entry in the config panel.

## Impact

- `src/kicadspice/ngspice.py`: `run_ngspice` writes the run-directory `.spiceinit`.
- `src/kicadspice/cli.py`: `validate_config` and the op and tran run paths, which pass the settings through to `_prepare_netlist` and `run_ngspice`.
- `src/kicadspice/web/projects.py` passes the config's settings to runs; the preview runs isolated without settings.
- The web UI gets a new settings editor in `app.js`/`editors.js` and new styles in `app.css`.
- `docs/usage.md` and `docs/api.md`.
- Tests in `tests/test_cli.py` or a new `tests/test_simulator_settings.py`, plus `tests/test_web.py`. Simulation tests are skipped without ngspice, as elsewhere.
- No new dependencies.
