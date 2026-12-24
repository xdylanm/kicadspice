# ui-actions Specification

## Purpose
Lets an agent do in the web UI what the user does there for viewing and running: one catalogue of named UI actions, shared by the page's controls and the MCP server, delivered by the running server to the pages that show a project, plus a report of what each page shows.

## Requirements

### Requirement: Action catalogue
spiceanalyst SHALL ship one action catalogue, a JSON file in the package that the page and the MCP server both read. Each entry SHALL have:
- `name`: a unique snake_case name;
- `target`: `workspace` (no study or tile addressed), `study` (a study id is required) or `tile` (a tile id is required);
- `tile_kind` (optional): the tile kind the action applies to (`waveform` or `values`);
- `study_types` (optional): the study types the action applies to;
- `delivery`: `all` (every page showing the project carries it out) or `one` (exactly one page does);
- `params`: a JSON Schema object describing the action's parameters (an empty object schema when it takes none);
- `description`: one line;
- `agent_only` (optional): a reason, for an action that has no control in the page.

The 0.1.0 catalogue SHALL hold exactly these actions:

| name | target | applies to | delivery | params |
|---|---|---|---|---|
| `select_study` | study | | all | none |
| `add_tile` | study | | all | `kind` (`waveform` default, `values`), `traces` (list of `{probe, kind}`; `kind` `voltage` default or `current`; at least one for a waveform tile, none for a values tile) |
| `close_tile` | tile | | all | none |
| `add_trace` | tile | waveform | all | `probe`, `kind` (`voltage` default, `current`) |
| `remove_trace` | tile | waveform | all | `probe`, `kind` |
| `show_trace` | tile | waveform | all | `probe`, `kind` |
| `hide_trace` | tile | waveform | all | `probe`, `kind` |
| `show_ac_parts` | tile | waveform, `ac` | all | `magnitude` (bool), `phase` (bool), at least one; optional `probe`, `kind` (default: every trace) |
| `set_ac_units` | tile | waveform, `ac` | all | `magnitude` (`abs`, `db`, `dbm`), `reference_ohms` (> 0), `phase` (`deg`, `rad`), at least one |
| `set_x_scale` | tile | waveform, `ac` | all | `scale` (`log`, `lin`) |
| `fit` | tile | waveform | all | none |
| `run` | study | `op`, `tran`, `ac` | one | none |
| `run_sweep` | study | `op`, `tran`, `ac` | one | `force` (bool, default false) |
| `cancel` | study | | one | none |

Every params schema SHALL forbid properties it does not list. New actions SHALL be added as catalogue entries without changing the entry shape or the MCP tools.

#### Scenario: Catalogue served to the page
- **WHEN** the page requests the catalogue file from the server's static files
- **THEN** it receives JSON listing the fourteen actions above, each with name, target, delivery, params and description

#### Scenario: Names are unique
- **WHEN** the catalogue is loaded
- **THEN** no two entries share a name, and every `params` is an object schema that forbids unlisted properties

### Requirement: Validating an action
Before an action is sent to any page, it SHALL be checked against the catalogue: the action name SHALL exist; a `study` target SHALL come with a study id and a `tile` target with a tile id, and an argument the target does not use SHALL be refused; the params SHALL satisfy the action's schema. A check that fails SHALL refuse the request with status 400 and a message naming the problem (for an unknown action, the catalogue's action names). Whether the study, tile or probe exists is checked by the page.

#### Scenario: Unknown action
- **WHEN** a client posts the action `zoom_in`
- **THEN** the request is refused with status 400 and a message listing the catalogue's action names, and no page receives an event

#### Scenario: Bad parameter
- **WHEN** a client posts `set_ac_units` for a tile with `{"magnitude": "dbu"}`
- **THEN** the request is refused with status 400 and a message naming `magnitude` and its allowed values

#### Scenario: Missing target
- **WHEN** a client posts `fit` without a tile id
- **THEN** the request is refused with status 400 and a message saying a tile id is required

### Requirement: Delivering an action to pages
The server SHALL accept an action with `POST /api/ui/actions` and a body `{"project", "action", "study", "tile", "params", "wait_for_page"}` (`study`, `tile`, `params` and `wait_for_page` optional). `project` SHALL be a root-relative schematic path, resolved as for other requests. The server SHALL give the action a unique id and send an `action` event (see "Live update stream" in `web-ui`) to the pages whose records show that project:
- for `delivery` `all`, to every such page whose stream is open;
- for `delivery` `one`, to exactly one such page whose stream is open: the one that most recently opened its stream or reported its state.

A page showing another project SHALL never be sent the action. The server SHALL then wait up to 5 seconds for each page it sent the action to, and SHALL answer `{"id", "action", "project", "pages": [{"page_id", "status", "message", "tile"}]}`, one entry per page the action was sent to or queued for (see "Pages in a background tab"). `status` SHALL be the page's reply (see "Applying an action in the page"), `queued` for a background page, or `no_answer` for a page that did not reply in time. `tile` SHALL be present for an applied `add_tile`.

When no page record shows the project and `wait_for_page` is a number of seconds (at most 30), the server SHALL wait that long for a page showing the project to open its stream and report, and deliver the action to it; when none does, or when `wait_for_page` is absent, it SHALL answer with an empty `pages` list. Waiting SHALL end at once when the server shuts down.

#### Scenario: Two pages follow
- **WHEN** pages `p1` and `p2` show `a.kicad_sch` with open streams, page `p3` shows `b.kicad_sch`, and a client posts `fit` for a tile of `a.kicad_sch`
- **THEN** `p1` and `p2` receive the `action` event, `p3` receives nothing, and the answer lists `p1` and `p2` with their replies

#### Scenario: Run goes to one page
- **WHEN** pages `p1` and `p2` show `a.kicad_sch` with open streams and a client posts `run` for study `s`
- **THEN** exactly one of them receives the `action` event, the answer lists that page only, and the other page shows the result through its `result` event

#### Scenario: Page does not answer
- **WHEN** a page with an open stream receives an action and never replies
- **THEN** after 5 seconds the answer lists that page with status `no_answer`

#### Scenario: No page
- **WHEN** no page shows `a.kicad_sch` and a client posts an action without `wait_for_page`
- **THEN** the answer's `pages` is empty and no event is sent

#### Scenario: Waiting for a new page
- **WHEN** no page shows `a.kicad_sch`, a client posts `select_study` with `wait_for_page` 20, and 3 seconds later a page opens `a.kicad_sch`
- **THEN** that page receives the action once it has reported the project, and the answer lists it with its reply

### Requirement: Pages in a background tab
A page record that shows the project but has no open stream (a tab hidden for more than 30 seconds) SHALL be queued an action whose `delivery` is `all`, and listed in the answer with status `queued`. The queued actions SHALL be sent to the page, in the order they were posted, right after the `hello` event when its stream opens again, and the page SHALL apply them as on arrival. A page's queue SHALL hold at most 50 actions, dropping the oldest, and SHALL be dropped with the page's record. Actions with `delivery` `one` SHALL NOT be queued: when no page showing the project has an open stream, the answer SHALL list each background page with status `refused` and a message saying the page is in a background tab.

#### Scenario: Hidden tab catches up
- **WHEN** page `p1` shows `a.kicad_sch` in a tab hidden long enough to close its stream, and a client posts `add_tile` and then `select_study`
- **THEN** both answers list `p1` as `queued` (a queued `add_tile` returns no tile id), and when the user shows the tab the page applies both in order; the client then calls `/api/ui/state` to learn the new tile's id

#### Scenario: No run in a background tab
- **WHEN** the only page showing `a.kicad_sch` is a background tab and a client posts `run`
- **THEN** nothing is queued and the answer lists the page as `refused`, saying it is in a background tab

### Requirement: Applying an action in the page
A page that receives an `action` event SHALL carry it out through the same code its own controls use, and SHALL reply with `POST /api/ui/replies/<id>`, naming itself with the `X-Spiceanalyst-Page` header, with a body `{"status", "message", "tile"}`. `status` SHALL be:
- `applied`: done (also when the page already showed the requested state, with a message saying so);
- `not_found`: the page does not show the project, or the study, tile, or probe does not exist there; the message SHALL say which;
- `refused`: the action cannot be done now or there (see the actions' rules below); the message SHALL say why;
- `error`: it failed; the message SHALL carry the error.

A reply for an unknown or finished request, or from a page the request was not sent to, SHALL be refused with status 404.

An action SHALL NOT change the config and SHALL NOT enter the undo history. A layout change SHALL be kept and saved exactly as the same change made with the page's controls. The rules per action:
- `select_study`: selects the study in the list, shows its config and brings its tab forward.
- `add_tile`: adds the tile where the page's own "+ Add tile…" puts a tile of that study (the end of its tab's bottom-right area), brings the study's tab forward and replies with the new tile's id. A waveform tile SHALL start with the given traces, in order, the first selected, in a new x-group. It SHALL be `refused` where the page offers no such tile: a waveform tile for an `op` study that does not sweep and has no sweep result, a waveform tile of an `ac` study with traces of both kinds, or a second values tile of a study (that one is `applied` with the existing tile's id). A trace whose probe is not among the study's probes SHALL make it `not_found`.
- `close_tile`: closes the tile as its Close control does.
- `add_trace`: adds the trace, shown, as the traces list does; `not_found` for a probe that is not among the study's probes; `refused` for a trace of the other kind on an `ac` tile.
- `remove_trace`: removes the trace as its chip's remove button does; removing a tile's last trace SHALL close the tile, and the message SHALL say so.
- `show_trace`, `hide_trace`: show or hide the trace as its chip's eye button does.
- `show_ac_parts`: sets whether the magnitude and phase of the named trace (or of every trace) are drawn.
- `set_ac_units`: sets the tile's magnitude unit, the dBm reference impedance and the phase unit as the tile settings do.
- `set_x_scale`: sets the tile's frequency axis scale as the tile settings do.
- `fit`: does what the tile's Fit button does.
- `run`: runs the study once at its parameters, as the study's Run button does. `run_sweep` runs its sweep, as the Run sweep button does; it SHALL be `refused` for a study without a sweep, and for a sweep of more points than the point limit unless `force` is true (the page SHALL NOT show its confirmation dialog for an action). Both SHALL be `refused` while the page has unsaved edits (an action never saves the config), while the page is running a study or a batch, and for a study that is running. The reply SHALL come as soon as the run has started, without waiting for it to finish; the result then appears in the page (and in the other pages showing the project) as for the user's own run.
- `cancel`: cancels the study's running sweep as its Cancel button does; `refused` when the study has no running sweep.

An action addressed to a tile of the wrong kind, or to a study or tile whose study type the catalogue entry does not list, SHALL be `refused`, naming the kind or type.

#### Scenario: Bode plot
- **WHEN** the page shows `a.kicad_sch` with `ac` study `bode` run, and the agent sends `select_study` `bode`, then `add_tile` with trace `/out`, then `set_ac_units` `{"magnitude": "db"}` and `fit` for the tile id the second reply gave
- **THEN** `bode` is selected with its tab in front, a waveform tile plots `/out` in dB over the whole run, and the config and its undo history are unchanged

#### Scenario: Unknown tile
- **WHEN** the agent sends `fit` for a tile id the page does not have
- **THEN** the page replies `not_found` naming the tile

#### Scenario: Run refused with unsaved edits
- **WHEN** the page has unsaved edits and receives `run` for study `s`
- **THEN** it replies `refused`, saying the page has unsaved edits, and runs nothing and saves nothing

#### Scenario: Big sweep needs force
- **WHEN** study `s` sweeps more points than the point limit and the page receives `run_sweep` without `force`
- **THEN** no dialog opens, nothing runs, and the page replies `refused` with the point count; with `force` true the sweep starts

#### Scenario: Agent layout change is not undone
- **WHEN** the agent closes a tile and the user then presses Ctrl+Z
- **THEN** the tile stays closed and only the user's own config edits are undone

### Requirement: Page view report
The server SHALL accept `POST /api/ui/state` with a body `{"project"}` (`null` or absent: every page). It SHALL send a `state` event to each page whose record shows that project (any project when none is named) and whose stream is open, wait up to 5 seconds for their replies (`POST /api/ui/replies/<id>` with `{"status": "applied", "view"}`), and answer `{"pages": [{"page_id", "project", "connected", "status", "view"}]}`, including background pages with `connected` false and `view` `null`, and pages that did not reply with status `no_answer`.

A page's `view` SHALL hold: `project`; `selected_study`; `unsaved`; `studies` as `[{"id", "name", "type", "status"}]` (`status` `idle`, `running`, `ok` or `error`); `panes` as `[{"id", "tabs", "active"}]` in layout order with the active pane named by `active_pane`; and `tiles` as `[{"id", "kind", "study", "title", "traces", "ac"}]`, where `title` is the tile's title as shown, `traces` (waveform tiles) is `[{"probe", "kind", "shown", "magnitude", "phase"}]` (`magnitude` and `phase` only for `ac` tiles) and `ac` (`ac` tiles) is `{"magnitude", "reference_ohms", "phase", "x_scale"}` with the values the tile uses.

#### Scenario: Tiles addressed by id
- **WHEN** a page shows `a.kicad_sch` with `ac` study `bode` selected and one waveform tile plotting `/out` in dB, and a client posts `/api/ui/state` for `a.kicad_sch`
- **THEN** the answer lists the page with `selected_study` `bode` and that tile with its id, kind `waveform`, its title, trace `/out` shown, and `ac.magnitude` `db`

#### Scenario: Background page listed
- **WHEN** a page showing `a.kicad_sch` is a background tab and the state is requested
- **THEN** it is listed with `connected` false and `view` `null`, and the answer does not wait for it

### Requirement: Every in-scope control maps to an action
Each page control that does what a catalogue action does (the study list's entries and its Run, Run sweep and Cancel buttons, each pane's "+ Add tile…", a tile's Close and Fit controls and their "…" menu items, a trace chip's eye, remove and magnitude/phase buttons, the traces list's entries, and the tile settings' magnitude unit, impedance, phase unit and frequency axis fields) SHALL carry out that action through the page's action dispatcher, and SHALL be marked with the action's name. The test suite SHALL check that every marked control names a catalogue action and that every catalogue action has at least one marked control or an `agent_only` reason.

#### Scenario: Unknown name caught
- **WHEN** a control is marked with an action name that is not in the catalogue
- **THEN** the test suite fails naming the control's file and the name

#### Scenario: Action without a control caught
- **WHEN** a catalogue action has no marked control and no `agent_only` reason
- **THEN** the test suite fails naming the action
