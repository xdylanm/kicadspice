# mcp-server Specification

## Purpose
Lets an agent drive spiceanalyst over the Model Context Protocol: read projects and netlists, change studies, export netlists, run studies and inspect their results, all through the running `spiceanalyst serve` for a project root, so that whatever the agent saves or runs is what the web UI shows.
## Requirements
### Requirement: Start the MCP server for a path
The CLI SHALL provide an `mcp` subcommand taking an optional `PATH`, which defaults to the current directory. It SHALL resolve `PATH` to a server root and an optional default project exactly as `spiceanalyst ui` resolves its `PATH`: a `.kicad_pro` or `.kicad_sch` file gives its folder as the root and its schematic as the default project; a folder is the root, and its single `.kicad_pro` with a matching schematic, when there is exactly one, is the default project.

The command SHALL then serve the Model Context Protocol over standard input and standard output until the client closes the connection, and exit with status 0. Standard output SHALL carry protocol messages only; diagnostics SHALL go to standard error.

When `PATH` cannot be resolved (it does not exist, is a file other than a `.kicad_pro` or `.kicad_sch`, or the project's schematic does not exist), the command SHALL print the same diagnostic as `spiceanalyst ui` on standard error and exit with a nonzero status without serving.

#### Scenario: Start in a project folder
- **WHEN** an MCP client launches `spiceanalyst mcp` in a folder holding `amp.kicad_pro` and `amp.kicad_sch`
- **THEN** the command completes the MCP handshake on standard input and output, lists its tools, and treats `amp.kicad_sch` as the default project

#### Scenario: Path does not exist
- **WHEN** a client launches `spiceanalyst mcp missing/`
- **THEN** the command exits with a nonzero status, names the path on standard error, writes nothing to standard output and starts no web server

### Requirement: Use the live server for the root
The MCP server SHALL perform every tool through the HTTP API of the `spiceanalyst serve` process for its root, and SHALL NOT run simulations, read or write config files, or validate configs itself. Before calling the API it SHALL find the live server for the root through the launcher's server registry; when none is live, it SHALL start one detached, as `spiceanalyst ui --no-browser` does, and that server SHALL keep running after the MCP server exits. It SHALL NOT open a browser.

When the server stops answering during a session, the next tool call SHALL find or start a live server again. When no server can be started, the tool SHALL fail with the launcher's message, which names the server's log file.

#### Scenario: Reuse the UI's server
- **WHEN** the user has `spiceanalyst ui` open for a root and an agent connected through `spiceanalyst mcp` for the same root calls a tool
- **THEN** the call is served by that same server, and no second server is started

#### Scenario: Start a server when none runs
- **WHEN** no server is running for the root and an agent calls `list_projects`
- **THEN** a detached server is started for the root and recorded in the registry, the call returns the projects, and `spiceanalyst ui --list` lists the server

#### Scenario: Server stopped mid-session
- **WHEN** the root's server is stopped with `spiceanalyst ui --stop` and the agent then calls `get_config`
- **THEN** a server is started again and the call returns the config

### Requirement: Identify projects
Every tool that works on a project SHALL take an optional `project`: the root-relative POSIX path of the project's `.kicad_sch`, as `list_projects` gives it. When `project` is omitted, the tool SHALL use the default project from `PATH`, or else the root's only listed project. When neither exists, the tool SHALL fail with a message that lists the root's project paths.

`list_projects` SHALL return the root, the default project (or none), and each project's `path`, `has_config` and `has_netlist`, as `GET /api/projects` reports them.

#### Scenario: Default project
- **WHEN** `spiceanalyst mcp` was started for `amp.kicad_pro` and the agent calls `get_config` without `project`
- **THEN** the config of `amp.kicad_sch` is returned

#### Scenario: Several projects and none named
- **WHEN** the root holds `amp/amp.kicad_sch` and `filter/filter.kicad_sch`, there is no default project, and the agent calls `get_config` without `project`
- **THEN** the call fails and the message lists `amp/amp.kicad_sch` and `filter/filter.kicad_sch`

### Requirement: Read tools
The server SHALL provide these read-only tools:
- `get_config(project?)`: the project's study configuration as `GET /api/projects/config` returns it (list-form probes shown in object form), without its version token, with `has_config: true`. When the project's schematic exists but it has no config yet, it SHALL return, instead of failing, `has_config: false`, `config: null` and a hint saying to add a study with `upsert_study`, which creates the config. An unknown project, a path that is not a schematic, or a path outside the root SHALL still fail.
- `netlist_info(project?, sheet?)`: the netlist's nets, components, current probe entries, models, parameters, `.param` definitions and element values, as `GET /api/projects/netlist` returns them, plus the netlist's freshness (`missing`, `stale` or `current`) and its root-relative path from `GET /api/projects/netlist/status`. When the netlist cannot be read, it SHALL return the server's reason and the freshness instead of failing.

#### Scenario: Read a config
- **WHEN** the agent calls `get_config` for a project whose config has studies `op` and `bode`
- **THEN** the result holds the config with both studies, exactly as the UI would load it, and `has_config` is `true`

#### Scenario: Project with no config yet
- **WHEN** the agent calls `get_config` for a project whose `.kicad_sch` exists but has no `<name>.json`
- **THEN** the call succeeds with the project, `has_config: false`, `config: null` and a hint naming `upsert_study`, and no config file is created

#### Scenario: Unknown project
- **WHEN** the agent calls `get_config` with a `project` whose `.kicad_sch` does not exist, or with a path outside the root
- **THEN** the call fails with the server's message

#### Scenario: Netlist not exported
- **WHEN** the agent calls `netlist_info` for a project with no `_spice/<name>.cir`
- **THEN** the result says the netlist is unavailable, with the server's reason and the status `missing`

### Requirement: Study-level config writes
The server SHALL change a project's config only through these tools, and SHALL NOT offer a tool that writes a whole config:
- `create_config(project?)`: creates the config (see "Create a config").
- `upsert_study(study, project?)`: `study` is one study object with a string `id`. It SHALL replace the study with that `id`, keeping its position, or append it when no study has that `id`. When the project has no config yet, it SHALL first create one as `POST /api/projects` does, and SHALL then remove the starter study that creation added, unless it was changed before the save, so the config holds only the requested study. Its answer SHALL then say the config was created and list the ids of every study the saved config holds. When another client creates the config first, it SHALL apply the study to that config and keep its studies. When the save is refused or keeps conflicting after the config was created, the error SHALL say that the config was created and list the studies it holds (or, when the config cannot be read, only that it was created).
- `delete_study(study_id, project?)`: removes the study with that `id`. An unknown `id` SHALL fail with a message listing the config's study ids.
- `set_simulator(simulator, project?)`: replaces the config's `simulator` object; `null` or an empty object removes it.

Each write SHALL change only its own study (or the `simulator` object) and keep the rest of the config as it is on disk at the time of the write. It SHALL be saved through `PUT /api/projects/config` with the version just read, so the server validates it with the CLI's rules before writing. When the file changed between the read and the save, the write SHALL be applied again to the current file, up to three attempts in all, and then fail saying the file kept changing. A config the server refuses as invalid SHALL fail the tool with the server's validation message, which names the study and the field, and the file SHALL be left unchanged.

The answer SHALL say what was done (study added, replaced or deleted, or simulator settings set or removed).

#### Scenario: Add a study
- **WHEN** the agent calls `upsert_study` with `{"id": "bode", "name": "Bode", "type": "ac", "probes": {"voltage": ["/out"], "current": []}, "analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}}` on a config without a `bode` study
- **THEN** the config file gains the study after the existing ones, and the answer says the study was added

#### Scenario: Add a study to a project without a config
- **WHEN** the agent calls `upsert_study` with a `bode` study for a project that has no config
- **THEN** the config is created holding only `bode`, and the answer says `created_config: true` and lists the studies `["bode"]`

#### Scenario: Config created by another client meanwhile
- **WHEN** the agent calls `upsert_study` with `o2` for a project without a config, and another client creates the config just before the tool does
- **THEN** the tool succeeds, the config holds the other client's `op` study and `o2`, and the answer does not say the config was created

#### Scenario: Starter study edited before the save
- **WHEN** `upsert_study` creates the config and the user renames its `op` study in the UI before the tool saves
- **THEN** the config holds the renamed `op` and the new study, and the answer lists both

#### Scenario: Refused study on a new config
- **WHEN** the agent calls `upsert_study` with an invalid study for a project that has no config
- **THEN** the tool fails with the server's validation message and says the config was created holding the study `op`

#### Scenario: Replace a study in place
- **WHEN** the config has studies `op`, `step` and `bode` and the agent calls `upsert_study` with a changed `step`
- **THEN** the file holds `op`, the new `step` and `bode`, in that order

#### Scenario: Invalid study names the field
- **WHEN** the agent calls `upsert_study` with a `tran` study that has no `analysis.tstop`
- **THEN** the tool fails with a message naming the study and `analysis.tstop`, and the file is unchanged

#### Scenario: File changed during the write
- **WHEN** the user saves the config from the UI between the tool's read and its save
- **THEN** the tool applies its change to the newly saved file and succeeds, and the user's saved edits are kept

#### Scenario: Delete an unknown study
- **WHEN** the agent calls `delete_study` with `study_id` `nope` on a config with studies `op` and `bode`
- **THEN** the tool fails and the message lists `op` and `bode`

#### Scenario: Set simulator settings
- **WHEN** the agent calls `set_simulator` with `{"compatibility": "lt"}`
- **THEN** the config's `simulator` becomes that object and every study is unchanged

### Requirement: Report unsaved edits in the UI
When the server's answer to a config save reports `unsaved_pages` greater than 0, the write tool's answer SHALL say that the user has unsaved edits to this project in the UI and was notified that the file changed. When `unsaved_pages` is absent or 0, the answer SHALL say nothing about it. The write SHALL succeed either way.

#### Scenario: Unsaved edits in an open page
- **WHEN** the agent calls `delete_study` and the save's answer reports `"unsaved_pages": 1`
- **THEN** the tool's answer says the study was deleted and that the user has unsaved edits in the UI and was notified

#### Scenario: Server without the field
- **WHEN** the save's answer has no `unsaved_pages`
- **THEN** the tool's answer has no notice about unsaved edits

### Requirement: Export a netlist
`export_netlist(project?, sheet?)` SHALL export the project's netlist (or one sheet's) with kicad-cli as `POST /api/projects/netlist/export` does, and return the resulting freshness and netlist path. An export failure or a missing kicad-cli SHALL fail the tool with the server's message.

#### Scenario: Export a project's netlist
- **WHEN** kicad-cli is available and the agent calls `export_netlist` for a project
- **THEN** `_spice/<name>.cir` is written beside the schematic and the answer reports the status `current` and the netlist path

### Requirement: Run a study
`run_study(study_id, project?, wait?, timeout?, force?, nominal?)` SHALL run the saved study through `POST /api/projects/run`, as the UI's Run button does, so its result becomes the study's latest result in the server and in any open page. A study with an enabled sweep axis SHALL run as a sweep unless `nominal` is true; `force` SHALL allow a sweep of more than the point limit. The call SHALL return a `run_id` that identifies this run within the MCP session.

With `wait` true (the default), the call SHALL return once the run (or every point of the sweep) has ended, with the result summary, or after `timeout` seconds (default 120, at most 3600) with `state` `running` and the `run_id`. With `wait` false, it SHALL return without waiting for the run to end, with `state` `running` and the `run_id` (or the result, when the run has already ended). Before starting the run, the tool SHALL check that the study exists in the project's config and otherwise fail with a message listing the config's study ids. A request the server refuses within about a second (a study that is still running, an invalid config, a sweep over the point limit without `force`) SHALL fail the tool in either mode rather than return a `run_id`; one it refuses later is reported through `run_status` as `done` with `status` `error` and the server's message.

A study that is still running from an earlier request (from the UI or the agent) SHALL fail the tool with the server's message. An unknown study, an invalid config or a sweep over the point limit without `force` SHALL fail the tool with the server's message.

#### Scenario: Blocking run
- **WHEN** the agent calls `run_study` for a `tran` study with `wait` true
- **THEN** the call returns `state` `done` and the result summary, and the UI's results for the study show the same run

#### Scenario: Non-blocking run
- **WHEN** the agent calls `run_study` for a swept study with `wait` false
- **THEN** the call returns without waiting for the sweep, with `state` `running` and a `run_id`

#### Scenario: Wait times out
- **WHEN** the agent calls `run_study` with `wait` true and `timeout` 5 for a sweep that takes longer
- **THEN** the call returns after about 5 seconds with `state` `running` and the `run_id`, and the sweep keeps running

### Requirement: Run status
`run_status(run_id, wait_seconds?)` SHALL return the run's `state`: `running`, `done` or `cancelled` (a sweep cancelled from the UI). A run that ended with a simulation failure is `done` with `status` `error` in its summary. For a running sweep it SHALL include the points done and failed and the total. Once the run has ended it SHALL include the result summary. `wait_seconds` (default 0, at most 60) SHALL let the call wait for the run to end before answering. An unknown `run_id` SHALL fail with a message saying run ids last only for the MCP session.

#### Scenario: Poll a sweep
- **WHEN** the agent calls `run_status` on a sweep that has finished 2 of 4 points
- **THEN** the answer has `state` `running`, 2 done, 0 failed and a total of 4, and no data file yet

#### Scenario: Finished run
- **WHEN** the agent calls `run_status` on a run that has ended
- **THEN** the answer has `state` `done` and the same summary `run_study` with `wait` would have returned

### Requirement: Compact result summary and data file
A run's result summary SHALL NOT contain raw samples. It SHALL contain the project, the study's `id`, `name` and `type`, and `status` (`ok` or `error`, with the error message), and:
- **`op`:** each probed value with its name, kind (`voltage` or `current`) and unit (`V` or `A`).
- **`tran`:** the x axis (`time`, unit `s`, first and last time, point count) and each signal's name, kind, unit and minimum and maximum.
- **`ac`:** the x axis (`frequency`, unit `Hz`, first and last frequency, point count, variation) and each signal's name, kind, unit and minimum and maximum magnitude.
- **Sweep:** the point count, done and failed counts, each swept column with its values, each failed point's number, values and error, and for `tran`/`ac` each signal's minimum and maximum over the points that succeeded.

For a `tran` or `ac` run or a sweep that has data, the summary SHALL give the absolute path of the data file and its columns:
- a `tran` run SHALL be written as one CSV, `time` then one column per probe (a current as `I(<entry>)`);
- an `ac` run SHALL be written as one CSV, `frequency` then `<probe>_re` and `<probe>_im` per probe;
- a sweep SHALL be saved as the files `spiceanalyst run --sweep` writes: `<stem>.parquet` and `<stem>.sweep.json`, and `<stem>.csv` for an `op` sweep.

The files SHALL be written in the project's `_spice/data/` folder (beside the schematic, created when missing), where `spiceanalyst run` writes its output, and a single run's CSV SHALL be named `<stem>_<id>.csv` with `<stem>` = `<kebab-name>_<type>` of the study as it ran and `<id>` the study's id (made file-safe), so two studies with one name keep separate files. A later run of the same study SHALL replace them. When the run's data is no longer held by the server when the file is written, the summary SHALL say it was replaced by a newer run, and when the server has no file for another reason, that no data file was written, instead of failing.

#### Scenario: Transient summary
- **WHEN** a `tran` study named "Step response" probing `/out` and `Q1:c` finishes with 412 points from 0 to 2 ms
- **THEN** the summary gives x `time` in `s` from 0 to 0.002 with 412 points, `/out` in `V` and `I(Q1:c)` in `A` with their minimum and maximum, and the data file `<project folder>/_spice/data/step-response_tran_step.csv` with columns `time`, `/out`, `I(Q1:c)`, and holds no sample arrays

#### Scenario: Operating point summary
- **WHEN** an `op` study probing `/mid` finishes
- **THEN** the summary gives `/mid` with its value and unit `V`, and no data file

#### Scenario: Sweep files
- **WHEN** a `tran` sweep of 4 points ends with one failed point
- **THEN** the summary gives 4 points, 3 done and ok, 1 failed with its values and error, and the paths of `<stem>.parquet` and `<stem>.sweep.json` in `_spice/data/`

### Requirement: Measure a run
`measure(run_id, probe, kind?, point?, times?, gate?, frequencies?, scale?, magnitude?)` SHALL measure a finished `tran` or `ac` run as `POST /api/runs/{run_id}/measure` does: for a `tran` run, values at up to 16 `times` and, with `gate` `{t0, t1}`, the gate's min, max, peak-to-peak, mean and rms; for an `ac` run, magnitude and phase at up to 16 `frequencies`. For a sweep, `point` SHALL select the point to measure, and SHALL be required. The answer SHALL give the unit of each value. Nothing is written.

For an `ac` run, `scale` SHALL select how values are interpolated between the run's frequency points: `log` (linearly in log10 of the frequency, the default) or `lin` (linearly in the frequency). `magnitude` SHALL select the magnitude's form: `abs` (the default, in `V` or `A`) or `db` (20·log10 of the magnitude, in `dBV` or `dBA`; a zero magnitude is given as `null`). The phase SHALL be in degrees either way. The tool description SHALL list these values, and a value outside them SHALL fail with a message listing the valid ones. `magnitude` `db` on a `tran` run SHALL fail saying it applies only to `ac` runs; `abs`, the default, is accepted there. A `null` magnitude or phase SHALL mean a frequency outside the run's range (or, in dB, a magnitude of exactly 0), and the tool description SHALL say so.

A request the server refuses (a time field on an `ac` run, an unknown probe, too many times) SHALL fail the tool with the server's message. When the study has been run again since, so the run is no longer held, the tool SHALL fail saying the result was replaced by a newer run of the study.

#### Scenario: Measure a transient run
- **WHEN** the agent calls `measure` on a finished `tran` run with `probe` `/out`, `times` `[1e-3]` and `gate` `{"t0": 0, "t1": 2e-3}`
- **THEN** the answer gives the value at 1 ms and the gate statistics, in volts

#### Scenario: Measure an ac run in dB
- **WHEN** the agent calls `measure` on a finished `ac` run of an RC low-pass with `probe` `/out`, `frequencies` at its corner frequency and `magnitude` `db`
- **THEN** the answer gives a magnitude of about -3 in `dBV` and the phase in degrees

#### Scenario: Current in dB
- **WHEN** the agent calls `measure` on an `ac` run for a current probe entry with `kind` `current` and `magnitude` `db`
- **THEN** the magnitude is 20·log10 of the current's magnitude, in `dBA`

#### Scenario: Unknown scale
- **WHEN** the agent calls `measure` on an `ac` run with `scale` `db`
- **THEN** the tool fails with a message listing `log` and `lin`, and mentioning `magnitude` for dB

#### Scenario: Run replaced
- **WHEN** the user re-runs the study in the UI and the agent then calls `measure` with the earlier `run_id`
- **THEN** the tool fails saying the result was replaced by a newer run of the study

### Requirement: Tool errors
A failure the agent can act on (a refused request, an invalid config, a missing project, study or run, a server that cannot start) SHALL be returned as a tool error whose message is the server's or launcher's message, not as a protocol error and not as a stack trace. A tool error SHALL leave the MCP server running.

#### Scenario: Error then success
- **WHEN** the agent calls `run_study` for an unknown study and then calls `list_projects`
- **THEN** the first call returns a tool error naming the study, and the second call succeeds

### Requirement: UI tools
The server SHALL provide three tools for what the web UI shows, built from the action catalogue (see the `ui-actions` capability), so that it knows every action whether or not a page is open:
- `ui_actions()` (read-only): the catalogue, one entry per action with its name, target, tile kind, study types, params schema and description.
- `ui_state(project?)` (read-only): what each open page shows, as `POST /api/ui/state` returns it. Without `project` it SHALL list every page, whatever project it shows; it SHALL NOT open a browser.
- `ui_action(action, project?, study?, tile?, params?)`: carry out a catalogue action in the pages showing the project. Its description SHALL be generated from the catalogue and list every action with its target, its parameters and its one-line description. `project` SHALL default as for the other tools. The arguments SHALL be checked against the catalogue before anything is sent to the web server, and a failed check SHALL be a tool error naming the problem.

`ui_action`'s answer SHALL hold the web server's per-page results (`page_id`, `status`, `message`, and `tile` for `add_tile`) and a one-line `summary` of what happened, such as "shown in 1 page", "shown in 2 pages", "opened a browser; shown in 1 page", "queued for 1 page in a background tab", "refused in 1 page: the page has unsaved edits" or "not found in 1 page: no tile t9". When every page replied `not_found`, `refused` or `error`, or no page received the action, the answer SHALL still be a result, not a tool error, and its summary SHALL say so.

These tools SHALL NOT change the config: config changes stay with `create_config`, `upsert_study`, `delete_study` and `set_simulator`. The study editor's actions SHALL NOT be offered. `ui_action`'s `run` and `run_sweep` start the run in a page, which shows it as the user's own run; `run_study` SHALL remain the way to run without a page and to wait for the result's summary. The server's instructions SHALL say when to use which.

#### Scenario: Catalogue listed without a page
- **WHEN** no page is open and the agent calls `ui_actions`
- **THEN** the result lists the catalogue's actions, and no browser is opened

#### Scenario: Description from the catalogue
- **WHEN** the agent lists the tools
- **THEN** `ui_action`'s description names every catalogue action with its target, parameters and description

#### Scenario: Invalid arguments
- **WHEN** the agent calls `ui_action` with action `set_x_scale`, a tile id and `params` `{"scale": "dB"}`
- **THEN** the call returns a tool error naming `scale` and its allowed values, and the web server receives no request

#### Scenario: Shown in the open page
- **WHEN** one page shows the project and the agent calls `ui_action` `select_study` for study `bode`
- **THEN** the page selects `bode` and the answer's summary is "shown in 1 page"

#### Scenario: Tile id for later actions
- **WHEN** the agent calls `ui_action` `add_tile` for study `bode` with trace `/out`, then `ui_state`
- **THEN** the first answer gives the new tile's id, and `ui_state` lists that tile with trace `/out`

### Requirement: Open a browser for a UI action
When `ui_action` finds no page record that shows the project, the MCP server SHALL open the project's deep link (`http://127.0.0.1:<port>/?project=<root-relative .kicad_sch>`) in a new browser tab on the machine it runs on, and SHALL then post the action with a wait of 20 seconds for the page to connect (see "Delivering an action to pages" in `ui-actions`). The browser SHALL be opened as "Open the browser without the desktop session's variables" in `ui-launcher` describes, so a server started by an app without the desktop session's variables still opens it. A page showing another project SHALL never be switched to this one. The summary SHALL begin "opened a browser". When no page connects in time, the summary SHALL say that a browser was opened but no page connected within 20 seconds; when the browser cannot be opened, it SHALL answer at once, without waiting, giving the URL for the user to open and, when it is known, why the browser could not be opened. Within 60 seconds of opening a tab for a project, a further `ui_action` for that project SHALL wait for that tab instead of opening another. `ui_state` and `ui_actions` SHALL never open a browser. A page record in a background tab counts as a page showing the project: the action is queued for it, and no browser is opened.

#### Scenario: Browser opened
- **WHEN** no page shows `a.kicad_sch` and the agent calls `ui_action` `select_study` for it, and the opened page connects 4 seconds later
- **THEN** one browser tab is opened on `?project=a.kicad_sch`, the page selects the study, and the summary is "opened a browser; shown in 1 page"

#### Scenario: Other project not switched
- **WHEN** the only open page shows `b.kicad_sch` and the agent calls `ui_action` for `a.kicad_sch`
- **THEN** the `b.kicad_sch` page is unchanged and a new browser tab is opened for `a.kicad_sch`

#### Scenario: Background tab, no browser
- **WHEN** the only page showing `a.kicad_sch` is a background tab and the agent calls `ui_action` `fit`
- **THEN** no browser is opened and the summary is "queued for 1 page in a background tab"

#### Scenario: No page connects
- **WHEN** a browser tab is opened but no page connects within 20 seconds
- **THEN** the summary says a browser was opened and no page connected within 20 seconds

#### Scenario: Started by the desktop app without session variables
- **WHEN** the MCP server was started on a Linux desktop by an app that passed no `DISPLAY`, `WAYLAND_DISPLAY` or `DBUS_SESSION_BUS_ADDRESS`, and no page shows the project
- **THEN** `ui_action` opens a browser tab on the project's deep link using the desktop session's variables, and the summary begins "opened a browser"

#### Scenario: Browser cannot be opened
- **WHEN** no page shows the project, no desktop session can be found and no other browser can be opened
- **THEN** `ui_action` answers at once with a summary that says it could not open a browser because no desktop session was found, and gives the URL to open

### Requirement: Netlist hints for agents
When a project's netlist is `missing` or `stale`, `netlist_info` SHALL add a `hint` telling the agent what to do; a `current` netlist SHALL have no `hint`. The hint SHALL name the netlist's root-relative path and:
- when kicad-cli is not known to be unavailable (including while the server is still checking it), tell the agent to call `export_netlist` (for a stale netlist: to export it again before relying on it);
- when the server reports kicad-cli unavailable, say that `export_netlist` cannot export it, give kicad-cli's reason, and tell the agent to ask the user to export the netlist from KiCad (Export › Netlist › SPICE, saved as the netlist path) or, unless kicad-cli's reason already names it, to set `KICAD_CLI` to the kicad-cli executable.

When the hierarchical sheet path does not resolve, the hint SHALL instead be the server's problem message and tell the agent to fix the sheet path (the `sheet` argument for `netlist_info`, the study's `sheet` for `run_study`), not to export; `netlist_info` SHALL also return that message as `problem`.

The `reason` `netlist_info` returns for an unreadable netlist SHALL NOT tell the agent to export it from KiCad; that advice is the web UI's, whose wording for people is unchanged.

When `run_study` fails because the server refuses the run for the study's netlist (the whole design's, or its sheet's) and that netlist is `missing`, the tool error SHALL be the server's message followed by the same hint. A refusal for another reason, or one whose netlist status cannot be read, SHALL carry the server's message alone.

#### Scenario: Missing netlist with kicad-cli available
- **WHEN** kicad-cli is available and the agent calls `netlist_info` for a project with no `_spice/<name>.cir`
- **THEN** the result has the status `missing` and a `hint` that says to call `export_netlist`, and its `reason` does not say to export it from KiCad

#### Scenario: Stale netlist
- **WHEN** kicad-cli is available and the schematic is newer than the project's netlist
- **THEN** `netlist_info` returns the netlist's contents with the status `stale` and a `hint` that says to call `export_netlist` to export it again

#### Scenario: kicad-cli unavailable
- **WHEN** kicad-cli cannot be found and the agent calls `netlist_info` for a project with no netlist
- **THEN** the `hint` says `export_netlist` cannot export it, gives kicad-cli's reason, and names the KiCad menu (Export › Netlist › SPICE), the netlist path and `KICAD_CLI`

#### Scenario: Current netlist
- **WHEN** the agent calls `netlist_info` for a project whose netlist is current
- **THEN** the result has no `hint`

#### Scenario: Run refused for a missing netlist
- **WHEN** the agent calls `run_study` for a study of a project with no netlist
- **THEN** the tool fails with the server's message followed by a hint to call `export_netlist`

#### Scenario: Still checking kicad-cli
- **WHEN** the server is still checking kicad-cli and the agent calls `netlist_info` for a project with no netlist
- **THEN** the `hint` says to call `export_netlist`

#### Scenario: Sheet path that does not resolve
- **WHEN** the agent calls `netlist_info` with a `sheet` that names no sheet of the design, or runs a study whose `sheet` does so
- **THEN** the hint gives the server's problem message and says to fix the sheet path, not to call `export_netlist`

#### Scenario: Run refused for another reason
- **WHEN** the project has no netlist and the server refuses a run for an invalid config
- **THEN** `run_study` fails with the server's message alone

### Requirement: Create a config
The server SHALL provide `create_config(project?)`, which creates the project's config as `POST /api/projects` does. Because a config must hold at least one study, the new config SHALL hold the server's starter `op` study, and the answer SHALL say the config was created and list every study it holds with its id, name and type. When the project already has a config, the tool SHALL change nothing and SHALL succeed, saying the config already existed and listing its studies.

#### Scenario: Create a config
- **WHEN** the agent calls `create_config` for a project without a config
- **THEN** the config file is created, and the answer says `created: true` and lists one study with id `op`, name `Operating point` and type `op`

#### Scenario: Config already exists
- **WHEN** the agent calls `create_config` for a project whose config has studies `op` and `bode`
- **THEN** the file is unchanged, and the answer says `created: false` and lists `op` and `bode`

### Requirement: Project files outside the root
When the web server refuses a project's config because it resolves outside the root (see the `web-ui` capability's "Derived project files stay inside the root"), `list_projects` SHALL report the project's `has_config` as the server lists it (`true`, as for a config that fails to load), `get_config` SHALL fail with the server's message instead of returning `has_config: false`, and `create_config`, `upsert_study`, `delete_study`, `set_simulator` and `run_study` SHALL fail with that message and SHALL NOT create or change any file. When the server refuses the netlist status (for example a `_spice` netlist or folder that resolves outside the root), `netlist_info` SHALL still succeed, with the netlist unavailable and its reason, a `null` status and the server's message as `problem`. The MCP server SHALL write a run's or sweep's data files only into a `_spice/data/` folder that resolves inside the root; when the folder resolves outside it (for example through a linked `_spice` or `data` folder), it SHALL write nothing and the summary SHALL say the data file could not be saved and why, instead of failing the run.

#### Scenario: get_config on an outside config
- **WHEN** a project's `<name>.json` is a symbolic link to a JSON file outside the root and the agent calls `get_config`
- **THEN** the call fails with a message saying `<name>.json` resolves outside the project root and what to do about it, the file's content is not in the result, and `list_projects` gives the project `has_config: true`

#### Scenario: Config tools do not touch an outside config
- **WHEN** a project's `<name>.json` is a symbolic link to a file outside the root and the agent calls `upsert_study`, `create_config`, `delete_study`, `set_simulator` or `run_study`
- **THEN** the call fails with that message, and the link and the outside file are unchanged

#### Scenario: netlist_info on an outside netlist
- **WHEN** a project's `_spice` folder is a symbolic link to a folder outside the root and the agent calls `netlist_info`
- **THEN** the call succeeds with `available: false`, a reason saying the netlist resolves outside the project root, `status: null` and that message as `problem`, and no nets or components

#### Scenario: Data folder linked outside the root
- **WHEN** a project's `_spice/data` is a symbolic link to a folder outside the root and a `tran` study run by the agent finishes
- **THEN** the summary has no data file and a note saying it could not be saved because the folder resolves outside the root, and nothing is written in the outside folder

### Requirement: Unsaved data file names the path and cause
When the MCP server cannot save a run's or sweep's data file in the project's `_spice/data/` folder because of a file system error, the summary's note SHALL name the file or folder and the likely cause, in the same terms as `spiceanalyst run` (see the `cli-node-voltage` capability's "Output folder and file errors name the path and cause"), and the run SHALL still be reported with its results.

#### Scenario: Data file open in another program
- **WHEN** an agent's `tran` run finishes on Windows and its data file in `_spice/data/` is open in a program that locks it
- **THEN** the run's summary has no data file and a note naming the file and saying it is open in another program and to close it there

### Requirement: Old ngspice warning in the result summary
When the server's response to a run carries a `warning` (an ngspice older than 47), the run's result summary SHALL include it as `warning`, whether the run succeeded or failed, and once for a sweep. The summary SHALL have no `warning` otherwise.

#### Scenario: Failed run with an old ngspice
- **WHEN** ngspice is version 44 and the agent runs a study that fails because it needs 47
- **THEN** the summary has `status` `error`, the study's error, and a `warning` naming 44 and 47

#### Scenario: Sweep with an old ngspice
- **WHEN** ngspice is version 44 and the agent runs a sweep
- **THEN** the summary has one `warning`

