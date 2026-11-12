## Purpose

Let users create or load a simulation project, edit its `op` and `tran` studies, run them, and read the probed values and plot the transient waveforms from a browser, served by a local `kicadspice` process.

## Requirements

### Requirement: Local web server
The CLI SHALL provide a `serve` subcommand taking a required `--root <dir>` and an optional `--port <n>`. It SHALL start a web server that serves the browser UI and its API, listening on the loopback interface (`127.0.0.1`) only. There SHALL be no option to bind another interface. The command SHALL fail with a diagnostic on standard error and a nonzero exit status when `--root` is not an existing directory.

#### Scenario: Server starts on loopback
- **WHEN** a user runs `kicadspice serve --root <dir>` with an existing directory
- **THEN** the UI is reachable at `http://127.0.0.1:<port>/` and the command reports that URL

#### Scenario: Missing root
- **WHEN** a user runs `kicadspice serve --root <dir>` and `<dir>` does not exist
- **THEN** the command exits with a nonzero status and names the directory on standard error

### Requirement: Root confinement
Every file the server reads or writes on behalf of the UI SHALL lie inside the `--root` directory, except the working files of runs, which SHALL lie in the server's private scratch directory (see "Run scratch storage"). The server SHALL reject a request naming a path that resolves outside the root (including via `..` segments or symbolic links) without reading or writing anything.

#### Scenario: Path escapes the root
- **WHEN** a request names a project path such as `../other/x.kicad_sch`
- **THEN** the server rejects the request with an error and no file outside the root is read or written

#### Scenario: Run files stay out of the root
- **WHEN** the user runs a `tran` study from the UI
- **THEN** no file is created or changed under the root

### Requirement: Project listing
The server SHALL list every `.kicad_sch` file under the root as a project, giving its root-relative path and, for each, whether a sibling `<name>.json` config exists and whether a sibling `<name>.cir` netlist exists.

#### Scenario: Schematic with config and netlist
- **WHEN** the root contains `basic_R_divider/basic_R_divider.kicad_sch`, `.json` and `.cir`
- **THEN** the listing includes that project marked as having a config and a netlist

#### Scenario: Schematic without config
- **WHEN** a schematic has no sibling `.json`
- **THEN** the listing includes it marked as having no config, so the UI can offer to create one

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL reference the schematic by its file name as `project` and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, so the file passes the same validation as the CLI. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written with `project` `b.kicad_sch` and a single `op` study, and `kicadspice run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with an identifier of the file's modification state. A save SHALL validate the supplied config with the same rules as `kicadspice run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis` and `sources`). A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's modification state differs from the identifier supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names and component designators. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout` and the components `R1`, `R2` and `V1`

#### Scenario: Netlist missing
- **WHEN** the project's `.cir` does not exist
- **THEN** the response reports the netlist as unavailable and the UI falls back to free-text entry with a notice

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op` or `tran`, setting each study's `id`, `name`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, labelled "DC" and "AC"). When adding a study the user SHALL choose its type, `op` or `tran`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes. The type of an existing study SHALL be shown and SHALL NOT be editable. Probes SHALL be chosen from the netlist's nets when available, and any text SHALL also be accepted. Parameter `ref` entry SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. The UI SHALL present `dc` and `ac` inputs for a parameter entry only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and SHALL NOT present them otherwise. The UI SHALL NOT present the `value` input for a parameter entry whose `ref` designates a voltage or current source, except that a non-empty `value` already stored on such an entry SHALL still be shown, highlighted as a warning, so it can be seen and removed; an entry already carrying `dc` or `ac` (key matched in any case) on a ref that is not a source SHALL still show those inputs, visibly highlighted as a warning, so no stored value is hidden and the user can spot and remove it; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. Clearing a `dc` or `ac` input SHALL remove that key. The UI SHALL NOT validate `dc` or `ac` values. Studies of type `op` and `tran` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**, and a `tran` study's list entry SHALL also show its type badge. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge). Activating it SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op` with id `dc2`, a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op`

#### Scenario: Add a tran study
- **WHEN** the user adds a study of type `tran`, adds probe `/Vout`, and saves
- **THEN** the config on disk contains that study with `type` `tran`, probe `/Vout` and `analysis` `{"tstep": "1u", "tstop": "1m"}`, and `kicadspice run` accepts the config

#### Scenario: Edit parameters
- **WHEN** the user adds a parameter with ref `R1` and value `47k` to a study and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "R1", "value": "47k"}`

#### Scenario: Set DC and AC on a source
- **WHEN** the user adds a parameter with ref `V1`, enters DC `5` and AC `1`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC and AC offered only for V and I refs
- **WHEN** a parameter entry's ref is `R1`
- **THEN** no DC or AC input is shown, and changing the ref to `I2` makes them appear

#### Scenario: No value input for V and I refs
- **WHEN** a parameter entry's ref is `V1` or `I2` and it has no stored `value`
- **THEN** no value input is shown (and a newly added row gains one only when its ref is changed to a non-source ref), while for `R1` it is shown

#### Scenario: Stored value on a source is highlighted
- **WHEN** a loaded config has `{"ref": "V1", "value": "5"}`
- **THEN** the value input is shown with `5`, highlighted as a warning, and is removed from the saved config when cleared

#### Scenario: Stored dc/ac on a non-source ref are highlighted
- **WHEN** a loaded config has `{"ref": "R1", "dc": "5"}`, or the user changes the ref of a source entry with DC `5` to `R1`
- **THEN** the DC input remains shown with `5`, highlighted as a warning, until cleared; the config is saved with that value if left alone, and the key is removed when the input is cleared

#### Scenario: Any key case loads
- **WHEN** a loaded config has `{"ref": "V1", "Dc": "5"}`
- **THEN** the DC input shows `5`, and editing it keeps the `Dc` key

#### Scenario: Tran study is editable and runnable
- **WHEN** the config contains a `tran` study and the user selects it
- **THEN** its id, name, probes, parameters, sources and analysis can be edited, its list entry shows a `tran` badge, a run control and an enabled checkbox, and **Run all** runs it

#### Scenario: Other study types are read-only
- **WHEN** a loaded config contains a study of a type other than `op` or `tran`
- **THEN** the study is listed with its type and cannot be edited or run in the UI

#### Scenario: Panel has no study actions
- **WHEN** a study is selected for editing
- **THEN** the configuration panel shows no "Study" group and no Run or Delete button

#### Scenario: Delete confirmed from the list
- **WHEN** the user clicks the delete button on a study's list entry and confirms
- **THEN** the study is removed from the list and the UI shows unsaved edits

#### Scenario: Delete declined
- **WHEN** the user clicks the delete button on a study's list entry and cancels the confirmation
- **THEN** the study remains in the list and nothing changes

#### Scenario: Delete does not select or run
- **WHEN** the user clicks the delete button or the run arrow on a list entry other than the selected one
- **THEN** the click performs only that action and does not change the selected study

### Requirement: Run studies
The UI SHALL let the user run one selected study, all selected studies, or all runnable (`op` and `tran`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one request per study, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes. Each run SHALL use the same execution as `kicadspice run --study <id>`, except that a `tran` run SHALL write no CSV files and SHALL return a run summary instead (see "Tran run resource"), and SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running. The server SHALL reject a request to run a study whose type is neither `op` nor `tran`.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with an `op` study that fails and a `tran` study that succeeds
- **THEN** both are attempted, the failed study shows `error` with its message, and the `tran` study shows `ok` and its waveforms

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a study whose type is neither `op` nor `tran`
- **THEN** the server rejects it with an error that names the unsupported type

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with one row per probed net and its recorded value in volts; for a successful `tran` study, each probe's waveform (see "Waveform tile"); for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies, and are not persisted across page reloads.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table

#### Scenario: Waveforms shown
- **WHEN** study `tr` with probes `/in` and `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting each of `/in` and `/out` against time

### Requirement: Test harness sources editing
For a study of type `op` or `tran`, the UI SHALL let the user add, edit and remove entries of the study's `sources`, each with a non-empty `name`, a positive net, a negative net (new entries default to `GND`) and a `DC` value. Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted. The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved. Removing every source SHALL remove the study's `sources` key. A source entry carrying a `stimulus` SHALL show a read-only badge naming its type; its `stimulus` SHALL be preserved on save and the UI SHALL NOT offer to edit it. Fields of a source that the UI does not edit SHALL be preserved on save. Studies of other types SHALL continue to display their sources, if any, read-only.

#### Scenario: Add rails to an op study
- **WHEN** the user adds three sources named `p12`, `n12` and `p5` to an `op` study, with positive nets `/VBUS_+12`, `/VBUS_-12` and `+5V`, negative net `GND` and `DC` `12`, `-12` and `5`, and saves
- **THEN** the study's `sources` in the file contains three `V` entries with those names, `nets` and `DC` values, and `kicadspice run` accepts the config

#### Scenario: SPICE value accepted
- **WHEN** the user enters `450m` as a source's DC and saves
- **THEN** the file contains `"DC": "450m"` and the save is not rejected by the UI

#### Scenario: Numeric DC untouched
- **WHEN** a loaded config has a source with `"DC": 12` and the user edits only its name
- **THEN** the saved source still has `"DC": 12` as a number

#### Scenario: Stimulus preserved and read-only
- **WHEN** a source with a `SIN` stimulus is loaded into an `op` or `tran` study and the user changes its DC and saves
- **THEN** the row shows a `SIN` badge with no stimulus inputs, and the saved source retains the original `stimulus` unchanged

#### Scenario: Removing the last source
- **WHEN** the user removes the only source of an `op` or `tran` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Edit sources of a tran study
- **WHEN** the user adds a source with DC `5` to a `tran` study that already has a `SIN` source, and saves
- **THEN** the study's `sources` in the file contains both, with the `SIN` stimulus unchanged

#### Scenario: Other study types read-only
- **WHEN** a study of a type other than `op` or `tran` with sources is selected
- **THEN** its sources are shown without edit, add, remove or copy controls

### Requirement: Copy sources between studies
The UI SHALL offer a "Copy sources from…" action on an `op` or `tran` study, listing the other studies that have at least one source. Choosing one SHALL merge copies of its sources into the current study as an unsaved edit: sources whose names are not already in the current study SHALL be appended, copied by value (including any `stimulus`), with no link to the source study afterwards. When one or more copied names clash with names already in the current study (compared exactly), the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing source, do not copy the clashing one), **Overwrite** (replace the existing source in place with the copy) or **Keep both** (append the copy under the name with the suffix `_copy1`, or the lowest `_copyN` not already in use in the current study). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has sources.

#### Scenario: Copy into an empty study
- **WHEN** study `a` has three sources, study `b` has none, and the user copies from `a` into `b`
- **THEN** `b` lists the same three sources and the UI shows unsaved edits; editing them does not change `a`

#### Scenario: Copy rails from an op study into a tran study
- **WHEN** an `op` study has rail sources and the user copies them into a `tran` study
- **THEN** the `tran` study lists copies of those sources after its own, as an unsaved edit

#### Scenario: Merge without clashes
- **WHEN** the current study has source `x` and the user copies from a study with sources `p12` and `p5`
- **THEN** the current study has `x`, `p12` and `p5` and no choice is asked

#### Scenario: Clash skipped
- **WHEN** both studies have a source `p12` with different DC values and the user chooses Skip
- **THEN** the current study keeps its own `p12` and receives the other copied sources

#### Scenario: Clash overwritten
- **WHEN** both studies have a source `p12` with different DC values and the user chooses Overwrite
- **THEN** the current study's `p12` takes the copied nets and DC, at its original position

#### Scenario: Clash kept both
- **WHEN** both studies have a source `p12` and the user chooses Keep both
- **THEN** the current study has its own `p12` and a copied `p12_copy1`; copying again and choosing Keep both adds `p12_copy2`

#### Scenario: Cancel
- **WHEN** the user cancels the clash choice
- **THEN** the current study is unchanged

### Requirement: Test harness source warnings
The UI SHALL highlight, with an explanatory tooltip and without blocking save or run, (a) a source net that is not among the netlist's net names, with `GND` and `0` exempt and the comparison case-insensitive, and (b) a source whose name prefixed with `V` equals a netlist component designator, compared case-insensitively. When the netlist is unavailable, neither warning SHALL be shown.

#### Scenario: Unknown net highlighted
- **WHEN** a source's positive net is `/NOPE`, which is not in the netlist
- **THEN** that net input is highlighted with a tooltip, and the config can still be saved

#### Scenario: Ground not flagged
- **WHEN** a source's negative net is `GND` or `0`
- **THEN** no warning is shown for it

#### Scenario: Name clash highlighted
- **WHEN** the netlist contains `V1` and a source is named `1`
- **THEN** the name input is highlighted with a tooltip stating that it clashes with `V1`

#### Scenario: No netlist, no warnings
- **WHEN** the project's netlist is unavailable
- **THEN** no source warnings are shown

### Requirement: Three-panel layout
When a project config is open, the UI SHALL show three panels side by side, left to right: the **study list**, the **config** panel for the selected study, and the **workspace**. The config panel SHALL hold the study's editors only and SHALL NOT show run results. Every editor in the config panel SHALL be usable without horizontal scrolling at the panel's minimum width of 280 px; editors MAY wrap or stack their fields to fit. The workspace SHALL take the remaining width.

#### Scenario: Three panels shown
- **WHEN** the user opens a project that has a config
- **THEN** the study list, the config panel and the workspace are shown left to right

#### Scenario: No results in the config panel
- **WHEN** an `op` study has run and is selected
- **THEN** the config panel shows its editors but no results table, and its values appear in the workspace

#### Scenario: Narrow config panel
- **WHEN** the config panel is at its minimum width and the selected study has parameters and sources
- **THEN** every parameter and source field can be read and edited without scrolling the panel horizontally

### Requirement: Collapsible and resizable side panels
The study list and the config panel SHALL each be resizable by dragging the divider on their right edge, and SHALL each be collapsible to a narrow rail and expandable again from that rail. Collapsing a panel SHALL give its width to the workspace and SHALL NOT discard unsaved edits or change the selected study. Each panel's width and collapsed state SHALL be remembered in browser storage and restored on the next page load; when browser storage is unavailable the UI SHALL still work, using default widths with both panels expanded.

#### Scenario: Collapse the config panel
- **WHEN** the user collapses the config panel while it has unsaved edits
- **THEN** the panel shrinks to a rail, the workspace widens, and the unsaved-changes indicator is still shown

#### Scenario: Expand from the rail
- **WHEN** the user activates a collapsed panel's rail
- **THEN** the panel is restored to its previous width with its content unchanged

#### Scenario: Panel state restored
- **WHEN** the user collapses the study list, resizes the config panel and reloads the page
- **THEN** the study list is still collapsed and the config panel has the width it was given

### Requirement: Workspace tiles
The workspace SHALL hold zero or more tiles stacked vertically, each spanning the workspace width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and id in its header. Tiles SHALL NOT depend on which study is selected: selecting a study in the list SHALL NOT add, remove, reorder or change any tile. The workspace SHALL offer an action to add a tile for a chosen study that has none. An empty workspace SHALL show a hint that running a study adds its results here.

#### Scenario: Selection does not change tiles
- **WHEN** the workspace shows tiles for studies `a` and `b` and the user selects study `c`
- **THEN** the config panel shows `c` and the workspace still shows the tiles for `a` and `b`, unchanged

#### Scenario: Close a tile
- **WHEN** the user closes the tile for study `a`
- **THEN** the tile is removed from the workspace, and study `a` and its last result are unchanged

#### Scenario: Reorder tiles
- **WHEN** the workspace shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** study `a` has run, its tile was closed, and the user adds a tile for `a`
- **THEN** a tile for `a` is shown with its last result

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error) and, for a successful `op` study, a table with one row per probed net and its value in volts; for a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so. When an `op` study runs and the workspace has no tile for it, the UI SHALL add a values tile for that study at the bottom of the workspace. When the workspace already has a tile for the study, running it SHALL update that tile in place, keeping its position and height.

#### Scenario: Run adds a tile
- **WHEN** the user runs study `op` and the workspace has no tile for it
- **THEN** a values tile for `op` is added at the bottom of the workspace, showing its status and, on success, its probed values

#### Scenario: Re-run updates in place
- **WHEN** the workspace has a values tile for `op` in the second position and the user runs `op` again
- **THEN** the same tile shows the new values and is still second, with the same height

#### Scenario: Run all adds tiles in order
- **WHEN** the user runs all studies, the config has `op` studies `a` and `b`, and the workspace has no tiles
- **THEN** values tiles for `a` and `b` are added in that order

### Requirement: Tile lifecycle follows the study
When a study's id is changed in the editor, every tile referring to the old id SHALL refer to the new id and keep showing that study's last result. When a study is deleted, or a tile refers to an id that is not in the loaded config, the tile SHALL remain in place and SHALL say that the study is not in the config, until the user closes it. Saving, reloading or overwriting the config SHALL NOT remove tiles.

#### Scenario: Study renamed
- **WHEN** the workspace has a tile for study `dc1` and the user changes that study's id to `dc2`
- **THEN** the tile now shows `dc2` with the result previously shown for `dc1`

#### Scenario: Study deleted
- **WHEN** the workspace has a tile for study `a` and the user deletes study `a`
- **THEN** the tile stays where it was and states that study `a` is not in the config

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (which tiles exist, which study each refers to, the probe and x-group of each waveform tile, their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges or zoom: a restored tile SHALL show that its study has not run yet. A layout saved before waveform tiles existed SHALL still load. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty workspace and SHALL still work.

#### Scenario: Layout restored after reload
- **WHEN** the workspace has tiles for `a` then `b` and the user reloads the page and reopens the project
- **THEN** tiles for `a` then `b` are shown with their previous heights, each saying its study has not run yet

#### Scenario: Layout per project
- **WHEN** project `x` has a tile for study `op` and the user opens project `y`
- **THEN** the workspace shows `y`'s saved layout (or is empty), and reopening `x` shows its tile again

#### Scenario: Config not touched
- **WHEN** the user rearranges tiles
- **THEN** the project config is not marked as having unsaved changes and no file under the root is written

#### Scenario: Waveform tiles restored
- **WHEN** the workspace has waveform tiles for `tr` probes `/in` and `/out` in one x-group, and the user reloads the page and reopens the project
- **THEN** both tiles are shown in the same order and heights, still in one x-group, each saying its study has not run yet

### Requirement: Transient analysis editing
For a study of type `tran`, the config panel SHALL show an **Analysis** section with inputs for `tstep`, `tstop` and `tstart` and a checkbox for `uic`. The `tstep`, `tstop` and `tstart` inputs SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `1u` are valid). A value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered. Clearing `tstart` SHALL remove that key; clearing `tstep` or `tstop` SHALL leave the key absent, so the save is rejected by validation with its message. Checking `uic` SHALL save `"uic": true`; unchecking it SHALL save `"uic": false` when the key was present and SHALL NOT add the key otherwise. Fields of `analysis` that the UI does not edit SHALL be preserved on save. The Analysis section SHALL NOT be shown for other study types.

#### Scenario: Edit timing with SPICE values
- **WHEN** the user sets a `tran` study's `tstep` to `10u` and `tstop` to `5m` and saves
- **THEN** the study's `analysis` in the file contains `"tstep": "10u"` and `"tstop": "5m"`, and `kicadspice run` accepts the config

#### Scenario: Untouched numbers stay numbers
- **WHEN** a loaded `tran` study has `"analysis": {"tstep": 1e-6, "tstop": 0.02}` and the user edits only `tstop` to `10m`
- **THEN** the saved `analysis` has `tstep` as the number `1e-06` and `tstop` as `"10m"`

#### Scenario: Clearing tstart removes it
- **WHEN** a `tran` study has `"tstart": "1m"` and the user clears the input and saves
- **THEN** the saved `analysis` has no `tstart` key

#### Scenario: Clearing tstop is rejected on save
- **WHEN** the user clears a `tran` study's `tstop` input and saves
- **THEN** the save is rejected with the missing-`analysis.tstop` message and the file is unchanged

#### Scenario: UIC checkbox
- **WHEN** a `tran` study has no `uic` key and the user checks UIC and saves
- **THEN** the saved `analysis` contains `"uic": true`, and unchecking it and saving gives `"uic": false`

#### Scenario: Unknown analysis fields preserved
- **WHEN** a loaded `tran` study's `analysis` has an extra field the UI does not edit and the user changes `tstep`
- **THEN** the saved `analysis` still contains the extra field unchanged

#### Scenario: No analysis for op studies
- **WHEN** an `op` study is selected
- **THEN** no Analysis section is shown

### Requirement: Tran run resource
When the UI runs a `tran` study, the server SHALL keep the run's data and give it a new run id, unique for the life of the server process. The run request SHALL return `{"id", "name", "status": "ok", "type": "tran", "run_id", "t0", "t1", "points", "probes"}`, where `t0` and `t1` are the first and last simulated times in seconds, `points` is the number of time samples, and `probes` maps each probed net to `{"min", "max"}`, its smallest and largest value in volts. A failed `tran` run SHALL return `{"id", "name", "status": "error", "error"}` and keep no data. The server SHALL keep only the latest run of each study, identified by project path and study id: a new run of that study, whether it succeeds or fails, SHALL discard the previous one. A UI run SHALL write no CSV files. Runs SHALL be kept in server memory only and are lost when the server stops.

#### Scenario: Tran run returns a summary
- **WHEN** the UI runs a `tran` study with probe `/out` and `tstop` `1m`
- **THEN** the response has status `ok`, a `run_id`, `t1` equal to 0.001, a positive `points`, and `min` and `max` for `/out`

#### Scenario: No CSV files from the UI
- **WHEN** the UI runs a `tran` study
- **THEN** no `.csv` file is written beside the config or anywhere else under the root

#### Scenario: Re-run discards the previous run
- **WHEN** a `tran` study has run with id `A` and runs again, getting id `B`
- **THEN** waveform requests for `B` succeed and requests for `A` are answered "not found"

#### Scenario: Failed run discards the previous run
- **WHEN** a `tran` study has run with id `A`, its probe is renamed to a net that does not exist, and it runs again
- **THEN** the run returns status `error` with the message, and requests for `A` are answered "not found"

### Requirement: Run scratch storage
When it starts, the server SHALL create a private scratch directory that is not inside the `--root` directory. The working files of every UI run (the edited netlist, any harness netlist, the raw file and the simulator log) SHALL be written under that directory and nowhere else. A run's working files SHALL be removed once its data has been read. The scratch directory and everything in it SHALL be removed when the server stops.

#### Scenario: Scratch is outside the root
- **WHEN** the server is running with `--root <dir>`
- **THEN** its scratch directory is not `<dir>` or inside `<dir>`

#### Scenario: Scratch removed on shutdown
- **WHEN** the server stops normally after one or more runs
- **THEN** its scratch directory no longer exists

### Requirement: Windowed waveform data
The server SHALL provide `GET /api/runs/<run_id>/waveform` with query parameters `probe` (a probed net of that run, required), `t0` and `t1` (the time window in seconds; each defaults to the run's first or last time) and `width` (the plot width in pixels, an integer from 1 to 10000, required). It SHALL return `{"run_id", "probe", "t0", "t1", "decimated", "points", "time", "values"}`, where `points` is the number of samples of the run inside the window, and `time` and `values` are equal-length arrays in increasing time order. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside the window, with `decimated` false. Otherwise the server SHALL divide the window into `width` equal columns and, for each column that holds samples, return the column's smallest and largest sample in the order they occur (one sample when they are the same), with `decimated` true. In both cases the response SHALL also include the last sample before `t0` and the first sample after `t1`, when they exist, so that a line drawn through the samples reaches the window edges. Values SHALL be returned at full precision. An unknown or discarded run id, or a `probe` that the run did not record, SHALL be answered with a "not found" error. A missing or out-of-range `width`, or `t0` not less than `t1`, SHALL be rejected with an error.

#### Scenario: Short window at full resolution
- **WHEN** a run has 300 samples between `t0` and `t1` and the request has `width` 500
- **THEN** the response has `decimated` false and all 300 samples, plus the nearest sample outside each edge

#### Scenario: Long window keeps the extremes
- **WHEN** a run has 100000 samples in the window, including a one-sample spike, and the request has `width` 500
- **THEN** the response has `decimated` true, at most 1002 samples, and includes the spike sample and the window's smallest and largest values

#### Scenario: Unknown probe
- **WHEN** a request names a probe the run did not record
- **THEN** the server answers "not found" and names the probe

#### Scenario: Invalid window
- **WHEN** a request has `t0` equal to `t1`, or `width` 0
- **THEN** the server rejects it with an error and returns no data

### Requirement: Waveform tile
A waveform tile SHALL show one probe of one `tran` study: its header SHALL show the study's name, the study id and the probe, and its body SHALL plot the probe's voltage against time, with a time axis in seconds and a voltage axis in volts, both with SI-prefixed tick labels. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run did not record the tile's probe, that the probe is not in the latest run. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range or its size changes. When a `tran` study runs and the workspace has no waveform tile for that study, the UI SHALL add one waveform tile per probe at the bottom of the workspace, in the study's probe order, all in one new x-group. When the workspace already has a waveform tile for the study, running it SHALL update its tiles in place, keeping their positions and heights, and SHALL NOT add tiles. The workspace's add-tile action SHALL also offer each probe of each `tran` study that has no waveform tile for that probe; a tile added this way SHALL start in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and the workspace has no tile for `tr`
- **THEN** waveform tiles for `/in` then `/out` are added at the bottom of the workspace, in one x-group, and each plots its probe once the run succeeds

#### Scenario: Re-run updates in place
- **WHEN** the workspace has waveform tiles for `tr` and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same positions and heights, plot the new run, and no tile is added

#### Scenario: Probe no longer recorded
- **WHEN** the workspace has a waveform tile for `tr` probe `/mid`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** that tile says `/mid` is not in the latest run, and the other tiles plot the new run

#### Scenario: Error shown in waveform tiles
- **WHEN** a `tran` study with waveform tiles fails to run
- **THEN** each of its tiles shows the error status and message in place of the plot

#### Scenario: Add a waveform tile manually
- **WHEN** `tr` has run, the tile for its probe `/out` was closed, and the user adds a tile for `tr` `/out`
- **THEN** a waveform tile for `/out` is shown, plotting the latest run, in an x-group of its own

#### Scenario: Theme followed
- **WHEN** the operating system switches between light and dark mode while waveform tiles are shown
- **THEN** the plots redraw in the new theme's colours

### Requirement: X-groups
Every waveform tile SHALL belong to exactly one x-group. All tiles in an x-group SHALL show the same time range: zooming, panning or fitting the time axis in one tile SHALL apply to every tile in its group, and SHALL NOT change tiles in other groups. Each tile's voltage axis SHALL remain its own. Each tile's header SHALL show which x-group it belongs to, and SHALL let the user move the tile into another existing x-group or into a new x-group of its own; a tile that joins a group SHALL take on that group's time range. A group whose time range has not been set SHALL show the full time range of the first run it plots. Running a study SHALL NOT change its group's time range once set; fitting SHALL show the full time range of the group's runs.

#### Scenario: Zoom applies to the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the user zooms the time axis of `/in`
- **THEN** `/out` shows the same time range as `/in`, and `/clk` is unchanged

#### Scenario: Voltage axes stay separate
- **WHEN** the user zooms the voltage axis of `/in`
- **THEN** the voltage axis of `/out` in the same group is unchanged

#### Scenario: Move a tile to another group
- **WHEN** the user moves the `/clk` tile into the group of `/in` and `/out`
- **THEN** `/clk` shows the same time range as `/in`, and later zooming any of the three applies to all three

#### Scenario: Move a tile to a new group
- **WHEN** the user moves `/out` into a new x-group
- **THEN** zooming `/out` no longer changes `/in`, and zooming `/in` no longer changes `/out`

#### Scenario: Re-run keeps the zoom
- **WHEN** a group is zoomed to 0.2 ms–0.3 ms and its study runs again
- **THEN** the group still shows 0.2 ms–0.3 ms, now plotting the new run

### Requirement: Plot navigation
In a waveform tile, turning the mouse wheel over the plot SHALL zoom the time axis in or out around the time under the pointer, and Shift+wheel SHALL zoom the voltage axis around the voltage under the pointer. Dragging in the plot SHALL pan the time axis, and SHALL also pan the voltage axis once the user has zoomed it. Dragging with Ctrl (Cmd on macOS) held SHALL zoom both axes to the dragged box. Double-clicking the plot, or the tile's Fit button, SHALL show the full time range of the group's runs and fit the voltage axis to the data. Until the user zooms or pans the voltage axis, it SHALL fit the data in the visible time range.

#### Scenario: Wheel zooms around the pointer
- **WHEN** the pointer is at 0.4 ms on a plot showing 0–1 ms and the user turns the wheel to zoom in
- **THEN** the plot shows a shorter time range that still has 0.4 ms at the same horizontal position

#### Scenario: Shift+wheel zooms voltage
- **WHEN** the user turns the wheel with Shift held over a plot
- **THEN** only the voltage axis zooms, and the time axis of the plot and its group is unchanged

#### Scenario: Drag pans time
- **WHEN** the user drags left across a plot whose voltage axis has not been zoomed
- **THEN** the plot and its group show a later time range of the same length, and the voltage axis fits the newly visible data

#### Scenario: Box zoom
- **WHEN** the user Ctrl-drags a box from 0.2 ms to 0.3 ms and from 1 V to 2 V
- **THEN** the group shows 0.2 ms–0.3 ms and that tile's voltage axis shows 1 V–2 V

#### Scenario: Fit
- **WHEN** a zoomed plot is double-clicked
- **THEN** its group shows the whole run and its voltage axis fits the data
