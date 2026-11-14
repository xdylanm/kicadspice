## Context

The proposal covers the motivation. When the change was proposed, the user chose three things: the scope is a compatibility mode plus `.options`, a project's own `.spiceinit` is ignored, and every run is isolated from personal init files.

What exists today:
- **`ngspice.run_ngspice(netlist, description, timeout)`** runs `ngspice -b -r <raw> -o <log> <netlist>` with `cwd = netlist.parent`. Every caller passes a netlist in a private directory that kicadspice created:
  - op runs: a `TemporaryDirectory`;
  - tran runs from the CLI: a `TemporaryDirectory`; from the server: the run store's `work_dir`;
  - the stimulus preview: `mkdtemp` under the scratch directory.

  No caller ever runs ngspice in the project directory.
- **`cli._prepare_netlist`** loads the netlist with netlistmod, applies parameter edits and saves a copy. Without sources the analysis directive goes into the copy. With sources the copy stays as the bare circuit and `render_harness` writes a harness netlist that `.include`s it.
- **`validate_config`** is shared by `kicadspice run` and the server's save and run routes. `run_study` is shared by the CLI and the server's op runs, and `simulate_transient` by both tran paths.
- **netlistmod** parses `.options` into `OptionsDirective` and `OptionItem`, and `directives.add` accepts exactly one statement. `harness.is_bare_value` already checks a single SPICE value through netlistmod.
- **ngspice 47** was checked by hand while planning (scratch netlists, `-b`):
  - `set ngbehavior=…` takes effect only from an init file. In a `.control` block it is too late, and the run reports "No compatibility mode selected".
  - `.spiceinit` is searched in this order, and the first file found wins: the netlist's directory, `$SPICE_USERINIT_DIR`, the working directory, `$HOME`. An empty `.spiceinit`, or one holding only a comment, in the netlist's directory stops `~/.spiceinit` being read.
  - An unknown mode (`xyz`, `ns`, `p`) is ignored without any error. ngspice matches flags by substring, so `spa` gives only `a`. Every value in D3 was confirmed to report exactly its flags, and uppercase is accepted.
  - `.options temp=100` inside the `.include`d circuit copy takes effect in the harness run: the diode drop changes from 0.693 V to 0.571 V.

## Goals / Non-Goals

**Goals:**
- One place decides what goes into the init file, and every ngspice run kicadspice starts goes through it, so isolation cannot be bypassed by a new caller.
- Netlist edits (`.options`) go through netlistmod only, so kicadspice adds no netlist text by hand.
- The list of accepted compatibility values is defined once, on the server, and the UI fetches it.

**Non-Goals:**
- Per-study overrides of the simulator settings.
- Free-form `.spiceinit` lines or `.control` scripts. ngspice scripts can run shell commands, and the web UI writes configs.
- Validating option names against ngspice's option list. ngspice reports an unknown option in its own log.
- Reading or migrating a project's existing `.spiceinit` automatically.
- Changing how ngspice's own `spinit` is found.

## Decisions

### D1. `run_ngspice` always writes the run directory's `.spiceinit`
`run_ngspice` gains an `init: str = ""` argument. Before starting ngspice it writes `netlist.parent / ".spiceinit"` containing a `* written by kicadspice` comment plus `init`. The netlist's own directory is first in ngspice's search order, so this file always wins, even over `SPICE_USERINIT_DIR`. With no settings the file is just the comment, which gives isolation from `~/.spiceinit`. The preview calls `run_ngspice` without `init`, so it is isolated too.

A helper `simulator_init(simulator) -> str` renders `set ngbehavior=<mode>\n`, or `""` when no mode is set.

- **Alternative:** `ngspice -n`, which skips init files. Rejected: it also skips the file we need for `ngbehavior`.
- **Alternative:** set `SPICE_USERINIT_DIR` to a private directory. Rejected: it comes after the netlist directory in the search order, so it depends on an implementation detail.
- **Alternative:** clear `HOME` in the environment. Rejected: it has side effects on other lookups.

### D2. `.options` through netlistmod in `_prepare_netlist`
`_prepare_netlist` takes `simulator` and, when `options` has entries, calls `netlist.directives.add(".options " + " ".join(items))` on the copy. Items are `name=value`, or bare `name` for `true`. Number settings are written with `str()` on JSON numbers, keeping the int/float form JSON gave. This happens before the analysis directive (no sources) or before the copy is saved (with sources), so in both paths the option lives in the simulated circuit copy and the project netlist is never touched. Implementation must check whether the config's line takes precedence over an `.options` already in the KiCad netlist, and record the result in the docs. If the netlist's own line wins, the added line goes at the end of the directives, which is the default of `add`.

**Alternative:** write `.options` into the harness text. Rejected: it only covers runs with sources, and it would add netlist text outside netlistmod.

### D3. Validation in `validate_config`
A new `validate_simulator(data)` in `cli.py` (or a small `simulator.py`) is called from `validate_config`, and raises `ConfigError` with messages naming the `simulator.<key>` path.
- **`compatibility`:**
  - `COMPAT_DIALECTS = ("ps", "hs", "lt", "ltps", "spe", "s3", "ki", "eg")`;
  - the accepted values are each dialect, each dialect + `a`, and `a`;
  - only exact, lowercase matches are accepted, so the config holds one spelling per mode.
- **`options`:**
  - each name matches `^[A-Za-z_][A-Za-z0-9_]*$`;
  - each setting is a number (not a bool), `true`, or a string for which `is_bare_value` is true;
  - the joined line is then parsed through netlistmod (`directives.add` on a scratch netlist) as a final check, so netlistmod remains the judge of what is valid SPICE.

### D4. Plumbing
- `run_study`, `run_operating_point`, `run_transient` and `simulate_transient` each gain an optional `simulator` argument. They pass it on to `_prepare_netlist` (options) and `run_ngspice` (`init=simulator_init(...)`).
- `report_run` and `projects.run_project_study`/`_run_tran` pass `config.get("simulator")`.
- `GET /api/simulator` returns `{"compatibility": {"dialects": [{"flag": "ps", "label": "PSpice"}, …], "whole": "a"}}` for the UI.

### D5. UI
- **Selection:** a `settingsOpen` ref in the App, rather than a fake study id. Selecting the pinned entry sets it, and selecting a study clears it. The config panel shows `<SimulatorSettings>` when it is set.
- **Editing:** `editors.js` gets `useSimulatorEditor(config)`:
  - `dialect` and `whole` (derived from `compatibility`) and `setCompatibility(dialect, whole)`;
  - option rows held as `[name, value]` with an untouched-value memory, using the same rule as `setDc`;
  - helpers that remove the empty `compatibility`, `options` and `simulator` keys.
- **Summary:** `psa · 2 options` / `defaults`.
- **Stored value outside the list:** a hand-edited, invalid `compatibility` value shows as a "custom: <value>" choice, so it isn't lost until the user changes it. The save still rejects it with the server message.

## Risks / Trade-offs

- **[BREAKING]** Someone relying on `~/.spiceinit` (for example `set num_threads` or a global compatibility mode) sees different results. → Docs explain the change and how to move a mode into `simulator.compatibility`. Only the compatibility mode and options can move; other init commands are deliberately unsupported.
- **[Risk]** A future ngspice changes its flag set. → A `needs_sim` test runs every accepted value and checks that ngspice reports exactly those flags.
- **[Risk]** A stray `.spiceinit` is written in a directory that isn't private. → Every current caller passes a private directory (see Context). `run_ngspice` documents that its netlist's directory is treated as private, and a test checks that runs leave no `.spiceinit` in the project directory.
- **[Trade-off]** Settings are global to the config, so a study needing a different mode needs its own config file. This is acceptable for the issue as written.

## Migration Plan

There is no data migration, because configs without `simulator` stay valid. For a project with a `.spiceinit` such as `tmp/binaryclockdiv`, add `"simulator": {"compatibility": "psa"}`. The project's `.spiceinit` can then be deleted, or kept for KiCad's own simulator. To roll back, revert the change: configs with a `simulator` key would then fail validation under the old code, so the key would need removing too.

## Implementation Notes

- **Option precedence (task 2.2):** netlistmod's `directives.add` appends the config's `.options` line after any `.options` already in the KiCad netlist, and ngspice uses the last setting it reads, so the config wins. A netlist with `.options temp=27` and a config with `temp=100` runs at 100 °C (`test_config_option_overrides_netlist_option`).
- **Option check:** each option is validated by parsing `.options name=value` with netlistmod and requiring exactly one `OptionItem` with that name. This replaces the planned `is_bare_value` check, which rejects identifiers such as `gear`.
- Validation and rendering live in a new `simulator.py`. `SimulatorError` is re-raised as `ConfigError` in `validate_config`.
- **Option rows keyed by position:** the settings editor keys its option rows by index, not by name. Keyed by name, renaming an option rebuilt the row, which dropped focus and lost the value typed after Tab.
- **binaryclockdiv check (task 4.2):** run on a scratch copy, leaving `tmp/` unchanged. From the UI, a Run after a settings edit saved first, and ngspice reported `ps a`. The run then stopped on `Unknown model type adc_bridge`. This ngspice 47 install was built for prefix `/home/dmcguire/ngspice` and lives in `~/.local/opt/ngspice`, so it cannot find its `spinit` and loads no XSPICE code models. That is not a compatibility-mode problem: with a corrected `spinit` given through `SPICE_LIB_DIR`, the study runs with or without `psa`.
