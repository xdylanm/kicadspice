## 1. Path check (spike, needs the user's KiCad)

- [x] 1.1 Write a throwaway IPC plugin in the session scratchpad, not the repo, as described in design D9. It writes the project path, project name, board name, the document specifier, `sys.executable` and `PATH` to a file in the user's home folder. Give the user install and run steps. Verify by loading its `plugin.json` as valid JSON with one `pcb` action. **Stop here and wait for the user's results.**
- [x] 1.2 From the user's run on KiCad 9.0.9, record each value plus these answers: whether `requirements.txt` was installed, the API-disabled behaviour, whether stderr is shown, and the PATH KiCad passed on. Write them under "Path check results" in design.md, along with the fallback the plugin will use and the kicad-python version to pin. Verify that design.md has no placeholder left.

## 2. Server registry and shutdown

- [x] 2.1 Add the registry from design D3: cache directory resolution with `KICADSPICE_CACHE_DIR`, locked atomic read-modify-write, `last_ports`, POSIX mode 0600, and pruning of dead records through `/api/info`. Verify with unit tests for the cache path on each platform, a record written then removed, a concurrent update keeping both records, a stale record pruned, and the file mode on POSIX.
- [x] 2.2 Change `serve` to use `uvicorn.Server`, register itself once started (with a fresh token) and unregister on exit (design D4). Verify with a test that starts `serve` in a subprocess with `KICADSPICE_CACHE_DIR` set: the record appears with the right root and port, and disappears after the process stops.
- [x] 2.3 Add `POST /api/shutdown` with the `X-Kicadspice-Token` check (design D6). Verify with tests: a missing or wrong token gets an error and the server keeps serving; the right token makes `serve` exit, removes its scratch directory and unregisters it.

## 3. Launcher

- [x] 3.1 Add path resolution for `kicadspice ui [PATH]`: a `.kicad_pro` file, a `.kicad_sch` file, a folder with one project, a folder with several, and the errors for a missing path, an unsupported file and a missing schematic. Verify with unit tests for each case in the "Launch the UI for a path" scenarios.
- [x] 3.2 Add port choice and detached start (design D2 and D5): candidate order, the test bind, logging to the log file, waiting for `/api/info`, up to 3 retries, and failing after 30 s with the log path. Verify with unit tests for candidate order when a port is taken and when there is a sticky port, plus a test where the child exits early and the error names the log.
- [x] 3.3 Wire the `ui` subcommand into `cli.py`: reuse a live server, otherwise start one; `--no-browser`; open the browser through `webbrowser`; print the URL and a hint on how to stop it. Verify with integration tests using `--no-browser` and a temporary cache dir:
  - the first run starts a server that answers at the printed URL with the right `?project=`;
  - a second run prints the same port and starts no second server;
  - a different root gets a different port;
  - the server keeps running after the command exits.
- [x] 3.4 Add `--list`, `--stop [PATH]` and `--stop --all`. Verify with integration tests: `--list` shows both servers; `--stop` ends one, which drops out of `--list` and stops answering at its URL; `--stop` with nothing running reports that and exits with status 0. Tests SHALL stop every server they start.

## 4. Deep link in the page

- [x] 4.1 Add an exported deep-link helper in a static module (design D7). Verify with a Node test in the style of `tests/test_web_family.py`: a listed path matches, an unknown path reports missing, and no parameter gives no action.
- [x] 4.2 Use it in `app.js` `onMounted` after the project list loads: select and open the project, show the "not found" message, and remove the parameter with `history.replaceState`. Verify that the template-compile test passes, and in the browser: `/?project=<listed>` opens the project and cleans the address; a project without a config offers creation; an unknown path shows the message.

## 5. KiCad plugin

- [x] 5.1 Create `kicad_plugin/` with `plugin.json`, `requirements.txt` (kicad-python pinned as recorded in 1.2) and light and dark 24 px PNG icons (design D8). Verify with a test that parses `plugin.json` and checks the fields from the "Plugin package" scenarios, checks that the entry point and both icons exist and are PNGs, and checks that `requirements.txt` lists only kicad-python.
- [x] 5.2 Write `plugin.py` as plain functions (`find_kicadspice`, `project_file`, `error_page`) and a kipy `main()`, using the fallback recorded in 1.2. Verify with unit tests, using stand-in project objects and a fake `which`, that do not import kicad-python:
  - `KICADSPICE_EXE` wins over PATH;
  - PATH is used when the variable is unset;
  - the usual install locations are found on Linux and Windows;
  - not found gives install advice;
  - the project file is built from path and name;
  - an empty path takes the fallback;
  - the launcher's error output appears in the error message;
  - the error is shown in a dialog naming the log in the temp folder, and no other file is written.
- [x] 5.3 Add `kicad_plugin/README.md` with short install steps that link to the docs. Verify that it names the plugins folder for Linux and Windows and the API server setting.

## 6. Documentation

- [x] 6.1 Add a section to `docs/usage.md` covering:
  - `kicadspice ui`, `kicadspice ui path/to/project.kicad_pro`, `--no-browser`, `--list` and `--stop`;
  - the `?project=` deep link;
  - port reuse and why layouts follow the port;
  - installing the plugin by hand on Linux and Windows (plugins folder, enabling the API server under Preferences > Plugins, the first-run venv build, the Python interpreter setting on Linux, `KICADSPICE_EXE`);
  - troubleshooting: kicadspice not found, API disabled, no board open, and where the server log is.
  
  Verify that the examples match the CLI's `--help` output.

## 7. Verification

- [x] 7.1 Run the full test suite with ngspice 47 and verify that it passes with no servers left running (`kicadspice ui --list` is empty afterwards).
- [x] 7.2 Browser check of the launcher on Linux: run `kicadspice ui <bjt project>`; check that the project opens, that a second launch reuses the port, and that `--stop` ends the server. Record the result in the PR.
- [x] 7.3 Ask the user to install the plugin on KiCad 9.0.9 (Linux), click the button on the bjt project, and confirm that the UI opens on that project. Also confirm the not-found page with `KICADSPICE_EXE` set to a missing path. The Windows check is part of #95.
