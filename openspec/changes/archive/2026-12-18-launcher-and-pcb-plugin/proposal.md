## Why

To open the web UI today, you run `kicadspice serve --root DIR --port N` in a terminal and then open a browser by hand. That is too many steps for a KiCad user trying the 0.1.0 beta (#96, split from #74). A one-command launcher, plus a KiCad PCB editor button that calls it for the open project, would let people use kicadspice without a terminal. The larger desktop app, the installers and Plugin and Content Manager publishing stay in #74.

## What Changes

- **New `kicadspice ui [PATH] [--no-browser]` command:**
  - `PATH` is a project file (`.kicad_pro` or `.kicad_sch`) or a folder, and defaults to the current directory.
  - It picks the server root and the project, reuses a running server for that root or starts a detached one, opens the default browser at the UI with a `?project=` deep link, and returns.
- **`kicadspice ui --list` and `kicadspice ui --stop [PATH | --all]`** list and stop the servers that are running.
- **Server registry:**
  - Every server, including `kicadspice serve`, records itself (root, port, process id and a private stop token) in a state file in the user's cache directory, and removes the record when it exits.
  - The launcher checks a record against the live server before reusing it.
  - A new server prefers the port last used for its root, then 8000, then the next free port. Saved layouts live in the browser's per-origin storage, so a stable port keeps them.
- **Token-protected `POST /api/shutdown`:** lets `--stop` end a server cleanly, so its scratch directory is removed on Windows as well as Linux.
- **Deep link in the page:** `?project=<root-relative schematic>` opens that project once the project list has loaded, then drops the parameter from the address. If the path is not a listed project, the page says so.
- **New `kicad_plugin/` folder:**
  - Holds an IPC API plugin for the KiCad 9+ PCB editor: `plugin.json`, `plugin.py`, `requirements.txt` (kicad-python only) and light and dark icons.
  - It asks KiCad for the open board's project, finds the user's installed `kicadspice`, and runs `kicadspice ui <project>`. It does not import kicadspice.
  - When something fails (kicadspice not found, the API unreachable, no board open, the launcher failing), it shows a message page in the browser.
- **Path check first:** the first task checks on KiCad 9.0.9, with a throwaway plugin, that KiCad fills in the project path, and records what it finds. Implementation then follows that answer.
- **Docs:** running the launcher directly, installing the plugin by hand, enabling the API server, and troubleshooting.
- `kicadspice serve` keeps its options and behaviour. The only addition is that it now registers itself. There are no breaking changes.

## Capabilities

### New Capabilities
- `ui-launcher`: the `kicadspice ui` command, which covers:
  - resolving the root and project from a path;
  - the server registry and checking records against live servers;
  - choosing a port;
  - starting a detached server;
  - opening the browser;
  - `--list`, `--stop` and `--no-browser`.
- `kicad-plugin`: the PCB editor IPC plugin, which covers:
  - its contents and metadata;
  - finding the project through the KiCad API;
  - finding the `kicadspice` executable;
  - calling the launcher;
  - reporting errors;
  - installing it by hand.

### Modified Capabilities
- `web-ui`:
  - "Local web server" gains self-registration and the token-protected shutdown endpoint.
  - A new requirement covers the `?project=` deep link.

## Impact

- **Code:**
  - new `src/kicadspice/launcher.py`;
  - new `ui` subcommand in `src/kicadspice/cli.py`;
  - `serve` registers and unregisters itself;
  - shutdown endpoint in `src/kicadspice/web/server.py`;
  - deep-link handling in `src/kicadspice/web/static/app.js`, with a small testable helper.
- **New files:** `kicad_plugin/` (plugin.json, plugin.py, requirements.txt, icons, README).
- **Dependencies:** none new for kicadspice; it uses the standard library (`webbrowser`, `subprocess`, `urllib`). The plugin's venv gets `kicad-python`.
- **Platforms:** Linux and Windows (macOS is untested, #95). Starting a detached process differs per OS.
- **Docs:** `docs/usage.md` gains a section on the launcher and the plugin.
- **Tests:**
  - launcher unit and integration tests (spawning a real server with `--no-browser`);
  - plugin logic tests with stand-in kicad-python objects;
  - a Node test for the deep-link helper.
  - Running the plugin inside KiCad is checked by hand.
