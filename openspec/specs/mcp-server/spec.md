# mcp-server Specification

## Purpose
Lets an agent drive kicadspice over the Model Context Protocol: read projects and netlists, change studies, export netlists, run studies and inspect their results, all through the running `kicadspice serve` for a project root, so that whatever the agent saves or runs is what the web UI shows.

## Requirements

### Requirement: Start the MCP server for a path
The CLI SHALL provide an `mcp` subcommand taking an optional `PATH`, which defaults to the current directory. It SHALL resolve `PATH` to a server root and an optional default project exactly as `kicadspice ui` resolves its `PATH`: a `.kicad_pro` or `.kicad_sch` file gives its folder as the root and its schematic as the default project; a folder is the root, and its single `.kicad_pro` with a matching schematic, when there is exactly one, is the default project.

The command SHALL then serve the Model Context Protocol over standard input and standard output until the client closes the connection, and exit with status 0. Standard output SHALL carry protocol messages only; diagnostics SHALL go to standard error.

When `PATH` cannot be resolved (it does not exist, is a file other than a `.kicad_pro` or `.kicad_sch`, or the project's schematic does not exist), the command SHALL print the same diagnostic as `kicadspice ui` on standard error and exit with a nonzero status without serving.

#### Scenario: Start in a project folder
- **WHEN** an MCP client launches `kicadspice mcp` in a folder holding `amp.kicad_pro` and `amp.kicad_sch`
- **THEN** the command completes the MCP handshake on standard input and output, lists its tools, and treats `amp.kicad_sch` as the default project

#### Scenario: Path does not exist
- **WHEN** a client launches `kicadspice mcp missing/`
- **THEN** the command exits with a nonzero status, names the path on standard error, writes nothing to standard output and starts no web server

### Requirement: Use the live server for the root
The MCP server SHALL perform every tool through the HTTP API of the `kicadspice serve` process for its root, and SHALL NOT run simulations, read or write config files, or validate configs itself. Before calling the API it SHALL find the live server for the root through the launcher's server registry; when none is live, it SHALL start one detached, as `kicadspice ui --no-browser` does, and that server SHALL keep running after the MCP server exits. It SHALL NOT open a browser.

When the server stops answering during a session, the next tool call SHALL find or start a live server again. When no server can be started, the tool SHALL fail with the launcher's message, which names the server's log file.

#### Scenario: Reuse the UI's server
- **WHEN** the user has `kicadspice ui` open for a root and an agent connected through `kicadspice mcp` for the same root calls a tool
- **THEN** the call is served by that same server, and no second server is started

#### Scenario: Start a server when none runs
- **WHEN** no server is running for the root and an agent calls `list_projects`
- **THEN** a detached server is started for the root and recorded in the registry, the call returns the projects, and `kicadspice ui --list` lists the server

#### Scenario: Server stopped mid-session
- **WHEN** the root's server is stopped with `kicadspice ui --stop` and the agent then calls `get_config`
- **THEN** a server is started again and the call returns the config

### Requirement: Identify projects
Every tool that works on a project SHALL take an optional `project`: the root-relative POSIX path of the project's `.kicad_sch`, as `list_projects` gives it. When `project` is omitted, the tool SHALL use the default project from `PATH`, or else the root's only listed project. When neither exists, the tool SHALL fail with a message that lists the root's project paths.

`list_projects` SHALL return the root, the default project (or none), and each project's `path`, `has_config` and `has_netlist`, as `GET /api/projects` reports them.

#### Scenario: Default project
- **WHEN** `kicadspice mcp` was started for `amp.kicad_pro` and the agent calls `get_config` without `project`
- **THEN** the config of `amp.kicad_sch` is returned

#### Scenario: Several projects and none named
- **WHEN** the root holds `amp/amp.kicad_sch` and `filter/filter.kicad_sch`, there is no default project, and the agent calls `get_config` without `project`
- **THEN** the call fails and the message lists `amp/amp.kicad_sch` and `filter/filter.kicad_sch`

### Requirement: Read tools
The server SHALL provide these read-only tools:
- `get_config(project?)`: the project's study configuration as `GET /api/projects/config` returns it (list-form probes shown in object form), without its version token.
- `netlist_info(project?, sheet?)`: the netlist's nets, components, current probe entries, models, parameters, `.param` definitions and element values, as `GET /api/projects/netlist` returns them, plus the netlist's freshness (`missing`, `stale` or `current`) and its root-relative path from `GET /api/projects/netlist/status`. When the netlist cannot be read, it SHALL return the server's reason and the freshness instead of failing.

#### Scenario: Read a config
- **WHEN** the agent calls `get_config` for a project whose config has studies `op` and `bode`
- **THEN** the result holds the config with both studies, exactly as the UI would load it

#### Scenario: Netlist not exported
- **WHEN** the agent calls `netlist_info` for a project with no `_spice/<name>.cir`
- **THEN** the result says the netlist is unavailable, with the server's reason and the status `missing`

### Requirement: Study-level config writes
The server SHALL change a project's config only through these tools, and SHALL NOT offer a tool that writes a whole config:
- `upsert_study(study, project?)`: `study` is one study object with a string `id`. It SHALL replace the study with that `id`, keeping its position, or append it when no study has that `id`. When the project has no config yet, it SHALL first create one as `POST /api/projects` does (with its starter `op` study) and say so in its answer.
- `delete_study(study_id, project?)`: removes the study with that `id`. An unknown `id` SHALL fail with a message listing the config's study ids.
- `set_simulator(simulator, project?)`: replaces the config's `simulator` object; `null` or an empty object removes it.

Each write SHALL change only its own study (or the `simulator` object) and keep the rest of the config as it is on disk at the time of the write. It SHALL be saved through `PUT /api/projects/config` with the version just read, so the server validates it with the CLI's rules before writing. When the file changed between the read and the save, the write SHALL be applied again to the current file, up to three attempts in all, and then fail saying the file kept changing. A config the server refuses as invalid SHALL fail the tool with the server's validation message, which names the study and the field, and the file SHALL be left unchanged.

The answer SHALL say what was done (study added, replaced or deleted, or simulator settings set or removed).

#### Scenario: Add a study
- **WHEN** the agent calls `upsert_study` with `{"id": "bode", "name": "Bode", "type": "ac", "probes": {"voltage": ["/out"], "current": []}, "analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}}` on a config without a `bode` study
- **THEN** the config file gains the study after the existing ones, and the answer says the study was added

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
- a sweep SHALL be saved as the files `kicadspice run --sweep` writes: `<stem>.parquet` and `<stem>.sweep.json`, and `<stem>.csv` for an `op` sweep.

The files SHALL be written in the project's `_spice/data/` folder (beside the schematic, created when missing), where `kicadspice run` writes its output, and a single run's CSV SHALL be named `<stem>_<id>.csv` with `<stem>` = `<kebab-name>_<type>` of the study as it ran and `<id>` the study's id (made file-safe), so two studies with one name keep separate files. A later run of the same study SHALL replace them. When the run's data is no longer held by the server when the file is written, the summary SHALL say it was replaced by a newer run, and when the server has no file for another reason, that no data file was written, instead of failing.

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
`measure(run_id, probe, kind?, point?, times?, gate?, frequencies?, scale?)` SHALL measure a finished `tran` or `ac` run as `POST /api/runs/{run_id}/measure` does: for a `tran` run, values at up to 16 `times` and, with `gate` `{t0, t1}`, the gate's min, max, peak-to-peak, mean and rms; for an `ac` run, magnitude and phase at up to 16 `frequencies`. For a sweep, `point` SHALL select the point to measure, and SHALL be required. The answer SHALL give the unit of each value. Nothing is written.

A request the server refuses (a time field on an `ac` run, an unknown probe, too many times) SHALL fail the tool with the server's message. When the study has been run again since, so the run is no longer held, the tool SHALL fail saying the result was replaced by a newer run of the study.

#### Scenario: Measure a transient run
- **WHEN** the agent calls `measure` on a finished `tran` run with `probe` `/out`, `times` `[1e-3]` and `gate` `{"t0": 0, "t1": 2e-3}`
- **THEN** the answer gives the value at 1 ms and the gate statistics, in volts

#### Scenario: Run replaced
- **WHEN** the user re-runs the study in the UI and the agent then calls `measure` with the earlier `run_id`
- **THEN** the tool fails saying the result was replaced by a newer run of the study

### Requirement: Tool errors
A failure the agent can act on (a refused request, an invalid config, a missing project, study or run, a server that cannot start) SHALL be returned as a tool error whose message is the server's or launcher's message, not as a protocol error and not as a stack trace. A tool error SHALL leave the MCP server running.

#### Scenario: Error then success
- **WHEN** the agent calls `run_study` for an unknown study and then calls `list_projects`
- **THEN** the first call returns a tool error naming the study, and the second call succeeds
