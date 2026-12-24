## Purpose

Let users create or load a simulation project, edit its `op` and `tran` studies, run them, and read the probed values and plot, measure and export the transient waveforms from a browser, served by a local `spiceanalyst` process.
## Requirements
### Requirement: Local web server
The CLI SHALL provide a `serve` subcommand taking a required `--root <dir>` and an optional `--port <n>`. It SHALL start a web server that serves the browser UI and its API, listening on the loopback interface (`127.0.0.1`) only. There SHALL be no option to bind another interface. The command SHALL fail with a diagnostic on standard error and a nonzero exit status when `--root` is not an existing directory.

The server SHALL record itself in the server registry while it runs (see the `ui-launcher` capability). It SHALL accept `POST /api/shutdown` only when the request carries its stop token. With the token, the server SHALL shut down normally, removing its scratch directory and its registry record. Without the token, or with a wrong one, the server SHALL reject the request and keep running. The stop token SHALL NOT be sent to the browser.

A shutdown, by the stop token or by Ctrl+C, SHALL complete within 5 seconds even while pages hold open live update streams: the server SHALL end those streams rather than wait for the pages to close them.

#### Scenario: Server starts on loopback
- **WHEN** a user runs `spiceanalyst serve --root <dir>` with an existing directory
- **THEN** the UI is reachable at `http://127.0.0.1:<port>/` and the command reports that URL

#### Scenario: Missing root
- **WHEN** a user runs `spiceanalyst serve --root <dir>` and `<dir>` does not exist
- **THEN** the command exits with a nonzero status and names the directory on standard error

#### Scenario: Shutdown with the token
- **WHEN** a client posts to `/api/shutdown` with the server's stop token
- **THEN** the server exits, its scratch directory is removed, and its registry record is gone

#### Scenario: Shutdown without the token
- **WHEN** a client posts to `/api/shutdown` with no token or a wrong one
- **THEN** the server rejects the request and keeps serving

#### Scenario: Shutdown with open pages
- **WHEN** two browser pages are open on the server and the user runs `spiceanalyst ui --stop`
- **THEN** the server process exits within 5 seconds and its registry record is gone

### Requirement: Root confinement
Every file the server reads or writes on behalf of the UI SHALL lie inside the `--root` directory, except the working files of runs, which SHALL lie in the server's private scratch directory (see "Run scratch storage"). The server SHALL reject a request naming a path that resolves outside the root (including via `..` segments or symbolic links) without reading or writing anything.

#### Scenario: Path escapes the root
- **WHEN** a request names a project path such as `../other/x.kicad_sch`
- **THEN** the server rejects the request with an error and no file outside the root is read or written

#### Scenario: Run files stay out of the root
- **WHEN** the user runs a `tran` study from the UI
- **THEN** no file is created or changed under the root

### Requirement: Project listing
The server SHALL list as a project each `.kicad_sch` file under the root that has a sibling `<name>.kicad_pro` (the root schematic of a KiCad project) or a sibling `<name>.json` config, giving its root-relative path and, for each, whether a sibling `<name>.json` config exists and whether its netlist `_spice/<name>.cir` exists (see the `netlist-export` capability's sheet netlist names). A `<name>.cir` beside the schematic SHALL NOT count as a netlist. A `.kicad_sch` file inside a `_spice` folder SHALL NOT be listed. A `.kicad_sch` with neither sibling, such as a sub-sheet file or a KiCad autosave copy, SHALL NOT be listed. A `.kicad_pro` without a sibling `<name>.kicad_sch` SHALL NOT be listed. spiceanalyst's own temporary schematic copies, made while a sheet is exported, SHALL NOT be listed. Leaving a schematic out of the listing SHALL NOT stop the other project operations from accepting its path.

#### Scenario: Schematic with config and netlist
- **WHEN** the root contains `basic_R_divider/basic_R_divider.kicad_sch`, `.kicad_pro`, `.json` and `_spice/basic_R_divider.cir`
- **THEN** the listing includes that project marked as having a config and a netlist

#### Scenario: Schematic without config
- **WHEN** a schematic has a sibling `.kicad_pro` but no sibling `.json`
- **THEN** the listing includes it marked as having no config, so the UI can offer to create one

#### Scenario: Sub-sheet files not listed
- **WHEN** the root contains the `hier` project (`hier.kicad_pro`, `hier.kicad_sch`, and the sub-sheet files `amp.kicad_sch`, `bias.kicad_sch` and `channel.kicad_sch`) and none of them has a config
- **THEN** the listing includes `hier/hier.kicad_sch` and none of the sub-sheet files

#### Scenario: Sub-sheet with a config stays listed
- **WHEN** a sub-sheet file such as `hier/amp.kicad_sch` has a sibling `amp.json`
- **THEN** the listing includes `hier/amp.kicad_sch` marked as having a config

#### Scenario: Config without a KiCad project file
- **WHEN** a schematic has a sibling `.json` config but no sibling `.kicad_pro`
- **THEN** the listing includes it marked as having a config

#### Scenario: Autosave copies not listed
- **WHEN** a project's directory holds a KiCad autosave copy `_autosave-<name>.kicad_sch`
- **THEN** the listing does not include it

#### Scenario: Project file without a schematic
- **WHEN** a directory holds `x.kicad_pro` and no `x.kicad_sch`
- **THEN** the listing includes nothing for it

#### Scenario: Temporary copies not listed
- **WHEN** the projects are listed while a sheet export has temporary schematic copies in the project's directory
- **THEN** the listing does not include them

#### Scenario: Unlisted schematic still opens
- **WHEN** a client requests the config, netlist or status of a `.kicad_sch` under the root that the listing leaves out
- **THEN** the request is handled the same as for a listed project

#### Scenario: Old netlist beside the schematic does not count
- **WHEN** a project has `basic_R_divider.cir` beside its schematic and no `_spice/basic_R_divider.cir`
- **THEN** the listing marks it as having no netlist

### Requirement: Create a project config
The server SHALL create a project config by writing `<name>.json` beside an existing `<name>.kicad_sch`. The new file SHALL begin with `"$schema"`, the URL of spiceanalyst's schema for the current config format, and `"format_version"`, the current format (see the `config-schema` capability), in that order. It SHALL name the project by its name, the schematic's file name without `.kicad_sch`, as `project` (see the `cli-node-voltage` capability's "Project name in a configuration") and SHALL contain one `op` study with id `op`, name `Operating point` and no probes, written as `"probes": {"voltage": [], "current": []}`, so the file passes the same validation as the CLI. When the project's netlist resolves and can be read, that study SHALL also have `parameters` holding one `{"param": <name>, "value": <value>}` entry per top-level `.param` definition the netlist information gives, in the same order, with the same spelling and value text. When the netlist has no top-level `.param`, is absent, or cannot be read, the study SHALL have no `parameters`, and creating the config SHALL still succeed. The server SHALL NOT overwrite an existing config and SHALL report an error when the schematic does not exist.

#### Scenario: Create beside a schematic
- **WHEN** a user creates a project for `a/b.kicad_sch` and `a/b.json` does not exist
- **THEN** `a/b.json` is written starting with `$schema` and `"format_version": 1`, with `project` `b` and a single `op` study, and `spiceanalyst run a/b.json` accepts it

#### Scenario: Config already exists
- **WHEN** a user creates a project for a schematic whose `<name>.json` already exists
- **THEN** the request fails with an error and the existing file is unchanged

#### Scenario: Starter study gets the netlist's .param entries
- **WHEN** a user creates a project for the `param_divider` schematic and its config does not exist
- **THEN** the starter `op` study has `parameters` `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]`, and `spiceanalyst run` accepts the config

#### Scenario: Starter study without .param entries
- **WHEN** a user creates a project for a schematic whose netlist has no top-level `.param`, or has no netlist
- **THEN** the config is written with a starter `op` study that has no `parameters`

### Requirement: Load and save a project config
The server SHALL return a project's config as parsed JSON together with its version: an opaque identifier of the file's content. Two different contents SHALL get different versions, however close together they were written; writing the same bytes again (a save that changes nothing, a touch, or an outside edit that restores the content) SHALL keep the version. A load's version SHALL never be newer than the config it returns, and a save's response SHALL give the version of the content that save wrote. A save SHALL validate the supplied config with the same rules as `spiceanalyst run` and, when valid, replace the file's contents with the supplied config, preserving every field the UI did not edit (such as `description`, non-`op` studies, `analysis`, `sources` and `sweep`). When the loaded config has a study whose `probes` is in the older list form, the server SHALL return that study's `probes` as `{"voltage": <the list>, "current": []}`. The UI SHALL NOT mark that as an unsaved edit, and the file SHALL NOT be rewritten until the user next saves, which then writes every study's `probes` in the object form. A save SHALL write `format_version` as the current format, whether the supplied config has one or not. A save SHALL keep a supplied `$schema` as it is, except that one that is spiceanalyst's schema URL for another format SHALL be replaced by the current format's URL; a save SHALL NOT add a `$schema` to a config that has none. A load of a config that spiceanalyst refuses for its `format_version` (see the `config-schema` capability) SHALL fail with that message and SHALL NOT change the file. A config that fails validation SHALL NOT be written, and the response SHALL carry the validation message. A save SHALL be refused when the file's current version differs from the version supplied with it, leaving the file unchanged and letting the user choose to reload or to overwrite explicitly.

A save request MAY name the page that sends it with the `X-Spiceanalyst-Page` header. A successful save's response SHALL be `{"version", "unsaved_pages"}`, where `unsaved_pages` is the number of open pages, other than the saving page, that show the saved project, had unsaved edits, and were sent a `config` event for this save (see "Detecting config changes"); it SHALL be `0` when there are none. Those pages keep their edits and show the "changed on disk" banner (see "Following config changes in the page").

#### Scenario: Round-trip preserves unedited content
- **WHEN** a config containing a `tran` study, `sources` and a `description` is loaded, an `op` study is renamed in the UI, and the config is saved
- **THEN** the written file contains the new name and every other field and study exactly as they were

#### Scenario: Round-trip preserves a sweep
- **WHEN** a config whose study has a `sweep` is loaded, that study's parameters are edited in the UI, and the config is saved
- **THEN** the written file has the study's `sweep` exactly as it was

#### Scenario: Invalid sweep is not written
- **WHEN** a save supplies a study whose `sweep` axis has `"step": 0`
- **THEN** the save is rejected with the sweep validation message and the file on disk is unchanged

#### Scenario: Old probes list migrated on save
- **WHEN** a config whose studies have `"probes": ["/Vout"]` is loaded, the file is not changed by loading, and the user renames a study and saves
- **THEN** the written file has `"probes": {"voltage": ["/Vout"], "current": []}` for each such study, and `spiceanalyst run` accepts it

#### Scenario: Invalid config is not written
- **WHEN** a save supplies two studies with the same `id`
- **THEN** the save is rejected with the duplicate-id message and the file on disk is unchanged

#### Scenario: Config changed on disk since load
- **WHEN** the file is modified outside the UI after it was loaded and the UI then saves
- **THEN** the save is refused as a conflict and the file keeps the externally made change

#### Scenario: Stale save within one file-time step
- **WHEN** a page loads the config, the file is then rewritten with different content, and the file's modification time is the same as at the load (both writes fell within one step of the file clock), and the page saves with the version it loaded
- **THEN** the save is refused as a conflict and the file keeps the rewritten content, and a save with Overwrite replaces it

#### Scenario: Two saves within one file-time step
- **WHEN** a config is saved twice with different content and both writes leave the file with the same modification time
- **THEN** the two saves return different versions, and each returned version is accepted by the next save

#### Scenario: Explicit overwrite
- **WHEN** the user chooses Overwrite after a conflict
- **THEN** the supplied config replaces the file's contents

#### Scenario: Unsaved pages counted
- **WHEN** pages `p1` and `p2` show `a.kicad_sch`, `p1` has unsaved edits and `p2` has none, and a client with no page id saves `a.kicad_sch`'s config
- **THEN** the response's `unsaved_pages` is 1, `p1` shows the "changed on disk" banner and keeps its edits, and `p2` reloads quietly

#### Scenario: No pages open
- **WHEN** no page shows `a.kicad_sch` and its config is saved
- **THEN** the response's `unsaved_pages` is 0

#### Scenario: Saving page not counted
- **WHEN** page `p1`, the only page showing `a.kicad_sch`, saves with its page id in `X-Spiceanalyst-Page`
- **THEN** the response's `unsaved_pages` is 0

#### Scenario: Save writes the format version
- **WHEN** a config without `format_version` and without `$schema` is loaded and saved
- **THEN** the written file has `"format_version": 1` and no `$schema`

#### Scenario: Save keeps a schema reference
- **WHEN** a config whose `$schema` is a URL that is not spiceanalyst's is loaded and saved
- **THEN** the written file has the same `$schema`

#### Scenario: Load of a newer format refused
- **WHEN** the UI loads a project whose config has `"format_version": 2`
- **THEN** the load fails with a message saying to update spiceanalyst, and the file is unchanged

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `spiceanalyst run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. It SHALL also return the branch-current entries: the current probe entries whose element is a branch, as the `cli-node-voltage` capability's AC current rule defines it (a voltage source, an inductor, or an E or H source), in the same order and spelling as the current probe entries, so that they are a subset of them. Harness sources are not in the netlist and SHALL NOT be listed; the UI SHALL treat a study's harness sources (as `V<name>`) as branch currents too. It SHALL also return the parameter values as written in the netlist: for each component that has named parameters on its element line (for example `XRV1 … POT_OJ R=100k POS=0.2`), those parameters, and for each model it lists, the parameters on its card, each as name to setting text in card order. A setting SHALL be returned exactly as written, without reinterpreting it (`100k` stays `100k`, `0.5u` stays `0.5u`), and a brace expression SHALL keep its braces (`{2*rr}`). A parameter written more than once on the same element or model SHALL be returned once, with its first spelling and its first setting. Components without named parameters SHALL be left out of the values. It SHALL also return the netlist's top-level `.param` definitions, each as name, spelled as written, to value text, in netlist order. The value SHALL be the one that takes effect (the last assignment when a name is assigned more than once, matched case-insensitively), returned as written by the same rule as parameter settings (a brace expression keeps its braces). `.param` definitions inside subcircuits or in included libraries SHALL be left out. A netlist without top-level `.param` definitions SHALL return none. It SHALL also return each component's value as written on its element line (the `10k` of `R1 a b 10k`, a brace expression keeping its braces), keyed by designator, for the components that have one; components without a value on their line (for example sources, diodes and subcircuit instances) SHALL be left out. The netlist SHALL be the project's `_spice` netlist; a netlist beside the schematic SHALL NOT be read. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request. When it is absent and an old netlist of the same name exists beside the schematic, the reason SHALL name that file and say netlists now live in `_spice/` (export again or move it), as the `netlist-export` capability's "Netlists from before the _spice folder" requires.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout`, the components `R1`, `R2` and `V1`, and the current probe entries `R1`, `R2` and `V1`

#### Scenario: Transistor terminals listed
- **WHEN** the UI requests the netlist information for a netlist containing bipolar transistor `Q1` and subcircuit instance `XU1`
- **THEN** the current probe entries include `Q1:c`, `Q1:b` and `Q1:e`, and no entry for `XU1`

#### Scenario: Branch currents listed
- **WHEN** the UI requests the netlist information for a netlist containing voltage source `V1`, inductor `L1`, resistor `R1`, capacitor `C1` and bipolar transistor `Q1`
- **THEN** the branch-current entries are `V1` and `L1`, and include no entry for `R1`, `C1`, `Q1:c`, `Q1:b` or `Q1:e`

#### Scenario: Divider branch currents
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the branch-current entries are `V1` only

#### Scenario: Netlist missing
- **WHEN** the project's `_spice/<name>.cir` does not exist
- **THEN** the response reports the netlist as unavailable and the UI falls back to free-text entry with a notice

#### Scenario: Netlist missing with an old netlist beside the schematic
- **WHEN** `_spice/basic_R_divider.cir` does not exist and `basic_R_divider.cir` exists beside the schematic
- **THEN** the response reports the netlist as unavailable, its reason names `basic_R_divider.cir` and the `_spice` folder, and the old file's nets are not offered
#### Scenario: Models and their parameters listed
- **WHEN** the UI requests the netlist information for `attenuverters`
- **THEN** the response lists the models `__RV1`, `__RV2` and `__RV3`, each with the parameter names `r` and `position`

#### Scenario: Netlist without models
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response lists no models

#### Scenario: Component parameter values listed
- **WHEN** the UI requests the netlist information for `clk_pulse`
- **THEN** the response gives `XRV1` the parameter values `{"R": "100k", "POS": "0.2"}`, in that order, and gives no parameter values for `R1`

#### Scenario: Model parameter values listed
- **WHEN** the UI requests the netlist information for `attenuverters`
- **THEN** the response gives `__RV1` the parameter values `{"r": "100k", "position": "0.5"}`, in that order

#### Scenario: Settings returned as written
- **WHEN** the netlist contains `XRV1 a b c POT R={2*rr} POS=0.5u`
- **THEN** the response gives `XRV1` the parameter values `{"R": "{2*rr}", "POS": "0.5u"}`

#### Scenario: .param definitions listed
- **WHEN** the UI requests the netlist information for `param_divider`
- **THEN** the response gives the `.param` definitions `{"n": "2", "m": "2", "R_base": "10k"}`, in that order

#### Scenario: Netlist without .param definitions
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response gives no `.param` definitions

#### Scenario: .param defined twice
- **WHEN** the netlist contains `.param n=2` followed later by `.param N={2*m}`
- **THEN** the response gives `n` once, spelled `n`, with the value `{2*m}`

#### Scenario: Component values listed
- **WHEN** the UI requests the netlist information for `param_divider`
- **THEN** the response gives the component values `{"R1": "{n*R_base}", "R2": "{m*R_base}"}`, and no value for `V1`

### Requirement: Editing and running op and tran studies
The UI SHALL let the user add, edit and delete studies of type `op`, `tran` or `ac`, setting each study's `name`, `description`, `probes` and `parameters` (each entry a `ref` with an optional `value`, an optional set of named `params`, and, for source refs only, an optional `dc` and `ac`, edited as the settings `dc` and `ac`, the AC with an optional phase (see "AC values on parts and sources")). When adding a study the user SHALL choose its type, `op`, `tran` or `ac`; a new `tran` study SHALL start with `"analysis": {"tstep": "1u", "tstop": "1m"}` and no probes, and a new `ac` study SHALL start with `"analysis": {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` and no probes. The type of an existing `op`, `tran` or `ac` study SHALL be editable from its Analysis section (see "Changing a study's analysis type"); a study can also be copied (see "Copy a study"). The config panel SHALL NOT show a separate Type field or type badge above the Name field.

A study's `id` SHALL NOT be shown or editable anywhere in the UI. A study added in the UI SHALL get an `id` of 8 characters, each drawn at random from `0`–`9` and `a`–`z` using the browser's cryptographic random source, and drawn again until it differs from every other study `id` in the loaded config. A loaded study's `id` SHALL be kept unchanged, whatever its form. The UI SHALL NOT require study names to be unique and SHALL NOT warn about repeated names.

The editor SHALL show the study's `description` above the probes, as text, not as an input:
- With a non-empty description, the text SHALL be shown in the same colour and contrast as other field values, followed by the hint "(click to edit)" in lower-contrast text.
- With no description (absent or empty), only the hint "Add a description..." SHALL be shown, in lower-contrast text.
- Clicking the text or hint SHALL replace it with a multi-line text area holding the description, focused. Enter SHALL insert a line break. Leaving the text area SHALL commit its content as the description (an unsaved edit when it changed). Escape SHALL discard the text area's changes. Either way the text is shown again.
- Line breaks in the description SHALL be shown as line breaks.
- A description committed as empty, or containing only whitespace, SHALL remove the `description` key from the study, and a committed description SHALL otherwise be saved as written.

The probes editor SHALL show two tables, **Voltage** and **Current** (see "Probe tables"). Voltage probes SHALL be chosen from the netlist's nets when available. Current probes SHALL be chosen from the netlist's current probe entries and the study's harness sources (as `V<name>`) when available. Both tables' cells SHALL also accept any text. A probe entered in a table SHALL be saved in that kind's list of `probes`. Parameter entries SHALL be edited in the parameter grid (see "Parameter grid"). A part entry's `ref` picker SHALL offer the netlist's component designators when available, and any text SHALL also be accepted. On a part entry, the setting names `dc` and `ac` SHALL be suggested only while its `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive), and `[value]` (the part's own `value`) only while it does not. A non-empty `value` already stored on a source entry SHALL still be shown as a setting line, highlighted as a warning, so it can be seen and removed; a `dc` or `ac` (key matched in any case) already stored on an entry whose ref is not a source SHALL likewise still be shown, highlighted as a warning, so no stored value is hidden; saving SHALL NOT drop them. Existing key spellings SHALL be preserved on save, and keys the UI adds SHALL be written lowercase. A `value`, `dc` or `ac` whose text is empty SHALL be omitted from the saved entry. The UI SHALL NOT validate `dc` or `ac` values.

Each study list entry SHALL show the study's name and a badge with its type, for every study, and SHALL NOT show its `id`. Studies of type `op`, `tran` and `ac` SHALL be runnable from the UI: each one's list entry SHALL show a run control and SHALL be selectable for **Run selected** and included in **Run all**. Studies of any other type SHALL be displayed read-only, shown with their type, and SHALL NOT be runnable from the UI. When such a study is selected, the config panel SHALL show only the note "Read-only: this is a <type> study; only op, tran and ac studies can be edited here.", with the study's type in place of `<type>`, and no Analysis section. Labels, tooltips and confirmation messages that name a study SHALL use its name, not its `id`. The UI SHALL indicate unsaved edits and SHALL show the validation message when a save is rejected. The study configuration panel SHALL NOT contain Run or Delete controls for the selected study; running and deleting a study SHALL be done from that study's entry in the study list. Each study list entry SHALL have a delete button beside its run control (for a study that cannot be run, beside its type badge), and a copy button immediately before the delete button (see "Copy a study"). Activating the delete button SHALL ask the user to confirm deletion of that study, and the study SHALL be removed (as an unsaved edit) only if the user confirms.

#### Scenario: Add an op study
- **WHEN** the user adds a study of type `op`, gives it a name and probe `/Vout`, then saves
- **THEN** the config on disk contains that study with `type` `op` and an `id` of 8 characters from `0`–`9` and `a`–`z`, and `spiceanalyst run` accepts the config

#### Scenario: Generated id avoids existing ids
- **WHEN** the user adds several studies to a config whose studies already have ids `op`, `tran` and `k7q2m9xd`
- **THEN** every study in the saved config has a different `id`, and `op`, `tran` and `k7q2m9xd` are unchanged

#### Scenario: No id in the editor or list
- **WHEN** a study with `id` `dc1`, name `Bias` and type `op` is selected
- **THEN** its list entry shows `Bias` and an `op` badge, the editor has no ID field, and `dc1` is not shown in the list, the editor or the study's tiles

#### Scenario: Existing ids kept
- **WHEN** a config with study ids `dc1` and `tran` is loaded, a study is renamed and the config is saved
- **THEN** the saved studies still have ids `dc1` and `tran`

#### Scenario: Duplicate names allowed
- **WHEN** the user gives two studies the name `Check` and saves
- **THEN** the save succeeds without a warning, and both entries are listed as `Check` with their type badges

#### Scenario: Add a description
- **WHEN** the selected study has no description and the user clicks "Add a description...", types two lines and clicks elsewhere
- **THEN** the editor shows the two lines followed by "(click to edit)", the UI shows unsaved edits, and saving writes them as the study's `description`

#### Scenario: Description hints are low contrast
- **WHEN** one study has a description and another has none
- **THEN** the description text is drawn like other field values, while "(click to edit)" and "Add a description..." are drawn in lower-contrast text

#### Scenario: Enter adds a line
- **WHEN** the user presses Enter while editing a description
- **THEN** a line break is inserted and the text area stays open

#### Scenario: Escape discards the edit
- **WHEN** the user edits a study's description and presses Escape
- **THEN** the text area closes, the earlier description is shown, and no unsaved edit is added

#### Scenario: Clearing the description removes it
- **WHEN** the user clears a study's description, clicks elsewhere and saves
- **THEN** the saved study has no `description` key

#### Scenario: Add a current probe
- **WHEN** the user enters `R1` in the blank row of the **Current** table of study `op`, whose probes are `{"voltage": ["/Vout"]}`, and saves
- **THEN** the config on disk has `"probes": {"voltage": ["/Vout"], "current": ["R1"]}` for `op`, and `spiceanalyst run` accepts the config

#### Scenario: Add a tran study
- **WHEN** the user adds a study of type `tran`, adds probe `/Vout`, and saves
- **THEN** the config on disk contains that study with `type` `tran`, probe `/Vout` and `analysis` `{"tstep": "1u", "tstop": "1m"}`, and `spiceanalyst run` accepts the config

#### Scenario: Edit parameters
- **WHEN** the user enters `R1` in the parameter grid's add row, adds the setting `[value]` = `47k` and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "R1", "value": "47k"}`

#### Scenario: Set DC and AC on a source
- **WHEN** the user enters `V1` in the add row, adds the settings `dc` = `5` and `ac` = `1`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "dc": "5", "ac": "1"}`

#### Scenario: DC and AC offered only for V and I refs
- **WHEN** a part entry's ref is `R1`
- **THEN** its setting pickers suggest `[value]` but not `dc` or `ac`, and after changing the ref to `I2` they suggest `dc` and `ac` but not `[value]`

#### Scenario: No value input for V and I refs
- **WHEN** a part entry's ref is `V1` or `I2` and it has no stored `value`
- **THEN** the entry shows no `[value]` line and its setting pickers do not suggest `[value]`, while for `R1` they do

#### Scenario: Stored value on a source is highlighted
- **WHEN** a loaded config has `{"ref": "V1", "value": "5"}`
- **THEN** a `[value]` line is shown with `5`, highlighted as a warning, and clearing its text or removing the line removes `value` from the saved config

#### Scenario: Stored dc/ac on a non-source ref are highlighted
- **WHEN** a loaded config has `{"ref": "R1", "dc": "5"}`, or the user changes the ref of a source entry with DC `5` to `R1`
- **THEN** the `dc` line remains shown with `5`, highlighted as a warning; the config is saved with that value if left alone, and the key is removed from the saved config when its text is cleared or the line is removed

#### Scenario: Any key case loads
- **WHEN** a loaded config has `{"ref": "V1", "Dc": "5"}`
- **THEN** the entry's `dc` line shows `5`, and editing it keeps the `Dc` key

#### Scenario: Tran study is editable and runnable
- **WHEN** the config contains a `tran` study and the user selects it
- **THEN** its name, description, probes, parameters, sources and analysis can be edited, its list entry shows a `tran` badge, a run control and an enabled checkbox, and **Run all** runs it

#### Scenario: Other study types are read-only
- **WHEN** a loaded config contains a study of a type other than `op`, `tran` or `ac`
- **THEN** the study is listed with its name and type and cannot be edited or run in the UI

#### Scenario: Read-only note names the type
- **WHEN** a study of type `noise` is selected
- **THEN** the config panel shows "Read-only: this is a noise study; only op, tran and ac studies can be edited here." and no Analysis section

#### Scenario: No type field above the name
- **WHEN** a `tran` study is selected
- **THEN** the config panel shows no Type label or type badge above the Name field, and its type is shown in the Analysis section's Type select

#### Scenario: Panel has no study actions
- **WHEN** a study is selected for editing
- **THEN** the configuration panel shows no "Study" group and no Run or Delete button

#### Scenario: Delete confirmed from the list
- **WHEN** the user clicks the delete button on the list entry of study `Bias` and confirms
- **THEN** the confirmation named `Bias`, not the study's id, and the study is removed from the list and the UI shows unsaved edits

#### Scenario: Delete declined
- **WHEN** the user clicks the delete button on a study's list entry and cancels the confirmation
- **THEN** the study remains in the list and nothing changes

#### Scenario: Delete does not select or run
- **WHEN** the user clicks the delete button or the run arrow on a list entry other than the selected one
- **THEN** the click performs only that action and does not change the selected study

#### Scenario: Add an ac study
- **WHEN** the user adds a study of type `ac`, adds probe `/out`, and saves
- **THEN** the config on disk contains that study with `type` `ac`, probe `/out` and `analysis` `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`, and `spiceanalyst run` accepts the config

#### Scenario: Ac study is editable and runnable
- **WHEN** the config contains an `ac` study and the user selects it
- **THEN** its name, description, probes, parameters, sources and analysis can be edited, its list entry shows an `ac` badge, a run control and an enabled checkbox, and **Run all** runs it

### Requirement: Model parameter editing
A model entry SHALL be saved as `{"model": <name>, "params": {...}}`, and component entries SHALL be unaffected. Model entries are added from the parameter grid's add row (see "Parameter grid") and shown in the grid with the kind badge `M` (see "Parameter entry kinds"). A model entry in the grid SHALL have:
- A model picker as its target. When the netlist is available, it SHALL offer the netlist's model names, leaving out models chosen by the study's other model entries.
- One setting line per param, each of which can be renamed, set and removed, and the "+ param" line for adding a param.
- In each setting line and the "+ param" line, a name picker. When the netlist is available, it SHALL offer the parameter names of the entry's model (matched case-insensitively), leaving out names already set on the entry.
- The entry's remove control.

The model picker and the name pickers SHALL accept any text, and SHALL offer no suggestions while the netlist is unavailable. On a model entry every setting is a param: the names `value`, `dc` and `ac` SHALL NOT be suggested and, if typed, SHALL be saved as params. A model entry loaded from a config SHALL be shown as a model entry, and saving SHALL keep its `model` and `params` as they are.

#### Scenario: Add a model parameter
- **WHEN** on a study of `attenuverters` the user picks `__RV1` (labelled as a model) in the parameter grid's add row, changes its `position` setting to `0.2` and saves
- **THEN** the study's `parameters` in the file contains a model entry for `__RV1` whose `params` include `"position": "0.2"`, and `spiceanalyst run` accepts the config

#### Scenario: Model and parameter suggestions
- **WHEN** a study of `attenuverters` already has a model entry for `__RV2`, and the user opens the target picker of another model entry, chooses `__RV1`, removes its `r` setting, and opens the name picker of its "+ param" line
- **THEN** the model picker offers `__RV1` and `__RV3` but not `__RV2`, and the name picker offers `r` but not `position`

#### Scenario: Any parameter name accepted
- **WHEN** the user types `tc1`, which `__RV1`'s card does not list, as a parameter name on a model entry and saves
- **THEN** the saved entry's `params` contains `tc1`

#### Scenario: No value or source inputs on a model entry
- **WHEN** a study has a model entry and the user opens the name picker of its "+ param" line
- **THEN** the picker does not suggest `value`, `dc` or `ac`

#### Scenario: Loaded model entry kept
- **WHEN** a config whose study has `{"model": "__RV1", "params": {"position": "0.2"}}` is loaded, another field is edited, and the config is saved
- **THEN** the saved study still contains that entry unchanged

### Requirement: Parameter autopopulation
When the user commits a `ref` on a component entry (by picking it or by typing it and leaving or confirming the input, including creating the entry from the parameter grid's add row) and the netlist is available, the UI SHALL add to the entry's `params` every parameter value the netlist information gives for that component (designator matched case-insensitively), in the order given. When the user commits a model name on a model entry, the UI SHALL do the same with that model's parameter values (model name matched case-insensitively). Added names SHALL be spelled as in the netlist and added settings SHALL be the text as given, unchanged. A commit that leaves the part unchanged, because the committed `ref` or model matches (case-insensitively, ignoring surrounding spaces) the one the input held when it gained focus, SHALL NOT change the entry's parameters at all; for example, tabbing through a loaded entry's `ref` SHALL add nothing.

A parameter the entry already has, with its name matched case-insensitively, SHALL NOT be overwritten or duplicated; only missing parameters SHALL be added. Committing a different `ref` or model SHALL add that one's missing parameters and SHALL NOT remove any parameter. The added parameters SHALL be an unsaved edit and SHALL be saved like parameters the user entered. Nothing SHALL be added while the netlist is unavailable, when the committed `ref` or model is not in the netlist information or has no parameter values, or when a config is loaded. Autopopulation SHALL NOT set `value`, `dc` or `ac`.

#### Scenario: Component params autopopulated
- **WHEN** on a study of `clk_pulse` the user picks `XRV1` in the parameter grid's add row and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "XRV1", "params": {"R": "100k", "POS": "0.2"}}`, and `spiceanalyst run` accepts the config

#### Scenario: Model params autopopulated
- **WHEN** on a study of `attenuverters` the user picks `__RV1` in the parameter grid's add row and saves
- **THEN** the study's `parameters` in the file contains `{"model": "__RV1", "params": {"r": "100k", "position": "0.5"}}`

#### Scenario: Typed ref matched case-insensitively
- **WHEN** on a study of `clk_pulse` the user types `xrv1` in the add row and presses Enter
- **THEN** the entry shows params `R` = `100k` and `POS` = `0.2`

#### Scenario: Unchanged part adds nothing
- **WHEN** a loaded entry `{"ref": "XRV1", "value": "1"}` has its ref input focused and left without changing the part (left as is, or retyped as `xrv1`)
- **THEN** the entry still has no params and the config is not marked as having unsaved edits

#### Scenario: Existing params kept
- **WHEN** an entry has params `{"pos": "0.9"}` and the user commits ref `XRV1`
- **THEN** the entry's params are `{"pos": "0.9", "R": "100k"}`

#### Scenario: Changing the ref adds, never removes
- **WHEN** an entry autopopulated from `XRV1` has its ref changed to `R1`, which has no named parameters
- **THEN** the entry keeps params `R` and `POS` unchanged

#### Scenario: No autopopulation without netlist information
- **WHEN** the netlist is unavailable, or the user commits a ref such as `R9` that the netlist does not contain
- **THEN** the entry's params are unchanged

#### Scenario: Loading a config does not autopopulate
- **WHEN** a config whose study has `{"ref": "XRV1", "value": "1"}` is loaded
- **THEN** the entry shows no params and the config is not marked as having unsaved edits

### Requirement: Reset parameters to netlist values
Each component entry and each model entry SHALL show a **reset** button while the netlist is available and the netlist information gives parameter values for the entry's current `ref` or model (matched case-insensitively). The button SHALL show the Material Symbols `restore_page` icon and no text, SHALL be the same height as the entry's delete button, and SHALL have the tooltip and accessible name "Restore params to netlist values". Activating it SHALL replace the entry's parameters with exactly the parameters the netlist information gives for that part: their names spelled, ordered and set as given. Any other parameter on the entry (for example one left over from a previous `ref` or model, or one the user added) SHALL be removed. The button SHALL be disabled when the reset would change nothing. A reset SHALL be an unsaved edit.

A reset SHALL be an undo step in the config's undo history (see "Undo and redo of config actions"), labelled `reset <target>`. Pressing Ctrl+Z (Cmd+Z on macOS) with focus outside any text field, when the reset is the most recent step not yet undone, SHALL undo it, restoring that entry's parameters exactly as they were before it (names, settings and order); repeated presses SHALL undo earlier steps, resets, other actions and edits alike, in reverse order. Ctrl+Z SHALL NOT act while focus is in a text input, text area or editable text, so text editing keeps its own undo.

#### Scenario: Reset restores netlist values
- **WHEN** on a study of `clk_pulse` an entry for `XRV1` has params `{"pos": "0.9", "tc1": "1m"}` and the user clicks the reset button
- **THEN** the entry's params are exactly `{"R": "100k", "POS": "0.2"}` (`tc1` removed) and the config is marked as having unsaved edits

#### Scenario: Reset on a model entry
- **WHEN** a model entry for `__RV1` has `position` set to `0.2` and the user clicks the reset button
- **THEN** the entry's params are exactly `{"r": "100k", "position": "0.5"}`

#### Scenario: Reset button appearance
- **WHEN** an entry for `XRV1` is shown with the netlist available
- **THEN** its reset button shows the `restore_page` icon without text, is as tall as its delete button, and its tooltip reads "Restore params to netlist values"

#### Scenario: Reset button availability
- **WHEN** an entry's ref is `R1` (no named parameters), the netlist is unavailable, or the entry for `XRV1` already has exactly `{"R": "100k", "POS": "0.2"}`
- **THEN** the button is not shown for the first two, and is shown disabled for the last

#### Scenario: Undo a reset
- **WHEN** the user resets an entry for `XRV1` whose params were `{"POS": "0.9", "R": "47k"}` and then presses Ctrl+Z with focus outside any text input
- **THEN** the entry's params are `{"POS": "0.9", "R": "47k"}` again, in that order

#### Scenario: Undo several resets in order
- **WHEN** the user resets entry A, then entry B, then presses Ctrl+Z twice
- **THEN** the first press restores entry B and the second restores entry A

#### Scenario: Text undo untouched
- **WHEN** the user resets an entry, then types in a param setting input and presses Ctrl+Z there
- **THEN** only the browser's text undo happens in that input and the reset is not undone

### Requirement: .param entry editing
A `.param` entry SHALL be saved as `{"param": <name>, "value": <value>}`, and component and model entries SHALL be unaffected. `.param` entries are added from the parameter grid's add row (see "Parameter grid") and shown in the grid with the kind badge `P` (see "Parameter entry kinds"). A `.param` entry in the grid SHALL have:
- A name picker as its target. When the netlist is available, it SHALL offer the netlist's top-level `.param` names, leaving out names chosen by the study's other `.param` entries (matched case-insensitively). It SHALL accept any text, so a study can add a variable the netlist does not define, and SHALL offer no suggestions while the netlist is unavailable.
- Exactly one line, holding the value input, whose setting-name cell is blank and which cannot be renamed or removed.
- The entry's remove control.

A `.param` entry SHALL NOT have `params`, `dc` or `ac`, and SHALL NOT show the "+ param" line. A `.param` entry loaded from a config SHALL be shown as a `.param` entry, and saving SHALL keep its `param` and `value` as they are.

When the user commits a name on a `.param` entry (by picking it or by typing it and leaving or confirming the input), the netlist is available, the netlist defines that name (matched case-insensitively), and the entry's value is empty, the UI SHALL set the entry's value to the netlist's value, as text unchanged, as an unsaved edit. A non-empty value SHALL NOT be overwritten. A commit that leaves the name unchanged (matched case-insensitively, ignoring surrounding spaces, against the name the input held when it gained focus) SHALL NOT change the entry. Nothing SHALL be set when a config is loaded.

A `.param` entry SHALL show the same **reset** button as component and model entries, with the tooltip and accessible name "Restore value to netlist value", while the netlist is available and defines the entry's name. Activating it SHALL set the entry's value to the netlist's value. The button SHALL be disabled when the value already equals it. Such a reset SHALL be an unsaved edit and an undo step (see "Undo and redo of config actions"), so Ctrl+Z (Cmd+Z on macOS) restores the entry's previous value under the same rules as other resets.

When the user adds a study, of any type, while the netlist is available, the new study's `parameters` SHALL start with one `.param` entry per top-level `.param` definition the netlist information gives, in that order, with the name spelled and the value written as given. A study added while the netlist is unavailable, or whose netlist has no top-level `.param`, SHALL start without them. Existing studies SHALL never get `.param` entries added automatically: loading a config, opening a project, or the netlist information becoming available SHALL NOT add any, and a `.param` entry the user removes SHALL stay removed.

#### Scenario: New study starts with the netlist's .param entries
- **WHEN** on `param_divider` the user adds a `tran` study
- **THEN** its `parameters` are `[{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]`, shown as `.param` entries, as an unsaved edit

#### Scenario: Existing studies not changed
- **WHEN** a `param_divider` config whose study has no `.param` entries is loaded, or the user removes a `.param` entry from a study and saves and reloads
- **THEN** no `.param` entry is added to that study and the config is not marked as having unsaved edits

#### Scenario: Add a .param entry
- **WHEN** on a study of `param_divider` the user picks `n` (labelled as a `.param`) in the parameter grid's add row, changes the filled-in value `2` to `3` and saves
- **THEN** the study's `parameters` in the file contains `{"param": "n", "value": "3"}`, and `spiceanalyst run` accepts the config

#### Scenario: Name suggestions
- **WHEN** a study of `param_divider` already has a `.param` entry for `n`, and the user opens the name picker of another `.param` entry, or the add row's picker
- **THEN** the picker offers `m` and `R_base` but not `n`

#### Scenario: New variable accepted
- **WHEN** the user types `k` (not defined in the netlist) in the add row, which creates a `.param` entry, enters `3` as its value and saves
- **THEN** the saved entry is `{"param": "k", "value": "3"}`

#### Scenario: Value filled from the netlist
- **WHEN** on a study of `param_divider` the user types `r_base` in the add row and presses Enter
- **THEN** the entry's value is `10k`

#### Scenario: Value not overwritten
- **WHEN** a `.param` entry has value `47k` and the user commits the name `R_base`
- **THEN** the entry's value stays `47k`

#### Scenario: Reset a .param entry
- **WHEN** a `.param` entry for `R_base` has value `47k` and the user clicks its reset button, then presses Ctrl+Z with focus outside any text input
- **THEN** the value becomes `10k` after the reset and `47k` again after the undo

#### Scenario: No .param suggestions or reset without netlist information
- **WHEN** the netlist is unavailable
- **THEN** a `.param` entry's name picker and the add row's picker offer no suggestions and accept typed text, and the entry shows no reset button

#### Scenario: Loaded .param entry kept
- **WHEN** a config whose study has `{"param": "n", "value": "3"}` is loaded, another field is edited, and the config is saved
- **THEN** the saved study still contains that entry unchanged, and loading did not mark the config as having unsaved edits

### Requirement: Run studies
The UI SHALL let the user run one study, run the sweep of one study, run all selected studies, or run all runnable (`op`, `tran` and `ac`) studies. Before running, the UI SHALL save any unsaved edits so that each run uses the saved config. Studies SHALL run one at a time, in order, and the UI SHALL show each study's status (idle, running, ok, error) as it changes.

**Execution.** Each run SHALL use the same execution as `spiceanalyst run --study <id>`, except that:
- a `tran` or `ac` run SHALL write no CSV files and SHALL return a run summary instead (see "Tran run resource" and "AC run resource");
- a study's Run action SHALL run it once with its `parameters`, whether or not it has a sweep, as it does from the command line without `--sweep`;
- a study with at least one enabled sweep axis SHALL also offer a Run sweep action, which SHALL run its sweep in the background (see "Sweep run resource").

**Study list actions.** Each runnable study's entry SHALL have a Run button (`play_circle`, accessible name "Run <study name>"). A study with at least one enabled sweep axis SHALL also have a Run sweep button (`playlist_play`, accessible name "Run sweep <study name>"), placed before the Run button so that Run buttons line up. A study without an enabled axis SHALL show no Run sweep button. The tab of a study that has not run SHALL offer the same actions.

**Isolation.** Each run SHALL be isolated from the others: a failing study SHALL NOT stop later studies from running.

**Batches.** A batch (Run selected or Run all) SHALL run the sweep of each study that has an enabled sweep axis, and run other studies once. A sweep study SHALL be waited for until its sweep ends before the next study starts, and a study that is already running SHALL be skipped.

**Unsupported types.** The server SHALL reject a request to run a study whose type is not `op`, `tran` or `ac`.

#### Scenario: Run all
- **WHEN** the user runs all studies on a config with an `op` study that fails and a `tran` study that succeeds
- **THEN** both are attempted, the failed study shows `error` with its message, and the `tran` study shows `ok` and its waveforms

#### Scenario: Run saves first
- **WHEN** the user has unsaved edits and chooses Run
- **THEN** the edits are saved before the run and the run reflects them

#### Scenario: Unsupported type rejected
- **WHEN** a request asks the server to run a study whose type is not `op`, `tran` or `ac`
- **THEN** the server rejects it with an error that names the unsupported type

#### Scenario: Sweep study runs its sweep
- **WHEN** the user activates "Run sweep a" on `op` study `a`, which has an enabled sweep axis
- **THEN** every point of its sweep runs, and its values tile shows the points table

#### Scenario: Run runs a sweep study once
- **WHEN** the user activates "Run a" on `op` study `a`, which has an enabled sweep axis
- **THEN** the study runs once with its `parameters` and its values tile shows its probe values, with no points table

#### Scenario: Run sweep only on swept studies
- **WHEN** study `a` has an enabled sweep axis and study `b` has none
- **THEN** `a`'s entry shows a `playlist_play` button named "Run sweep a" before its Run button, and `b`'s entry shows only its Run button

#### Scenario: Sweep study runs its nominal configuration
- **WHEN** the user runs an `op` study whose sweep axes are all disabled
- **THEN** the study runs once with its `parameters` and shows `ok` with its probe values

#### Scenario: Batch waits for a sweep
- **WHEN** the user runs all studies, and the first is a sweep study and the second an `op` study
- **THEN** the `op` study starts only after the sweep has ended

### Requirement: Results display
After a study runs, the UI SHALL show its result in the workspace (see "Values tile"), not in the config panel: for a successful `op` study, a table with a **Voltage** sub-heading, followed by one row per probed net and its recorded value in volts, and then a **Current** sub-heading, followed by one row per probed current, labelled `I(<entry>)`, and its value in amperes. A sub-heading is omitted when the study has no probes of that kind; for a successful `tran` study, each probe's waveform (see "Waveform tile"); for a successful `ac` study, each probe's frequency response (see "AC waveform tiles"); for a failed study, the error message instead. Results SHALL remain visible while the user selects other studies. They SHALL be shown again after a page reload, or after reopening the project, for as long as the server keeps them (see "Restoring results on open"). They SHALL NOT survive a server restart.

#### Scenario: Probed values shown
- **WHEN** study `op` with probe `/Vout` succeeds with a value of 2.5 V
- **THEN** the values tile for `op` shows a row for `/Vout` with 2.5

#### Scenario: Error shown
- **WHEN** a probe is absent from the simulation results
- **THEN** the study shows an error status, and its values tile shows the error message in place of the table

#### Scenario: Waveforms shown
- **WHEN** study `tr` with probes `/in` and `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting each of `/in` and `/out` against time

#### Scenario: Frequency response shown
- **WHEN** `ac` study `bode` with probe `/out` succeeds
- **THEN** the workspace shows a waveform tile plotting `/out`'s magnitude and phase against frequency

#### Scenario: Results after a reload
- **WHEN** study `op` has succeeded with `/Vout` at 2.5 V and the user reloads the page and reopens the project
- **THEN** the values tile for `op` shows `/Vout` with 2.5 and the study shows `ok`

### Requirement: Test harness sources editing
For a study of type `op`, `tran` or `ac`, the UI SHALL let the user add, edit and remove entries of the study's `sources`, laid out as the source table (see "Source table"). Each entry has a non-empty `name`, a positive net, a negative net (new entries default to `GND`), a `DC` value, an optional `AC` magnitude and phase (see "AC values on parts and sources") and an optional `stimulus`.

**Nets.** Nets SHALL be offered from the netlist's net names when available, and any text SHALL also be accepted.

**DC.** The `DC` input SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `450m` are valid). A `DC` value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number). An edited value SHALL be saved as the text entered, and an empty value SHALL remove the `DC` key. New `DC` keys SHALL be written as `DC`; an existing key spelling SHALL be preserved.

**Stimulus function.** Each source SHALL offer a function choice of None (shown as "DC only") or one of the stimulus types the harness supports, on its stimulus line. Choosing None SHALL remove the `stimulus` key.

**Collapsed row.** While collapsed, a source SHALL take no more than two lines of the source table: its field line, and its stimulus line when it has one. The stimulus line SHALL show the chosen function as a one-line summary in SPICE form, with long argument lists abbreviated, and a sparkline preview.

**Expanded editor.**
- Expanding a source SHALL show, below its lines, that source's stimulus parameters as a labelled grid, in SPICE order, with the required ones marked. Each empty optional input SHALL show the parameter's default as its placeholder, such as `0`, `TSTEP` or `TSTOP`.
- At most one source SHALL be expanded at a time.
- A `PWL` stimulus SHALL be edited as a list of time/value point rows that can be added and removed, plus its `r` and `td` options.
- The PWL editor SHALL offer an import of the points from a local text file. The file is read in the browser and the server SHALL NOT receive it. The import follows these rules:
  - Each line holds a time and a value, separated by whitespace, a comma or a semicolon.
  - Blank lines are skipped, as are lines starting with `*`, `#` or `;`.
  - A first line whose fields are not both plain numbers is skipped as a header.
  - The imported fields SHALL be stored as text, exactly as written in the file.
  - A file with any other line that does not have exactly two fields, a file with no points, or a file with more than 10,000 points SHALL be refused with a message naming the problem (and the line, where there is one), leaving the points unchanged.
  - A successful import SHALL replace the existing points. When the stimulus already has more than one point, the UI SHALL ask the user to confirm first.
  - The config SHALL NOT keep any reference to the file.
- An empty optional parameter that must be set because a later one is set SHALL be highlighted as a warning, naming the later parameter.

**Stimulus values.** Stimulus inputs SHALL accept any text and SHALL NOT validate values. A parameter the user did not edit SHALL be saved exactly as loaded. An edited one SHALL be saved as the text entered, and an emptied one SHALL remove its key.

**Changing the function.** Changing the function of a source SHALL start the new function with no parameters (and, for `PWL`, one point `[0, 0]`). Switching back to a function used earlier in the same editing session SHALL restore the values entered for it.

**Unknown stimulus.** A loaded `stimulus` whose type the UI does not support SHALL be shown as a read-only badge and preserved on save.

**Op studies.** For an `op` study, the expanded editor SHALL note that the operating point uses the stimulus's value at time zero.

**Preservation.** Removing every source SHALL remove the study's `sources` key. Fields of a source that the UI does not edit SHALL be preserved on save. Studies of other types SHALL continue to display their sources read-only, if they have any, including each stimulus's one-line summary.

#### Scenario: Add rails to an op study
- **WHEN** the user adds three sources named `p12`, `n12` and `p5` to an `op` study, with positive nets `/VBUS_+12`, `/VBUS_-12` and `+5V`, negative net `GND` and `DC` `12`, `-12` and `5`, and saves
- **THEN** the study's `sources` in the file contains three `V` entries with those names, `nets` and `DC` values, and `spiceanalyst run` accepts the config

#### Scenario: SPICE value accepted
- **WHEN** the user enters `450m` as a source's DC and saves
- **THEN** the file contains `"DC": "450m"` and the save is not rejected by the UI

#### Scenario: Numeric DC untouched
- **WHEN** a loaded config has a source with `"DC": 12` and the user edits only its name
- **THEN** the saved source still has `"DC": 12` as a number

#### Scenario: Set a pulse stimulus
- **WHEN** the user chooses `PULSE` for a source of a `tran` study and enters `v1` `0`, `v2` `3.3`, `td` `1u`, `pw` `2u` and `per` `5u`, leaving `tr` and `tf` empty, and saves
- **THEN** the file contains a `PULSE` stimulus with exactly those five parameters as strings, and the collapsed row shows `PULSE(0 3.3 1u …)` with a sparkline

#### Scenario: Loaded stimulus untouched
- **WHEN** a source with a `SIN` stimulus with numeric `vo` -4.5, `va` 4 and `f` 8 is loaded, and the user changes only its DC and saves
- **THEN** the saved source retains the original `stimulus` unchanged, with numeric values

#### Scenario: Stimulus preserved and read-only
- **WHEN** a loaded source has a `stimulus` whose type the UI does not support, and the user changes its DC and saves
- **THEN** the row shows a badge naming that type with no stimulus inputs, and the saved source keeps the original `stimulus` unchanged

#### Scenario: Remove a stimulus
- **WHEN** the user sets the function of a source with a `SIN` stimulus to None and saves
- **THEN** the saved source has no `stimulus` key and keeps its `DC`

#### Scenario: Edit PWL points
- **WHEN** the user chooses `PWL`, adds points so that the list is `0 0`, `1u 5`, `3u 5`, `4u 0`, removes the `3u 5` row, and saves
- **THEN** the file's stimulus has `points` `[["0", "0"], ["1u", "5"], ["4u", "0"]]`, except that the initial `[0, 0]` point stays numeric if it was not edited

#### Scenario: Import PWL points from a file
- **WHEN** the user imports a file containing the header `time,v` followed by the lines `0,0`, `1e-6,5` and `4e-6,0` into a PWL stimulus that has only its initial point, and saves
- **THEN** the file's stimulus has `points` `[["0", "0"], ["1e-6", "5"], ["4e-6", "0"]]` and no reference to the imported file

#### Scenario: Malformed import refused
- **WHEN** the user imports a file whose third line is `2e-6 5 7`
- **THEN** the UI reports that line 3 does not have two fields, and the points are unchanged

#### Scenario: Function switch restores earlier values
- **WHEN** the user enters `PULSE` parameters, switches the source to `SIN`, then back to `PULSE`
- **THEN** the `PULSE` parameters entered earlier are shown again, and the saved stimulus contains only the `PULSE` parameters

#### Scenario: Gap highlighted
- **WHEN** a `PULSE` stimulus has `per` set and `pw` empty
- **THEN** the `pw` input is highlighted as a warning that names `per`

#### Scenario: One editor expanded
- **WHEN** a study has two sources with stimuli and the user expands the second while the first is expanded
- **THEN** the first collapses to its summary row

#### Scenario: Removing the last source
- **WHEN** the user removes the only source of an `op`, `tran` or `ac` study and saves
- **THEN** the study in the file has no `sources` key

#### Scenario: Edit sources of a tran study
- **WHEN** the user adds a source with DC `5` to a `tran` study that already has a `SIN` source, and saves
- **THEN** the study's `sources` in the file contains both, with the `SIN` stimulus unchanged

#### Scenario: Other study types read-only
- **WHEN** a study of a type other than `op`, `tran` or `ac` with sources is selected
- **THEN** its sources are shown with their stimulus summaries, without edit, add, remove or copy controls

### Requirement: Stimulus preview
The server SHALL provide a preview endpoint that takes a stimulus (in the same form as a source's `stimulus`), an optional `DC` and an optional `params` object mapping a `.param` name to its value text. It SHALL validate them with the same rules as a harness source. When they are valid, it SHALL run that source alone through ngspice and return its waveform, decimated to a requested pixel width in the same way as a run's waveform.

The response SHALL include the time window it covers. A validation failure or a simulator error SHALL be returned as an error response carrying the message, including the simulator's reason where there is one. The endpoint SHALL NOT write any file under the root, and SHALL keep nothing after it responds.

**Parameters.** The preview netlist SHALL define, as `.param` lines, each `params` entry that the stimulus or `DC` uses, directly or through another used entry's value. Names SHALL match without regard to case, as in ngspice, and a number's suffix (such as the `k` of `1k`) SHALL NOT count as a use. Entries that nothing used refers to SHALL NOT affect the preview, whatever their names or values, so an entry that ngspice cannot evaluate on its own, or whose name is not a plain parameter name, SHALL NOT break a preview that does not use it. The preview's own working parameters SHALL NOT clash with any `params` name; a stimulus, `DC` or used value that names one of them SHALL be rejected with a message naming it. When the stimulus or `DC` uses a parameter that `params` does not define, the error SHALL name that parameter and say that it is not defined in the study or its netlist, instead of showing ngspice's raw expression errors. A function call that the preview cannot evaluate SHALL be named as a function instead. `params` that is not an object of names to text values, or a used value spanning more than one line, SHALL be rejected as a bad request.

**Assumed analysis.** A parameter whose ngspice default depends on the analysis SHALL be previewed as if TSTOP were 1 ms and TSTEP were 1 µs. The default computed that way SHALL be written explicitly into the preview netlist only. It SHALL NOT be written into the config or into a study's harness.

**Window.** The preview window SHALL start at time zero and SHALL be chosen from the stimulus's parameters (given or assumed), not from the study's analysis:

| Function | Window | Assumed when omitted |
|---|---|---|
| `PULSE` | `td + per` (one period). If `per` is omitted: `td + tr + pw + tf`, plus 10% | `tr` = `tf` = 1 µs; `pw` = `per` = 1 ms |
| `SIN` | `td + 1/f` (one period) | `f` = 1 kHz |
| `EXP` | `td2 + 5·tau2` | `tau1` = `tau2` = 1 µs; `td2` = `td1` + 1 µs |
| `SFFM` | `td + 1/fm` (one modulation period) | `fc` = 500 kHz; `fm` = 5 kHz |
| `AM` | `td + 1/fm` (one modulation period) | `fm` = 5 kHz; `fc` = 500 kHz |
| `TRNOISE` | the larger of `200·nt` and `10·(rtscapt + rtsemt)` | none |
| `TRRANDOM` | `td + 50·ts` | none |
| `PWL` | `td + tlast`, where `tlast` is the last point's time; with `r` given, `td + tlast + (tlast − r)`, so one repeat shows. 1 ms when that is 0 | none |

**Time step.** The preview's time step SHALL be one thousandth of the window. For `SFFM` and `AM` it SHALL also be no larger than 1/(20·`fc`), with at most 20,000 steps.

**In the UI.**
- Each collapsed source row with a stimulus SHALL show a sparkline of its preview.
- The expanded editor SHALL show a larger preview, labelled with its time span and its minimum and maximum values.
- The UI SHALL send as `params` the `.param` values in scope for the source's study: the study's `.param` entries, then the netlist's `.param` definitions the study does not set (the same names and values the expression autocomplete offers).
- The preview SHALL refresh after the user stops editing the stimulus, the DC or a `.param` value in scope for a short time. A newer edit SHALL abandon an outstanding request.
- When the preview fails, the expanded editor SHALL show the error message, and the collapsed row SHALL mark the sparkline as failed. The error SHALL NOT block saving or running.
- A `TRNOISE` or `TRRANDOM` preview SHALL be labelled as one random sample.

#### Scenario: Pulse preview window
- **WHEN** the preview is requested for `PULSE(0 5 1u 10n 10n 2u 5u)`
- **THEN** the returned waveform covers 0 to 6 µs and shows one pulse between 0 and 5

#### Scenario: PWL preview window
- **WHEN** the preview is requested for a `PWL` with points ending at `4u` and no `r` or `td`
- **THEN** the returned window covers 0 to 4 µs

#### Scenario: Sine with assumed frequency
- **WHEN** the preview is requested for `SIN(0 1)`, whose frequency defaults to 1/TSTOP
- **THEN** the waveform covers 0 to 1 ms and shows exactly one period of a 1 kHz sine, and the saved config still has no `f`

#### Scenario: Modulated carrier is sampled finely
- **WHEN** the preview is requested for `AM(0 1)`
- **THEN** the waveform covers 0 to 200 µs with a time step no larger than 0.1 µs

#### Scenario: Preview reports an error
- **WHEN** the preview is requested for a stimulus that ngspice rejects, or one whose parameter is `"1 AC 1"`
- **THEN** the endpoint returns an error carrying the message, and the expanded editor shows it while the source can still be saved

#### Scenario: Sparkline follows edits
- **WHEN** the user changes a `SIN` source's `va` from `1` to `2` in the expanded editor
- **THEN** shortly after typing stops, the sparkline and the larger preview redraw with twice the amplitude

#### Scenario: Nothing written
- **WHEN** previews are requested
- **THEN** no file appears under the root

#### Scenario: Stimulus uses a study parameter
- **WHEN** a study has the `.param` entry `offset` = `0.5` and a source's stimulus is `SIN({offset} 1 1k)`
- **THEN** the sparkline and the larger preview show a 1 kHz sine between -0.5 and 1.5, with no error

#### Scenario: Stimulus uses a netlist parameter through another
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with `params` `{"offset": "{base*2}", "base": "0.25"}`
- **THEN** the waveform is centred on 0.5

#### Scenario: Unused parameter does not break the preview
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with `params` `{"offset": "0", "gain": "{myfunc(3)}"}`, where `myfunc` is defined nowhere
- **THEN** the preview succeeds

#### Scenario: Parameter defined nowhere
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with no `params` entry named `offset`
- **THEN** the endpoint returns an error that names `offset` as not defined in the study or its netlist, and the expanded editor shows it

#### Scenario: Preview follows a parameter edit
- **WHEN** the user changes the study's `.param` entry `offset` from `0` to `1` while a source's stimulus is `SIN({offset} 1 1k)`
- **THEN** shortly after typing stops, the sparkline and the larger preview redraw centred on 1

#### Scenario: Unused entries are ignored
- **WHEN** the preview is requested for `SIN({offset} 1 1k)` with `params` `{"offset": "0", "k": "{myfunc(1)}", "a.b": "1"}`
- **THEN** the preview succeeds

#### Scenario: Function call
- **WHEN** the preview is requested for `SIN({myfunc(3)} 1 1k)`
- **THEN** the endpoint returns an error saying `myfunc` is a function the preview can't evaluate

### Requirement: Copy sources between studies
The UI SHALL offer a "Copy sources from…" action on an `op`, `tran` or `ac` study, listing the other studies that have at least one source. Choosing one SHALL merge copies of its sources into the current study as an unsaved edit: sources whose names are not already in the current study SHALL be appended, copied by value (including any `AC` and `stimulus`), with no link to the source study afterwards. When one or more copied names clash with names already in the current study (compared exactly), the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing source, do not copy the clashing one), **Overwrite** (replace the existing source in place with the copy) or **Keep both** (append the copy under the name with the suffix `_copy1`, or the lowest `_copyN` not already in use in the current study). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has sources.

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

#### Scenario: Copy a tran stimulus source into an ac study
- **WHEN** a `tran` study has a source with `"AC": 1` and a `SIN` stimulus and the user copies it into an `ac` study
- **THEN** the `ac` study lists a copy with the same `AC` and `stimulus`, as an unsaved edit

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
Each study tab (see "Study tabs") SHALL hold zero or more tiles of its study, arranged in areas (see "Split areas"). Within an area, tiles SHALL be stacked vertically, each spanning the area's width, with a divider between neighbouring tiles that the user can drag to change their heights. The user SHALL be able to move a tile up or down within its area, to move it elsewhere by dragging (see "Dragging a tile"), and to close it. Each tile SHALL refer to a study by its id and SHALL show that study's name and type, and not its id: a values tile in a title above its table, a waveform tile in its plot label (see "Tile side bar and layout"). Selecting a study in the list SHALL activate its tab, in whichever pane holds it, and SHALL NOT add, remove, reorder or change any tile. Each pane's strip SHALL offer **+ Add tile…** for that pane's active tab, listing only tiles of that tab's study that it does not show: for an `op` study its values tile and, while the study has an enabled sweep axis or its latest result is a sweep, each probe that no sweep plot tile in the tab shows as a trace, named by the probe (see "Op sweep plot tiles"); for a `tran` or `ac` study each probe that no waveform tile shows as a trace (see "Waveform tile"), named by the probe. While nothing is left to add, the action SHALL be disabled. A tile added this way SHALL be placed at the end of the tab's bottom-right area. A tab with no tiles SHALL say that running the study adds its results here, and, for a study the UI can run, SHALL offer a button that runs it.

#### Scenario: Selection does not change tiles
- **WHEN** the tabs of studies `a` and `b` hold tiles and the user selects study `c`
- **THEN** the config panel shows `c`, `c`'s tab is active, and the tiles in `a`'s and `b`'s tabs are unchanged

#### Scenario: Tile header shows name and type
- **WHEN** the tab of the `op` study with id `dc1` and name `Bias` holds its values tile
- **THEN** the tile's title shows `Bias` and `op`, and not `dc1`

#### Scenario: Waveform tile label shows name and type
- **WHEN** the tab of the `tran` study with id `k7q2m9xd` and name `Step` holds a waveform tile for probe `/out`
- **THEN** the tile's plot label shows `Step`, `tran` and `/out`, and not `k7q2m9xd`, and the tile has no header row

#### Scenario: Close a tile
- **WHEN** the user closes the tile for study `a`
- **THEN** the tile is removed from `a`'s tab, the tab stays, and study `a` and its last result are unchanged

#### Scenario: Reorder tiles
- **WHEN** an area shows tiles for `a` then `b` and the user moves `b` up
- **THEN** the tile for `b` is shown above the tile for `a`, in the same area

#### Scenario: Resize tiles
- **WHEN** the user drags the divider between two tiles in an area
- **THEN** one tile grows and the other shrinks by the same amount

#### Scenario: Add a tile manually
- **WHEN** `op` study `a` has run, its values tile was closed, `a`'s tab is active, and the user adds a tile
- **THEN** the add-tile choices offer `a`'s values tile, and choosing it shows the tile at the end of the tab's bottom-right area with its last result

#### Scenario: Add tile lists only the active study
- **WHEN** `tran` studies `a` and `b` have run, `a`'s tab is active and no tile shows `a`'s probe `/out`
- **THEN** **+ Add tile…** offers `/out` and no probe of `b`

#### Scenario: Empty tab
- **WHEN** the user activates the tab of an `op` study that has not run
- **THEN** the tab says that running the study adds its results here and offers a button that runs it

#### Scenario: Add tile per pane
- **WHEN** the left pane's active tab is `tran` study `a` and the right pane's is `tran` study `b`
- **THEN** the left strip's **+ Add tile…** offers only `a`'s probes and adds to `a`'s tab, and the right strip's offers only `b`'s

#### Scenario: Add tile offers op sweep plots
- **WHEN** `op` study `a` probing `/out` and `I(R1)` has an enabled sweep axis, its tab is active and no sweep plot tile shows either probe
- **THEN** **+ Add tile…** offers `/out` and `I(R1)` as sweep plots, besides the values tile if the tab has none

#### Scenario: No sweep plots for an unswept op study
- **WHEN** `op` study `a` has no enabled sweep axis and its latest result is a single run
- **THEN** **+ Add tile…** offers only its values tile, when the tab has none

### Requirement: Values tile
A values tile SHALL show the run status of its study (idle, running, ok, error). For a successful `op` study run once, it SHALL show a table of its probed voltages in volts and probed currents in amperes, under **Voltage** and **Current** sub-headings as described in "Results display". For a sweep study's latest run, it SHALL show the run's progress and points table (see "Sweep progress and cancel" and "Sweep points table"). For a failed study it SHALL show the error message in place of the table, and for a study that has not run since the page loaded it SHALL say so.

When an `op` study, or a `tran` or `ac` study with an enabled sweep axis, runs and its tab has no values tile, the UI SHALL add a values tile for that study at the end of its tab's bottom-right area (see "Split areas"). When the tab already has the tile, running it SHALL update that tile in place, keeping its area, position and height. A `tran` or `ac` sweep study's tab SHALL offer the values tile under "+ Add tile…" when it has none.

#### Scenario: Run adds a tile
- **WHEN** the user runs study `op` and its tab has no tile
- **THEN** a values tile for `op` is added at the end of the tab's bottom-right area, showing its status and, on success, its probed values

#### Scenario: Currents shown with units
- **WHEN** study `op` probes voltage `/Vout` and current `R1` and succeeds with 2.5 V and 250 µA
- **THEN** its values tile shows `/Vout` with 2.5 V under **Voltage** and `I(R1)` with 250 µA under **Current**

#### Scenario: Re-run updates in place
- **WHEN** `op`'s values tile is second in its area of `op`'s tab and the user runs `op` again
- **THEN** the same tile shows the new values and is still second in that area, with the same height

#### Scenario: Run all adds tiles in order
- **WHEN** the user runs all studies, the config has `op` studies `a` and `b`, and neither tab has a tile
- **THEN** a values tile is added to `a`'s tab and one to `b`'s tab, and `a`'s tab is active

#### Scenario: Values tile for a tran sweep
- **WHEN** the user closes a `tran` sweep study's values tile
- **THEN** that tab's "+ Add tile…" offers the values tile

### Requirement: Tile lifecycle follows the study
A tile SHALL belong to its study's tab and SHALL keep referring to that study; renaming a study or editing its description SHALL update its tab's label and its tiles' headers and SHALL NOT change which study they show. Deleting a study SHALL remove its tab together with its tiles, and the layout of that tab SHALL be discarded. Studies not in the loaded config SHALL have no tab: when the config is reloaded or overwritten, tabs SHALL be added for studies that are new and removed for studies that are gone, and the remaining tabs SHALL keep their tiles. Saving the config SHALL NOT remove tiles or tabs.

#### Scenario: Study renamed
- **WHEN** the tab of the study named `Bias` holds its values tile and the user renames that study to `Bias 2`
- **THEN** the tab's label and the tile's header show `Bias 2`, and the tile keeps showing that study's last result

#### Scenario: Study deleted
- **WHEN** study `a`'s tab holds tiles and the user deletes study `a` and confirms
- **THEN** `a`'s tab and its tiles are removed, and the other tabs are unchanged

#### Scenario: Deletion cancelled
- **WHEN** the user deletes study `a` and declines the confirmation
- **THEN** `a`'s tab and its tiles are unchanged

### Requirement: Workspace layout persistence
The UI SHALL save the workspace layout (how the workspace is split into panes and the sizes of those splits, which pane is active, each pane's tabs in their order and its active tab, and for each tab how it is split into areas and the sizes of those splits, which tiles each area holds, the traces of each waveform tile and sweep plot tile (each trace's probe, its kind (voltage or current) and whether it is hidden, and for an AC tile whether its magnitude and its phase are shown), its selected trace, its x-group, whether its traces panel is open (see "Chart traces"), whether it shows its grid, for an AC tile its settings (see "AC tile settings"), and for a tile of a swept study its sweep view (its family axis, its slice values, its subset and its curve colour scheme, and for a sweep plot tile its x axis and x scale; see "Sweep role bar", "Family view", "Family colours and legend", "Op sweep plot roles" and "Op sweep plot x scale"), their order and heights) in browser storage, keyed by the project root and the project path, whenever it changes. Opening a project SHALL restore that project's saved layout; opening another project SHALL show that project's own layout. Result values and waveform data SHALL NOT be saved, and neither SHALL time ranges, zoom, cursor positions or whether cursors are shown: a restored tile SHALL show that its study has not run yet, with its cursors off. A layout saved before waveform tiles existed SHALL still load, and so SHALL a layout saved before current probes existed. In such a layout, every waveform tile SHALL be a voltage tile. A layout saved before tiles had a grid setting or AC settings SHALL load with the grid shown and, for an AC tile, the default settings. A layout saved before tiles had a traces panel SHALL load with every panel closed. A layout saved before tiles had a sweep view, or whose sweep view names axes the sweep does not have, SHALL load with the default roles (see "Sweep role bar"), and a sweep plot tile whose saved x axis or x scale the sweep does not have SHALL load with the default x axis or x scale (see "Op sweep plot roles" and "Op sweep plot x scale"). A layout saved before waveform tiles held several traces SHALL load with each waveform tile's probe as its only trace, shown and selected. A layout saved before split areas existed SHALL load as a single area holding its tiles in their saved order and heights. A layout saved before study tabs existed SHALL load with one tab per study in the loaded config, in the config's order: each study's tab SHALL hold that study's tiles in the arrangement they had, with the other studies' tiles taken out and the areas left empty removed, and a study with no tiles SHALL get an empty tab. In such a layout, an x-group that held tiles of several studies SHALL become one group per study. A layout saved before panes existed SHALL load as a single pane holding its tabs in their saved order, with its active tab. A study that the saved layout does not mention SHALL get an empty tab at the end of the active pane's strip, and saved tabs of studies not in the loaded config SHALL be dropped, along with any pane left with no tabs. The layout SHALL NOT be written to the project config or to any file under the project root. When browser storage is unavailable or the saved layout cannot be read, the UI SHALL start with an empty tab for each study and SHALL still work.

#### Scenario: Layout restored after reload
- **WHEN** study `s`'s tab has tiles `a` then `b`, the tabs are in the order `t`, `s`, `s` is active, and the user reloads the page and reopens the project
- **THEN** the tabs are in the order `t`, `s`, `s` is active, and its tab shows `a` then `b` with their previous heights, each saying its study has not run yet

#### Scenario: Layout per project
- **WHEN** project `x`'s tab for study `op` holds a tile and the user opens project `y`
- **THEN** the workspace shows `y`'s tabs and saved layout, and reopening `x` shows its tile again

#### Scenario: Config not touched
- **WHEN** the user rearranges tiles or reorders tabs
- **THEN** the project config is not marked as having unsaved changes and no file under the root is written

#### Scenario: Waveform tiles restored
- **WHEN** `tr`'s tab has waveform tiles for probes `/in` and `/out` in one x-group, and the user reloads the page and reopens the project
- **THEN** both tiles are shown in the same order and heights, still in one x-group, each saying its study has not run yet

#### Scenario: Cursors not restored
- **WHEN** an x-group has X1 and X2 shown and a tile has Y1 and Y2 shown, and the user reloads the page and reopens the project
- **THEN** the tiles are restored with no cursors shown

#### Scenario: Split layout restored
- **WHEN** a tab has two areas side by side, the left holding tiles `a` then `b` and the right holding `c`, the user has widened the left area, and the user reloads the page and reopens the project
- **THEN** that tab shows the same two areas at the same widths, holding the same tiles in the same order and heights

#### Scenario: Single-column layout migrated
- **WHEN** the browser holds a layout for the project saved before split areas existed, with tiles `a` then `b` of study `s`
- **THEN** opening the project shows `s`'s tab with one area holding `a` then `b`, with their saved heights

#### Scenario: Shared layout split into tabs
- **WHEN** the browser holds a layout saved before study tabs existed, with two areas side by side: the left holding waveform tiles of `tr` then the values tile of `op`, the right holding another waveform tile of `tr`
- **THEN** opening the project shows `tr`'s tab with the two areas side by side holding its waveform tiles, `op`'s tab with one area holding its values tile, and an empty tab for each other study

#### Scenario: Study added outside the UI
- **WHEN** the saved layout has tabs for `a` and `b` and the config, edited outside the UI, now has studies `a`, `b` and `c`
- **THEN** opening the project shows tabs `a`, `b` and then an empty tab for `c`

#### Scenario: Traces restored
- **WHEN** a waveform tile in `tr`'s tab has traces `/in`, `/out` and `I(L1)`, with `/out` hidden and `I(L1)` selected, and the user reloads the page and reopens the project
- **THEN** the tile has the same three traces in the same order, `/out` still hidden and `I(L1)` still selected

#### Scenario: Traces panel restored
- **WHEN** a waveform tile's traces panel is open and the user reloads the page and reopens the project
- **THEN** the tile is restored with its traces panel open, and a tile whose panel was closed is restored with it closed

#### Scenario: Single-probe tiles migrated
- **WHEN** the browser holds a layout for the project saved before waveform tiles held several traces, with a waveform tile for `tr` probe `/out`
- **THEN** opening the project shows that tile with `/out` as its only trace, shown and selected

#### Scenario: Panes restored
- **WHEN** the workspace has two panes side by side, the left holding `a` and `b` with `b` active and the right holding `c`, the user has widened the left pane, the right pane is active, and the user reloads the page and reopens the project
- **THEN** the same two panes are shown at the same widths with the same tabs in the same order, `b` and `c` active in their panes, and the right pane active

#### Scenario: Single-pane layout migrated
- **WHEN** the browser holds a layout saved before panes existed, with tabs `t` then `s` and `s` active
- **THEN** opening the project shows one pane with tabs `t` then `s`, `s` active, each tab with its saved tiles

#### Scenario: Removed study empties a pane
- **WHEN** the saved layout's right pane holds only `c`'s tab and the config, edited outside the UI, no longer has study `c`
- **THEN** opening the project shows only the other panes, and no empty pane

#### Scenario: AC tile settings restored
- **WHEN** an AC tile shows magnitude in dBm at 600 Ω, phase in radians, a linear frequency axis and no grid, and its trace `/out` shows only its magnitude, and the user reloads the page and reopens the project
- **THEN** the tile has the same settings, and `/out` still shows only its magnitude

#### Scenario: Layout without tile settings
- **WHEN** the browser holds a layout saved before tiles had grid or AC settings, with a waveform tile of `ac` study `bode`
- **THEN** opening the project shows that tile with its grid shown and the default AC settings

#### Scenario: Sweep view restored
- **WHEN** a waveform tile of a `tran` sweep study over `R1` and `C1` has family `C1`, slice `R1` at `2k`, subset every 2nd and gradient colours, and the user reloads the page and reopens the project
- **THEN** once the study's results are restored, the tile shows family `C1`, slice `R1` at `2k`, the every-2nd subset and gradient colours

#### Scenario: Sweep plot tile restored
- **WHEN** a sweep plot tile of an `op` sweep over `R1` and `C1` has x `C1` on a log scale and family `R1`, and the user reloads the page and reopens the project
- **THEN** the tile is restored with its traces, and once the study's results are restored it shows x `C1` on a log scale and family `R1`

### Requirement: Transient analysis editing
For a study of type `tran`, the config panel's **Analysis** section SHALL show, below its Type select (see "Changing a study's analysis type"), inputs for `tstep`, `tstop` and `tstart` and a checkbox for `uic`. The `tstep`, `tstop` and `tstart` inputs SHALL accept any text and SHALL NOT be restricted to numbers (SPICE values such as `1u` are valid). A value the user did not edit SHALL be saved exactly as loaded (a JSON number stays a number); an edited value SHALL be saved as the text entered. Clearing `tstart` SHALL remove that key; clearing `tstep` or `tstop` SHALL leave the key absent, so the save is rejected by validation with its message. Checking `uic` SHALL save `"uic": true`; unchecking it SHALL save `"uic": false` when the key was present and SHALL NOT add the key otherwise. Fields of `analysis` that the UI does not edit SHALL be preserved on save. These transient fields SHALL NOT be shown for other study types (an `ac` study has its own fields, see "AC analysis editing", and an `op` study has none).

#### Scenario: Edit timing with SPICE values
- **WHEN** the user sets a `tran` study's `tstep` to `10u` and `tstop` to `5m` and saves
- **THEN** the study's `analysis` in the file contains `"tstep": "10u"` and `"tstop": "5m"`, and `spiceanalyst run` accepts the config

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

#### Scenario: No transient fields for op studies
- **WHEN** an `op` study is selected
- **THEN** the Analysis section shows its Type select and the operating-point note, and no `tstep`, `tstop`, `tstart` or UIC input

#### Scenario: No transient fields for ac studies
- **WHEN** an `ac` study is selected
- **THEN** no `tstep`, `tstop`, `tstart` or UIC input is shown

### Requirement: Tran run resource
When the UI runs a `tran` study, the server SHALL keep the run's data and give it a new run id, unique for the life of the server process. The run request SHALL return `{"id", "name", "status": "ok", "type": "tran", "run_id", "t0", "t1", "points", "probes"}`, where `t0` and `t1` are the first and last simulated times in seconds, `points` is the number of time samples, and `probes` is `{"voltage": {...}, "current": {...}}`. `voltage` maps each probed net to `{"min", "max"}`, its smallest and largest value in volts. `current` maps each current probe entry, as the config spells it, to its smallest and largest value in amperes. A failed `tran` run SHALL return `{"id", "name", "status": "error", "error"}` and keep no data. The server SHALL keep only the latest run of each study, identified by project path and study id: a new run of that study, whether it succeeds or fails, SHALL discard the previous one. A UI run SHALL write no CSV files. Runs SHALL be kept in server memory only and are lost when the server stops.

#### Scenario: Tran run returns a summary
- **WHEN** the UI runs a `tran` study with probe `/out` and `tstop` `1m`
- **THEN** the response has status `ok`, a `run_id`, `t1` equal to 0.001, a positive `points`, and `min` and `max` for `/out` under `probes.voltage`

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
The server SHALL provide `GET /api/runs/<run_id>/waveform` with query parameters `probe` (required: a probed net of that run, or for a current a current probe entry of that run), `kind` (`voltage` or `current`, default `voltage`), `t0` and `t1` (the time window in seconds; each defaults to the run's first or last time) and `width` (the plot width in pixels, an integer from 1 to 10000, required). It SHALL return `{"run_id", "probe", "kind", "t0", "t1", "decimated", "points", "time", "values"}`, where `points` is the number of samples of the run inside the window, and `time` and `values` are equal-length arrays in increasing time order. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside the window, with `decimated` false. Otherwise the server SHALL divide the window into `width` equal columns and, for each column that holds samples, return the column's smallest and largest sample in the order they occur (one sample when they are the same), with `decimated` true. In both cases the response SHALL also include the last sample before `t0` and the first sample after `t1`, when they exist, so that a line drawn through the samples reaches the window edges. Values SHALL be returned at full precision. An unknown or discarded run id, or a `probe` that the run did not record as that `kind`, SHALL be answered with a "not found" error. A `kind` other than `voltage` or `current` SHALL be rejected with an error. A missing or out-of-range `width`, or `t0` not less than `t1`, SHALL be rejected with an error.

#### Scenario: Short window at full resolution
- **WHEN** a run has 300 samples between `t0` and `t1` and the request has `width` 500
- **THEN** the response has `decimated` false and all 300 samples, plus the nearest sample outside each edge

#### Scenario: Long window keeps the extremes
- **WHEN** a run has 100000 samples in the window, including a one-sample spike, and the request has `width` 500
- **THEN** the response has `decimated` true, at most 1002 samples, and includes the spike sample and the window's smallest and largest values

#### Scenario: Unknown probe
- **WHEN** a request names a probe the run did not record
- **THEN** the server answers "not found" and names the probe

#### Scenario: Current waveform
- **WHEN** a run probed current `R1` and a request has `probe` `R1` and `kind` `current`
- **THEN** the response has `kind` `current` and `R1`'s current samples in amperes

#### Scenario: Invalid window
- **WHEN** a request has `t0` equal to `t1`, or `width` 0
- **THEN** the server rejects it with an error and returns no data

### Requirement: Waveform tile
A waveform tile SHALL show one or more traces of one `tran` or `ac` study (see "Chart traces"), each a probe of that study: a voltage or a current. A tile of an `ac` study is an AC tile and plots against frequency instead of time, as set out in "AC waveform tiles"; where that requirement differs from this one, it governs AC tiles. Its plot label SHALL show the study's name and type and a chip for each trace naming its probe: the net name for a voltage, `I(<entry>)` for a current. It SHALL NOT show the study's id. Its body SHALL plot each visible trace against time, with a time axis in seconds and SI-prefixed tick labels. Voltage traces SHALL be plotted against a value axis in volts and current traces against a value axis in amperes. The axis for the first trace's unit SHALL be on the left; while the tile also has a trace of the other unit, that unit's axis SHALL be on the right. The plot's horizontal grid lines SHALL follow the left axis's ticks, or the right axis's while every trace on the left axis is hidden. Readouts and measurements of a trace SHALL use its unit. The tile SHALL show the study's run status; while the study runs, that it is running; after a failed run, the error message in place of the plot; for a study that has not run since the page loaded, that it has not run yet; and when the latest run recorded none of its traces' probes, that its probes are not in the latest run. While the tile shows any of these in place of the plot, it SHALL hide its plot label, chips and readout, so that the status can be read in full. A trace whose probe the latest run did not record SHALL draw no line, and its chip SHALL say that it is not in the latest run, while the tile's other traces are plotted. The plot SHALL show the data for its visible time range at its current width in pixels, and SHALL request new data when the range, its size or its traces change. When a `tran` or `ac` study runs and its tab has no waveform tile, the UI SHALL add one waveform tile per probe, each with that probe as its only trace, at the end of the tab's bottom-right area (see "Split areas"), all in one new x-group: first the voltage probes, then the current probes, each kind in the study's order. When the tab already has a waveform tile, running the study SHALL update its tiles in place, keeping their areas, positions, heights and traces, and SHALL NOT add tiles. The tab's add-tile action (see "Workspace tiles") SHALL offer each probe of the study that no waveform tile in its tab shows as a trace, named by the probe; a tile added this way SHALL start with that probe as its only trace, in a new x-group of its own. The plot's colours SHALL follow the UI's light or dark theme, including when the theme changes while the page is open.

#### Scenario: Run adds one tile per probe
- **WHEN** the user runs `tran` study `tr` with probes `/in` and `/out` and `tr`'s tab has no tile
- **THEN** waveform tiles for `/in` then `/out` are added at the end of `tr`'s tab's bottom-right area, in one x-group, each with its probe as its only trace, and each plots its probe once the run succeeds

#### Scenario: Header without the id
- **WHEN** a waveform tile shows probe `/out` of the `tran` study with id `k7q2m9xd` and name `Step`
- **THEN** its plot label shows `Step`, `tran` and a chip for `/out`, and not `k7q2m9xd`

#### Scenario: Current tile
- **WHEN** the user runs `tran` study `tr` with voltage probe `/out` and current probe `L1`, and `tr`'s tab has no tile
- **THEN** a tile for `/out` and then a tile whose chip reads `I(L1)` are added, the second plotting `L1`'s current with an ampere axis

#### Scenario: Second value axis
- **WHEN** a waveform tile has traces `/out` and then `I(L1)`
- **THEN** `/out` is plotted against a volt axis on the left and `I(L1)` against an ampere axis on the right

#### Scenario: Re-run updates in place
- **WHEN** `tr`'s tab has waveform tiles and the user changes `tstop` and runs `tr` again
- **THEN** the same tiles, in the same areas, positions and heights and with the same traces, plot the new run, and no tile is added

#### Scenario: Probe no longer recorded
- **WHEN** `tr`'s tab has a waveform tile whose only trace is probe `/mid`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** that tile says `/mid` is not in the latest run, and the other tiles plot the new run

#### Scenario: One trace no longer recorded
- **WHEN** a waveform tile has traces `/mid` and `/out`, the user removes `/mid` from `tr`'s probes and runs `tr`
- **THEN** the tile plots `/out`, draws no line for `/mid`, and the `/mid` chip says it is not in the latest run

#### Scenario: Error shown in waveform tiles
- **WHEN** a `tran` study with waveform tiles, plotted by an earlier run, fails to run
- **THEN** each of its tiles shows the error status and message in place of the plot, and none of its plot label, chips or readout covers the message

#### Scenario: Add a waveform tile manually
- **WHEN** `tr` has run, no tile shows its probe `/out`, and the user adds a tile for `tr` `/out`
- **THEN** a waveform tile with `/out` as its only trace is shown, plotting the latest run, in an x-group of its own

#### Scenario: Theme followed
- **WHEN** the operating system switches between light and dark mode while waveform tiles are shown
- **THEN** the plots and their traces redraw in the new theme's colours

### Requirement: X-groups
Every waveform tile SHALL belong to exactly one x-group, and every x-group SHALL hold tiles of one study only. All tiles in an x-group SHALL show the same time range: zooming, panning or fitting the time axis in one tile SHALL apply to every tile in its group, and SHALL NOT change tiles in other groups. Each tile's voltage axis SHALL remain its own. Each tile's side bar SHALL show which x-group it belongs to, and SHALL let the user move the tile into another existing x-group of its study or into a new x-group of its own; x-groups of other studies SHALL NOT be offered, and group labels SHALL be numbered within each study's tab; a tile that joins a group SHALL take on that group's time range. A group whose time range has not been set SHALL show the full time range of the first run it plots. Running a study SHALL NOT change its group's time range once set; fitting SHALL show the full time range of the group's runs.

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

#### Scenario: Groups of other studies not offered
- **WHEN** `tr`'s tab has tiles in groups `X1` and `X2` and `tr2`'s tab has a tile in its own group, and the user opens the group badge of a `tr` tile
- **THEN** the menu offers `X1`, `X2` and a new group, and no group of `tr2`

#### Scenario: Re-run keeps the zoom
- **WHEN** a group is zoomed to 0.2 ms–0.3 ms and its study runs again
- **THEN** the group still shows 0.2 ms–0.3 ms, now plotting the new run

### Requirement: Plot navigation
In a waveform tile, turning the mouse wheel over the plot SHALL zoom the time axis in or out around the time under the pointer, and Shift+wheel SHALL zoom the value axis of the tile's selected trace (see "Chart traces") around the value under the pointer. Dragging in the plot SHALL pan the time axis, and SHALL also pan each value axis that the user has zoomed. Dragging with Ctrl (Cmd on macOS) held SHALL zoom the time axis and every shown value axis to the dragged box. Pressing on a shown cursor's line or its label (see "X cursors" and "Y cursors") and dragging SHALL move that cursor and SHALL NOT pan or zoom; pressing anywhere else in the plot SHALL pan as described above. Double-clicking the plot, or the tile's Fit button, SHALL show the full time range of the group's runs and fit each value axis to the visible traces on it. Until the user zooms or pans a value axis, it SHALL fit the visible traces on it over the visible time range.

#### Scenario: Wheel zooms around the pointer
- **WHEN** the pointer is at 0.4 ms on a plot showing 0–1 ms and the user turns the wheel to zoom in
- **THEN** the plot shows a shorter time range that still has 0.4 ms at the same horizontal position

#### Scenario: Shift+wheel zooms voltage
- **WHEN** the user turns the wheel with Shift held over a plot whose selected trace is a voltage
- **THEN** only the volt axis zooms, and the time axis of the plot and its group is unchanged

#### Scenario: Shift+wheel follows the selected trace
- **WHEN** a tile has traces `/out` and `I(L1)`, `I(L1)` is selected, and the user turns the wheel with Shift held
- **THEN** the ampere axis zooms and the volt axis is unchanged

#### Scenario: Drag pans time
- **WHEN** the user drags left across a plot whose value axes have not been zoomed
- **THEN** the plot and its group show a later time range of the same length, and each value axis fits the newly visible data

#### Scenario: Box zoom
- **WHEN** the user Ctrl-drags a box from 0.2 ms to 0.3 ms and from 1 V to 2 V on the volt axis
- **THEN** the group shows 0.2 ms–0.3 ms and that tile's volt axis shows 1 V–2 V

#### Scenario: Fit
- **WHEN** a zoomed plot is double-clicked
- **THEN** its group shows the whole run and each value axis fits its visible traces

#### Scenario: Dragging a handle moves the cursor
- **WHEN** X1 is shown and the user presses on X1's line halfway up the plot and drags to the right
- **THEN** X1 moves to the time under the pointer, and the time range of the plot and its group is unchanged

#### Scenario: Dragging away from a cursor pans
- **WHEN** X1 is shown and the user presses well away from any cursor line or label and drags
- **THEN** the plot and its group pan, and X1 keeps its time

### Requirement: Unit display
Every value the web UI shows with a unit SHALL be written as the number followed directly by its SI prefix and unit, with no space between them (for example `1.5ms`, `250µA`, `2.5V`, `100Hz`, `0V`). This SHALL apply to the plot tick labels, the hover label, the X- and Y-cursor readouts, the gate measurements, the values tile and the stimulus preview.

#### Scenario: Values tile
- **WHEN** study `op` probes voltage `/Vout` and current `R1` and succeeds with 2.5 V and 250 µA
- **THEN** its values tile shows `2.5V` for `/Vout` and `250µA` for `I(R1)`

#### Scenario: Cursor deltas
- **WHEN** X1 is at 10 ms and X2 at 20 ms
- **THEN** the readout shows ΔX as `10ms` and 1/ΔX as `100Hz`

#### Scenario: Stimulus preview span
- **WHEN** the stimulus preview covers 0 to 1 ms
- **THEN** its time span reads `0s – 1ms`

### Requirement: Hover crosshair
While the pointer is over the plot of a waveform tile that is plotting a run, every tile in that tile's x-group SHALL show a crosshair: a vertical dashed line at the time under the pointer and a horizontal dashed line, in the same style, at its selected trace's value at that time (see "Chart traces"), interpolated from the data it is plotting, so that the two lines cross on that trace. Each of those tiles SHALL also show that time and its selected trace's value at that time in its plot label's position field (see "Tile side bar and layout"), with their units (for example `400µs, 1.25V`); the value SHALL NOT carry an approximation mark (such as `≈`), even where the plotted data is decimated, and SHALL be shown as `—` when unavailable or when the selected trace is hidden. The chips SHALL NOT show values. A tile SHALL NOT draw the horizontal line when its selected trace is hidden, or its value at that time is unavailable or lies outside its axis's visible range; the vertical line is drawn regardless. While the pointer is over a cursor's line or label, no tile in the group SHALL draw the crosshair lines, and the time and value SHALL still be shown. The lines, the time and the value SHALL disappear when the pointer leaves the plot, leaving a long dash (`—`) in place of each of the time and the value, at their fixed widths. A tile with no run to plot SHALL show none of them.

#### Scenario: Crosshair synced across the group
- **WHEN** tiles for `/in` and `/out` are in one x-group, a tile for `/clk` is in another, and the pointer rests over `/in` at 0.4 ms
- **THEN** `/in` and `/out` each show a vertical line at 0.4 ms and a horizontal line at their own value at 0.4 ms, and `/clk` shows neither line

#### Scenario: Label shows time and value
- **WHEN** the pointer rests over a tile at 400 µs whose only trace `/out` has the plotted value 1.25 V there, whether or not the plotted data is decimated
- **THEN** the tile's position field shows `400µs, 1.25V`, and the `/out` chip shows no value

#### Scenario: Value of the selected trace
- **WHEN** a tile has traces `/out` and `I(L1)` with `/out` selected, and the pointer rests at a time where they are 1.25 V and 2 mA
- **THEN** the position field shows the time and `1.25V` after a ring in `/out`'s colour, and the horizontal line crosses `/out`; after the user selects `I(L1)`, it shows `2mA` after a ring in `I(L1)`'s colour

#### Scenario: Value unavailable
- **WHEN** the hovered time is outside the time range of a tile's run
- **THEN** that tile shows the vertical line, no horizontal line, and `—` as the value in its position field

#### Scenario: Value outside the visible range
- **WHEN** a tile's selected trace's value at the hovered time lies above or below its axis's visible range
- **THEN** that tile shows the vertical line and the value in its position field, but no horizontal line

#### Scenario: Crosshair leaves with the pointer
- **WHEN** the pointer leaves the plot
- **THEN** no tile in the group shows the crosshair lines, and each position field shows `—, —` at its fixed width

#### Scenario: No crosshair over a cursor
- **WHEN** X1 is shown and the pointer rests on X1's line at 0.4 ms
- **THEN** no tile in the group draws the crosshair lines, and each position field still shows the time 0.4 ms and its selected trace's value

### Requirement: X cursors
Each x-group SHALL have two time cursors, X1 and X2, which the user SHALL be able to show and hide from the side bar of any waveform tile in the group. Showing them SHALL show them in every tile of the group. When shown for the first time in a group, X1 and X2 SHALL be placed at one third and two thirds of the group's visible time range. Hiding and showing them again SHALL keep their previous times. Each X cursor SHALL be drawn as a vertical line in every tile of the group, with its name as a text label beside the line near the bottom of the plotting area, on the line's right, or on its left where the label would not fit on the right. Pressing on the line anywhere along its height, or on its label, and dragging in any tile SHALL move it in all of them (see "Cursor lines"). A cursor SHALL keep its time when the group is zoomed or panned, and is not drawn while its time is outside the visible range. While X1 and X2 are shown, each tile in the group SHALL show a readout with the times of X1 and X2, ΔX (X2 − X1), 1/ΔX in hertz (shown as unavailable when ΔX is zero), and the selected trace's value at X1 and at X2 while that trace is drawn (see "Tile side bar and layout" for how the readout is arranged). The readout SHALL NOT show the values of the tile's other traces. A value SHALL be prefixed with `≈` while it is interpolated from the plotted data and shown as `—` when unavailable. While a cursor is being dragged, those values SHALL be interpolated from the data the tile is plotting. Once the cursor is released, they SHALL be replaced with the values from the server's full-resolution data (see "Gate measurements"). A cursor time outside the run's time range SHALL show its value as unavailable. A tile that moves into another x-group SHALL show that group's X cursors, if they are shown, and no longer those of its old group. Running a study SHALL NOT move its group's X cursors.

#### Scenario: Show X cursors for a group
- **WHEN** tiles for `/in` and `/out` share an x-group showing 0–1 ms and the user shows X cursors from the `/in` tile
- **THEN** both tiles show X1 at about 0.333 ms and X2 at about 0.667 ms, and each shows its readout

#### Scenario: Drag X1 in one tile
- **WHEN** the user drags X1's line in the `/out` tile from 0.333 ms to 0.2 ms
- **THEN** X1 is at 0.2 ms in both `/in` and `/out`, and both readouts show the new X1 time, ΔX and 1/ΔX

#### Scenario: Values refined on release
- **WHEN** the user releases X2 at a time where the plotted data is decimated
- **THEN** the readout's value at X2 is replaced with the value linearly interpolated between the run's two full-resolution samples around that time

#### Scenario: Cursor kept through zoom and re-run
- **WHEN** X1 is at 0.2 ms, the user zooms the group to 0.5–0.6 ms, and then runs the study again
- **THEN** X1 is not drawn but stays at 0.2 ms, and it is drawn again at 0.2 ms once the group shows that time

#### Scenario: Hide X cursors
- **WHEN** the user hides the X cursors from any tile in the group
- **THEN** no tile in the group shows X1, X2 or their readout

#### Scenario: X label beside the line
- **WHEN** X1 is shown at a time in the middle of the visible range
- **THEN** the label `X1` is drawn just right of X1's line, near the bottom of the plotting area, and no handle tab is drawn on the top edge

#### Scenario: X label flips at the right edge
- **WHEN** X2 is shown so close to the right edge of the plotting area that its label would not fit on its right
- **THEN** the label `X2` is drawn on the left of X2's line

#### Scenario: X1 entry format
- **WHEN** X1 is released at 12.5 ms where the selected trace's full-resolution value is 1.2 V
- **THEN** the readout's first line shows X1 as `12.5ms`, and the trace's line shows X1 as `1.2V`

#### Scenario: Values of the selected trace
- **WHEN** X1 and X2 are shown in a group with a tile that has visible traces `/out` and `I(L1)`, with `I(L1)` selected
- **THEN** that tile's readout has one trace line, for `I(L1)`, with its values at X1 and X2 in amperes, and none for `/out`

### Requirement: Y cursors
Each waveform tile SHALL have two value cursors, Y1 and Y2, that the user SHALL be able to show and hide from that tile's side bar, independently of every other tile. They SHALL be measured on the value axis of the tile's selected trace (see "Chart traces"), and their readout SHALL use that axis's unit. When shown for the first time in a tile, Y1 and Y2 SHALL be placed at one third and two thirds of that axis's visible range. When the selected trace changes to a trace on the other value axis, Y1 and Y2 SHALL move to that axis and SHALL be placed at one third and two thirds of its visible range; when it changes to a trace on the same axis, they SHALL keep their values. Each Y cursor SHALL be drawn as a horizontal line, with its name as a text label beside the line near the left end of the plotting area, clear of the legend, above the line, or below it where the label would not fit above. Pressing on the line anywhere along its width, or on its label, and dragging SHALL move it (see "Cursor lines"). A Y cursor SHALL keep its value when its axis is zoomed, panned or fitted. While Y1 and Y2 are shown, the tile's readout SHALL show Y1, Y2 and ΔY (Y2 − Y1).

#### Scenario: Show Y cursors on one tile
- **WHEN** tiles for `/in` and `/out` share an x-group and the user shows Y cursors on `/in`
- **THEN** `/in` shows Y1, Y2 and ΔY, and `/out` shows no Y cursors

#### Scenario: Drag Y2
- **WHEN** the user drags Y2's line to 3.3 V
- **THEN** Y2 shows 3.3 V and ΔY shows 3.3 V minus Y1

#### Scenario: Y cursors follow the selected axis
- **WHEN** a tile has traces `/out` and `I(L1)`, `/out` is selected with Y cursors shown, and the user selects `I(L1)`
- **THEN** Y1 and Y2 move to the ampere axis at one third and two thirds of its visible range, and the readout shows them in amperes

#### Scenario: Y cursors keep their values on the same axis
- **WHEN** a tile has voltage traces `/in` and `/out`, `/in` is selected with Y1 at 1 V, and the user selects `/out`
- **THEN** Y1 stays at 1 V

#### Scenario: Y label beside the line
- **WHEN** Y1 is shown at a value in the middle of the visible range
- **THEN** the label `Y1` is drawn just above Y1's line, near the left end of the plotting area, and no handle tab is drawn on the right edge

#### Scenario: Y label flips at the top edge
- **WHEN** Y2 is shown so close to the top of the plotting area that its label would not fit above it
- **THEN** the label `Y2` is drawn below Y2's line

### Requirement: Gate measurements
While an x-group shows X1 and X2, the interval between them SHALL be the group's measurement gate, from the smaller of the two times to the larger. Each tile in the group SHALL show its selected trace's min, max, peak-to-peak (max − min), mean and RMS over the gate, while that trace is drawn, in the trace's unit, computed by the server from the run's full-resolution samples, and SHALL update them when a cursor is released or the study runs again. The waveform SHALL be taken as the straight lines between consecutive samples. Values at the gate edges SHALL be interpolated, min and max SHALL include those edge values, and mean and RMS SHALL be the time-weighted average and root-mean-square of that line over the gate. When the gate has zero width or does not overlap the run's time range, the tile SHALL show the measurements as unavailable. A gate that only partly overlaps the run SHALL be measured over the overlapping part.

The server SHALL provide `POST /api/runs/<run_id>/measure` with a JSON body `{"probe", "kind", "times", "gate", "options"}`:
- `probe` is a probed net, or a current probe entry, of that run.
- `kind` (`voltage` or `current`, default `voltage`) says which.
- `times` is a list of times in seconds (it may be empty).
- `gate` is `{"t0", "t1"}` or null.
- `options` is an object.

It SHALL return `{"run_id", "probe", "kind", "values", "gate", "markers"}`, with values in volts for a voltage and amperes for a current:
- `values` lists, for each requested time in order, `{"t", "value"}`, where `value` is the probe's interpolated value at `t`, or null when `t` is outside the run's time range.
- `gate` is null when no gate was requested. Otherwise it is `{"t0", "t1", "min", "max", "pp", "mean", "rms"}` over the part of the requested gate that overlaps the run. Its statistics are null when that overlap has zero width.
- `markers` is a list of time points that measurements mark on the plot. It SHALL be empty while no measurement defines any.

An unknown or discarded run id, or a `probe` the run did not record as that `kind`, SHALL be answered "not found". A `kind` other than `voltage` or `current` SHALL be rejected with an error. A gate whose `t0` is not less than its `t1`, or an `options` key the server does not support, SHALL be rejected with an error that names it. A request SHALL write no file.

#### Scenario: Gate statistics of a ramp
- **WHEN** a run's `/out` rises linearly from 0 V at 0 s to 1 V at 1 ms and the gate is 0–1 ms
- **THEN** the gate result has `min` 0, `max` 1, `pp` 1, `mean` 0.5 and `rms` about 0.5774

#### Scenario: Non-uniform timesteps are time-weighted
- **WHEN** a run's `/out` has 100 samples of 0 V evenly spaced from 0 to 0.099 ms, then samples of 1 V at 0.1 ms and at 1 ms, and the gate is 0–1 ms
- **THEN** the mean is about 0.9005 V (weighted by time), not the average of the 102 sample values (about 0.0196 V)

#### Scenario: Gate edges interpolated
- **WHEN** the gate starts between two samples of 0 V and 2 V, halfway between them
- **THEN** the gate's `min` includes the interpolated edge value of 1 V when no sample inside the gate is lower

#### Scenario: Values at cursor times
- **WHEN** the request has `times` `[0.0005, 5]` for a run from 0 to 1 ms
- **THEN** `values` has the interpolated value at 0.5 ms and null for 5 s

#### Scenario: Gate outside the run
- **WHEN** the gate is 2–3 ms for a run from 0 to 1 ms
- **THEN** the tile shows the measurements as unavailable

#### Scenario: Measurements follow the cursors
- **WHEN** the user releases X2 at a new time
- **THEN** every tile in the group shows measurements over the new gate

#### Scenario: Invalid measure request
- **WHEN** a request has a gate with `t0` equal to `t1`, or an `options` key `edges` that the server does not support
- **THEN** the server rejects it with an error that names the problem and returns no data

#### Scenario: Measurements of the selected trace
- **WHEN** X1 and X2 are shown in a group with a tile that has visible traces `/out` and `I(L1)`, with `/out` selected
- **THEN** that tile shows gate measurements for `/out` in volts, and none for `I(L1)`; after the user selects `I(L1)`, it shows them for `I(L1)` in amperes

#### Scenario: Selected trace hidden
- **WHEN** X1 and X2 are shown and the user hides a tile's selected trace
- **THEN** the tile's readout keeps its first line and shows no trace line

### Requirement: Waveform export
Each waveform tile that is plotting a run SHALL offer an export menu, opened from its side bar, with **PNG**, **CSV (visible range)**, **CSV (whole run)** and, while its group shows X1 and X2, **CSV (X1–X2)**. A tile with no run to plot SHALL NOT offer export.

Exported files SHALL be named `<kebab-name>_<type>_<sanitized-probe>.<ext>`, where a tile with several visible traces joins their sanitized probes, in trace order, with `_`, using the study's current name and type and the same `<kebab-name>` and `<sanitized-probe>` rules (including the fallback to the id for a name with no letters or digits) as the CLI's CSV files, but never with an id suffix.

**PNG** SHALL save an image of the tile's plot as currently shown (time range, value ranges, each visible trace in its colour, the shown cursors, and the study name, study type and the visible traces' probes as a title, without the study id), with a key naming each visible trace in its colour when there are several, always drawn in the light theme's colours whatever theme the UI uses, and without the hover crosshair. Cursors in the PNG SHALL be drawn in their dimmed style with their labels, none highlighted. While the tile shows a readout (see "X cursors" and "Y cursors"), the PNG SHALL show it below the plot with the same lines, labels and values, its labels in the cursors' colours.

**CSV** SHALL save a file of the visible traces' full-resolution samples over the chosen time range, produced by the server, with the header row `time,<probe>,...`, one column per visible trace in trace order, where `<probe>` is the net name for a voltage and `I(<entry>)` for a current, and one row per sample in time order, values at full precision. Hidden traces SHALL NOT be exported.

The server SHALL provide `GET /api/runs/<run_id>/csv` with query parameters `probe` (required, and repeated once per column for several probes), `kind` (`voltage` or `current`, default `voltage`; given once to apply to every probe, or once per probe in the same order), `t0` and `t1` (each defaulting to the run's first or last time). It SHALL return the run's samples with `t0 <= time <= t1` as `text/csv`, marked as a download with a file name built by the same rule from the study's name and type as they were when it ran. A window that holds no samples SHALL return only the header row. An unknown or discarded run id, or a probe the run did not record as that `kind`, SHALL be answered "not found". `t0` not less than `t1`, or a number of `kind` values that is neither one nor the number of probes, SHALL be rejected with an error. With several probes, the file name SHALL join their sanitized probes with `_`. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the visible range
- **WHEN** the group of a tile for probe `/out` of the `tran` study named `Step response` shows 0.2–0.3 ms and the user chooses CSV (visible range)
- **THEN** the browser saves `step-response_tran__out.csv` with header `time,/out` and every sample of the run from 0.2 ms to 0.3 ms, even where the plot was decimated

#### Scenario: Export a current
- **WHEN** the user chooses CSV (whole run) on the tile for current probe `Q1:c` of the `tran` study named `Step response`
- **THEN** the browser saves `step-response_tran_I_Q1_c_.csv` with header `time,I(Q1:c)`

#### Scenario: Server download name
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/out` for a run of the `tran` study named `Step response`
- **THEN** the response is marked as a download named `step-response_tran__out.csv`

#### Scenario: Export the whole run
- **WHEN** the user chooses CSV (whole run) on a zoomed tile
- **THEN** the saved file has every sample of the run from its first time to its last

#### Scenario: Export the gate
- **WHEN** the group shows X1 at 0.6 ms and X2 at 0.4 ms and the user chooses CSV (X1–X2)
- **THEN** the saved file has every sample from 0.4 ms to 0.6 ms

#### Scenario: Gate export needs X cursors
- **WHEN** the tile's group does not show X1 and X2
- **THEN** the export menu does not offer CSV (X1–X2)

#### Scenario: PNG in light colours
- **WHEN** the UI is in dark mode and the user chooses PNG on a tile for probe `/out` of the `tran` study named `Step response` showing X cursors
- **THEN** the browser saves `step-response_tran__out.png` showing the plot as zoomed, with its X cursors and a title naming `Step response`, `tran` and `/out` but not the study id, on a light background

#### Scenario: Nothing written by export
- **WHEN** the user exports a PNG and each kind of CSV
- **THEN** no file is created or changed on the server or under the root

#### Scenario: Invalid CSV window
- **WHEN** a CSV request has `t0` equal to `t1`, or names a probe the run did not record
- **THEN** the server rejects it, or answers "not found", and returns no data

#### Scenario: Export several traces
- **WHEN** a tile for the `tran` study named `Step response` has visible traces `/in` and `I(L1)` and hidden trace `/out`, and the user chooses CSV (whole run)
- **THEN** the browser saves `step-response_tran__in_I_L1_.csv` with header `time,/in,I(L1)` and every sample of the run

#### Scenario: Server CSV of several probes
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/in&probe=L1&kind=voltage&kind=current`
- **THEN** the response has the header `time,/in,I(L1)` and one row per sample with both values

#### Scenario: PNG of several traces
- **WHEN** the user chooses PNG on a tile with visible traces `/in` and `/out`
- **THEN** the image draws both traces in their colours with a key naming `/in` and `/out`

#### Scenario: PNG with the cursor readout
- **WHEN** a tile shows X1 and X2 and the user chooses PNG
- **THEN** the image shows the readout's lines below the plot, with the same values as the tile

### Requirement: Simulator settings editing
When a project config is open, the studies panel SHALL show a "Simulator settings" entry pinned to the bottom of the panel, below the list of studies. The entry SHALL stay at the bottom edge of the panel and remain visible however many studies there are and however the study list is scrolled; the study list SHALL fill the space above it and scroll on its own. The entry SHALL show a one-line summary of the config's `simulator` object, such as `psa · 2 options`, or `defaults` when none is set. The entry SHALL have no run button or checkbox, and SHALL NOT be counted as a study or offered by the "copy sources" picker.

Selecting the entry SHALL open the settings editor inline in the studies panel, between the study list and the entry, so that it grows upward from the bottom of the panel; the study list SHALL shrink to make room and SHALL still scroll. Selecting the entry again SHALL close the editor. The entry SHALL indicate whether the editor is open. The settings editor SHALL NOT be shown in the config panel: the config panel SHALL keep showing the selected study's editors while the settings are open, the selected study SHALL stay selected, and selecting a study SHALL NOT close the settings. Opening or closing the settings SHALL NOT change which studies are checked for running and SHALL NOT discard unsaved edits. Loading a config SHALL show the settings closed.

The open editor SHALL take at most 60% of the studies panel's height and SHALL scroll within itself when its content is taller; the study list SHALL keep room for at least two study rows. Collapsing the studies panel SHALL hide the settings with it, and expanding the panel SHALL show them open or closed as they were.

The editor SHALL offer:
- a compatibility picker with `None` and each dialect (PSpice `ps`, HSpice `hs`, LTspice `lt`, LTspice + PSpice `ltps`, Spectre `spe`, Spice3 `s3`, KiCad `ki`, EAGLE `eg`), together with a "Whole netlist (a)" checkbox. Together they produce the accepted `compatibility` values, so `None` with the checkbox gives `a`.
- a list of solver options that can be added to and removed from, each with a name and a value. A blank value SHALL be saved as `true` (an option that takes no value).

The editor SHALL follow the setDc rule for values:
- a value the user did not edit SHALL be saved exactly as loaded, so a number stays a number;
- an edited value SHALL be saved as the text entered.

Choosing `None` with the checkbox cleared SHALL remove `compatibility`. Removing the last option SHALL remove `options`. When neither remains, the `simulator` key SHALL be removed. An untouched config SHALL be saved with its `simulator` content exactly as loaded. Settings SHALL be validated on save with the same rules as `spiceanalyst run`, and a rejected save SHALL show the validation message. Because runs use the saved config, a run started after a settings edit SHALL save first and use the new settings. Results shown from earlier runs SHALL be left as they are.

The editor SHALL fit the studies panel's 160 px minimum width without horizontal scrolling; its fields MAY stack or wrap to fit. It SHALL include a short note that the settings apply to every study, and that `.spiceinit` files on the machine are not read.

#### Scenario: Settings open inline and grow upward
- **WHEN** study `a` is selected and the user selects the "Simulator settings" entry
- **THEN** the settings editor opens in the studies panel directly above the entry, the study list above it becomes shorter, the config panel still shows study `a`'s editors, and `a` is still shown as selected

#### Scenario: Toggle closes the settings
- **WHEN** the settings editor is open and the user selects the "Simulator settings" entry again
- **THEN** the editor closes and the study list regains the height

#### Scenario: Selecting a study keeps the settings open
- **WHEN** the settings editor is open and the user selects study `b`
- **THEN** the config panel shows study `b`'s editors and the settings editor stays open

#### Scenario: Editor height is capped
- **WHEN** the settings have more solver options than fit in 60% of the studies panel's height
- **THEN** the editor scrolls within itself, and at least two study rows remain visible above it and the study list still scrolls

#### Scenario: Collapsing the panel keeps the settings state
- **WHEN** the settings editor is open with an unsaved edit and the user collapses and then expands the studies panel
- **THEN** the editor is shown open again with the edit intact and the unsaved-changes indicator still shown

#### Scenario: Editor fits the minimum panel width
- **WHEN** the studies panel is at its 160 px minimum width and the settings editor is open with solver options
- **THEN** the compatibility picker, the "Whole netlist (a)" checkbox and every option's name, value and remove control can be read and used without scrolling horizontally

#### Scenario: Entry pinned to the bottom of the studies panel
- **WHEN** a project config with three studies is open
- **THEN** the "Simulator settings" entry is shown at the bottom edge of the studies panel, below the last study, with empty space between them when the panel is taller than the list

#### Scenario: Entry stays visible while the list scrolls
- **WHEN** a config has more studies than fit in the studies panel and the user scrolls the study list
- **THEN** the studies scroll and the "Simulator settings" entry stays in place at the bottom of the panel

#### Scenario: Set PSpice compatibility
- **WHEN** the user opens "Simulator settings", picks PSpice, ticks "Whole netlist (a)" and saves
- **THEN** the saved config contains `"simulator": {"compatibility": "psa"}`, and the entry's summary reads `psa`

#### Scenario: Add a solver option
- **WHEN** the user adds an option named `reltol` with value `1e-4` and another named `klu` with a blank value, and saves
- **THEN** the saved config contains `"options": {"reltol": "1e-4", "klu": true}`

#### Scenario: Clearing settings removes the key
- **WHEN** a config with `"simulator": {"compatibility": "psa"}` is loaded, the user picks `None` with the checkbox cleared, and saves
- **THEN** the saved config has no `simulator` key

#### Scenario: Untouched settings round-trip
- **WHEN** a config with `"simulator": {"options": {"itl1": 500}}` is loaded, a study is renamed, and the config is saved
- **THEN** the saved `simulator` object is exactly `{"options": {"itl1": 500}}`, with `500` still a number

#### Scenario: Invalid option rejected on save
- **WHEN** the user enters an option value `1e-4 abstol=1` and saves
- **THEN** the save is rejected, the file is unchanged, and the message names `simulator.options` and the option

#### Scenario: Settings entry is not a study
- **WHEN** the user opens "Simulator settings" and chooses "Run all"
- **THEN** every runnable study runs and the settings entry shows no run status

### Requirement: Netlist export and out-of-date flag
For the open project, the server SHALL report the status (`missing`, `stale` or `current`) of the netlist for a hierarchical path, the whole design when none is given, together with whether kicad-cli is available, its version, or the reason it is not. The netlist SHALL be the one in the project's `_spice` folder. The server SHALL also export that netlist on request, by the rules of netlist export, creating the `_spice` folder when it is missing. When the netlist is `missing` and an old netlist of the same name exists beside the schematic, the status SHALL also give that old file's root-relative path. Both SHALL be confined to the server root: a schematic or netlist path outside the root SHALL be refused, and nothing SHALL be written outside it. A failed export SHALL return the error and leave the previous netlist in place.

The netlist the UI checks and exports SHALL be the selected study's: the netlist of the study's sheet, including an unsaved `sheet`, or the whole design's when the study has none or no study is selected. When a project is open, the UI SHALL show an **Export netlist** button in the header. Its tooltip SHALL name the netlist file it writes. While that netlist is `missing` or `stale`, the UI SHALL show a banner saying so with the same action, and SHALL highlight the header button:
- for `missing`: "No netlist yet", and, when an old netlist exists beside the schematic, a message naming it and saying netlists now live in `_spice/`: export again or move it there;
- for `stale`: "The schematic was saved after the netlist was exported".

The server SHALL learn whether kicad-cli is available by running `kicad-cli version` in the background, with a timeout of 20 seconds, and SHALL run at most one such check at a time. It SHALL start the first check when it starts, and another when the last answer is older than about a minute. A status request SHALL NOT start a second check while one runs, and SHALL NOT wait for a check, except that a request made while no answer is known yet MAY wait for the running check for at most about a second. Until a check has answered, and after a check timed out, the status SHALL report kicad-cli as **checking**: not available (`available` false, so a client that reads only `available` sees it as before), marked as checking, with a reason saying kicad-cli is starting or slow to respond and is being checked again. A timed-out check SHALL NOT be remembered as unavailable: the next status request SHALL start a new check. When a check times out after kicad-cli was known to be available, the status SHALL keep reporting it available. kicad-cli that cannot be found or started, or whose `version` exits with a non-zero status, or that is older than the minimum KiCad version (see the `netlist-export` capability), SHALL be reported unavailable, and that answer SHALL be kept for about a minute as before.

An export SHALL go ahead whatever the last answer was, checking its kicad-cli's version itself and using its own timeout. A successful export SHALL record kicad-cli as available, and an export that fails because kicad-cli cannot be found or is too old SHALL record it as unavailable, so the status reflects it at once.

While kicad-cli is unavailable, the button SHALL be disabled, its tooltip and the banner SHALL give the reason and mention `KICAD_CLI`, and the banner SHALL still tell the user to export from KiCad, saving the netlist as the file the status names (in `_spice/`). While kicad-cli is checking, the button SHALL stay enabled, its tooltip SHALL say kicad-cli is being checked, and the banner SHALL say "Checking kicad-cli…" instead of the unavailable message, keeping its Export netlist action; the UI SHALL keep re-checking the status at its usual interval, and SHALL show the available or unavailable state once a check answers, without a page reload.

The UI SHALL re-check the status about every 5 seconds while the page is visible, when the window regains focus, and when the selected study or its sheet changes, so that saving the schematic in KiCad flags the netlist without a page reload. It SHALL stop checking while the page is hidden. While an export runs, the button SHALL show progress and SHALL NOT accept another click. After a successful export, the UI SHALL reload the netlist's nets and components for the pickers, and clear the banner. After a failed export, it SHALL show the error. The UI SHALL NOT export automatically, and SHALL NOT change the config or any unsaved edits.

#### Scenario: Schematic saved in KiCad
- **WHEN** a project with a current netlist is open and the user saves its schematic in KiCad
- **THEN** within a few seconds the banner shows the netlist is out of date and the Export netlist button is highlighted, with no page reload

#### Scenario: Export from the UI
- **WHEN** the user clicks Export netlist on a stale project
- **THEN** the netlist file is rewritten, the banner disappears, and a net added in the schematic is offered by the probe picker

#### Scenario: Export with no netlist yet
- **WHEN** a project has no `_spice` folder and the user clicks Export netlist in the "No netlist yet" banner
- **THEN** `_spice/` is created, the netlist is written in it, and the pickers offer its nets and components instead of free text only

#### Scenario: kicad-cli not installed
- **WHEN** kicad-cli cannot be found and a project is open
- **THEN** the Export netlist button is disabled with a tooltip naming `KICAD_CLI`, and a stale or missing netlist banner still tells the user to export from KiCad

#### Scenario: kicad-cli slow to start
- **WHEN** the server has just started and `kicad-cli version` takes 10 seconds to answer the first time, and a page with a stale netlist polls the status
- **THEN** the status reports kicad-cli as checking (`available` false, `checking` true, with a reason), the banner says "Checking kicad-cli…", the Export netlist button is enabled, and once the check answers the status reports kicad-cli available with its version, without a page reload

#### Scenario: Version check times out
- **WHEN** `kicad-cli version` does not answer within 20 seconds
- **THEN** the status reports kicad-cli as checking, not unavailable, and the next status request starts a new check

#### Scenario: Export while checking
- **WHEN** kicad-cli is checking and the user (or the MCP `export_netlist` tool) exports the netlist
- **THEN** the export runs and succeeds, and the returned status reports kicad-cli as available

#### Scenario: One check at a time
- **WHEN** several status requests arrive while a check is running
- **THEN** none of them starts another `kicad-cli version`, and none waits more than about a second

#### Scenario: Export fails
- **WHEN** kicad-cli fails on the schematic
- **THEN** the UI shows kicad-cli's error, the previous netlist is unchanged, and unsaved config edits are kept

#### Scenario: Unsaved edits survive an export
- **WHEN** the config has unsaved edits and the user exports the netlist
- **THEN** the edits are still present and still marked unsaved

#### Scenario: Export the selected study's sheet
- **WHEN** the selected study is on `/amp/` and the user clicks Export netlist
- **THEN** `_spice/hier.amp.cir` is written, `_spice/hier.cir` is not touched, and the button's tooltip named `hier/_spice/hier.amp.cir`

#### Scenario: Status follows the selected study
- **WHEN** `_spice/hier.cir` is current, `_spice/hier.amp.cir` is missing, and the user selects a study on `/amp/`
- **THEN** the "No netlist yet" banner is shown without waiting for the next periodic check

#### Scenario: Old netlist named in the banner
- **WHEN** a project has `basic_R_divider.cir` beside its schematic and no `_spice/basic_R_divider.cir`
- **THEN** the status is `missing`, the "No netlist yet" banner names `basic_R_divider.cir` and says netlists now live in `_spice/` (export again or move it), and exporting writes `_spice/basic_R_divider.cir` and leaves the old file unchanged

#### Scenario: No old netlist, no hint
- **WHEN** a project has no netlist in `_spice/` and none beside its schematic
- **THEN** the "No netlist yet" banner does not mention an old netlist

#### Scenario: kicad-cli too old
- **WHEN** the only kicad-cli is KiCad 8.0's and a project is open
- **THEN** the status reports kicad-cli unavailable with a reason naming 8.0, its path and the 9.0 minimum, and an export request fails with the same message

### Requirement: Editable field typography
A text input placed inside a captioned field label (the transient `tstep`/`tstop`/`tstart` fields and the AC analysis `points`/`fstart`/`fstop` fields) SHALL render its value in the same font family, font size and text color as
the standard editable inputs (for example net name pickers and parameter value fields), in both light and dark
themes. Such an input SHALL NOT take on the caption's muted color or smaller size; the caption text itself MAY
remain muted and smaller. An input inside a field shown in a warning state SHALL keep the warning colors. The
expanded stimulus editor (its parameter grid and PWL point rows) is not a captioned field label in this sense
and MAY keep its compact sizing. A source's `DC`, AC magnitude and phase are cells of the source table, not captioned fields: they SHALL use the table's
12 px text, the same font family, size and text color as that table's name and net inputs, in both themes.

#### Scenario: Source DC value matches other editable fields
- **WHEN** a harness source shows its DC cell with a value such as `12`
- **THEN** the DC value is drawn in the same font family, size and color as that source's net name inputs
- **AND** the `DC` column header, not a per-row caption, names the column

#### Scenario: Part DC/AC and analysis fields match
- **WHEN** a study shows a V or I part with DC/AC fields, or a tran study shows its `tstep`, `tstop` and `tstart` fields
- **THEN** each of those input values is drawn in the same font family, size and color as a parameter value input

#### Scenario: Warning state is kept
- **WHEN** a part that is not a V or I element has a DC or AC value, so its field is shown in the warning state
- **THEN** the field keeps the warning background and text color

#### Scenario: Dark theme
- **WHEN** the UI uses the dark theme
- **THEN** the input values above use the dark theme's normal text color, not its muted color

#### Scenario: AC fields match
- **WHEN** a source shows its AC magnitude and phase cells, or an `ac` study shows its `points`, `fstart` and `fstop` fields
- **THEN** the source's AC values are drawn like its net name inputs, and the analysis values are drawn in the same font family, size and color as a parameter value input

### Requirement: Material Symbols icons for icon-only controls
Every icon-only control in the web UI SHALL show a Material Symbols (Outlined) icon and no Unicode glyph or text, as listed below. Each icon SHALL take the color of its control's text and be sized to the control's text line. Each icon-only button SHALL have a tooltip and an accessible name that say what it does, and the icon itself SHALL be hidden from assistive technology. Icons SHALL be served with the UI and SHALL NOT need network access.

| Control | Icon |
|---|---|
| Studies or Config panel: collapse button in the panel header | `left_panel_close` |
| Studies or Config panel: collapsed rail (expand) | `left_panel_open` |
| Simulator settings entry | `settings`, plus `bottom_panel_open` while the editor is closed and `bottom_panel_close` while it is open |
| Source row: stimulus editor toggle | `expand_content` while the editor is collapsed, `collapse_content` while it is expanded |
| Config panel section title bar: expand/collapse toggle | `expand_circle_down` while the section is collapsed, `expand_circle_up` while it is expanded |
| Config panel section title bar: copy from another study | `content_copy` |
| Every control that deletes or removes an item: study delete, simulator option, parameter entry (any kind), PWL point, source | `delete` |
| Voltage or current probe table row: remove | `close` |
| Voltage or current probe table: insert a row (the bubble on the insertion bar) | `add_circle` |
| Parameter grid setting line (one setting of a part or model entry): remove | `remove` |
| Parameter grid entry or source table row: drag handle | `drag_indicator` |
| Study list entry: run | `play_circle` |
| Study list entry: run the study's sweep | `playlist_play` |
| Study list entry: cancel a running sweep | `stop_circle` |
| Study list entry: copy the study | `content_copy` |
| Analysis section of an `op` study: the operating-point note (not a control) | `info` |
| Workspace tile: close; notice: dismiss | `close` |
| Workspace tile: move up / move down | `arrow_upward` / `arrow_downward` |
| Waveform tile side bar: Fit | `fit_screen` |
| Waveform tile side bar: X cursors toggle / Y cursors toggle | `width` / `height` |
| Waveform tile side bar: export menu | `download` |
| Values tile side bar: sweep data download menu | `download` |
| Tile side bar: overflow menu of folded controls | `more_horiz` |
| Tile side bar: drag grip | `drag_indicator` |
| Waveform tile side bar: Traces | `vital_signs` |
| Traces menu: expand to the traces panel | `left_panel_open` |
| Traces panel: close | `close` |
| Waveform tile side bar: tile settings | `tune` |
| Trace chip: show or hide the trace | `visibility` while shown, `visibility_off` while hidden |
| Trace chip: remove the trace | `close` |
| Plot label: position field, in the selected trace's colour | `trip_origin` |
| Workspace pane strip: split menu | `splitscreen_right` |
| Study run status: running / ok / error (idle shows nothing) | `progress_activity` (spinning) / `check_circle` / `error` |
| Parameter entry: reset | `restore_page` |
| Sweep section axis: enable toggle | `check_box` while enabled, `check_box_outline_blank` while disabled |
| Sweep section zipped axis: fold toggle | `expand_content` while folded, `collapse_content` while open |

Text-labelled buttons (for example **Save**, **Run selected**, **Export netlist**) SHALL keep their text. The X-group badge in a waveform tile's side bar is text-labelled and SHALL show its group's label as text. The rail SHALL keep showing its panel's name next to the icon, and the Simulator settings entry SHALL keep its label and summary.

While a study is running, its `progress_activity` status icon, in the study list and in any tile's side bar, SHALL rotate continuously. It SHALL stop when the run ends. When the user's system asks for reduced motion, the icon SHALL be shown without rotating.

The panel collapse control in the Studies and Config panel headers SHALL show only its icon, without a button border or background. Its icon SHALL be muted and SHALL change color on hover. The collapsed rail SHALL likewise show its icon and label with no button border or background around the icon. Both SHALL stay clickable and reachable by keyboard, and SHALL show the visible focus outline when focused.

#### Scenario: Panel collapse and expand icons
- **WHEN** the user collapses the studies panel
- **THEN** the header button they clicked showed `left_panel_close` with the tooltip "Hide studies", and the rail now shows `left_panel_open` with the label "Studies" and the tooltip "Show studies"

#### Scenario: Settings entry reflects open state
- **WHEN** the Simulator settings editor is closed and the user selects the entry
- **THEN** the entry shows the `settings` icon before and after, and its state icon changes from `bottom_panel_open` to `bottom_panel_close`

#### Scenario: Stimulus toggle icon
- **WHEN** a source row with a stimulus is collapsed and the user expands its editor
- **THEN** the toggle changes from `expand_content` to `collapse_content`, and its accessible name changes from "Edit stimulus of <name>" to "Collapse <name>"

#### Scenario: Removal uses the trash can
- **WHEN** a study with an option, a component entry, a source and a PWL stimulus is shown
- **THEN** the study's delete button in the list and the remove controls of the option, the entry, the source and each PWL point show the `delete` icon with no `×` or "Remove" text, and each has an accessible name

#### Scenario: Probe chips use close
- **WHEN** a study has voltage probe `out` and current probe `R1`
- **THEN** each probe row's remove button shows `close`, not `delete`, with the accessible names "Remove voltage probe out" and "Remove current probe R1"

#### Scenario: Insertion bubble icon
- **WHEN** the mouse is over the boundary between two rows of a probe table
- **THEN** the insertion bubble shows `add_circle`, with a tooltip and an accessible name such as "Insert voltage probe above out"

#### Scenario: Parameter rows use minus
- **WHEN** a component entry for `XRV1` has param `POS`
- **THEN** the `POS` line's remove button shows `remove` with the accessible name "Remove setting POS", the entry's own remove button shows `delete` with the accessible name "Remove entry XRV1", and its drag handle shows `drag_indicator`

#### Scenario: Close is not delete
- **WHEN** a workspace tile is shown
- **THEN** its close button shows `close` and not `delete`, and its move buttons show `arrow_upward` and `arrow_downward`

#### Scenario: Waveform side bar icons
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows Fit as `fit_screen`, the X and Y cursor toggles as `width` and `height`, and the export menu button as `download`, each with a tooltip and an accessible name and no text

#### Scenario: Drag grip icon
- **WHEN** any tile is shown
- **THEN** the top of its side bar shows `drag_indicator`, with a tooltip and an accessible name that say it moves the tile

#### Scenario: Trace chip icons
- **WHEN** a waveform tile has traces `/in`, shown, and `/out`, hidden
- **THEN** the `/in` chip's toggle shows `visibility`, the `/out` chip's toggle shows `visibility_off`, each chip's remove button shows `close`, and the side bar's Traces button shows `vital_signs`, each with a tooltip and an accessible name

#### Scenario: Run status icons
- **WHEN** a study is running, then finishes successfully
- **THEN** its list entry status shows a rotating `progress_activity` while running and a still `check_circle` afterwards, and a failed run shows `error`

#### Scenario: Reduced motion
- **WHEN** the system asks for reduced motion and a study is running
- **THEN** its status shows `progress_activity` without rotating

#### Scenario: Borderless panel toggles
- **WHEN** the studies panel is expanded
- **THEN** its header shows the `left_panel_close` icon with no button border or background, clicking it or pressing Enter or Space on it collapses the panel, and keyboard focus on it shows the focus outline

#### Scenario: Works offline
- **WHEN** the UI is loaded with no internet access
- **THEN** every icon listed above still renders

#### Scenario: Split menu icon
- **WHEN** the user looks at the end of a pane's tab strip
- **THEN** the split menu shows the `splitscreen_right` icon, with a tooltip and an accessible name saying it splits the pane

#### Scenario: Section title bar icons
- **WHEN** the Probes section is expanded and another study has probes
- **THEN** its title bar starts with a toggle showing `expand_circle_up` and ends with a button showing `content_copy`, each with a tooltip and an accessible name, and collapsing the section changes the toggle to `expand_circle_down`

#### Scenario: Tile settings icon
- **WHEN** a waveform tile is shown
- **THEN** its side bar's tile settings button shows `tune`, with a tooltip and an accessible name saying it opens the tile's settings

#### Scenario: Cancel icon on a running sweep
- **WHEN** study `a`'s sweep is running
- **THEN** its study list entry shows a `stop_circle` button named "Cancel a" in place of the `playlist_play` Run sweep button, and its Run button is disabled

#### Scenario: Traces menu and panel icons
- **WHEN** the user opens a tile's Traces menu and expands it to the traces panel
- **THEN** the menu's expand button showed `left_panel_open`, and the panel's close button shows `close`, each with a tooltip and an accessible name

#### Scenario: Sweep enable toggle icons
- **WHEN** a study's sweep has axis 1 enabled and axis 2 disabled
- **THEN** axis 1's enable toggle shows `check_box` and axis 2's shows `check_box_outline_blank`, and no native checkbox is shown in the Sweep section

### Requirement: Tile side bar and layout
No tile SHALL have a header row. Every tile SHALL have a narrow side bar along its left edge, holding a drag grip at the top (see "Dragging a tile"), then the study's run status, then the tile's controls. A waveform tile's side bar SHALL hold, top to bottom: the tile's x-group badge; Fit; the X-cursor and Y-cursor toggles; the export menu button; Traces (see "Chart traces"); tile settings (see "Plot grid" and "AC tile settings"); and move up, move down and close. A values tile's side bar SHALL hold move up, move down and close, and the tile SHALL show the study's name and type as a title above its table. The x-group badge SHALL show the group's label and, when activated, SHALL open a menu to move the tile into another existing x-group or into a new one. Every side bar control SHALL be reachable by keyboard.

When a tile is too short for all of its side bar controls, the controls that do not fit SHALL be hidden from the bottom of the bar upward, and an overflow button SHALL take the last place in the bar. The overflow button SHALL open a menu that lists every hidden control in the bar's order, each doing what its button does: a toggle shows whether it is on, a control that is unavailable is shown disabled, and the x-group and export choices are listed directly; tile settings opens the same settings as its button, and Traces is listed as a single entry, **Traces…**, which opens the tile's traces panel (see "Chart traces"). As the tile grows, hidden controls SHALL return to the bar, and the overflow button SHALL disappear once every control fits. The grip and the status SHALL always stay in the bar.

A waveform tile's plot SHALL fill the tile apart from the side bar, the traces panel while it is open (see "Chart traces"), and, while it has entries, the readout along the tile's bottom edge. Each plot SHALL keep its own time axis tick labels.

Each of a plot's value axes SHALL be wide enough to show its longest tick label in full, and SHALL grow or shrink as its labels change (for example when the value axis is zoomed into a small range). All waveform tiles in the same area SHALL draw their left value axes at the same width, the widest that any of them needs, and likewise their right value axes, so that their plotting areas line up on both sides; while any tile in the area has a right axis, a tile without one SHALL leave that width empty on its right. Tiles in other areas SHALL NOT change those widths. A tile whose traces panel is open SHALL use the same axis widths, and its plotting area SHALL start further right by the panel's width.

The plot label SHALL be drawn in two parts, each on a translucent background so the trace stays visible beneath it. The plot SHALL keep a band above its plotting area for the first part, which SHALL be aligned with the plotting area's left edge and SHALL show the study's name and type, then the position field: a `trip_origin` ring in the selected trace's colour, then the hover time and the selected trace's value (see "Hover crosshair"), each in a fixed width so the label does not shift as the pointer moves. The second part SHALL start at the plotting area's top-right corner and SHALL show a chip for each of the tile's traces (see "Chart traces") as a legend: one chip per row, in trace order from the top, each right-aligned to the plotting area's right edge, whether or not the chips would fit side by side. The first part SHALL stay on one line, and when the plot is narrow it SHALL be drawn over the legend rather than wrap; the position field SHALL NOT wrap, and only the study's name SHALL be shortened when the first part is wider than the tile. The legend SHALL NOT capture pointer input outside its chips: pressing, dragging or turning the wheel over it there SHALL act on the plot beneath. The band above the plotting area SHALL NOT pan or zoom the plot.

The readout (see "X cursors", "Y cursors" and "Gate measurements") SHALL run along the tile's bottom edge, below the time axis, in a smaller type than the body text, and SHALL scroll sideways when its entries do not fit the tile's width. It SHALL show the selected trace only, in at most two lines: a first line with the X cursor times, ΔX, 1/ΔX and the Y cursors, and, while the X cursors are shown and the selected trace is drawn, a second line starting with the trace's probe in its colour and holding its values at X1 and X2 and its gate measurements. Each label and each value SHALL have its own column, shared by both lines, with labels and values right-aligned, so that the two lines line up. Each time and each value SHALL take a fixed width, wide enough for any value it can show, so that entries do not shift sideways as the values change, including while a cursor is dragged. It SHALL be shown only while it has entries. A notice such as an export error SHALL be shown on its own line just above the readout position, and dismissing it SHALL return the space to the plot.

#### Scenario: No header row
- **WHEN** a waveform tile for `/out` of the `tran` study named `Step` is shown
- **THEN** the tile has no header row, its side bar is on its left edge, and `Step`, `tran` and `/out` appear in the label over the plot

#### Scenario: Side bar controls
- **WHEN** a waveform tile is plotting a run
- **THEN** its side bar shows the grip, its status, its x-group badge, Fit, the X and Y cursor toggles, the export menu button, Traces, tile settings, and move up, move down and close

#### Scenario: Group badge moves the tile
- **WHEN** a tile is in x-group `X2` and the user opens its badge and chooses `X1`
- **THEN** the tile joins `X1` and its badge shows `X1`

#### Scenario: Label does not block the plot
- **WHEN** the user starts a drag on the legend, outside its chips
- **THEN** the plot pans as if the drag had started on the plot

#### Scenario: Readout only with entries
- **WHEN** a tile shows no X or Y cursors
- **THEN** it shows no readout line and the plot fills that space

#### Scenario: Long value labels fit
- **WHEN** a tile's value axis shows a small range, with tick labels such as `9.42864mV`
- **THEN** every tick label is shown in full inside the tile, and every other waveform tile in the same area has its plotting area start at the same horizontal position

#### Scenario: Axis shrinks back
- **WHEN** that tile's value axis is fitted again, so its labels are short
- **THEN** the value axes of all waveform tiles in that area narrow to the widest width any of them still needs

#### Scenario: Areas align separately
- **WHEN** two areas are side by side, each holding waveform tiles, and one tile in the left area shows tick labels such as `9.42864mV`
- **THEN** the left area's tiles widen their value axes to match, and the right area's value axes keep their own width

#### Scenario: Readout does not shift
- **WHEN** X cursors are shown and the user drags X1 so that its time changes from `9.5ns` to `666.7ns`
- **THEN** every readout entry after X1 stays at the same horizontal position

#### Scenario: Readout scrolls when narrow
- **WHEN** X and Y cursors are shown on a tile too narrow for all readout entries
- **THEN** the readout stays one line and can be scrolled sideways to reach every entry

#### Scenario: Values tile side bar
- **WHEN** a values tile for the `op` study named `DC analysis` is shown
- **THEN** it has no header row, its side bar holds the grip, its status, move up, move down and close, and `DC analysis` and `op` are shown as a title above its table

#### Scenario: Controls fold into the overflow menu
- **WHEN** a waveform tile is made so short that only its status, x-group badge and Fit fit in its side bar
- **THEN** the bar shows the grip, the status, the x-group badge, Fit and the overflow button, and the overflow menu lists X cursors, Y cursors, each export choice, Traces…, Tile settings, Move up, Move down and Close

#### Scenario: Overflow toggle shows its state
- **WHEN** the X cursors toggle is folded into the overflow menu and the X cursors are shown
- **THEN** the menu shows X cursors as on, and choosing it hides the X cursors

#### Scenario: Controls return as the tile grows
- **WHEN** a tile with folded controls is made tall enough for all of them
- **THEN** every control is back in the side bar and the overflow button is gone

#### Scenario: Readout lines up
- **WHEN** X and Y cursors are shown in a tile whose selected trace is `/out`
- **THEN** its readout shows two lines, the cursor times, ΔX, 1/ΔX and the Y cursors, then `/out` with its values at X1 and X2 and its gate measurements, with each label and value right-aligned in a column shared by both lines

#### Scenario: Right axes line up
- **WHEN** an area holds a tile with traces `/out` and `I(L1)` and a tile with only `/in`
- **THEN** both tiles' plotting areas start and end at the same horizontal positions, the second leaving the right axis's width empty

#### Scenario: Traces from the overflow menu
- **WHEN** Traces is folded into a tile's overflow menu and the user chooses Traces…
- **THEN** the tile's traces panel opens

### Requirement: Cursor lines
A shown cursor (X1, X2, Y1 or Y2) SHALL be grabbed by pressing within a few pixels of its line, anywhere along it within the plotting area, or on its label. While the pointer rests within that distance of a cursor's line or on its label, that cursor SHALL be drawn highlighted (brighter and thicker) and the pointer SHALL show a resize cursor along the cursor's axis; every other shown cursor SHALL be drawn dimmed. The highlight SHALL stay on the dragged cursor until it is released. When the pointer is within reach of more than one cursor, the nearest line SHALL be grabbed; where an X cursor and a Y cursor are equally near, the X cursor SHALL be grabbed; where X1 and X2 (or Y1 and Y2) coincide, the one moved most recently SHALL be grabbed. Labels SHALL be drawn in the cursor's colour.

#### Scenario: Highlight on hover
- **WHEN** X1 and X2 are shown and the pointer rests on X1's line
- **THEN** X1 is drawn highlighted, X2 dimmed, and the pointer shows a horizontal resize cursor

#### Scenario: Dimmed when not hovered
- **WHEN** X1, X2, Y1 and Y2 are shown and the pointer is away from every cursor
- **THEN** all four are drawn dimmed

#### Scenario: Grab by label
- **WHEN** the user presses on the `Y1` label and drags down
- **THEN** Y1 moves to the value under the pointer and the plot does not pan

#### Scenario: Coinciding cursors
- **WHEN** the user drags X1 onto X2's time, releases it, and presses on the shared line again
- **THEN** X1 is grabbed

### Requirement: Split areas
Each study tab SHALL be divided into one or more **areas** by splits, independently of every other tab. A split SHALL arrange its parts either side by side or stacked, and each part SHALL be an area or another split. An area SHALL hold one or more tiles stacked vertically, and SHALL NOT arrange tiles side by side. A tab with no splits SHALL be a single area spanning the whole tab.

Between neighbouring parts of a split there SHALL be a divider that the user can drag to change their sizes: the part on one side grows by the amount the other shrinks. Sizes SHALL be kept as proportions, so resizing the window keeps each part's share.

A tab SHALL NOT exceed 3 × 3: no horizontal line across the tab SHALL cross more than 3 areas, and no vertical line SHALL cross more than 3 areas.

When an area's last tile is moved out of it or closed, the area SHALL be removed and the neighbouring parts of its split SHALL take its space. A split left with one part SHALL be replaced by that part.

A tab's **bottom-right area** is the area at its bottom-right corner. New tiles that do not come from a drag SHALL be placed at the end of the bottom-right area of their study's tab. When the tab has no tiles, a new tile SHALL start a single area.

#### Scenario: One area to start
- **WHEN** the user opens a project with no saved layout and runs a study
- **THEN** its tiles are shown in its tab, in a single area spanning the tab

#### Scenario: Resize a split
- **WHEN** two areas are side by side and the user drags the divider between them to the right
- **THEN** the left area widens and the right area narrows by the same amount, and each keeps its tiles

#### Scenario: Proportions kept on window resize
- **WHEN** two areas are side by side with the left at a third of the width, and the browser window is made wider
- **THEN** the left area still takes a third of the tab's width

#### Scenario: Empty area removed
- **WHEN** three areas are side by side and the user closes the only tile in the middle area
- **THEN** the middle area is removed and the left and right areas share the tab's width

#### Scenario: Split collapses to its remaining part
- **WHEN** a tab has a top row split into areas `L` and `R` above a spanning bottom area `B`, and the last tile in `R` is moved into `B`
- **THEN** the workspace shows `L` above `B`, each spanning the full width

#### Scenario: New tiles go to the bottom-right area
- **WHEN** study `s`'s tab has a top row split into areas `L` and `R` above a spanning bottom area `B`, and the user adds a tile to `s`'s tab
- **THEN** the tile is added at the end of `B`'s stack

#### Scenario: Bottom-right of columns
- **WHEN** a tab has two areas side by side, the right one split into a top and a bottom area, and the user adds a tile to that tab
- **THEN** the tile is added at the end of the right column's bottom area

### Requirement: Dragging a tile
The user SHALL be able to move a tile by dragging it, starting on the drag grip at the top of its side bar or on any part of the side bar that is not a control. Pressing a side bar control SHALL activate that control and SHALL NOT start a drag.

A tile SHALL be dragged only within its tab: the places offered SHALL all be in that tab, and no tab strip, other tab or other pane SHALL accept it. A tile drag SHALL NOT offer the pane places of a tab drag (see "Moving tabs between panes"). While a tile is dragged, the tab SHALL highlight the place where it would be dropped under the pointer, and the tile being dragged SHALL be shown as moving. The places offered SHALL be:

- **the left or right edge of the tab:** the tile goes into a new area along that edge, spanning the tab's full height;
- **the top or bottom edge of the tab:** the tile goes into a new area along that edge, spanning the tab's full width. This SHALL be offered only while the tab has areas side by side, so that the new area spans more than one of them;
- **the left or right edge of an area:** that area is split in two side by side, and the tile goes into a new area on that side of it;
- **inside an area:** the area's tiles make room at the insertion point, above its first tile, between two tiles, or below its last tile, and the tile goes there.

The top and bottom edges of an area SHALL NOT be offered: a new area directly above or below an area of the same width would do the same as inserting into that area's stack. A place SHALL NOT be offered when dropping there would exceed 3 × 3 (see "Split areas") or would leave the layout as it was. When two places would give the same layout, only one of them SHALL be offered.

Dropping SHALL move the tile to the highlighted place. A new area made by a drop SHALL take an equal share of the split it joins. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the layout unchanged. A moved tile SHALL keep its study, probe, x-group, cursors, time range and result. The layout SHALL be saved after a drop, as for any other layout change.

#### Scenario: Drag from the grip
- **WHEN** the user presses the grip of a tile and moves the pointer over its tab
- **THEN** the tile is shown as moving and the place under the pointer is highlighted

#### Scenario: Drag from blank side bar space
- **WHEN** the user presses an empty part of a tile's side bar, below its controls, and moves the pointer
- **THEN** a drag starts as it would from the grip

#### Scenario: Control press is not a drag
- **WHEN** the user presses the Fit button in a tile's side bar and releases it
- **THEN** the tile is fitted and no drag starts

#### Scenario: Split a single area
- **WHEN** a tab is a single area holding tiles `a`, `b` and `c`, and the user drags `c` to the right edge of the tab
- **THEN** the tab has two areas side by side, the left holding `a` and `b` and the right holding `c`

#### Scenario: Add a third column
- **WHEN** two areas are side by side, holding `a` and `b` on the left and `c` on the right, and the user drags `b` to the right edge of the tab
- **THEN** the tab has three areas side by side, holding `a`, `c` and `b`

#### Scenario: Spanning bottom row
- **WHEN** two areas are side by side, holding `a` and `b` on the left and `c` on the right, and the user drags `b` to the bottom edge of the tab
- **THEN** the tab has `a` and `c` side by side in a top row, and `b` in an area spanning the full width below them

#### Scenario: Split one area
- **WHEN** a tab has `a` and `c` side by side in a top row and an area spanning the full width below them holding `b` and `d`, and the user drags `d` to the right edge of the bottom area
- **THEN** the bottom row is split into an area holding `b` and an area holding `d`, side by side, below `a` and `c`

#### Scenario: Area top and bottom edges not offered
- **WHEN** two areas are side by side and the user drags a tile over the top or bottom edge of either area, away from the tab's own edges
- **THEN** no new area is offered there, and the place highlighted is an insertion point in that area's stack

#### Scenario: Insert between tiles
- **WHEN** an area holds tiles `a` and `b`, another area holds `c`, and the user drags `c` over the boundary between `a` and `b`
- **THEN** `a` and `b` make room between them, and dropping places `c` between `a` and `b`

#### Scenario: Insert above the first tile
- **WHEN** the user drags a tile over the top of an area's first tile
- **THEN** the area makes room above that tile, and dropping places the dragged tile first in the area

#### Scenario: Cap not exceeded
- **WHEN** three areas are side by side, each holding two tiles, and the user drags a tile
- **THEN** no place is offered on the left or right edge of the tab or of any area

#### Scenario: Reorder columns at the cap
- **WHEN** three areas are side by side holding `a`, `b` and `c`, each the only tile in its area, and the user drags `b` to the right edge of the tab
- **THEN** the place is offered, since the layout stays 3 × 3, and dropping gives three areas holding `a`, `c` and `b`

#### Scenario: No-op places not offered
- **WHEN** a tab is a single area and the user drags one of its tiles
- **THEN** the top and bottom edges of the tab and of the area are not offered, and the left and right edges are

#### Scenario: Cancel a drag
- **WHEN** the user is dragging a tile and presses Escape
- **THEN** the drag ends, no place is highlighted, and the layout is unchanged

#### Scenario: No drop outside the tab
- **WHEN** the user drags a tile over its pane's tab strip
- **THEN** no place is highlighted there, and releasing the pointer leaves the layout unchanged

#### Scenario: Moved tile keeps its state
- **WHEN** a waveform tile in x-group `X1`, zoomed to 0.2 ms–0.3 ms with X cursors shown, is dragged into another area
- **THEN** it is still in `X1`, still shows 0.2 ms–0.3 ms with its X cursors, and still plots its latest run

#### Scenario: No drop in another pane
- **WHEN** two panes are side by side and the user drags a tile from the left pane over the right pane
- **THEN** no place is highlighted in the right pane, and releasing the pointer there leaves the layout unchanged

### Requirement: Windowed waveform data for several probes
The server SHALL provide `POST /api/runs/<run_id>/waveforms` with a JSON body `{"traces", "t0", "t1", "width"}`:
- `traces` is a list of 1 to 16 objects `{"probe", "kind"}`, each naming a probed net of that run, or for a current a current probe entry of that run, with `kind` `voltage` or `current` (default `voltage`).
- `t0` and `t1` are the time window in seconds, each defaulting to the run's first or last time.
- `width` is the plot width in pixels, an integer from 1 to 10000, required.

It SHALL return `{"run_id", "t0", "t1", "decimated", "points", "time", "traces"}`, where `points` is the number of samples of the run inside the window, `time` is an array in increasing time order, and `traces` lists, for each requested trace in order, `{"probe", "kind", "values"}`, with `values` the same length as `time`: the trace's value at each of those times, in volts for a voltage and amperes for a current. Every returned time SHALL be a time at which the run recorded a sample, so every value is a recorded sample, at full precision. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside the window, with `decimated` false. Otherwise the server SHALL divide the window into `width` equal columns and, for each column that holds samples and for each trace, include the column's samples where that trace is smallest and largest, with `decimated` true; the response SHALL hold at most `2 × width` samples per trace inside the window. In both cases the response SHALL also include the last sample before `t0` and the first sample after `t1`, when they exist. An unknown or discarded run id, or a trace whose `probe` the run did not record as that `kind`, SHALL be answered with a "not found" error that names the probe. A `kind` other than `voltage` or `current`, an empty `traces` list or one with more than 16 entries, a missing or out-of-range `width`, or `t0` not less than `t1` SHALL be rejected with an error.

#### Scenario: Several probes share one time array
- **WHEN** a run probed `/in` and current `L1`, and a request asks for both with `width` 500 over a window holding 300 samples
- **THEN** the response has `decimated` false, one `time` array with all 300 samples plus the nearest sample outside each edge, and `/in` and `L1` values for each of those times

#### Scenario: Extremes of every trace kept
- **WHEN** a run has 100000 samples in the window, `/in` has a one-sample spike at one time and `/out` a one-sample dip at another, and a request asks for both with `width` 500
- **THEN** the response has `decimated` true, includes both the spike's and the dip's times with their values, and holds at most 2002 samples

#### Scenario: Unknown probe in the list
- **WHEN** a request asks for `/in` and a probe `/nope` that the run did not record
- **THEN** the server answers "not found", names `/nope`, and returns no data

#### Scenario: Invalid list
- **WHEN** a request has an empty `traces` list, or 17 traces
- **THEN** the server rejects it with an error and returns no data

### Requirement: Chart traces
A waveform tile SHALL hold one or more traces in order, all probes of its study, each probe and kind at most once. Each trace SHALL be drawn in its own colour, taken in trace order from a palette for the UI's theme whose colours are distinct from one another and from the plot's background, grid and cursors.

The tile's plot label SHALL show a chip for each trace, in trace order, stacked one per row and right-aligned over the top-right corner of the plot, holding the trace's probe in its colour, a show/hide toggle and a remove button, with a thin, dim separator between the probe and the buttons. Exactly one trace SHALL be **selected**, shown by its chip's selected style; a tile starts with its first trace selected. Clicking a chip outside its buttons SHALL select that trace. The selected trace SHALL set which value axis the Y cursors, Shift+wheel zoom and the crosshair's horizontal line use (see "Y cursors", "Plot navigation" and "Hover crosshair").

The show/hide toggle SHALL hide or show its trace. A hidden trace SHALL draw no line, SHALL be left out of fitting, the readout and export, and its chip SHALL be shown dimmed. A value axis whose traces are all hidden SHALL be hidden. A hidden trace SHALL stay selectable, and hiding the selected trace SHALL keep it selected.

The remove button SHALL remove its trace from the tile. When the selected trace is removed, the next trace SHALL be selected, or the previous one when it was last. Removing a tile's last trace SHALL close the tile.

The side bar's **Traces** button SHALL open the tile's traces menu: a checklist of the study's probes that the tile can hold. At its top, a filter field SHALL take focus when the menu opens; typing SHALL narrow the list to probes whose names, as their chips would show them, contain the typed text, ignoring case. The down arrow SHALL move from the filter field into the list, and Enter in the filter field SHALL toggle the first entry listed. The list SHALL show the tile's traces first, checked, in trace order; then a separator; then the study's other probes, unchecked, voltage probes first and then current probes, each kind in the study's order. Entries SHALL be named as their chips would be. In an AC tile the list SHALL hold only probes of the kind its traces already have (see "AC waveform tiles").

Checking an entry SHALL add its probe as a shown trace at the end of the tile's traces, without changing the selection. Unchecking an entry SHALL remove that trace as its chip's remove button does, except that the entry of a tile's only trace SHALL be shown checked and disabled, so the menu never empties the tile. The menu SHALL stay open after an entry is toggled, and SHALL keep each entry where it was until the menu is reopened or the filter changes, so that toggling an entry does not move the list under the pointer. Escape or a press outside the menu SHALL close it. The traces menu SHALL only change which traces the tile holds: showing and hiding a trace SHALL stay on its chip. While the study is not in the config, Traces SHALL be disabled.

The menu's header SHALL hold, after the filter field, an expand button that turns the menu into the tile's **traces panel**: the same filter field and checklist, docked inside the tile between the side bar and the plot, at a fixed width. While the panel is open the plot SHALL narrow to make room for it; when the tile is too narrow for both the panel and the plot's smallest width, the panel SHALL be drawn over the plot's left part instead. The panel SHALL have a close button in its header, which SHALL close the panel; it SHALL NOT return to a floating menu. While the panel is open, the Traces button SHALL show as on, and activating it SHALL close the panel. Every control in the menu and in the panel SHALL be reachable by keyboard.

#### Scenario: Traces in their own colours
- **WHEN** a tile has traces `/in` and `/out`
- **THEN** `/in` and `/out` are drawn in different colours, and each chip shows its probe in its trace's colour

#### Scenario: First trace selected
- **WHEN** a tile is added for `/in` and the user checks `/out` in its traces menu
- **THEN** `/in` stays selected and `/out` is added after it

#### Scenario: Select a trace
- **WHEN** a tile has traces `/in` and `/out` with `/in` selected and the user clicks the `/out` chip
- **THEN** `/out` is selected and `/in` is not

#### Scenario: Hide a trace
- **WHEN** the user hides `/out` in a tile with traces `/in` and `/out`
- **THEN** `/out` draws no line, its chip is dimmed and shows `visibility_off`, the value axis fits `/in` alone, and the readout has no entries for `/out`

#### Scenario: Axis hidden with its traces
- **WHEN** a tile has traces `/out` and `I(L1)` and the user hides `I(L1)`
- **THEN** the ampere axis is hidden and `/out` is plotted against the volt axis alone

#### Scenario: Remove the selected trace
- **WHEN** a tile has traces `/in`, `/out` and `I(L1)` with `/out` selected and the user removes `/out`
- **THEN** the tile has `/in` and `I(L1)`, and `I(L1)` is selected

#### Scenario: Remove the last trace
- **WHEN** a tile has only the trace `/in` and the user removes it
- **THEN** the tile is closed

#### Scenario: Traces menu lists the tile's traces first
- **WHEN** study `tr` probes `/in`, `/out` and current `L1`, a tile shows `/out`, and the user opens Traces
- **THEN** the menu lists `/out`, checked, then a separator, then `/in` and `I(L1)`, unchecked

#### Scenario: Add a trace from the menu
- **WHEN** the user checks `I(L1)` in that menu
- **THEN** `I(L1)` is added at the end of the tile's traces, plotted against an ampere axis on the right, `/out` stays selected, the menu stays open, and `I(L1)` stays where it was in the list, now checked

#### Scenario: Remove a trace from the menu
- **WHEN** a tile has traces `/in`, `/out` and `I(L1)` with `/out` selected, and the user unchecks `/out` in its traces menu
- **THEN** the tile has `/in` and `I(L1)`, `I(L1)` is selected, and the menu stays open

#### Scenario: Last trace cannot be unchecked
- **WHEN** a tile has only the trace `/in` and the user opens Traces
- **THEN** `/in` is shown checked and disabled, and the tile cannot be emptied from the menu

#### Scenario: Filter the list
- **WHEN** study `tr` probes `/in`, `/out` and `/out2`, and the user opens Traces and types `OUT`
- **THEN** the list shows only `/out` and `/out2`, and pressing Enter toggles `/out`

#### Scenario: Hiding stays on the chip
- **WHEN** a tile has traces `/in` and `/out`, `/out` hidden, and the user opens Traces
- **THEN** both are listed checked, and `/out` stays hidden

#### Scenario: Expand to the traces panel
- **WHEN** the user opens Traces and activates its expand button
- **THEN** the menu closes, the traces panel opens between the side bar and the plot with the same filter and list, and the plot narrows

#### Scenario: Close the traces panel
- **WHEN** the traces panel is open and the user activates its close button
- **THEN** the panel closes, no menu opens, and the plot takes the tile's full width again

#### Scenario: Panel over a narrow plot
- **WHEN** the traces panel is open on a tile too narrow for both the panel and the plot
- **THEN** the panel is drawn over the left part of the plot and the plot keeps its width

#### Scenario: Nothing left to add
- **WHEN** a tile shows every probe of its study and the user opens Traces
- **THEN** every entry is checked and no separator or unchecked entry is shown

### Requirement: Dragging a trace
The user SHALL be able to copy a trace into another waveform tile by dragging its chip, starting anywhere on the chip outside its buttons. A press on a chip that is released without moving SHALL select the trace and SHALL NOT start a drag.

While a trace is dragged, every other waveform tile of the same study that does not already show the trace's probe and kind, and, for an AC tile, whose traces are of the trace's kind, SHALL be highlighted as a place it can be dropped, and the tile under the pointer, if it is one of them, SHALL be highlighted more strongly. Tiles of other studies, values tiles, and tiles that already show the trace SHALL NOT be highlighted and SHALL NOT accept the drop. Dropping on a highlighted tile SHALL add the trace, shown, at the end of that tile's traces, without changing that tile's selection. The tile the drag started from SHALL keep the trace unchanged. Pressing Escape, or releasing anywhere else, SHALL cancel the drag and change nothing. Traces SHALL NOT be dropped onto workspace edges, area edges or gaps between tiles.

#### Scenario: Copy a trace into another chart
- **WHEN** tiles for `tr` traces `/in` and `/out` are shown and the user drags the `/in` chip onto the `/out` tile
- **THEN** the `/out` tile has traces `/out` and `/in`, with `/out` still selected, and the `/in` tile still shows `/in`

#### Scenario: Only matching charts accept the trace
- **WHEN** the user drags the `/in` chip of `tr` while the workspace also has a tile of another study, a values tile, and a `tr` tile that already shows `/in`
- **THEN** none of those three tiles is highlighted, and releasing over any of them changes nothing

#### Scenario: Click selects without dragging
- **WHEN** the user presses the `/out` chip and releases it without moving
- **THEN** `/out` is selected and no trace is copied

#### Scenario: Cancel a trace drag
- **WHEN** the user is dragging a chip and presses Escape
- **THEN** no tile is highlighted and every tile keeps its traces

#### Scenario: AC tile of the other kind refuses the drop
- **WHEN** the user drags the `I(R1)` chip of `ac` study `bode` while another tile of `bode` shows only voltage traces
- **THEN** that tile is not highlighted, and releasing over it changes nothing

### Requirement: Study tabs
The workspace SHALL have one tab for every study in the loaded config, each in the tab strip of one pane (see "Workspace panes"), and each pane SHALL show its active tab's tiles below its strip. Each pane that holds tabs SHALL have exactly one active tab. A tab SHALL show its study's name and type, and not its id, and its study's run status: a `progress_activity` icon, spinning, while it runs, `check_circle` after a successful run and `error` after a failed one, and no icon before the study has run since the page loaded. Tabs SHALL NOT be closable. A study added in the UI SHALL get a tab at the end of the active pane's strip. A study whose type the UI cannot run SHALL have a tab that says the study cannot be run from the UI. When a pane's tabs do not fit its strip's width, the strip SHALL scroll sideways, and activating a tab SHALL scroll it into view in its strip.

Selecting a study in the study list SHALL activate its tab in whichever pane holds it, and activating a tab SHALL select its study in the list, showing it in the config panel. Activating a tab SHALL NOT discard unsaved edits.

Running a single study SHALL activate its tab when the run starts. Running several studies (Run selected or Run all) SHALL activate the tab of the first study run when the batch starts, and SHALL NOT activate other tabs while the batch runs; the user MAY activate tabs during the batch.

Switching tabs, in any pane, SHALL keep each tab's tiles, x-groups, time ranges, value-axis zoom, shown cursors and their positions, and selected traces, so that returning to a tab shows it as it was left. A tab that is not active in its pane SHALL NOT draw or fetch its plots until it is shown.

#### Scenario: One tab per study
- **WHEN** the user opens a project whose config has studies `Bias` (`op`), `Step` (`tran`), `Bode` (`ac`) and `Hiss` (`noise`)
- **THEN** the tab strip shows `Bias · op`, `Step · tran`, `Bode · ac` and `Hiss · noise`, only the `Hiss` tab says it cannot be run from the UI, and no tab can be closed

#### Scenario: Status on the tab
- **WHEN** study `Step` is running while `Bias`'s tab is active
- **THEN** `Step`'s tab shows a spinning `progress_activity` icon, and `check_circle` once the run succeeds

#### Scenario: List selects the tab
- **WHEN** `Bias`'s tab is active and the user selects `Step` in the study list
- **THEN** `Step`'s tab becomes active and the config panel shows `Step`

#### Scenario: Tab selects the study
- **WHEN** `Bias` is selected in the list and the user activates `Step`'s tab
- **THEN** `Step` is selected in the list and the config panel shows it

#### Scenario: Run brings the tab forward
- **WHEN** `Bias`'s tab is active and the user runs `Step` from the study list
- **THEN** `Step`'s tab becomes active as the run starts, and its tiles show the run

#### Scenario: Batch activates the first tab only
- **WHEN** the user runs all studies, `Bias` first and then `Step`
- **THEN** `Bias`'s tab becomes active when the batch starts, and the active tab does not change when `Step` starts running

#### Scenario: New study adds a tab
- **WHEN** the user adds a `tran` study named `Load`
- **THEN** a tab `Load · tran` is added at the end of the active pane's strip, empty

#### Scenario: State kept across tabs
- **WHEN** `Step`'s tab has a group zoomed to 0.2 ms–0.3 ms with X cursors shown and a value axis zoomed, and the user activates `Bias`'s tab and then `Step`'s again
- **THEN** `Step`'s tab shows 0.2 ms–0.3 ms with the X cursors where they were and the value axis still zoomed

### Requirement: Reordering tabs
The user SHALL be able to reorder tabs by dragging a tab along its pane's strip, and to move it to another pane (see "Moving tabs between panes"). A drag SHALL start once the pointer has moved a few pixels with the button held on a tab; a press released without moving SHALL activate the tab. While a tab is dragged, the strip SHALL show where it would be inserted, and releasing SHALL move it there. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the order unchanged. The tab order SHALL be independent of the study list: reordering tabs SHALL NOT reorder the study list or the config, and reordering studies SHALL NOT reorder tabs. Each pane's tab order SHALL be saved with the layout and SHALL NOT mark the config as having unsaved changes.

#### Scenario: Reorder by dragging
- **WHEN** the tabs are `a`, `b`, `c` and the user drags `c` to between `a` and `b`
- **THEN** the tabs are `a`, `c`, `b`, and the study list and the config keep their order

#### Scenario: Press without moving activates
- **WHEN** the user presses tab `b` and releases without moving
- **THEN** `b` becomes active and the order is unchanged

#### Scenario: Cancel a tab drag
- **WHEN** the user is dragging a tab and presses Escape
- **THEN** the drag ends and the tab order is unchanged

### Requirement: Workspace panes
The workspace SHALL be split into one or more panes, side by side or stacked, each holding a tab strip and, below it, its active tab's tiles. Every study's tab SHALL be in exactly one pane. A line across or down the workspace SHALL cross at most 3 panes (3 × 3). The user SHALL be able to drag the divider between neighbouring panes to resize them, and panes SHALL keep their proportions when the window is resized. A pane SHALL disappear when its last tab is moved out of it, unless it is the only pane, and the panes left SHALL take its space.

Exactly one pane SHALL be active: the pane last pressed, or the pane holding the tab last activated. The active pane's strip SHALL show an accent line; the other panes' strips SHALL NOT. The study selected in the study list SHALL be the active pane's active tab:
- activating a tab, or pressing anywhere in a pane, SHALL make that pane active and select its active tab's study in the list. A press that activates a pane SHALL still act on the control or chart it was on;
- selecting a study in the list, or running it, SHALL activate its tab in whichever pane holds it and make that pane active.

A study added in the UI SHALL get its tab at the end of the active pane's strip. A tab moved to another pane SHALL keep its tiles, x-groups, time ranges, value-axis zoom, shown cursors and their positions, and selected traces.

#### Scenario: Two panes side by side
- **WHEN** the workspace has panes holding `Bias` and `Step` side by side
- **THEN** both tabs' tiles are shown at once, each below its own strip

#### Scenario: Resize panes
- **WHEN** the user drags the divider between two panes
- **THEN** one pane grows and the other shrinks by the same amount, and their proportions are kept when the window is resized

#### Scenario: Press activates the pane
- **WHEN** the left pane's active tab is `Bias`, the right pane's is `Step`, the left pane is active, and the user presses a chart in the right pane
- **THEN** the right pane shows the accent line, `Step` is selected in the list, and the press acts on the chart as it would otherwise

#### Scenario: List activates the tab in its pane
- **WHEN** `Load`'s tab is in the right pane behind `Step`, the left pane is active, and the user selects `Load` in the study list
- **THEN** `Load`'s tab becomes active in the right pane, the right pane becomes active, and the left pane's tabs are unchanged

#### Scenario: Run activates the tab in its pane
- **WHEN** `Step`'s tab is in the right pane, the left pane is active, and the user runs `Step`
- **THEN** `Step`'s tab becomes active in the right pane as the run starts, and the right pane becomes active

#### Scenario: New study goes to the active pane
- **WHEN** the right pane is active and the user adds a `tran` study named `Load`
- **THEN** a tab `Load · tran` is added at the end of the right pane's strip, empty

#### Scenario: Last tab moved out
- **WHEN** a pane holds only `Bias`'s tab and the user moves that tab into another pane
- **THEN** the emptied pane disappears and the remaining panes take its space

#### Scenario: Moved tab keeps its state
- **WHEN** `Step`'s tab has a group zoomed to 0.2 ms–0.3 ms with X cursors shown and a value axis zoomed, and the user moves the tab to another pane
- **THEN** in its new pane `Step`'s tab shows 0.2 ms–0.3 ms with the X cursors where they were and the value axis still zoomed

### Requirement: Moving tabs between panes
The user SHALL be able to move a tab by dragging it, as for reordering tabs (see "Reordering tabs"). While a tab is dragged, the workspace SHALL highlight the place where it would be dropped under the pointer. The places offered SHALL be:

- **a pane's strip:** the strip shows where the tab would be inserted among its tabs, and the tab goes there;
- **a pane's body:** the whole pane is highlighted, and the tab goes to the end of its strip;
- **the left, right, top or bottom edge of a pane's body:** the half of the pane on that side is highlighted, and the pane is split in two, with the tab in a new pane on that side;
- **the left, right, top or bottom edge of the workspace:** the tab goes into a new pane along that whole edge.

A tab drag SHALL NOT offer places inside a tab's areas, and a tile drag SHALL NOT offer pane places (see "Dragging a tile"). A place SHALL NOT be offered when dropping there would exceed 3 × 3 panes or would leave the panes as they were; in particular, a pane's only tab SHALL NOT be offered its own pane's body or edges. When two places would give the same panes, only one of them SHALL be offered.

Dropping SHALL move the tab to the highlighted place, make it the active tab of its pane, and make that pane active. The pane it left SHALL activate a neighbouring tab, or disappear when it is left empty (see "Workspace panes"). A new pane made by a drop SHALL take an equal share of the split it joins. Pressing Escape, or releasing the pointer where no place is highlighted, SHALL cancel the drag and leave the panes unchanged. Moving a tab SHALL be saved with the layout and SHALL NOT mark the config as having unsaved changes.

#### Scenario: Drop on another strip
- **WHEN** the left pane holds `a` and `b`, the right pane holds `c` and `d`, and the user drags `b` to between `c` and `d`
- **THEN** the left pane holds `a`, the right pane holds `c`, `b`, `d` with `b` active, and the right pane is active

#### Scenario: Drop on a pane body
- **WHEN** the user drags `b` from the left pane over the middle of the right pane's body
- **THEN** the whole right pane is highlighted, and dropping puts `b` at the end of the right pane's strip

#### Scenario: Split a pane by its edge
- **WHEN** one pane holds `a`, `b` and `c`, and the user drags `c` to the right edge of the pane's body
- **THEN** the right half of the pane is highlighted, and dropping gives two panes side by side, the left holding `a` and `b` and the right holding `c`

#### Scenario: Split below
- **WHEN** two panes are side by side, the left holding `a` and `b`, and the user drags `b` to the bottom edge of the left pane's body
- **THEN** dropping stacks `a`'s pane above `b`'s in the left column, and the right pane keeps the full height

#### Scenario: Workspace edge spans the panes
- **WHEN** two panes are side by side, each holding two tabs, and the user drags a tab to the bottom edge of the workspace
- **THEN** dropping puts the tab in a new pane spanning the full width below both panes

#### Scenario: Only tab not offered its own pane
- **WHEN** a pane holds only tab `a` and the user drags `a`
- **THEN** that pane's body and edges are not highlighted, and every other pane's strip, body and edges are offered

#### Scenario: Pane cap not exceeded
- **WHEN** three panes are side by side and the user drags a tab
- **THEN** no place is offered on the left or right edge of the workspace or of any pane

#### Scenario: Tab drag offers no area places
- **WHEN** the user drags a tab over a tab body with two areas
- **THEN** only the pane's whole body or its edges are highlighted, and no area edge or insertion point in a tile stack is offered

#### Scenario: Cancel a move
- **WHEN** the user is dragging a tab over another pane and presses Escape
- **THEN** the drag ends, nothing is highlighted, and the panes and their tabs are unchanged

### Requirement: Splitting a pane from its strip
Each pane's strip SHALL end with a split menu, an icon-only control with a tooltip and an accessible name, offering **Split right** and **Split down**. **Split right** SHALL move the pane's active tab into a new pane to the right of it, and **Split down** into a new pane below it; the moved tab SHALL be active in the new pane and the new pane SHALL become active, as for a drop (see "Moving tabs between panes"). An item SHALL be disabled while the pane holds fewer than two tabs, or when that split would exceed 3 × 3 panes, and the menu SHALL be disabled while both items are. The menu SHALL be reachable and usable by keyboard.

#### Scenario: Split right from the menu
- **WHEN** one pane holds `a` and `b` with `b` active, and the user chooses **Split right**
- **THEN** there are two panes side by side, the left holding `a` and the right holding `b`, and the right pane is active

#### Scenario: Split down from the menu
- **WHEN** a pane holds `a` and `b` with `a` active, and the user chooses **Split down**
- **THEN** `b`'s pane is above a new pane holding `a`, which is active

#### Scenario: Single tab cannot split
- **WHEN** a pane holds only one tab
- **THEN** its split menu is disabled

#### Scenario: Split at the cap
- **WHEN** three panes are side by side and one of them holds two tabs
- **THEN** that pane's **Split right** is disabled and its **Split down** is enabled

### Requirement: AC analysis editing
For a study of type `ac`, the config panel's **Analysis** section SHALL show, below its Type select (see "Changing a study's analysis type"), a choice of `variation` (**Decade** `dec`, **Octave** `oct`, **Linear** `lin`) and inputs for `points`, `fstart` and `fstop`. `fstart` and `fstop` SHALL accept any text, including SPICE values such as `1Meg`. `points` SHALL accept any text and SHALL be saved as a JSON integer when the text is a whole number, and as the text entered otherwise, so that validation rejects it with its message. The `points` input SHALL be labelled "points/dec" for `dec`, "points/oct" for `oct` and "points" for `lin`. A value the user did not edit SHALL be saved exactly as loaded. Clearing `points`, `fstart` or `fstop` SHALL leave the key absent, so the save is rejected by validation with its message. Fields of `analysis` that the UI does not edit SHALL be preserved on save. These AC fields SHALL NOT be shown for other study types.

#### Scenario: Edit the sweep
- **WHEN** the user sets an `ac` study's variation to Octave, `points` to `12`, `fstart` to `100` and `fstop` to `10Meg` and saves
- **THEN** the study's `analysis` in the file is `{"variation": "oct", "points": 12, "fstart": "100", "fstop": "10Meg"}`, and `spiceanalyst run` accepts the config

#### Scenario: Points label follows the variation
- **WHEN** an `ac` study's variation is changed from Decade to Linear
- **THEN** the `points` input's label changes from "points/dec" to "points"

#### Scenario: Invalid points rejected on save
- **WHEN** the user enters `2.5` for `points` and saves
- **THEN** the save is rejected with the `analysis.points` message and the file is unchanged

#### Scenario: Untouched numbers stay numbers
- **WHEN** a loaded `ac` study has `"fstart": 10` and the user edits only `fstop`
- **THEN** the saved `analysis` still has `fstart` as the number `10`

#### Scenario: No AC analysis for other types
- **WHEN** an `op` or `tran` study is selected
- **THEN** no variation, `points`, `fstart` or `fstop` input is shown

### Requirement: AC values on parts and sources
**Parts.** A part entry's `ac` setting line SHALL hold a magnitude input and, after it, a phase input marked `∠`, with the accessible name "AC phase" and the tooltip "AC phase in degrees". The phase input SHALL be enabled only while the magnitude has a value. With a phase, the entry's `ac` SHALL be saved as `{"mag": <AC text>, "phase": <phase text>}`; with no phase, as the AC text alone, as before. A loaded `ac` object SHALL show its `mag` in the magnitude input and its `phase` in the phase input. Clearing the magnitude SHALL clear the phase too and leave the `ac` line empty, so that `ac` is omitted from the saved entry; removing the line SHALL remove the `ac` key. A loaded `ac` that is a string SHALL be saved unchanged while the user does not edit it. A part's `ac` loaded in a form the UI cannot show SHALL be shown in its line as a read-only badge, highlighted as a warning, and preserved on save.

**Harness sources.** Each source SHALL show an AC input and a phase input in the source table's AC and ∠ columns, after its DC input. They SHALL follow the same rules as a part's AC magnitude and phase inputs, saving the key `AC` (an existing key spelling preserved), except that clearing the AC input SHALL remove the key, phase included. An AC value the user did not edit SHALL be saved exactly as loaded, so a JSON number stays a number. An `AC` loaded in a form the UI cannot show (for example an object with other keys) SHALL be shown as a read-only badge across the AC and ∠ cells, highlighted as a warning, and preserved on save.

The UI SHALL NOT validate AC or phase values. The inputs SHALL be shown for studies of every type that the UI edits.

#### Scenario: AC with phase on a part
- **WHEN** the user adds the setting `ac` to an entry for `V1`, enters magnitude `1` and phase `90`, and saves
- **THEN** the study's `parameters` in the file contains `{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}`

#### Scenario: Clearing the phase
- **WHEN** a part entry has `"ac": {"mag": "1", "phase": "90"}` and the user clears the phase and saves
- **THEN** the saved entry has `"ac": "1"`

#### Scenario: AC on a harness source
- **WHEN** the user enters AC `1` on source `in` of an `ac` study and leaves the phase empty, and saves
- **THEN** the saved source has `"AC": "1"` and no phase

#### Scenario: Numeric AC untouched
- **WHEN** a loaded source has `"AC": 1` and the user edits only its name
- **THEN** the saved source still has `"AC": 1` as a number

#### Scenario: Phase disabled without a magnitude
- **WHEN** a source's AC input is empty
- **THEN** its phase input is disabled

### Requirement: AC run resource
When the UI runs an `ac` study, the server SHALL keep the run's data and give it a new run id, as for a `tran` run (see "Tran run resource"). The run request SHALL return `{"id", "name", "status": "ok", "type": "ac", "run_id", "f0", "f1", "points", "variation", "probes"}`, where `f0` and `f1` are the first and last simulated frequencies in hertz, `points` is the number of frequencies, `variation` is the study's sweep variation, and `probes` is `{"voltage": {...}, "current": {...}}` mapping each probe to `{"min", "max"}`, the smallest and largest magnitude |A| of its response in volts or amperes. With the run, the server SHALL keep each probe's real and imaginary parts and its magnitude and phase at every frequency. The phase SHALL be unwrapped over the whole sweep, in degrees: the first frequency's phase SHALL lie in (−180°, 180°], and each later phase SHALL differ from the one before it by no more than 180°. A failed `ac` run SHALL return `{"id", "name", "status": "error", "error"}` and keep no data. Only the latest run of each study SHALL be kept, as for `tran` runs. A UI run SHALL write no CSV files.

#### Scenario: AC run returns a summary
- **WHEN** the UI runs the `rc_lowpass` `ac` study with probe `/out` and a sweep from 10 Hz to 1 MHz
- **THEN** the response has status `ok`, `type` `ac`, a `run_id`, `f0` 10, `f1` 1000000, a positive `points`, `variation` `dec`, and `min` and `max` for `/out` under `probes.voltage`

#### Scenario: Phase unwrapped past −180°
- **WHEN** an `ac` run's probe is the output of three cascaded RC low-pass stages, whose phase falls through −180° towards −270°
- **THEN** the phase returned for it keeps falling past −180°, with no jump of 360°

#### Scenario: Re-run discards the previous run
- **WHEN** an `ac` study has run with id `A` and runs again, getting id `B`
- **THEN** requests for `B` succeed and requests for `A` are answered "not found"

### Requirement: Windowed AC data
For an AC run, `POST /api/runs/<run_id>/waveforms` SHALL take a JSON body `{"traces", "f0", "f1", "width", "scale"}`:
- `traces` is as for a `tran` run (see "Windowed waveform data for several probes").
- `f0` and `f1` are the frequency window in hertz, each defaulting to the run's first or last frequency.
- `width` is the plot width in pixels, an integer from 1 to 10000, required.
- `scale` is `log` or `lin`, default `log`.

It SHALL return `{"run_id", "f0", "f1", "scale", "decimated", "points", "frequency", "traces"}`, where `points` is the number of the run's frequencies inside the window, `frequency` is an array in increasing order, and `traces` lists, for each requested trace in order, `{"probe", "kind", "magnitude", "phase"}`. `magnitude` is |A| in volts or amperes, and `phase` the unwrapped phase in degrees, at each of those frequencies. Every returned frequency SHALL be one at which the run recorded a sample, and values SHALL be at full precision. When the window holds at most `2 × width` samples, the response SHALL contain every sample inside it, with `decimated` false. Otherwise the server SHALL divide the window into `width` columns of equal width on the requested scale (equal ratios of frequency for `log`), and include, for each column that holds samples and for each trace, the samples where its magnitude and where its phase are smallest and largest, with `decimated` true. In both cases the response SHALL also include the last sample below `f0` and the first above `f1`, when they exist.

The request SHALL be rejected with an error when it gives `t0` or `t1`, when `scale` is neither `log` nor `lin`, when `scale` is `log` and `f0` is not greater than zero, or when `f0` is not less than `f1`, and for the same list and width errors as a `tran` run. A `tran` run's request that gives `f0`, `f1` or `scale` SHALL be rejected with an error. `GET /api/runs/<run_id>/waveform` for an AC run SHALL be rejected with an error that names `POST /api/runs/<run_id>/waveforms`.

#### Scenario: Short window at full resolution
- **WHEN** an AC run has 101 frequencies and a request asks for `/out` with `width` 500 over the whole sweep
- **THEN** the response has `decimated` false, all 101 frequencies, and `/out`'s magnitude and phase at each

#### Scenario: Log columns keep a narrow resonance
- **WHEN** an AC run of a high-Q resonator has 100000 points per decade from 1 Hz to 1 MHz, and a request asks for its output with `width` 300 and `scale` `log`
- **THEN** the response has `decimated` true and includes the frequency of the magnitude's peak with its value

#### Scenario: Time window refused
- **WHEN** a request to an AC run gives `t0` and `t1`
- **THEN** the server rejects it with an error and returns no data

#### Scenario: Log window from zero refused
- **WHEN** a request to an AC run has `scale` `log` and `f0` 0
- **THEN** the server rejects it with an error and returns no data

### Requirement: AC cursor values
For an AC run, `POST /api/runs/<run_id>/measure` SHALL take a JSON body `{"probe", "kind", "frequencies", "scale"}`, where `frequencies` is a list of frequencies in hertz (it may be empty) and `scale` is `log` or `lin` (default `log`). It SHALL return `{"run_id", "probe", "kind", "values"}`, where `values` lists, for each requested frequency in order, `{"f", "magnitude", "phase"}`: the probe's magnitude |A| and unwrapped phase in degrees at `f`, interpolated linearly in log10(f) for `log` and in f for `lin` between the run's two samples around `f`, or null for both when `f` is outside the run's range. A request with a non-null `gate`, `times` or an `options` key SHALL be rejected with an error that names it. Unknown runs and probes SHALL be answered as for a `tran` run. A request SHALL write no file.

#### Scenario: Value between two samples
- **WHEN** an AC run has samples at 1 kHz and 10 kHz only, with magnitudes 1 and 0.1, and a request asks for 3.1623 kHz with `scale` `log`
- **THEN** the returned magnitude is about 0.55, halfway in log10(f) between the two samples

#### Scenario: Outside the sweep
- **WHEN** a request asks for 5 MHz on a run that ends at 1 MHz
- **THEN** that entry's magnitude and phase are null

#### Scenario: Gate refused
- **WHEN** a request to an AC run has a `gate`
- **THEN** the server rejects it with an error that names `gate`

### Requirement: AC waveform tiles
An AC tile (a waveform tile of an `ac` study) SHALL behave as described in "Waveform tile", "Chart traces", "Dragging a trace", "X-groups", "Plot navigation", "Hover crosshair", "X cursors", "Y cursors", "Cursor lines", "Tile side bar and layout" and "Waveform export", with frequency in hertz in place of time, except as stated here. Where this requirement and one of those differ, this requirement governs AC tiles.

**Axes.** The tile SHALL plot each visible trace's magnitude against a value axis on the left and its phase against a value axis on the right, in the units chosen in "AC tile settings", over a frequency axis that is logarithmic or linear. A logarithmic frequency axis SHALL place its ticks and grid lines at round values, whatever range it shows: at each decade and at 2 to 9 times it, or, when that gives fewer than 4 within the range, at a finer step of the same kind (for example every 0.5, 0.2 or 0.1 times the decade). Tick labels SHALL be at decades (for example `10Hz`, `100Hz`, `1kHz`) while the range spans more than about a decade, at 1, 2 and 5 times the decade while it spans less, and at every tick (every other one past 6) at a finer step, so that a zoomed axis always shows labels. A magnitude of zero SHALL draw a gap in dB and dBm.

**Traces.** All traces of an AC tile SHALL be of one kind, voltage or current: the kind of its first trace. Each trace SHALL draw its magnitude as a solid line and its phase as a dashed line, both in the trace's colour. Besides its show/hide toggle, each chip SHALL have a magnitude toggle, labelled `|V|` for a voltage or `|I|` for a current, and a phase toggle, labelled `∠`, that show or hide that part of the trace. A toggle whose part is hidden SHALL be dimmed and SHALL NOT be struck through, since a struck-through chip name means the probe is not in the latest run. These two toggles are labelled controls, not icons, so "Material Symbols icons for icon-only controls" does not apply to them; the `∠` SHALL be drawn to the height of the chip's `close` icon. A part that is hidden SHALL be left out of fitting and of the readout. While every visible trace hides its magnitude, the magnitude axis SHALL be hidden, and likewise for phase. Running an `ac` study SHALL add tiles as for a `tran` study, each starting with its magnitude and its phase shown.

**Navigation.** On a logarithmic axis, wheel zoom SHALL keep the frequency under the pointer at the same position and change the shown frequency ratio. Dragging SHALL pan by a constant frequency ratio. Box zoom and fit SHALL work as for time. Fit SHALL show the run's whole sweep.

**Crosshair.** The position field SHALL show the frequency under the pointer and the selected trace's magnitude and phase there (for example `1kHz, -3.01dBV, -45°`). The horizontal line SHALL follow the selected trace's magnitude, or its phase while its magnitude is hidden.

**Y cursors.** Y1 and Y2 SHALL be measured on the magnitude axis while the selected trace shows its magnitude, and on the phase axis otherwise. They SHALL move to the other axis when that changes, as they do when the selected trace changes unit.

**X cursors and readout.** When first shown, X1 and X2 SHALL be placed at one third and two thirds of the visible frequency range as the axis draws it (on a logarithmic axis, by ratio). While X1 and X2 are shown, the readout's first line SHALL show X1 and X2, the ratio X2/X1, and on a logarithmic axis its size in decades or on a linear axis ΔX. Its second line, labelled with the selected trace, SHALL show that trace's magnitude and phase at X1 and at X2, in the tile's units, refined on release from the server (see "AC cursor values"), followed by Y1, Y2 and ΔY while the Y cursors are shown. While only the Y cursors are shown, the readout SHALL be that trace's line with Y1, Y2 and ΔY alone. An AC tile SHALL NOT show gate measurements.

**Units.** Values SHALL be written by the rule of "Unit display": frequencies with SI prefixes and `Hz`, magnitudes as `V`/`A` with SI prefixes in |A|, and as `dBV`, `dBA` or `dBm` without an SI prefix, and phase as `°` or `rad`.

#### Scenario: Bode plot of a low-pass
- **WHEN** the `rc_lowpass` `ac` study runs and its tab had no tile
- **THEN** a tile for `/out` plots its magnitude against a dBV axis on the left and its phase against a degree axis on the right, over a logarithmic frequency axis from 10 Hz to 1 MHz with decade ticks

#### Scenario: Crosshair at the corner
- **WHEN** the pointer rests at 1 kHz on that tile
- **THEN** the position field shows `1kHz`, a magnitude of about `-3.01dBV` and a phase of about `-45°`

#### Scenario: Hide the phase of a trace
- **WHEN** the user turns off the phase toggle on the `/out` chip of a tile whose only trace is `/out`
- **THEN** `/out`'s phase line and the phase axis are hidden, and its magnitude is still drawn

#### Scenario: One kind per AC tile
- **WHEN** an AC tile has voltage trace `/out` and its study also probes current `R1`
- **THEN** the tile's Add trace menu does not list `I(R1)`

#### Scenario: Zoom around a frequency
- **WHEN** the pointer is at 1 kHz on a logarithmic axis showing 10 Hz to 1 MHz and the user turns the wheel to zoom in
- **THEN** the axis shows a smaller frequency ratio with 1 kHz at the same horizontal position

#### Scenario: Cursor readout
- **WHEN** X1 is released at 100 Hz and X2 at 10 kHz on the low-pass tile with magnitude in dB
- **THEN** the readout's first line shows `100Hz`, `10kHz`, a ratio of 100 and 2 decades, and the second line shows `/out`'s magnitude and phase at each, near `0dBV` and `-6°` at X1 and `-20dBV` and `-84°` at X2

#### Scenario: Y cursors on the trace's line
- **WHEN** X and Y cursors are both shown on the low-pass tile with `/out` selected
- **THEN** the first line shows only X1, X2, X2/X1 and the decades, and `/out`'s line shows its values at X1 and X2 followed by Y1, Y2 and ΔY

#### Scenario: No gate measurements
- **WHEN** X1 and X2 are shown on an AC tile
- **THEN** the readout shows no min, max, peak-to-peak, mean or RMS

#### Scenario: Zoomed frequency axis keeps its labels
- **WHEN** the user zooms a logarithmic frequency axis to show 37.2 Hz to 4.1 kHz, and then 120 Hz to 140 Hz
- **THEN** the first shows grid lines at 40 Hz, 50 Hz, ... 4 kHz with labels `100Hz` and `1kHz`, and the second shows labelled ticks at `120Hz`, `125Hz`, `130Hz`, `135Hz` and `140Hz`

### Requirement: AC tile settings
Each AC tile SHALL have its own settings, opened from its side bar's tile settings button. The settings SHALL hold:
- **Magnitude**: `|A|` (volts or amperes), **dB** (20·log10 of |A| per volt or ampere, shown as dBV for a voltage tile and dBA for a current tile) or **dBm** (10·log10 of the power into the reference impedance per milliwatt: |V|²/R for a voltage, |I|²·R for a current). Default dB.
- **Reference impedance** for dBm, in ohms. Shown only while dBm is chosen. It accepts a positive number with an optional SI prefix (for example `50`, `600`, `1k`). Default 50 Ω. A value that is not a positive number SHALL be highlighted as a warning and SHALL NOT be applied.
- **Phase**: degrees or radians. Default degrees.
- **Frequency axis**: logarithmic or linear. Default logarithmic for a study whose `variation` is `dec` or `oct`, linear for `lin`. Logarithmic SHALL be unavailable while the run's sweep starts at 0 Hz.
- **Grid**: see "Plot grid".

Changing a setting SHALL redraw the tile in the new units at once, without running the study again. The tile's axis labels, crosshair, Y cursor values and readout SHALL use the new units. A change of magnitude unit or impedance SHALL refit the magnitude axis, and a change of phase unit SHALL refit the phase axis. A change of frequency axis SHALL keep the shown frequency range where it is valid on the new axis, and fit otherwise. The settings SHALL be the tile's own and SHALL NOT change other tiles, including tiles in its x-group. They SHALL be saved with the layout (see "Workspace layout persistence"). While dBm is chosen, the magnitude axis label SHALL name the impedance (for example `dBm (50Ω)`).

#### Scenario: Switch to dBm
- **WHEN** an AC voltage tile whose trace is 1 V at some frequency is switched to dBm at 50 Ω
- **THEN** its magnitude there is shown as about `13dBm`, and the magnitude axis label reads `dBm (50Ω)`

#### Scenario: dBm at 600 Ω
- **WHEN** the impedance of that tile is changed to `600`
- **THEN** the same point is shown as about `2.2dBm` and the axis label reads `dBm (600Ω)`

#### Scenario: Current in dB
- **WHEN** an AC tile's traces are currents and its magnitude is dB
- **THEN** its magnitude axis and readouts are in `dBA`

#### Scenario: Phase in radians
- **WHEN** the user switches a tile's phase to radians
- **THEN** a phase of −45° is shown as about `-0.785rad`

#### Scenario: No refetch for a unit change
- **WHEN** the user switches a tile's magnitude from dB to |A|
- **THEN** the tile redraws without a new waveform request to the server

#### Scenario: Linear sweep defaults to a linear axis
- **WHEN** an `ac` study with `variation` `lin` runs and adds a tile
- **THEN** the tile's frequency axis is linear

#### Scenario: Settings are per tile
- **WHEN** two AC tiles share an x-group and the user switches one to radians
- **THEN** the other tile still shows degrees

#### Scenario: Invalid impedance
- **WHEN** the user enters `-50` as the impedance
- **THEN** the input is highlighted as a warning and the tile keeps its previous impedance

### Requirement: Plot grid
Every waveform tile, `tran` and AC alike, SHALL have a grid setting, shown by default, that the user can turn on or off in the tile's settings. With the grid off, the tile SHALL draw no grid lines and SHALL still draw its axes, ticks and tick labels. The setting SHALL be the tile's own, SHALL NOT affect PNG export differently from the screen (a PNG SHALL show the grid as the tile does), and SHALL be saved with the layout. For a `tran` tile, the settings SHALL hold only the grid. In the light theme, and in a PNG export (which is always drawn in the light theme's colours), grid lines SHALL be clearly visible against the plot background, with a contrast ratio of at least 1.4:1 against it, and SHALL remain lighter than the plot's axes and traces so that they stay visually subordinate to them.

#### Scenario: Turn the grid off
- **WHEN** the user turns the grid off on a `tran` tile
- **THEN** the tile draws no grid lines, keeps its tick labels, and other tiles keep their grids

#### Scenario: PNG follows the grid
- **WHEN** a tile with its grid off is exported as PNG
- **THEN** the image has no grid lines

#### Scenario: Grid visible in light mode
- **WHEN** the UI uses the light theme and a waveform tile shows its grid
- **THEN** the grid lines are drawn in a colour with at least 1.4:1 contrast against the white plot background, lighter than the axes and the traces

#### Scenario: PNG grid matches the light theme
- **WHEN** a tile with its grid shown is exported as PNG, in either theme
- **THEN** the image's grid lines are drawn in the same colour as the light theme's on-screen grid

### Requirement: AC export
An AC tile that is plotting a run SHALL offer the export menu of "Waveform export", with **CSV (visible range)** and **CSV (X1–X2)** taken over frequency. Files SHALL be named by the same rule, with `<type>` `ac`. **PNG** SHALL save the tile as shown, in its units and frequency scale, with its readout as shown (see "Waveform export"). **CSV** SHALL save the visible traces' raw complex response over the chosen frequency range, whatever the tile's units and whether a trace's magnitude or phase is hidden, with the header row `frequency,<probe>_re,<probe>_im,...`, two columns per visible trace in trace order, and one row per sample in frequency order, at full precision.

For an AC run, `GET /api/runs/<run_id>/csv` SHALL take `probe` and `kind` as for a `tran` run, and `f0` and `f1` (each defaulting to the run's first or last frequency) in place of `t0` and `t1`. It SHALL return the run's samples with `f0 <= frequency <= f1`, in that form, marked as a download named by the same rule. `t0` or `t1` SHALL be rejected for an AC run, and `f0` or `f1` for a `tran` run. Exporting SHALL write no file on the server or under the root.

#### Scenario: Export the whole sweep
- **WHEN** the user chooses CSV (whole run) on an AC tile for `/out` of the `ac` study named `Bode`, whose magnitude is shown in dB
- **THEN** the browser saves `bode_ac__out.csv` with the header `frequency,/out_re,/out_im` and every frequency of the run, with real and imaginary parts, not dB

#### Scenario: Export between the cursors
- **WHEN** X1 is at 10 kHz and X2 at 100 Hz on an AC tile and the user chooses CSV (X1–X2)
- **THEN** the saved file has every sample from 100 Hz to 10 kHz

#### Scenario: Server CSV of several probes
- **WHEN** a client requests `GET /api/runs/<run_id>/csv?probe=/in&probe=/out&f0=100&f1=1000` for an AC run
- **THEN** the response has the header `frequency,/in_re,/in_im,/out_re,/out_im` and one row per sample from 100 Hz to 1 kHz

#### Scenario: Time range refused for an AC run
- **WHEN** a CSV request for an AC run gives `t0`
- **THEN** the server rejects it with an error and returns no data

### Requirement: Copy probes between studies
The UI SHALL offer a "Copy probes from…" action in the Probes section of an `op`, `tran` or `ac` study. It SHALL list the other studies that have at least one voltage or current probe, each with its probe count. Choosing one SHALL append that study's voltage probes to the current study's voltage probes, then its current probes to the current study's current probes, in the order they appear there. Probes the current study already has of the same kind SHALL be skipped, compared case-insensitively. The copy SHALL be an unsaved edit, SHALL NOT ask the user anything, and SHALL leave no link to the source study. The action SHALL NOT be offered when no other study has probes.

#### Scenario: Copy into a study with no probes
- **WHEN** study `a` probes voltages `/IN` and `/OUT` and current `R1`, study `b` has no probes, and the user copies probes from `a` into `b`
- **THEN** `b` probes voltages `/IN` and `/OUT` and current `R1`, the UI shows unsaved edits, and removing a probe from `b` does not change `a`

#### Scenario: Probes already present are skipped
- **WHEN** the current study probes voltage `/out`, and the user copies from a study probing voltages `/IN` and `/OUT`
- **THEN** the current study probes `/out` and `/IN`, in that order, and no choice is asked

#### Scenario: Kinds are kept apart
- **WHEN** the current study probes voltage `R1`, and the user copies from a study probing current `R1`
- **THEN** the current study probes voltage `R1` and current `R1`

#### Scenario: No study to copy from
- **WHEN** no other study in the config has a probe
- **THEN** the Probes section offers no "Copy probes from…" action

### Requirement: Copy parameters between studies
The UI SHALL offer a "Copy parameters from…" action in the Parameters section of an `op`, `tran` or `ac` study. It SHALL list the other studies that have at least one parameter entry with a non-empty `ref`, `model` or `param`, each with the count of those entries. Choosing one SHALL merge copies of those entries into the current study as an unsaved edit. Each entry SHALL be copied by value, including its `value`, `params`, `dc` and `ac`, and SHALL keep no link to the source study. Entries whose `ref`, `model` and `param` are all empty SHALL NOT be copied.

Two entries SHALL clash when both are component entries with the same `ref`, both are model entries with the same `model`, or both are `.param` entries with the same `param`, compared case-insensitively. Copied entries that clash with none of the current study's entries SHALL be appended in their order in the source study. When one or more copied entries clash, the UI SHALL ask the user once for that copy to choose **Skip** (keep the existing entry and do not copy the clashing one) or **Overwrite** (replace the existing entry, in its position, with the copy). Cancelling the choice SHALL leave the study unchanged. The action SHALL NOT be offered when no other study has such an entry.

#### Scenario: Copy into a study with no parameters
- **WHEN** study `a` has entries for `R1` (`value` `47k`), model `__RV1` (`position` `0.2`) and `.param` `R_base` (`10k`), study `b` has none, and the user copies parameters from `a` into `b`
- **THEN** `b` has the same three entries in the same order, the UI shows unsaved edits, and editing them does not change `a`

#### Scenario: Merge without clashes
- **WHEN** the current study has an entry for `R2`, and the user copies from a study with entries for `R1` and `C1`
- **THEN** the current study has `R2`, `R1` and `C1`, and no choice is asked

#### Scenario: Clash skipped
- **WHEN** the current study has `R1` with `value` `1k`, and the user copies from a study with `r1` (`value` `47k`) and `C1`, and chooses Skip
- **THEN** the current study keeps `R1` with `1k` and receives `C1`

#### Scenario: Clash overwritten
- **WHEN** the current study has entries `R2` then `R1` (`value` `1k`), and the user copies from a study with `R1` (`value` `47k`, `params` `{"tc1": "0.01"}`) and chooses Overwrite
- **THEN** the current study has `R2` then `R1` with `value` `47k` and `params` `{"tc1": "0.01"}`, and nothing else from its old `R1` entry

#### Scenario: Different kinds of entry do not clash
- **WHEN** the current study has a `.param` entry `R1`, and the user copies from a study with a component entry for `R1`
- **THEN** both entries are present and no choice is asked

#### Scenario: Cancel
- **WHEN** the user cancels the clash choice
- **THEN** the current study's parameters are unchanged

#### Scenario: Unnamed entries are not copied
- **WHEN** the source study has an entry for `R1` and a new entry whose `ref` is still empty
- **THEN** the picker counts that study as having 1 entry, and copying from it adds only `R1`

### Requirement: Copy clash prompt
A clash choice for a copy of sources or parameters SHALL appear in the section being copied into. At most one clash choice SHALL be open at a time. Starting another copy, in any section, or selecting another study SHALL dismiss an open choice and leave the study it belonged to unchanged.

#### Scenario: Prompt shows in its own section
- **WHEN** copying parameters from another study finds a clash
- **THEN** the Skip / Overwrite / Cancel choice appears in the Parameters section, not in the Test harness sources section

#### Scenario: A new copy replaces an open prompt
- **WHEN** a clash choice for copied sources is open and the user starts copying parameters
- **THEN** the sources choice is dismissed, the current study's sources are unchanged, and the parameter copy proceeds

#### Scenario: Switching study dismisses the prompt
- **WHEN** a clash choice is open and the user selects another study
- **THEN** the choice is dismissed and the first study is unchanged

### Requirement: Config panel sections
For a study of type `op`, `tran` or `ac`, the config panel SHALL show the Name and Description fields first, followed by the Sheet field when it applies (see "Study sheet picker"). It SHALL then show these sections, each only when it applies, in this order: **Analysis** (every `op`, `tran` and `ac` study), **Probes**, **Parameters**, **Sweep** and **Test harness sources**.

Each section SHALL start with a title bar holding, from left to right:
- an expand/collapse toggle;
- the section title;
- a short summary of the section's contents, in muted text at the same size as the title;
- the section's actions, right-aligned.

The only section actions SHALL be the copy-from actions (see "Copy from menu"). A title bar SHALL NOT hold a control that adds an item. When the summary does not fit, it SHALL be cut short with an ellipsis, and its full text SHALL be its tooltip. The title and actions SHALL stay visible.

The summaries SHALL be:
- **Analysis**: the analysis line the run would use. For `op` that is `.op`. For `tran` that is `.tran <tstep> <tstop>`, followed by ` <tstart>` when `tstart` is set and ` uic` when `uic` is true, e.g. `.tran 1u 100m`. For `ac` it is `.ac <variation> <points> <fstart> <fstop>`, e.g. `.ac dec 20 10 1Meg`.
- **Probes**: `(<n>V, <m>I)`, counting voltage and current probes, e.g. `(4V, 2I)` or `(0V, 0I)`.
- **Parameters**: `(<n>)`, counting entries that name a `ref`, `model` or `param`, e.g. `(4)` or `(0)`.
- **Sweep**: the point count (see "Sweep section"), e.g. `3 × 11 × 2 = 66 points`, `11 points`, `off` or `(none)`.
- **Test harness sources**: `(<n>)`, counting sources.

A summary SHALL follow the study's current, unsaved contents. An analysis value that is missing SHALL be shown as `?`.

Activating the toggle SHALL collapse an expanded section so that only its title bar shows, or expand a collapsed one. The toggle SHALL be a button with an accessible name that says which it does (e.g. "Collapse Probes", "Expand Probes") and SHALL report its state through `aria-expanded`. Collapsing SHALL NOT change the study. Whether each section is collapsed SHALL be remembered by the browser per section, not per study or per project. It SHALL apply to every study and SHALL persist across reloads. All sections SHALL start expanded in a browser with nothing remembered.

#### Scenario: Analysis comes first
- **WHEN** a `tran` study is selected
- **THEN** the panel shows Name, Description, then the Analysis, Probes, Parameters, Sweep and Test harness sources sections in that order

#### Scenario: Sheet field before the sections
- **WHEN** a `tran` study of a hierarchical project is selected
- **THEN** the panel shows Name, Description, Sheet, then the Analysis, Probes, Parameters, Sweep and Test harness sources sections in that order

#### Scenario: Op sections and summary
- **WHEN** an `op` study is selected
- **THEN** the panel shows the Analysis, Probes, Parameters, Sweep and Test harness sources sections in that order, and the Analysis title bar shows `.op`

#### Scenario: Summaries follow the study
- **WHEN** a `tran` study has `tstep` `1u` and `tstop` `5m`, voltage probes `/IN` and `/OUT`, current probe `R1`, one parameter entry and no sources
- **THEN** the title bars show `.tran 1u 5m`, `(2V, 1I)`, `(1)`, `(none)` and `(0)`, and adding a voltage probe changes the Probes summary to `(3V, 1I)` before saving

#### Scenario: AC analysis summary
- **WHEN** an `ac` study has variation `dec`, points `20`, `fstart` `10` and `fstop` `1Meg`
- **THEN** the Analysis title bar shows `.ac dec 20 10 1Meg`

#### Scenario: Collapse a section
- **WHEN** the user activates the Parameters toggle
- **THEN** only the Parameters title bar remains, its summary still shows, the toggle's accessible name becomes "Expand Parameters", and the config has no unsaved edits

#### Scenario: Collapsed state is remembered per section
- **WHEN** the user collapses Test harness sources, selects another study, opens another project and reloads the page
- **THEN** Test harness sources is collapsed each time, and the other sections are expanded

#### Scenario: Long summary is cut short
- **WHEN** the panel is at its minimum width and a `tran` study's Analysis summary does not fit
- **THEN** the summary ends with an ellipsis, its tooltip shows the whole summary, and the toggle and title are fully shown

### Requirement: Copy from menu
Each copy-from action ("Copy probes from…", "Copy parameters from…", "Copy sources from…") SHALL be an icon-only button at the right end of its section's title bar: Probes, Parameters and Test harness sources respectively. Its tooltip and accessible name SHALL be the action's name, e.g. "Copy probes from…". Activating it SHALL open a menu below the button. The menu SHALL list the action's candidate studies, each with its name and the count of items it would copy, as "<name> (<count>)". Choosing an entry SHALL close the menu and start that copy, under the same rules as before (see "Copy probes between studies", "Copy parameters between studies", "Copy sources between studies" and "Copy clash prompt").

The menu SHALL be operable by keyboard: arrow keys move between entries, Enter chooses, and Escape closes the menu and returns focus to the button. Clicking outside the menu SHALL close it without copying. The button SHALL NOT be shown when the action has no candidate studies. Starting a copy into a collapsed section SHALL expand that section, so the result or the clash choice is visible.

#### Scenario: Copy probes from the title bar
- **WHEN** another study `Nominal` has 2 probes and the user activates the Probes copy button and chooses "Nominal (2)"
- **THEN** the menu closes and the current study gains the probes it lacked, as an unsaved edit

#### Scenario: Keyboard use
- **WHEN** the user focuses the Parameters copy button, presses Enter, moves with the arrow keys and presses Enter on an entry
- **THEN** that study's parameters are copied; pressing Escape instead would have closed the menu with nothing copied and focus back on the button

#### Scenario: Nothing to copy from
- **WHEN** no other study has sources
- **THEN** the Test harness sources title bar shows no copy button

#### Scenario: Copy into a collapsed section
- **WHEN** Parameters is collapsed and the user copies parameters from a study whose entries clash with the current ones
- **THEN** Parameters expands and shows the Skip / Overwrite / Cancel choice

### Requirement: Compact analysis inputs
The Analysis section's first row SHALL hold only the Type select, with its caption "Type" on the same line, to its left (see "Changing a study's analysis type"). Below it, the inputs of the study's type SHALL be laid out in a single row, each with its caption above it, in this order:
- `tran`: `tstep`, `tstop`, `tstart`, then the UIC checkbox with its label beside it.
- `ac`: the variation choice captioned "sweep", the points input with its variation-dependent caption, `fstart`, `fstop`.
- `op`: no inputs; the note "The operating point uses the stimulus value at t = 0." is shown in their place, starting with the Material Symbols `info` icon, in the same font size as the captions, and clear of the Type select.

When the panel is too narrow for one row, the inputs SHALL wrap onto further rows and SHALL keep their order and captions. Each input SHALL be sized for short SPICE values rather than stretched to the panel's width. The captions, placeholders, accessible names and saving behavior SHALL stay as specified in "Transient analysis editing" and "AC analysis editing".

#### Scenario: Tran inputs in one row
- **WHEN** a `tran` study is selected and the panel is at its default width
- **THEN** the Type select is on the first row, and `tstep`, `tstop`, `tstart` and UIC appear side by side in one row below it, each caption above its input

#### Scenario: AC inputs wrap when narrow
- **WHEN** an `ac` study is selected and the panel is narrowed to its minimum width
- **THEN** the sweep, points, `fstart` and `fstop` inputs wrap onto more rows in that order, each still captioned above

### Requirement: Probe tables
The Probes section SHALL show a **Voltage** table and a **Current** table side by side, each taking half of the section's width, at every config panel width. Each table SHALL have a header row with its title. Below the header there SHALL be one row per probe of that kind, in the study's order, and then one blank row.

An occupied row SHALL hold an editable cell showing the probe's name and, at the right, a remove button. Cell text, including the blank rows' placeholders, SHALL be 12 px, smaller than the 14 px of other editable fields, and the remove icon SHALL be sized to match. A current probe's cell SHALL have the tooltip `I(<name>)`. Names too long for the cell SHALL be cut short with an ellipsis while the cell is not being edited. Each cell SHALL offer the same suggestions as the blank row of its table, excluding names already used by the table's other probes. A cell's accessible name SHALL say the kind and the probe, e.g. "Voltage probe /out".

The blank row SHALL hold an empty cell, with the placeholder "+ net" in the Voltage table and "+ element" in the Current table, and no remove button. Committing a name in the blank row SHALL append it to that kind's probes. The blank row SHALL then be empty again and keep focus, so several probes can be entered one after another.

A cell's edit SHALL be committed by Enter, by picking a suggestion or by leaving the cell. On commit, after trimming surrounding whitespace:
- an unchanged name SHALL change nothing;
- a new name SHALL replace the probe in place, keeping its position;
- an empty name SHALL remove the probe (in the blank row, it SHALL change nothing);
- a name that matches, case-insensitively, another probe of the same kind SHALL be refused. The cell SHALL revert to its previous text, or to empty in the blank row, and a message under the table SHALL say that the name is already a probe of that kind, e.g. "/out is already a voltage probe". The message SHALL clear on the next edit in that table.

Escape in a cell SHALL discard its uncommitted text and show the stored name again, or empty text in the blank row. The remove button SHALL remove its row's probe. Probes SHALL NOT be reorderable.

Each table SHALL offer row insertion by mouse. When the pointer is over the boundary between two occupied rows, or between the header and the first occupied row, a horizontal bar SHALL show across the table at that boundary, with a round + bubble at its left end. Clicking the bubble SHALL open a blank, focused row at that position, without changing the study. Committing a name in that row SHALL insert the probe at that position. A duplicate committed with Enter SHALL be refused as above, and the row SHALL stay open for another try; a duplicate committed by leaving the row SHALL be refused, with the message, and SHALL close the row. After a name is inserted with Enter or a pick, focus SHALL move to the blank row. Leaving the row empty, or pressing Escape in it, SHALL close it without changing the study. At most one inserted row SHALL be open at a time. No bar SHALL show at the boundary above the blank row at the end, since entering a name there already appends. The bubble SHALL have a tooltip and an accessible name saying where it inserts, e.g. "Insert voltage probe above /out". The bubble SHALL NOT be a tab stop: appending through the blank row is the keyboard route.

Every edit made in the tables SHALL be an unsaved edit of the config, like any other config panel edit, and the Probes summary SHALL follow it.

#### Scenario: Tables side by side
- **WHEN** a study has voltage probes `/in` and `/out` and current probe `R1`, and the config panel is 280 px wide
- **THEN** the Probes section shows the Voltage table, with rows `/in`, `/out` and a blank "+ net" row, beside the Current table, with row `R1` and a blank "+ element" row

#### Scenario: Append from the blank row
- **WHEN** the user types `/mid` in the Voltage table's blank row and presses Enter
- **THEN** the study's voltage probes are `/in`, `/out`, `/mid`, the blank row is empty and focused, and the summary shows `(3V, 1I)`

#### Scenario: Rename in place
- **WHEN** the user changes the `/in` cell to `/src` and leaves the cell
- **THEN** the study's voltage probes are `/src`, `/out`

#### Scenario: Duplicate refused
- **WHEN** the user changes the `/in` cell to `/OUT` and presses Enter
- **THEN** the cell shows `/in` again, the voltage probes are unchanged, and the message "/OUT is already a voltage probe" shows under the Voltage table

#### Scenario: Duplicate in the blank row refused
- **WHEN** the user types `r1` in the Current table's blank row and presses Enter
- **THEN** the current probes are unchanged, the blank row is empty, and the message "r1 is already a current probe" shows under the Current table

#### Scenario: Clearing a cell removes the probe
- **WHEN** the user deletes all the text in the `/in` cell and presses Enter
- **THEN** the study's voltage probes are `/out`

#### Scenario: Escape reverts
- **WHEN** the user types `/x` over the `/in` cell and presses Escape
- **THEN** the cell shows `/in` and the probes are unchanged

#### Scenario: Remove button
- **WHEN** the user activates the remove button of the `R1` row
- **THEN** the study has no current probes and the Current table shows only its blank row

#### Scenario: Insert between rows
- **WHEN** the user hovers between the `/in` and `/out` rows, clicks the bubble, types `/mid` and presses Enter
- **THEN** the study's voltage probes are `/in`, `/mid`, `/out`

#### Scenario: Insert above the first row
- **WHEN** the user hovers between the Voltage header and the `/in` row, clicks the bubble, types `/top` and presses Enter
- **THEN** the study's voltage probes are `/top`, `/in`, `/out`

#### Scenario: Abandoned insertion
- **WHEN** the user opens an inserted row between `/in` and `/out` and then clicks elsewhere without typing
- **THEN** the row closes and the study has no unsaved edits

#### Scenario: No bar above the blank row
- **WHEN** the pointer is over the boundary between the `/out` row and the blank row
- **THEN** no insertion bar or bubble shows

#### Scenario: Suggestions exclude used names
- **WHEN** the netlist has nets `/in`, `/mid` and `/out`, and the user focuses the `/in` cell
- **THEN** the suggestions are `/in` and `/mid`, and not `/out`

### Requirement: Parameter grid
The Parameters section SHALL show the study's `parameters` as one grid, in the study's order, followed by an add row. The grid SHALL have these columns: a drag handle, a kind badge (see "Parameter entry kinds"), the target, the setting name, `=`, the setting's value, an axis cell (see "Sweep axis assignment"), and a remove button. The "+ param" line and the add row SHALL leave the axis cell empty. Every setting of an entry SHALL take one line. The handle, badge and target SHALL show only on the entry's first line, and the entry's other lines SHALL leave those cells empty, so all targets, names and values line up. Entries SHALL be separated by thin lines, not drawn as boxes. Grid text SHALL be 12 px, as in the probe tables.

An entry's lines SHALL be, in this order:
- **Part entry (`E`)**: `value`, `dc` and `ac` when present, then one line per `params` key in its order. This is the order in which they apply.
- **Model entry (`M`)**: one line per `params` key in its order.
- **`.param` entry (`P`)**: one line holding its value, with a blank setting-name cell (e.g. `P m = 2`).

A part or model entry with no settings SHALL show its "+ param" line as its first line. On a part entry, the setting names `value`, `dc` and `ac` (in any case) SHALL refer to the entry's own keys, not to `params`. The `value` line's name SHALL be shown, and suggested, as `[value]`, so it is not mistaken for a param named `value`; committing `[value]` or `value` (in any case) as a name SHALL mean the part's `value`. When a `.param` entry becomes a part entry, its value SHALL show as the `[value]` line. A `params` key spelled like one of them SHALL be shown as its own line, highlighted as a warning with the tooltip "A param named <name> is ambiguous here; rename it.", and kept on save.

**Target.** The target cell SHALL hold the entry's `ref`, `model` or `param` picker, with the suggestions and commit behaviour that kind already has (see "Model parameter editing", "Parameter autopopulation" and ".param entry editing").

**Setting names.** Each setting line of a part or model entry SHALL hold a name picker. It SHALL accept any text and suggest the names allowed for that kind (see "Editing and running op and tran studies" and "Model parameter editing"), leaving out names the entry already has. Committing a new name SHALL rename the setting. Renaming to a name the entry already has (case-insensitively) SHALL be refused: the picker reverts, and a message under the grid says, e.g., "XRV1 already has POS". On a part entry, renaming a setting to `value`, `dc` or `ac` SHALL move its text to that key. Renaming `value`, `dc` or `ac` to another name SHALL move its text into `params`, at the end. Committing an empty name on a param SHALL leave a line with a blank name, highlighted as missing a name. Committing an empty name on `value`, `dc` or `ac` SHALL be refused like a duplicate.

**Values.** Each line's value input SHALL edit that setting's text. An empty `value`, `dc` or `ac` line SHALL stay shown while the entry is edited, highlighted as missing a setting, and SHALL be omitted from the saved entry. A param with an empty setting SHALL be highlighted as missing a setting, as before.

**Removing a setting.** Each setting line of a part or model entry SHALL have a remove button showing `remove`, with the accessible name and tooltip "Remove setting <name>". It SHALL remove that setting. A `.param` entry's line SHALL have no remove button.

**Adding a setting.** While focus is inside a part or model entry, a "+ param" line SHALL show as its last line: a name picker with the placeholder "+ param" and the same suggestions as the entry's setting names. Committing a name there SHALL add that setting with empty text, in the position its kind takes (`value`, `dc` and `ac` in their places, params at the end), and SHALL move focus to the new line's value input. A name the entry already has SHALL be refused, with the message. An empty commit SHALL change nothing. The line SHALL hide when focus leaves the entry.

**Entry actions.** The entry's reset button (see "Reset parameters to netlist values") and its remove button SHALL show inside the right end of its target cell while the pointer is over the entry or focus is inside it, and SHALL otherwise be hidden but stay in the tab order, after the target. They SHALL show whenever one of them has focus. The remove button SHALL show `delete`, with the accessible name and tooltip "Remove entry <target>" ("Remove entry" while the target is empty), and SHALL remove the entry.

**Add row.** The last row of the grid SHALL have an empty badge cell and a target picker with the placeholder "+ new". When the netlist is available, the picker SHALL offer, in one list, the part refs, models and `.param` names that the target pickers of new entries of each kind would offer. Each suggestion SHALL be labelled with its kind ("part", "model" or ".param") in muted text. Committing a name SHALL create an entry and add it at the end of `parameters`, as an unsaved edit:
- A picked suggestion SHALL create an entry of the suggestion's kind.
- Typed text SHALL create an entry of the kind the netlist resolves the name to (see "Parameter entry kinds"), preferring part, then model, then `.param` when it resolves to several. A name that resolves to none, including every name while the netlist is unavailable, SHALL create a `.param` entry.
- The new entry SHALL be autopopulated, or have its value filled in, as committing its target would. A new part entry whose ref is not a voltage or current source SHALL also start with its `value` set to the component's value from the netlist information, when it has one, so that it shows as its `[value]` line.

The add row SHALL then be empty again, and focus SHALL move to the new entry's first setting value input, or to its "+ param" line when it has no settings. An empty commit SHALL change nothing.

The grid SHALL replace the separate **+ Add parameter**, **+ Add model parameter**, **+ Add .param** and **+ param** buttons, which SHALL NOT be shown.

#### Scenario: One line per setting
- **WHEN** a study has entries `{"ref": "XRV1", "params": {"pos": "0"}}`, `{"ref": "V1", "dc": "5", "ac": {"mag": "1", "phase": "90"}}`, `{"model": "__RV1", "params": {"position": "0.2"}}` and `{"param": "R_base", "value": "10k"}`
- **THEN** the grid shows `E XRV1 pos = 0` on one line; `E V1 dc = 5`, then a line with an empty target cell and `ac = 1 ∠ 90`; `M __RV1 position = 0.2`; `P R_base = 10k` with a blank setting-name cell; then the add row

#### Scenario: Settings in applied order
- **WHEN** a part entry is loaded as `{"ref": "R1", "params": {"tc1": "1m"}, "value": "47k"}`
- **THEN** its lines are `[value] = 47k` then `tc1 = 1m`, and saving without edits keeps the entry unchanged

#### Scenario: Add a part from the add row
- **WHEN** on a study of `clk_pulse` the user types `D3` (a diode, with no value on its line) in the add row and presses Enter
- **THEN** a part entry for `D3` (badge `E`) is added at the end, the add row is empty, and focus is in the entry's "+ param" line

#### Scenario: New part starts with its netlist value
- **WHEN** on a study of `attenuverters` the user picks `Rnb1` (written `Rnb1 … 100k` in the netlist) in the add row
- **THEN** the new entry is `{"ref": "Rnb1", "value": "100k"}`, shown as `E Rnb1 [value] = 100k`, and focus is in that value input

#### Scenario: Combined suggestions
- **WHEN** on a study of `attenuverters` the user focuses the add row
- **THEN** the list offers the netlist's part refs labelled "part", its models labelled "model" and its `.param` names labelled ".param", without the targets the study's entries of that kind already use

#### Scenario: Unknown name becomes a .param
- **WHEN** the user types `gain` (not in the netlist) in the add row and presses Enter
- **THEN** a `.param` entry `{"param": "gain", "value": ""}` is added, with badge `P`, and focus is in its value input

#### Scenario: Add a setting
- **WHEN** a loaded entry `{"ref": "R1"}` has focus, and the user picks `[value]` in its "+ param" line, then types `47k`
- **THEN** the entry has a `[value]` line with `47k` (saved as `"value": "47k"`), and the "+ param" line hides when focus leaves the entry

#### Scenario: Duplicate setting name refused
- **WHEN** an entry for `XRV1` has `R` and `POS`, and the user renames `R` to `pos`
- **THEN** the name reverts to `R`, the settings are unchanged, and the message "XRV1 already has pos" shows under the grid

#### Scenario: Renaming into a key
- **WHEN** a part entry for `V1` has a param `DC2` = `5` and the user renames it to `dc`
- **THEN** the entry has `"dc": "5"` and no `DC2` param, and the `dc` line shows before the params

#### Scenario: Empty dc omitted on save
- **WHEN** an entry `{"ref": "V1", "dc": "5"}` has its `dc` text cleared, focus leaves the entry, and the user saves
- **THEN** the `dc` line is still shown, highlighted as missing a setting, and the saved entry has no `dc` key

#### Scenario: Remove a setting
- **WHEN** the user activates "Remove setting POS" on an entry for `XRV1` with params `R` and `POS`
- **THEN** the entry's params are `{"R": "100k"}`

#### Scenario: Entry actions on hover and focus
- **WHEN** the pointer is not over an entry for `XRV1` and focus is elsewhere
- **THEN** its reset and remove buttons are hidden; they show while the pointer is over the entry, and when the user tabs from its target onto them

#### Scenario: No add buttons
- **WHEN** the Parameters section is shown
- **THEN** it has no **+ Add parameter**, **+ Add model parameter**, **+ Add .param** or **+ param** button

### Requirement: Parameter entry kinds
Every entry in the parameter grid SHALL show a kind badge of fixed width: `E` for a part entry (`ref`), `M` for a model entry (`model`) and `P` for a `.param` entry (`param`). Their tooltips SHALL be "Part (element) entry", "Model entry" and ".param entry". The badge SHALL be a picker of the three kinds, reachable by keyboard, with the accessible name "Kind of <target>" ("Kind" while the target is empty).

Choosing another kind SHALL convert the entry as an unsaved edit. The target name SHALL be kept, moved to the new kind's key (`ref`, `model` or `param`), and the entry's settings SHALL be carried over:
- between part and model entries, `params` are kept;
- between part and `.param` entries, a non-empty `value` is kept; a `.param` entry made from a part with no `value` gets an empty one, and an empty `value` is not carried to a part.

A kind SHALL be offered disabled, with a tooltip saying which setting prevents it, when converting to it would drop a setting. That is: a part entry with `dc`, `ac` or `params` cannot become a `.param`, and one with `value`, `dc` or `ac` cannot become a model; a model entry with `params` cannot become a `.param`; a `.param` entry with a non-empty `value` cannot become a model.

A name *resolves to* a kind when the netlist information lists it, case-insensitively, as a component (part), a top-level model, or a top-level `.param` definition. It can resolve to several kinds, or to none. While the netlist is available and the entry's target is not empty, an entry whose name resolves to one or more kinds, none of which is the entry's own kind, SHALL be highlighted as a warning on its badge and target. The tooltip SHALL say what the name is, e.g. "R1 is a part in the netlist, not a .param". A name that resolves to no kind SHALL NOT be highlighted.

#### Scenario: Badges
- **WHEN** a study has a part, a model and a `.param` entry
- **THEN** their badges show `E`, `M` and `P`, each the same width, with their tooltips

#### Scenario: Change a new entry's kind
- **WHEN** the netlist is unavailable, the user types `R1` in the add row (creating a `.param` entry with an empty value) and changes its badge to `E`
- **THEN** the entry is `{"ref": "R1"}`, shown as a part entry; had the `.param` a value `5`, the part would show it as its `[value]` line

#### Scenario: Lossy kinds disabled
- **WHEN** a part entry for `XRV1` has params `R` and `POS`
- **THEN** its badge picker offers `M` but shows `P` disabled, with a tooltip naming the params

#### Scenario: Mismatch highlighted
- **WHEN** on a study of `param_divider` a `.param` entry's name is `R1`, which the netlist lists as a component
- **THEN** the entry's badge and target are highlighted as a warning with the tooltip "R1 is a part in the netlist, not a .param", and changing the badge to `E` clears it

#### Scenario: Unknown name not highlighted
- **WHEN** a `.param` entry's name is `gain`, which the netlist does not list
- **THEN** the entry is not highlighted

### Requirement: Reordering parameter entries
Each entry's first line SHALL have a drag handle showing `drag_indicator`, with the tooltip "Drag to reorder" and the accessible name "Move entry <target>" ("Move entry" while the target is empty). The user SHALL be able to move an entry, with all its settings, to another position in `parameters`. Settings within an entry SHALL NOT be reorderable.

Pressing the pointer on a handle and moving it SHALL start a drag. While dragging:
- the dragged entry SHALL be dimmed;
- a horizontal bar across the grid SHALL show at the boundary between entries nearest the pointer (above the first entry, between two entries, or below the last entry, but never inside an entry or below the add row), where the entry will go.

No bar SHALL show at the two boundaries next to the dragged entry, since dropping there would not move it. Releasing over a shown bar SHALL move the entry there as an unsaved edit. Releasing elsewhere, or pressing Escape, SHALL cancel the drag without changing the study.

With focus on a handle, ArrowUp and ArrowDown SHALL move the entry one place up or down as an unsaved edit, keeping focus on its handle. At the first or last position they SHALL do nothing.

Moving an entry SHALL change only its position. Its contents SHALL be unaffected. Each completed move (a drag released over a bar, or one ArrowUp or ArrowDown press that moves the entry) SHALL be one undo step labelled `move entry <target>` (see "Undo and redo of config actions"); a cancelled drag, or an arrow press at the first or last position, SHALL record none.

#### Scenario: Drag an entry up
- **WHEN** a study's entries are `R1`, `C1`, `XRV1`, and the user drags `XRV1`'s handle to the bar above `R1` and releases
- **THEN** the entries are `XRV1`, `R1`, `C1`, with `XRV1`'s settings unchanged, and the config has unsaved edits

#### Scenario: Insertion bar while dragging
- **WHEN** the user drags `R1`'s handle over the boundary between `C1` and `XRV1`
- **THEN** a bar shows across the grid at that boundary and `R1` is dimmed; over the boundaries just above and below `R1`, no bar shows

#### Scenario: Cancel a drag
- **WHEN** the user drags an entry and presses Escape before releasing
- **THEN** the entries keep their order, the config has no new unsaved edit, and no undo step is recorded

#### Scenario: Keyboard move
- **WHEN** focus is on `C1`'s handle and the user presses ArrowUp
- **THEN** the entries are `C1`, `R1`, `XRV1`, and focus stays on `C1`'s handle; pressing Ctrl+Z then gives `R1`, `C1`, `XRV1` and shows "Undone: move entry C1"

#### Scenario: Order saved
- **WHEN** the user moves `XRV1` above `R1` and saves
- **THEN** the study's `parameters` in the file list the `XRV1` entry before the `R1` entry

### Requirement: Source table
For a study of type `op`, `tran` or `ac`, the Test harness sources section SHALL show the study's `sources` as one table, in the study's order, followed by an add row. The table SHALL have a header row, shown once, naming its columns: a first column for the drag handle (see "Reordering sources"), **name**, **+ net**, **− net**, **DC**, **AC**, **∠** and a last column for the remove button. Sources SHALL be separated by thin lines, not drawn as boxes. Table text, including placeholders, SHALL be 12 px, as in the probe tables and the parameter grid. The columns SHALL line up across sources at every config panel width from 280 px, with the name and net columns sharing the width left after the handle, DC, AC, ∠ and remove columns.

**Field line.** Each source's first line SHALL hold its drag handle, its name, positive net, negative net, DC, AC magnitude and AC phase inputs in those columns, and its remove button, without per-field captions. Each input SHALL keep its tooltip and an accessible name that says the field and the source, e.g. "DC of p12". The remove button SHALL show `delete`, with the accessible name and tooltip "Remove source <name>". The AC and ∠ cells SHALL be shown for every study type the UI edits. An `AC` the UI cannot show SHALL be a read-only warning badge across the AC and ∠ cells (see "AC values on parts and sources").

**Stimulus line.** A source with a `stimulus` SHALL have a second line, starting under the name column, holding its function picker, its one-line summary, its sparkline and its stimulus editor toggle (see "Test harness sources editing" and "Stimulus preview"). A stimulus whose type the UI does not support SHALL show its read-only badge in place of the picker, with no summary, sparkline or toggle. A source without a `stimulus` SHALL take only its field line, except that while focus is inside that source, a stimulus line SHALL show with its function picker set to "DC only", so a function can be chosen. That line SHALL hide when focus leaves the source while it is still "DC only". Choosing a function SHALL keep the line and open the source's editor.

**Expanded editor.** A source's stimulus editor SHALL open below its lines, across the table's full width. The open source SHALL be marked with an accent bar at its left edge. At most one source SHALL be open at a time.

**Add row.** The last row of the table SHALL hold an empty name input with the placeholder "+ source" and no other inputs. Committing a non-empty name (by Enter or by leaving the input, after trimming) SHALL append a source with that name, the negative net `GND`, an empty positive net and no `DC`, as an unsaved edit, and SHALL move focus to the new source's positive net. The add row SHALL then be empty again. An empty commit SHALL change nothing, and Escape SHALL clear the row. The table SHALL replace the **+ Add source** button, which SHALL NOT be shown.

**Warnings.** The warnings of "Test harness source warnings" SHALL highlight the affected name or net cell.

#### Scenario: One line for a DC rail
- **WHEN** an `op` study has sources `p12` (`/VBUS_+12`, `GND`, DC `12`) and `n12` (`/VBUS_-12`, `GND`, DC `-12`) and the config panel is 380 px wide
- **THEN** the section shows one header row `name | + net | − net | DC | AC | ∠` (after an unlabelled handle column), then one line per source with its values in those columns, separated by a thin line, then the "+ source" add row

#### Scenario: Stimulus on a second line
- **WHEN** a `tran` study has a source `clk` with a `PULSE` stimulus
- **THEN** `clk` takes two lines: its fields, then a line under the name column with the `PULSE` picker, the summary `PULSE(0 3.3 1u …)`, a sparkline and the `expand_content` toggle

#### Scenario: Choosing a stimulus for a DC source
- **WHEN** the user focuses the DC cell of a source with no stimulus
- **THEN** a stimulus line appears under it with "DC only" selected, and choosing `SIN` sets the stimulus and opens the editor below the source

#### Scenario: DC line hides on blur
- **WHEN** focus leaves a source whose stimulus line still shows "DC only"
- **THEN** the source shows only its field line again, and the config is unchanged

#### Scenario: Add a source from the add row
- **WHEN** the user types `in` in the "+ source" row and presses Enter
- **THEN** the table shows a new last source `in` with negative net `GND`, focus is in its positive net, the add row is empty, and the config has an unsaved edit

#### Scenario: Narrow panel keeps columns aligned
- **WHEN** the config panel is 280 px wide and the study has three sources, one with an `AC` of `1` and phase `90`
- **THEN** every source's DC, AC and ∠ inputs line up under their headers, and no field line wraps

#### Scenario: Open source marked
- **WHEN** the user expands the stimulus editor of `clk`
- **THEN** the editor shows below `clk`'s lines across the table's width, and `clk` has an accent bar at its left edge

### Requirement: Reordering sources
Each source's field line SHALL start with a drag handle showing `drag_indicator`, with the tooltip "Drag to reorder" and the accessible name "Move source <name>" ("Move source" while the name is empty). Sources SHALL be reorderable exactly as parameter entries are (see "Reordering parameter entries"):
- A pointer drag on a handle SHALL dim the dragged source, with its stimulus line and open editor.
- While dragging, a bar across the table SHALL show at the boundary between sources nearest the pointer, never inside a source or below the add row, and not at the two boundaries next to the dragged source.
- Releasing over a bar SHALL move the source there as an unsaved edit. Releasing elsewhere, or pressing Escape, SHALL cancel.
- With focus on a handle, ArrowUp and ArrowDown SHALL move the source one place, keeping focus on its handle, and SHALL do nothing at the ends.

Moving a source SHALL change only its position in `sources`. Its fields, and whether its editor is open, SHALL be unaffected.

#### Scenario: Drag a source down
- **WHEN** a study's sources are `p12`, `n12`, `in`, and the user drags `p12`'s handle to the bar below `in` and releases
- **THEN** the sources are `n12`, `in`, `p12`, with `p12`'s fields unchanged, and the config has unsaved edits

#### Scenario: Keyboard move of a source
- **WHEN** focus is on `in`'s handle and the user presses ArrowUp
- **THEN** the sources are `p12`, `in`, `n12`, and focus stays on `in`'s handle

#### Scenario: Open editor moves with its source
- **WHEN** `clk`'s stimulus editor is open and the user moves `clk` up one place
- **THEN** the editor stays open under `clk` at its new position

#### Scenario: Cancel a source drag
- **WHEN** the user drags a source and presses Escape before releasing
- **THEN** the sources keep their order and the config has no new unsaved edit

### Requirement: Focused cell in dense tables
In the probe tables, the parameter grid and the source table, the input or picker that has focus SHALL be marked inside its own box: an accent-coloured border 2 px wide and a faint accent tint over its background. It SHALL NOT draw a focus ring outside the cell, so the marking never overlaps a neighbouring row or cell and is never covered by one, and the tables' rows SHALL NOT grow to make room for it. A cell shown in a warning state SHALL keep its warning background while focused. Other inputs in the UI SHALL keep the standard focus ring.

#### Scenario: Focus stays inside the cell
- **WHEN** the user focuses the name cell of a source whose stimulus line shows below it
- **THEN** the cell shows an accent border and tint within its own bounds, the row above and the stimulus picker below are not overlapped, and the row height is unchanged

#### Scenario: Warning kept while focused
- **WHEN** the user focuses a source net cell that is highlighted as an unknown net
- **THEN** it keeps the warning background and shows the accent border

#### Scenario: Other fields unchanged
- **WHEN** the user focuses the study's Name field
- **THEN** it shows the standard focus ring

### Requirement: Sheet listing
For an open project, the server SHALL list the hierarchical paths of the project's design, each with the file name of the sheet placed there. The root, `/`, SHALL come first. The sheets SHALL follow depth first, each sheet's own sheets directly after it, and sheets placed in the same sheet ordered by name. A sheet file referenced but not found SHALL be listed with its path and marked missing, and nothing below it SHALL be listed. A project whose schematic places no sheets SHALL list only the root. The listing SHALL be confined to the server root, like the other project endpoints.

#### Scenario: Hierarchy listed
- **WHEN** the UI requests the sheets of `hier.kicad_sch`, whose root places `amp` (which places `bias`), `ch1` and `ch2`
- **THEN** the response lists `/`, `/amp/`, `/amp/bias/`, `/ch1/`, `/ch2/` in that order, each with its sheet file name

#### Scenario: Flat project
- **WHEN** the UI requests the sheets of `basic_R_divider.kicad_sch`
- **THEN** the response lists only `/`

### Requirement: Study sheet picker
For a study of type `op`, `tran` or `ac`, the config panel SHALL show a **Sheet** field below the Description. It SHALL be a drop-down listing "Whole design" for the root and then each hierarchical path from the sheet listing, in the listing's order. Choosing an entry SHALL set the study's `sheet` to that hierarchical path, or remove `sheet` for "Whole design", as an unsaved edit. The field SHALL be shown only when the design places at least one sheet or the study has a `sheet`. A study whose `sheet` is not in the listing SHALL show that hierarchical path as the selected entry, marked "(not found)", with a warning tooltip. Saving and running SHALL still be allowed.

When the study's probes or test harness sources name nets that are not in the netlist of the chosen sheet, the field SHALL show a notice with how many of them there are, e.g. "3 probe or source nets are not in this sheet's netlist". `GND` and `0` SHALL be exempt, and the comparison SHALL be case-insensitive. Changing the sheet SHALL NOT change the study's probes, parameters or sources. When the chosen sheet's netlist is unavailable, the notice SHALL NOT be shown.

#### Scenario: Pick a sheet
- **WHEN** the user picks `/amp/` in the Sheet field of a study with no `sheet`
- **THEN** the study's `sheet` becomes `/amp/`, the UI shows unsaved edits, and the pickers offer the nets and components of `hier.amp.cir`

#### Scenario: Back to the whole design
- **WHEN** the user picks "Whole design" for a study with `"sheet": "/amp/"`
- **THEN** the study's `sheet` is removed, as an unsaved edit

#### Scenario: Flat project shows no picker
- **WHEN** a study of `basic_R_divider` is selected
- **THEN** no Sheet field is shown

#### Scenario: Saved sheet no longer in the design
- **WHEN** a study has `"sheet": "/old/"` and the design has no sheet `/old/`
- **THEN** the Sheet field shows `/old/ (not found)` with a warning tooltip, and the config can still be saved

#### Scenario: Nets missing after a sheet change
- **WHEN** a study probes `/amp/OUT` and `/IN`, and the user picks `/amp/`, whose netlist has `/OUT` and `/IN`
- **THEN** the Sheet field shows that 1 probe or source net is not in this sheet's netlist, and the probes are unchanged

### Requirement: Pickers follow the study's sheet
The netlist introspection, out-of-date status and export endpoints SHALL accept an optional hierarchical path. With one, they SHALL work on that sheet's netlist. Without one, they SHALL work on the whole design's netlist, as before. The UI SHALL pass the selected study's `sheet`, including its unsaved value, so that the net, component, current, model and parameter pickers, the parameter autopopulation, the reset to netlist values, and the test harness source warnings all use the netlist of the selected study's sheet. When the selected study's sheet changes, the UI SHALL reload the netlist information for the new sheet. Running a study SHALL use the study's sheet netlist, as `spiceanalyst run --study-id` would.

#### Scenario: Pickers show the sheet's nets
- **WHEN** a study with `"sheet": "/amp/"` is selected and `hier.amp.cir` exists
- **THEN** the voltage probe picker offers `/OUT` and not `/amp/OUT`

#### Scenario: Switching studies switches netlists
- **WHEN** the user selects a study on the whole design after a study on `/amp/`
- **THEN** the pickers offer the nets of `hier.cir`

#### Scenario: Source warnings use the sheet netlist
- **WHEN** a study on `/amp/` has a source on net `/OUT`
- **THEN** no unknown-net warning is shown for `/OUT`

#### Scenario: Sheet netlist missing
- **WHEN** the selected study is on `/amp/` and `hier.amp.cir` does not exist
- **THEN** the pickers report the netlist as unavailable and fall back to free-text entry with a notice, as for a missing project netlist

### Requirement: Sweep axis assignment
Each setting line of the parameter grid SHALL *match* at most one sweep target, compared case-insensitively:
- a `.param` entry's line matches `{"param": <name>}`;
- a model entry's line for param `<p>` matches `{"model": <model>, "param": <p>}`;
- a part entry's `value`, `dc` or `ac` line matches `{"ref": <ref>, "field": "value" | "dc" | "ac"}`;
- a part entry's line for param `<p>` matches `{"ref": <ref>, "param": <p>}`.

A line is *swept* when a target of one of the study's sweep axes matches it. The axes SHALL be numbered from 1 in their order in `sweep`. A swept line's axis cell SHALL show its axis number, dimmed when that axis is disabled. A line that is not swept SHALL show an empty axis cell, meaning the setting is fixed at its value. An empty axis cell SHALL still be visible, drawn with a solid grey border and a light grey fill.

The axis cell SHALL be a button with the accessible name "Sweep axis of <target> <setting>" that opens a menu offering each axis, as "Axis <n>" followed by its targets' display names (see "Sweep axis display names"), then "New axis", then "Fixed". The menu SHALL be operable by keyboard as the copy-from menu is. Choosing:
- **New axis** SHALL append an enabled axis whose only target matches the line, with `values` holding the line's value as its only item, saved as a list item the user has edited is (see "Sweep section");
- **Axis <n>** SHALL add a target matching the line to that axis (see "Sweep section" for how its values change);
- **Fixed** SHALL remove the line's target from its axis.

A line moved from one axis to another SHALL leave its old axis. When a line leaves an axis that then has no targets, that axis SHALL be removed and the other axes SHALL keep their order. Every choice SHALL be an unsaved edit.

When a line is put on an axis and its value is empty, its value SHALL be filled from the netlist information when that has a value for the setting. A swept line whose value is empty SHALL be highlighted as missing a setting, and saving SHALL fail with an error that names the entry and the setting and says that a swept setting needs a nominal value.

Changing a swept line's entry kind, target or setting name SHALL change its sweep target to match the line again, keeping the target's `name` and `label`. Removing a swept line with its "Remove setting" button, or removing its entry, SHALL remove its target from its axis. Any other change that leaves a target matching no line (for example a copy that overwrites an entry) SHALL leave the target in the sweep, unlinked (see "Unlinked sweep targets"). Copying parameters from another study SHALL NOT change the current study's sweep.

#### Scenario: Put a line on a new axis
- **WHEN** a study with no sweep has `P vin = 1`, and the user opens the line's axis cell and chooses New axis
- **THEN** the study's sweep is `[{"targets": [{"param": "vin"}], "values": [1]}]`, the axis cell shows `1`, the summary is `1 point`, and the config has unsaved edits

#### Scenario: Fixed lines show nothing
- **WHEN** a study has `P vin = 1` on axis 1 and `P gain = 2` on no axis
- **THEN** `vin`'s axis cell shows `1` and `gain`'s is empty

#### Scenario: Settings of one entry on different axes
- **WHEN** a model entry for `__RV1` has lines `position` and `tol`, and the user puts `position` on a new axis and `tol` on another new axis
- **THEN** the sweep has two axes, on `{"model": "__RV1", "param": "position"}` and `{"model": "__RV1", "param": "tol"}`

#### Scenario: Nominal filled from the netlist
- **WHEN** on a study of `attenuverters` a part entry for `Rnb1` has an empty `[value]` line and the user puts it on a new axis
- **THEN** the line's value becomes `100k`, as in the netlist, and the axis's only value is `100k`

#### Scenario: Swept line needs a nominal value
- **WHEN** a swept `.param` line `vin` has its value cleared and the user saves
- **THEN** the line is highlighted as missing a setting, the save fails with an error naming `vin`, and the file is unchanged

#### Scenario: Back to fixed removes an emptied axis
- **WHEN** the sweep has axes 1 (`vin`), 2 (`pos`) and 3 (`R5`), and the user sets `pos` to Fixed
- **THEN** the sweep has two axes, `vin` then `R5`, and `R5`'s axis cell shows `2`

#### Scenario: Renaming follows the line
- **WHEN** a part entry's ref `R5` is swept by `{"ref": "R5", "field": "value", "name": "Rtop"}` and the user changes the entry's target to `R7`
- **THEN** the sweep target becomes `{"ref": "R7", "field": "value", "name": "Rtop"}`

#### Scenario: Removing the entry removes its targets
- **WHEN** a model entry for `__RV1` has `position` on axis 1 and `tol` on axis 2 with `vin`, and the user removes the entry
- **THEN** axis 1 is removed and the remaining axis has only `vin`

### Requirement: Sweep section
The Sweep section SHALL be shown for `op`, `tran` and `ac` studies. When the study has no sweep, it SHALL show only the hint "Choose an axis in a parameter's axis cell to sweep it." Otherwise it SHALL list the axes in order, one block per axis. An axis block's first row SHALL hold:
- a drag handle, reordering axes with the same pointer and keyboard behaviour as parameter entries (see "Reordering parameter entries");
- an enable toggle (see "Enable toggle");
- the axis number;
- for an axis with one target, the target's label input followed by its column name as read-only text (see "Labels and column names"); for an axis with several targets, each target's display name, joined with `, `, as read-only text;
- a remove button showing `delete`, with the accessible name and tooltip "Remove axis <n>", which removes the axis, leaving its lines fixed.

The first row SHALL NOT show a separate point count. The label input SHALL keep a usable width when the panel is narrow; the column name text SHALL shrink first, ending in an ellipsis, with the full name in its tooltip.

**Enable toggle.** The toggle SHALL be icon only, showing `check_box` while the axis is enabled and `check_box_outline_blank` while it is disabled, styled like the section's other icon controls. It SHALL be reachable with Tab, SHALL toggle on a click, Space or Enter, and SHALL expose the checkbox role with its state as checked or unchecked, the accessible name "Enable axis <n>", and a tooltip saying what toggling it does. The section SHALL NOT show a native checkbox.

**Second row.** An axis with one target (`lin`, `log`, `step` or `list`) SHALL always show its value editing on its second row, aligned under the label input, and SHALL have no fold toggle. An axis with several targets (a zipped axis) SHALL have a fold toggle at the start of its second row, under the enable toggle. The fold toggle SHALL be icon only, with the accessible name "Edit axis <n>" while folded and "Fold axis <n>" while open, and SHALL report its state through `aria-expanded`. While a zipped axis is folded, its second row SHALL show a one-line summary of its table after the fold toggle. While it is open, its table SHALL follow the toggle.

**Folding.** A zipped axis SHALL start folded when a config is loaded. An axis that becomes zipped during the session, when a line is put on it, SHALL start open. Toggling SHALL NOT change the study, and SHALL NOT be remembered across reloads. A zipped axis's summary SHALL read `list: (<a1>, <b1>, …), (<a2>, <b2>, …), (<a3>, <b3>, …)[, …] <n>pts`. That is its first 3 rows, each holding one value per target in target order, followed by `, …` when there are more rows. It SHALL shrink first when the panel is narrow, ending in an ellipsis, with the full summary in its tooltip. One point SHALL read `1pt`, and a count that cannot be worked out `?pts`.

A disabled axis SHALL be shown dimmed, except for its drag handle, enable toggle, fold toggle and remove button. It SHALL keep its targets, values and position, and be saved with `"enabled": false`. Enabling it SHALL save it without `enabled` or with `"enabled": true`. Every edit in the section SHALL be an unsaved edit.

**Values.** An axis with one target SHALL offer the modes `lin`, `log`, `step` and `list`. `lin` and `log` SHALL show `start`, `stop` and `num` inputs, and save as `start`, `stop`, `num` and, for `log`, `"scale": "log"`. `step` SHALL show `start`, `stop` and `step` inputs. The mode picker and these inputs SHALL be on the axis's second row. `list` SHALL show the values on that row as one text input of comma-separated values, after the mode picker; committing it SHALL drop empty items. Only a comma outside any `{…}` expression and outside any `(…)` SHALL separate items, so a comma inside an expression such as `{max(n,m)*1k}` SHALL stay part of its item, and committing the text the input shows SHALL give back the same items. An axis with several targets SHALL always use a list, shown when open as a table with one column per target, and one row per point, with a "+ point" row at its end. Each column SHALL be headed by the target's label input above its column name as read-only text. Each table row SHALL have a remove button.

On an axis's second row, the mode picker SHALL be as tall as the inputs, and the range inputs SHALL share the row's width so that the rightmost ends where a list input would. A focused input or picker in the section SHALL be marked inside its own box, as in the dense tables (see the parameter grid), with no outer focus ring.

A range input SHALL be highlighted as an error once committed when it cannot be used: a `start`, `stop` or `step` that does not read as a SPICE number, or a `num` that is not a whole number of at least 2. An empty list SHALL be highlighted the same way.

**Number display.** A value saved as a JSON number SHALL be shown as JSON writes it, except that a nonzero number smaller than 1e-2 in size SHALL be shown in scientific notation (e.g. `0.0001` as `1e-4`). Text values SHALL be shown as given. This applies to the range inputs, list inputs, table cells and summaries.

A list item the user has not edited SHALL be saved as it was loaded; in a comma-separated list, an item whose text is unchanged counts as not edited, even when the items around it change. An edited item SHALL be saved as a JSON number when its text is a plain decimal number, and as text otherwise.

**Changing mode.** Changing a range (`lin`, `log` or `step`) to `list` SHALL write out the range's values as the list. Changing between range modes SHALL keep `start` and `stop`. Changing `list` to a range mode SHALL keep the first and last values as `start` and `stop` when they read as SPICE numbers, and leave the inputs empty otherwise.

**Adding a target.** When a line is put on an existing axis (see "Sweep axis assignment"), a range axis SHALL first become a list of its values. The new target's column SHALL then be filled with the line's value on every row. When an axis is left with one target, its table SHALL become that target's list, shown on its second row.

**Labels and column names.** Each target's label input SHALL show its `label`, with the placeholder `label` while it has none. The input's accessible name SHALL be "Label of <column name>". Committing text SHALL save it, with leading and trailing whitespace removed, as the target's `label`. Committing empty or whitespace-only text SHALL remove `label`. The target's column name (its `name` when it has one, otherwise the generated name, see "Sweep targets") SHALL be shown next to the label input as read-only text that cannot be focused for editing. The section SHALL NOT edit a target's `name`. A `name` loaded from the config SHALL be shown as the column name and saved unchanged. When a target has a `name`, the column name's tooltip SHALL also give the generated name. A column name that equals another target's column name in any axis, `point`, `time`, `frequency`, or a probe's column SHALL be highlighted as an error, with a tooltip saying what it clashes with and that the target's `name` can be changed in the config file.

**Point count.** The section summary SHALL be the point count of the enabled axes: `<n> points` for one enabled axis (e.g. `11 points`, or `1 point`), and `<n1> × <n2> × … = <N> points` for several. An axis whose count cannot be worked out from its inputs SHALL count as `?`, and the total SHALL then be `?`. With no axes the summary SHALL be `(none)`, and with every axis disabled it SHALL be `off`. When the total is more than 100, the summary SHALL be highlighted as a warning, with a tooltip saying that a sweep of more than 100 points needs `--force-sweep` to run.

#### Scenario: Axis blocks in order
- **WHEN** a study's sweep has an axis on `vin` with `"values": [-5, 0, 5]` and an axis on `__RV1.position` with `"start": 0, "stop": 1, "num": 11`, and the config has just loaded
- **THEN** the section shows axis 1 as an empty label input and `vin`, with the mode `list` and the values `-5, 0, 5` on its second row. Axis 2 shows an empty label input and `__RV1.position`, with the mode `lin`, start `0`, stop `1` and num `11` on its second row. Neither axis has a fold toggle, and the summary is `3 × 11 = 33 points`

#### Scenario: Set a label
- **WHEN** the user types `  Gain pot ` in the label input of the axis on `{"model": "__RV8", "param": "position"}` and commits it
- **THEN** the target is saved as `{"model": "__RV8", "param": "position", "label": "Gain pot"}`, and `__RV8.position` is still shown, read-only, next to the input

#### Scenario: Clear a label
- **WHEN** a target has `"label": "Gain pot"` and the user clears its label input and commits it
- **THEN** the target is saved without `label`

#### Scenario: Column name is not editable
- **WHEN** a sweep has the target `{"param": "vin", "name": "Vin"}`
- **THEN** the section shows `Vin` as read-only text with a tooltip that also gives `vin`, offers no input for it, and saving keeps `"name": "Vin"`

#### Scenario: Zipped axis folded on load
- **WHEN** a config loads with an axis on `R5` and `R6` with `"values": [[1000, "10k"], [2000, "10k"], [3000, "10k"], [4000, "10k"]]`
- **THEN** axis 1's first row shows `R5, R6`, and its second row shows the "Edit axis 1" toggle under the enable toggle, followed by `list: (1000, 10k), (2000, 10k), (3000, 10k), … 4pts`

#### Scenario: Open an axis
- **WHEN** the user activates "Edit axis 1" on that study
- **THEN** the summary is hidden, the toggle becomes "Fold axis 1" with `aria-expanded` true, and the table shows columns headed by a label input over `R5` and a label input over `R6`, with 4 rows and a "+ point" row

#### Scenario: Enable toggle by keyboard
- **WHEN** the user tabs to "Enable axis 1", which shows `check_box` and is announced as checked, and presses Space
- **THEN** it shows `check_box_outline_blank`, is announced as unchecked, and axis 1 is dimmed

#### Scenario: Comma-separated list
- **WHEN** axis 1 is a `list` and the user types `1, 2.2, 4.7k` in its values input and commits it
- **THEN** the saved `values` are `[1, 2.2, "4.7k"]`

#### Scenario: Comma inside an expression
- **WHEN** axis 1 is a `list` and the user types `1k, {max(n,m)*1k}, 4k` in its values input and commits it
- **THEN** the saved `values` are `["1k", "{max(n,m)*1k}", "4k"]`, and the input shows `1k, {max(n,m)*1k}, 4k`

#### Scenario: Whole number required for num
- **WHEN** the user types `2.5` in a `lin` axis's num input and leaves it
- **THEN** the num input is highlighted as an error

#### Scenario: Small numbers in scientific notation
- **WHEN** an axis has `lin` start `100u`, stop `300u`, num `3`, and the user changes its mode to `list`
- **THEN** its saved `values` are `[0.0001, 0.0002, 0.0003]` and its values input shows `1e-4, 2e-4, 3e-4`

#### Scenario: Disable an axis
- **WHEN** the user turns off "Enable axis 1" on that study and saves
- **THEN** axis 1 is dimmed, its values and position are kept, the summary is `11 points`, and the saved axis has `"enabled": false`

#### Scenario: Reorder axes
- **WHEN** the user drags axis 2's handle above axis 1
- **THEN** `__RV1.position` is axis 1 and `vin` is axis 2, in the section and in the parameter grid's axis cells

#### Scenario: Range written out as a list
- **WHEN** an axis has `lin` start `0`, stop `1`, num `3`, and the user changes its mode to `list`
- **THEN** its list is `0`, `0.5`, `1`

#### Scenario: Zipping turns a range into a table
- **WHEN** axis 1 is on `R5` with `step` start `1k`, stop `3k`, step `1k`, and the user puts the line `E R6 [value] = 10k` on axis 1
- **THEN** axis 1 is open, with a fold toggle, and shows a table with columns `R5` and `R6` and rows (`1000`, `10k`), (`2000`, `10k`), (`3000`, `10k`)

#### Scenario: Unedited values keep their type
- **WHEN** a sweep loaded with `"values": [0, "10k"]` is saved after the user edits only its label
- **THEN** the saved `values` are `[0, "10k"]`

#### Scenario: Column name clash
- **WHEN** a config has a sweep with `{"model": "__RV1", "param": "position", "name": "pos"}` and `{"model": "__RV2", "param": "position", "name": "pos"}`
- **THEN** both column names are highlighted as errors with a tooltip saying `pos` is used twice and that `name` can be changed in the config file

#### Scenario: Large sweep warned
- **WHEN** the enabled axes have 11 and 11 points
- **THEN** the summary is `11 × 11 = 121 points`, highlighted as a warning

### Requirement: Unlinked sweep targets
A sweep target that matches no setting line of the parameter grid SHALL be shown in the Sweep section highlighted as a warning, with the tooltip "No parameter sets <column name>; add one so its nominal value is shown." and an "Add parameter" action. That action SHALL add a setting line that matches the target, to the study's existing entry for that target when there is one and otherwise to a new entry at the end of `parameters`, with its value filled from the netlist information when that has one. Loading a config SHALL NOT add lines or change its sweep, and saving SHALL keep unlinked targets as they are.

#### Scenario: Hand-written sweep shown unlinked
- **WHEN** a config whose study has no `parameters` and a sweep axis on `{"ref": "R5", "field": "value"}` is loaded
- **THEN** the target is highlighted as unlinked in the Sweep section, and the config has no unsaved edits

#### Scenario: Add the missing parameter
- **WHEN** the user activates "Add parameter" on that target in a study of a netlist where `R5` is `10k`
- **THEN** the grid gains `E R5 [value] = 10k` with axis cell `1`, and the target is no longer highlighted

### Requirement: Sweep run resource
When the UI runs the sweep of a study that has at least one enabled sweep axis, the server SHALL run the study's sweep in the background with the same execution as `spiceanalyst run --study <id> --sweep`: one point at a time, in point order, with a failing point not stopping later points. Each run SHALL use the saved config as it was when the run started; saving the config during the run SHALL NOT change it.

**Starting.**
- A run request SHALL run the study's sweep unless it sets `nominal` to true; a `nominal` request SHALL run the study once with its `parameters`, as for a study without a sweep.
- A sweep run request SHALL return at once with `{"id", "name", "status": "running", "type", "sweep": {"sweep_id", "total"}}`. `sweep_id` is new and unique for the life of the server process, and `total` is the number of points.
- When the study's enabled axes have more than 100 points, the server SHALL refuse the run unless the request sets `force` to true. The refusal SHALL name the point count, and no point SHALL run.
- A study SHALL have at most one run in progress, identified by project path and study id. A request to run a study that is still running SHALL be refused with an error saying it is running.
- A sweep that fails before any point runs (for example, its netlist cannot be loaded) SHALL end with status `error` and the error message.

**Progress.** A progress request for a `sweep_id` SHALL return:
- `state`: `running`, `done`, `cancelled` or `error`;
- `total`;
- `done`: the number of points finished;
- `failed`: the number of failed points;
- `results`: the finished points, each `{"point", "values", "status", "error"?}` as in the CLI's JSON report.

The request MAY ask only for results after a given point count. For an `op` study, each finished `ok` point SHALL also carry `probes`: `{"voltage": {...}, "current": {...}}` with its probed values. For a `tran` or `ac` study, each finished `ok` point SHALL carry a `run_id` and the summary a single `tran` or `ac` run returns (see "Tran run resource" and "AC run resource"). The waveform, measure and CSV requests SHALL accept that `run_id` as they accept a single run's.

**Cancelling.** A cancel request SHALL stop the run after the point that is running; no later point SHALL start. The finished points SHALL be kept, and the run SHALL end in state `cancelled`. Cancelling a run that has ended SHALL change nothing.

**Ending.** When the run ends, its status SHALL be `ok` unless every point that ran failed, or the run failed before any point; then it is `error`.

**What is kept.** A study's sweep run, with its points' data, SHALL be kept as that study's latest run, in server memory only. Starting any new run of the study, swept or not, SHALL discard it and its point runs, and their ids SHALL then be reported as not found. Stopping the server SHALL cancel runs in progress.

#### Scenario: Start a sweep
- **WHEN** the UI runs a `tran` study whose sweep has one enabled axis with values `1k`, `2k` and `3k`
- **THEN** the response has status `running`, a `sweep_id` and `total` 3, and progress requests then report `done` rising to 3 and state `done`

#### Scenario: Points of a tran sweep can be plotted
- **WHEN** that sweep has finished and point 2 is `ok`
- **THEN** point 2's entry has a `run_id`, and a waveform request for that `run_id` returns its probes' samples

#### Scenario: Cancel keeps finished points
- **WHEN** a sweep of 9 points (numbered 0 to 8) is cancelled while point 3 runs
- **THEN** point 3 finishes, no further point runs, the state is `cancelled`, and points 0 to 3 are in the results

#### Scenario: Large sweep needs force
- **WHEN** the UI asks to run a study whose enabled axes have 11 × 11 points, without `force`
- **THEN** the server refuses with a message naming 121 points, and no point runs

#### Scenario: One run per study
- **WHEN** a request asks to run a study whose sweep is still running
- **THEN** the server refuses it, and the running sweep continues

#### Scenario: Edits during a run
- **WHEN** the user changes and saves an axis's values while that study's sweep runs
- **THEN** the run continues with the values it started with

#### Scenario: A new run replaces the sweep
- **WHEN** a study's sweep has finished and the study is run again
- **THEN** the earlier sweep's `sweep_id` and point `run_id`s are reported as not found

### Requirement: Sweep progress and cancel
While a study's sweep runs, its status SHALL be running, and its values tile SHALL show the progress as `Point <done> of <total>` with a progress bar and a Cancel button. The study list's Run sweep action and the tab's Run sweep action for that study SHALL be replaced by a Cancel action with the accessible name "Cancel <study name>". The UI SHALL update the progress and the points table at least once a second while the run is in progress. Cancelling SHALL send a cancel request. A cancelled run SHALL show `Cancelled after <done> of <total> points` above its points table. A run's status SHALL be `ok` or `error` as the server ends it.

Running a single sweep study SHALL release the UI once the sweep has started. While it runs, the user MAY edit and save the config, view other studies' results, and run other studies. Switching to another project SHALL stop following the project's sweeps and SHALL NOT cancel them. They SHALL continue on the server, and reopening the project SHALL reattach to them (see "Restoring results on open").

#### Scenario: Progress shown
- **WHEN** a 9-point sweep has finished 3 points
- **THEN** its values tile shows `Point 3 of 9` with a progress bar, three rows in its points table, and a Cancel button

#### Scenario: Other studies run meanwhile
- **WHEN** study `a`'s sweep is running and the user runs `op` study `b`
- **THEN** `b` runs and shows its result while `a`'s sweep continues

#### Scenario: Cancel from the tab
- **WHEN** the user activates "Cancel a" on the running sweep of study `a`
- **THEN** the sweep stops after its current point and shows `Cancelled after <n> of 9 points` with the finished points

#### Scenario: Switching projects leaves a sweep running
- **WHEN** study `a`'s sweep is running, and the user opens another project and then reopens `a`'s project
- **THEN** `a`'s sweep has kept running, and its values tile shows its progress or its finished points

### Requirement: Sweep point limit confirmation
Before running a study whose enabled axes have more than 100 points, the UI SHALL ask for confirmation, naming the study and its point count. Confirming SHALL run it with `force`. Declining SHALL leave the study unrun: its previous result is kept, and a batch continues with its next study.

#### Scenario: Confirm a large sweep
- **WHEN** the user runs a study with 121 points and confirms
- **THEN** the sweep runs with all 121 points

#### Scenario: Decline a large sweep
- **WHEN** the user runs a study with 121 points and declines
- **THEN** nothing runs and the study keeps its previous result

### Requirement: Sweep points table
A swept study's values tile SHALL show a points table with one row per finished point, in point order:
- **Columns:** `point`, one column per swept target headed by its display name (see "Sweep axis display names"), with its column name in the header's tooltip, and a status column showing `ok` or the point's error.
- **`op` study:** the table SHALL also have one column per probe, labelled as in "Results display" (`<net>` in volts, `I(<entry>)` in amperes), filled for each `ok` point.
- **`tran` or `ac` study:** the table SHALL have no probe columns. Its rows SHALL NOT be selectable: clicking a row or pressing a key on it SHALL NOT change what any waveform tile plots (see "Sweep role bar").

A failed point's row SHALL be highlighted as an error, with the error message in its status cell. A run that ended in `error` before any point ran SHALL show its error in place of the table. When an `op`, `tran` or `ac` sweep study runs and its tab has no values tile, the UI SHALL add one, as it does for an `op` study (see "Values tile").

#### Scenario: op sweep table
- **WHEN** an `op` study probing `/out` sweeps `vin` over `1`, `2` and `3` and every point succeeds
- **THEN** its values tile shows rows for points 0, 1 and 2 with `vin` `1`, `2`, `3` and each point's `/out` voltage

#### Scenario: Failed point shown
- **WHEN** point 1 of that sweep fails with "ngspice exited with status 1"
- **THEN** its row is highlighted as an error with that message, and points 0 and 2 show their values

#### Scenario: tran sweep gets a values tile
- **WHEN** a `tran` sweep study runs and its tab has only waveform tiles
- **THEN** a values tile with the points table is added to the tab

#### Scenario: Rows do not pick a point
- **WHEN** a `tran` sweep has finished and the user clicks the row of point 2
- **THEN** no waveform tile of the study changes what it plots, and no row is shown as selected

#### Scenario: Labelled column header
- **WHEN** an `op` sweep ran with the target `{"param": "vin", "label": "Input"}`
- **THEN** that column's header reads `Input`, with the tooltip `vin`

### Requirement: Sweep curves resource
The server SHALL provide `POST /api/sweeps/<sweep_id>/curves`, which returns one probe's curves for several points of a `tran` or `ac` sweep, resampled onto one x array that every curve shares, for a plot of a given pixel width.

**Request.** The body SHALL hold:
- `probe` and `kind` (`voltage` or `current`, default `voltage`);
- `points`: from 1 to 200 point numbers of the sweep;
- `width`: the plot width in pixels, from 1 to 10000;
- for a `tran` sweep, `t0` and `t1`; each defaults to the earliest first time or latest last time of the requested points that have data;
- for an `ac` sweep, `f0`, `f1` and `scale` (`log` or `lin`, default `log`), taken as for "Windowed AC data".

**Response.**
- `sweep_id` and the window used (`t0` and `t1`, or `f0`, `f1` and `scale`);
- `decimated`: whether any curve was reduced;
- `x`: the shared array, in non-decreasing order, with at most `2 × width + 2` entries;
- `curves`: one entry per requested point, in request order, each with its `point` and either its values or a `status`:
  - for a `tran` point, `values`, the same length as `x`;
  - for an `ac` point, `magnitude` and unwrapped `phase` in degrees, each the same length as `x`;
  - for a point that failed, `status` `error` with its `error` message, and no values;
  - for a point that has not finished, `status` `pending`, and no values.

**Resampling.** The window SHALL be divided into `width` equal columns, equal in log10(f) on a log frequency scale.
- In a column where a curve has samples, the curve's values there SHALL include its smallest and largest sample in that column, so that peaks survive.
- In a column where a curve has no sample, its value SHALL be interpolated linearly between its neighbouring samples (in log10(f) on a log scale).
- Where `x` lies outside a curve's own first and last sample, the curve's value SHALL be `null`.

**Errors.**
- A request on a sweep that is still running SHALL be answered with the points that have finished.
- An unknown or discarded `sweep_id`, or a probe the sweep's points did not record as that `kind`, SHALL be answered "not found".
- Each of these SHALL be rejected with an error:
  - an `op` sweep;
  - an empty `points` list, or more than 200 points;
  - a point number the sweep does not have;
  - a window whose start is not less than its end;
  - window fields of the other analysis type (`f0`, `f1` or `scale` for `tran`; `t0` or `t1` for `ac`).

#### Scenario: Curves of a tran sweep
- **WHEN** a client asks for `/out` at points 0, 1 and 2 of a finished `tran` sweep, with `width` 400
- **THEN** the response has one `x` array of at most 802 entries and three curves, each with `values` as long as `x`

#### Scenario: Peak survives
- **WHEN** a point's `/out` has a one-sample spike to 5 V among 100 000 samples, and its curve is requested over the whole run with `width` 200
- **THEN** that curve's values include 5 V

#### Scenario: Zoomed in
- **WHEN** a curve is requested over a window holding 10 of its samples, with `width` 400
- **THEN** the curve has a value in every column, interpolated between those samples, and is `null` only outside its own run

#### Scenario: Failed and pending points
- **WHEN** a request names point 1, which failed, and point 5, which has not finished
- **THEN** point 1's entry has `status` `error` with its message, point 5's has `status` `pending`, and neither has values

#### Scenario: Too many points
- **WHEN** a request names 201 points
- **THEN** the server rejects it with an error and returns no curves

#### Scenario: AC curves on a log scale
- **WHEN** a client asks for `/out` at two points of an `ac` sweep with `scale` `log`
- **THEN** each curve has `magnitude` and `phase` as long as `x`, with columns equal in log10(f)

### Requirement: Sweep family CSV resource
The server SHALL provide `GET /api/sweeps/<sweep_id>/curves/csv` with query parameters:
- `probe` and `kind`;
- `point`, repeated once per point, at least once and at most 200 times;
- `column`, repeated: the target columns that name each curve;
- `f0` and `f1`, each defaulting to the first or last frequency.

**Response.** For an `ac` sweep whose requested points all finished `ok` with the same frequencies, it SHALL return the raw complex response of each point as `text/csv`, marked as a download.
- **Header row:** `frequency`, then for each point, in request order, `<probe> <names>_re` and `<probe> <names>_im`. `<probe>` is named as in "Waveform export", and `<names>` is `<column>=<value>` for each requested column, joined with a space, e.g. `/out R1=2k_re`.
- **Rows:** one per frequency with `f0 <= frequency <= f1`, at full precision.
- **File name:** `<kebab-name>_ac_<sanitized-probe>_by_<sanitized-column>.csv`. It uses the first requested column and the study's name as it was when the sweep ran.

**Errors.** Each of these SHALL be rejected with an error saying the family should be taken from the sweep's Parquet file:
- a `tran` sweep;
- requested points whose frequencies differ.

Each of these SHALL be rejected with an error:
- a requested point that failed or has not finished;
- a `column` the sweep does not have;
- no `point`, or more than 200 points.

An unknown sweep or probe SHALL be answered "not found". Exporting SHALL write no file on the server or under the root.

#### Scenario: AC family as a table
- **WHEN** a client requests `/out` at points 0 and 1 of an `ac` sweep of `R1` over `1k` and `2k`, with `column=R1`
- **THEN** the response has the header `frequency,/out R1=1k_re,/out R1=1k_im,/out R1=2k_re,/out R1=2k_im` and one row per frequency

#### Scenario: tran family refused
- **WHEN** a client requests the family CSV of a `tran` sweep
- **THEN** the server rejects it with an error pointing to the Parquet file

### Requirement: Sweep role bar
A waveform tile of a `tran` or `ac` study whose latest result is a sweep with at least one finished point SHALL show a role bar above its plot.

**Axes.** The bar SHALL offer the sweep's enabled axes as it ran.
- Each axis SHALL be named by its display name (see "Sweep axis display names"). A zipped axis is one axis, named by its targets' display names joined with `, `.
- An axis's values SHALL be those that appear in the sweep's finished points, in point order.
- A zipped axis's values are tuples, shown joined with `, `. Values SHALL be shown as in the points table.

**Short values.** In the role bar, the head label, the legend and the readout, a value that is a plain decimal number with more than 3 decimal places SHALL be shown rounded to 3 decimal places, or to 3 significant digits when its magnitude is below 0.1 (`0.56234132519` as `0.562`, `0.000123456` as `0.000123`). Other values, such as `10`, `2k` or `1e-9`, SHALL be shown as they are. The full value SHALL be in the element's tooltip. Exports (CSV headers, the PNG, file names) SHALL use full values.

**Menus.** The bar's menus (probe, family, subset and slice axis) SHALL be drop-down lists styled like the UI's other drop-down lists.

**Probe.** While the family is an axis, the bar SHALL begin with the probe the family plots: the tile's selected trace, named and coloured as its chip. When the tile has more than one trace, it SHALL be a menu of the tile's traces, and choosing one SHALL make it the selected trace. Traces SHALL be added and removed through the tile's traces menu or panel (see "Chart traces" and "Family view"), not through this menu. With one trace left, the probe SHALL be shown as its name, not a menu. In an AC tile it SHALL be followed by the trace's magnitude and phase toggles (see "AC waveform tiles").

**Roles.** Every axis SHALL have one role:
- **Family:** at most one axis. The bar's `family` menu SHALL offer `none` and each axis.
- **Slice:** every axis that is not the family. Each slice SHALL be shown, in sweep order, as a menu naming its axis followed by a stepper: a previous button, its current value, and a next button.
  - The steppers SHALL NOT wrap: the previous button is disabled at the first value, and the next button at the last.
  - Their accessible names SHALL be "Previous <axis> value" and "Next <axis> value".
  - The current value SHALL be shown in a field of fixed width, so the stepper does not move as the value changes.

**Changing roles.** Choosing an axis that already has another role SHALL swap the two roles.
- An axis that leaves the family becomes a slice at the selected curve's value (see "Family highlight and readout").
- An axis that leaves a slice for the family makes its slice value the selected curve.
- Choosing `none` turns the family axis into a slice in the same way.

**Defaults.** Until the user changes them, a tile's family SHALL be the sweep's first enabled axis, and each slice SHALL be at its first value. These defaults also apply when the tile's saved roles name an axis the sweep does not have, or a slice value it does not have.

**Family `none`.** When the family is `none`, the tile SHALL plot the single point at its slice values as a single run of the study, including its traces, readout and exports.
- Its head label SHALL name the point, e.g. `point 4: R1=2k, C1=10n`.
- When that point failed, the tile SHALL show the point's error. When it has not finished, the tile SHALL say so.

**Head label.** With a family axis, the tile's head label SHALL name the slice values, e.g. `C1=10n`.

**x-groups.** Changing a slice value SHALL set the same value on every other tile in the tile's x-group that has the same axis as a slice. A tile that joins an x-group SHALL take that group's slice values for the axes they share. Family and subset SHALL NOT be shared.

**Other behaviour.**
- Changing roles or slice values SHALL keep the tile's x range, cursors and selected trace.
- A tile of a study whose latest result is not a sweep SHALL show no role bar.

#### Scenario: Default roles
- **WHEN** a `tran` sweep of `R1` over `1k`, `2k`, `3k` and `C1` over `1n`, `10n` has finished, and the study's tile has no saved roles
- **THEN** the tile's bar shows `family: R1` and `slice: C1` at `1n`, and the tile plots three curves, one per `R1` value, at `C1` = `1n`

#### Scenario: Step a slice
- **WHEN** the user activates "Next C1 value" on that tile
- **THEN** the slice shows `10n`, the curves are those of the points with `C1` = `10n`, and the next button is disabled

#### Scenario: Swap family and slice
- **WHEN** the selected curve is `R1` = `2k` and the user chooses `C1` in the family menu
- **THEN** the family is `C1`, `R1` becomes a slice at `2k`, and the tile plots two curves, one per `C1` value, at `R1` = `2k`

#### Scenario: Family none plots one point
- **WHEN** the user chooses `none` in the family menu while the selected curve is `R1` = `3k` and `C1` is at `10n`
- **THEN** the tile plots the single point with `R1` = `3k` and `C1` = `10n`, with its traces, and its head label names that point

#### Scenario: Slices shared by the x-group
- **WHEN** two tiles of the study, for `/in` and `/out`, are in one x-group with `C1` as a slice, and the user steps `C1` to `10n` on `/in`
- **THEN** the `/out` tile's `C1` slice also shows `10n`

#### Scenario: Zipped axis
- **WHEN** a sweep zips `R1` and `C1` over `(1k, 1n)` and `(2k, 2n)` and also sweeps `V1`, and the tile's family is `V1`
- **THEN** the bar has one slice named `R1, C1` whose stepper walks `1k, 1n` then `2k, 2n`

#### Scenario: Labelled axes in the bar
- **WHEN** a finished `tran` sweep has axes on `{"model": "__RV8", "param": "position", "label": "Gain pot"}` and `{"ref": "C1", "field": "value"}`
- **THEN** the family menu offers `none`, `Gain pot` and `C1`, the slice for `C1` is named `C1`, and with family `C1` the slice stepper's buttons are named "Previous Gain pot value" and "Next Gain pot value"

#### Scenario: Remove a trace from the probe menu
- **WHEN** a family tile has traces `/in`, `/out` and `I(R1)`, with `/out` selected, and the user opens the bar's probe menu
- **THEN** the menu lists `/in`, `/out` and `I(R1)` with no `Remove` entries, choosing `I(R1)` makes it the plotted probe, and traces are removed from the tile's traces menu instead

### Requirement: Family view
While a tile's family is an axis, the tile SHALL plot one curve for each family value in its subset, at its slice values. Each curve SHALL be the tile's selected trace's probe and kind at the point whose values match. The data SHALL come from the sweep curves resource, for the tile's x range and plot width.

**Traces.** The tile's other traces SHALL be kept but not drawn. Its trace chips SHALL be replaced by the family legend (see "Family colours and legend"). Choosing family `none` SHALL show the tile's traces again. The traces menu and panel SHALL stay available, as in "Chart traces". Checking a probe SHALL first set the family to `none` (as choosing `none` in the family menu does), then add the trace. Unchecking a trace SHALL remove it without changing the family; when it was the selected trace, the next trace SHALL become the plotted probe, as in "Chart traces".

**AC.** In an AC tile, each curve SHALL show magnitude and phase in the tile's units. The selected trace's magnitude and phase toggles SHALL apply to every curve.

**Missing points.**
- A family value whose point failed SHALL draw no line, and its legend entry SHALL be marked as failed, with the error in its tooltip.
- A family value whose point has not finished SHALL draw no line until it finishes. Its legend entry SHALL be marked as pending.
- While the sweep runs, the tile SHALL add curves as their points finish.
- When no point at the slice values has finished `ok`, the plot SHALL say so.

**Subset.** The bar SHALL offer a subset menu after the family menu, with these choices:
- **All:** every family value.
- **Every nth:** every nth value, for a whole number n of at least 2, always including the first and last values.
- **Range:** the values from a chosen first value to a chosen last value.
- **Pick:** a chosen list of values.

**Thinning.**
- When All would show more than 20 curves, the tile SHALL show every nth value instead, with the smallest n that gives at most 20 curves.
- When any other subset would show more than 200 curves, it SHALL be thinned the same way to at most 200.
- When thinned, the bar SHALL show "showing <n> of <N>".

**Fitting.** Fitting the tile SHALL show the full x span of its drawn curves.

#### Scenario: Family plotted
- **WHEN** a finished `tran` sweep of `R1` over `1k`, `2k`, `3k` has a tile for `/out` with family `R1`
- **THEN** the tile draws three `/out` curves, and its legend names `1k`, `2k` and `3k`

#### Scenario: Other traces kept
- **WHEN** a tile with traces `/in` and `/out`, `/out` selected, shows a family
- **THEN** only `/out` curves are drawn

#### Scenario: Add trace off
- **WHEN** a tile with trace `/out` shows family `R1` with slice `C1=1n`, and the user checks `/in` in its traces menu
- **THEN** the family view is turned off: the tile's family is `none`, `R1` becomes a slice at the selected curve's value, and the tile draws `/out` and `/in` at that point

#### Scenario: Remove a trace in a family view
- **WHEN** a tile with traces `/in`, `/out` and `I(R1)`, `/out` selected, shows family `R1`, and the user unchecks `/out` in its traces panel
- **THEN** the family is still `R1`, and the tile plots `I(R1)` curves with `I(R1)` as the bar's probe

#### Scenario: Failed point leaves a gap
- **WHEN** the point with `R1` = `2k` failed
- **THEN** the tile draws the `1k` and `3k` curves, and the `2k` legend entry is marked as failed

#### Scenario: Curves appear while running
- **WHEN** a sweep is running and the point for `R1` = `3k` finishes
- **THEN** the tile adds the `3k` curve without the user doing anything

#### Scenario: Large family thinned
- **WHEN** the family axis has 101 values and the subset is All
- **THEN** the tile draws every 6th value plus the last, 18 curves including the first and last values, and the bar shows "showing 18 of 101"

#### Scenario: Every nth keeps the ends
- **WHEN** the family axis has 10 values and the subset is every 4th
- **THEN** the tile draws the 1st, 5th, 9th and 10th values

### Requirement: Family colours and legend
Each curve of a family SHALL be drawn in a colour chosen by its rank among the tile's shown family values. The colour scheme is one of two:

- **Gradient:** colour i of n SHALL be taken at i/(n−1) along the viridis colour map, clipped for each theme so that both ends contrast with the plot's background. A single curve takes the middle of the clipped range.
- **Categorical:** colour i SHALL be the trace palette's colour i mod 8. The line SHALL be solid for i < 8, dashed for 8 ≤ i < 16, and dotted for 16 ≤ i < 24, repeating after that.

**Default scheme.** It SHALL be gradient for a single-target axis whose values all read as SPICE numbers, and categorical otherwise. The tile's settings SHALL let the user choose either scheme for that tile.

**Legend.** It SHALL take the place of the trace chips, over the top-right corner of the plot.
- **Chips:** for categorical colours, and for gradient colours with at most 8 curves, the legend SHALL show a chip per shown family value, in family order. Each chip holds a line in the curve's colour and dash, and the value.
- **Colour bar:** for gradient colours with more than 8 curves, the legend SHALL show a colour bar. It is labelled with the family axis's name and its first and last shown values, with a mark for each shown curve.

#### Scenario: Gradient by rank
- **WHEN** a family of `R1` over `1k`, `2k`, `5k`, `100k` uses gradient colours
- **THEN** the curves take colours at 0, 1/3, 2/3 and 1 of the clipped map, in that order, whatever the gaps between the values

#### Scenario: Text axis uses categorical colours
- **WHEN** the family axis's values are `{2*R}` and `{3*R}`
- **THEN** the curves use categorical colours by default

#### Scenario: Dashes past eight
- **WHEN** a categorical family shows 10 curves
- **THEN** curves 9 and 10 repeat the first two colours, drawn dashed

#### Scenario: Colour bar for many curves
- **WHEN** a gradient family shows 12 curves
- **THEN** the legend is a colour bar labelled with the axis name and the first and last values, not 12 chips

### Requirement: Family highlight and readout
A family tile SHALL have exactly one **selected curve**: the first shown curve whose point finished `ok`, until the user selects another.
- **Selecting:** clicking a legend chip, or clicking a curve on the plot without dragging, SHALL select it. While the legend is a colour bar, clicking a mark selects its curve.
- **Highlight:** the selected curve, and only it, SHALL be highlighted: drawn thicker, with the other curves slightly dimmed. Moving the pointer over a curve, a chip or a mark SHALL NOT highlight it, nor SHALL dragging a cursor.

**Readout.** It SHALL show the selected curve only, named by its family value:
- the hover crosshair's value;
- the values at X1 and X2;
- for a `tran` tile, the gate statistics.

The X1/X2 values and gate statistics SHALL be measured exactly on the selected curve's point, as for a single run (see "X cursors").

**Selected trace.** The selected curve SHALL set the value axis that Y cursors, Shift+wheel zoom and the crosshair's horizontal line use, as the selected trace does.

**When the selection changes.** When the selected curve stops being shown (the subset or slices change), the first shown `ok` curve SHALL be selected.

#### Scenario: Readout follows the selected curve
- **WHEN** a family of `R1` over `1k`, `2k`, `3k` shows X1 and X2 and the user clicks the `2k` chip
- **THEN** the readout names `R1=2k` and shows that point's exact values at X1 and X2 and its gate statistics

#### Scenario: Hover does not highlight
- **WHEN** `2k` is selected and the pointer moves over the plot next to the `3k` curve, or drags an X cursor across it
- **THEN** the `2k` curve stays the one drawn thicker, and the `3k` curve is drawn like the other unselected curves

#### Scenario: Probe menu
- **WHEN** a family tile has traces `/in` and `/out`, with `/out` selected, and the user chooses `/in` in the bar's probe menu
- **THEN** the tile plots the family of `/in` curves, and `/in` is the tile's selected trace

#### Scenario: Magnitude only
- **WHEN** the user turns off the phase toggle next to the probe in an AC family tile's bar
- **THEN** every curve's phase line is hidden and every magnitude line is still drawn

#### Scenario: Long slice value
- **WHEN** a slice is at `0.56234132519`
- **THEN** its stepper shows `0.562`, its tooltip shows `0.56234132519`, and the head label names `n=0.562`

### Requirement: Family export
A tile showing a family SHALL offer the export menu of "Waveform export".
- **File names:** `<kebab-name>_<type>_<sanitized-probe>_by_<sanitized-column>.<ext>`, using the family axis's first column.
- **PNG:** SHALL save the tile as shown, as in "Waveform export". Its title SHALL name the study, its type, the probe, the family axis and the slice values. It SHALL include the legend as shown (chips or colour bar) and the readout as shown, in light theme colours.
- **CSV, `ac` sweep:** when every shown curve finished `ok` on the same frequencies, the menu SHALL offer **CSV (visible range)**, **CSV (whole sweep)** and, while X1 and X2 are shown, **CSV (X1–X2)**. Each saves the shown curves through the sweep family CSV resource, named by the family axis's columns.
- **Parquet instead of CSV:** for a `tran` sweep, or an `ac` family whose curves differ in frequency, the menu SHALL offer **Parquet (whole sweep)** in place of the CSV choices. It downloads the sweep's Parquet file (see "Sweep data downloads") and is disabled while the sweep runs.
- **Family `none`:** a tile with family `none` SHALL export as for a single run.

#### Scenario: PNG with legend
- **WHEN** the user exports a PNG of a 3-curve `tran` family of `R1` for `/out` of the study `Step` at `C1` = `10n`
- **THEN** the browser saves `step_tran__out_by_R1.png` showing the three curves, a chip per `R1` value, and a title naming `/out`, `R1` and `C1=10n`

#### Scenario: AC family CSV
- **WHEN** the user chooses CSV (whole sweep) on an `ac` family of `R1` for `/out`
- **THEN** the browser saves a CSV with `frequency` and a real and an imaginary column per shown `R1` value

#### Scenario: tran family offers Parquet
- **WHEN** the user opens the export menu of a finished `tran` family
- **THEN** it offers PNG and Parquet (whole sweep) and no CSV choice

### Requirement: Sweep data downloads
A swept study's values tile SHALL offer a download menu once its run has ended with at least one finished point. The menu SHALL offer:
- **Parquet**: the sweep's table;
- **Sidecar**: the `.sweep.json` file;
- **CSV**: for an `op` study only.

Each file SHALL have the content and name `spiceanalyst run --sweep` gives it for that study (`<stem>.parquet`, `<stem>.sweep.json`, `<stem>.csv`). For a cancelled run, the files SHALL hold only the points that ran. The files SHALL be kept with the run and discarded with it.

#### Scenario: Download a sweep's Parquet file
- **WHEN** a finished `tran` sweep of study `Step` is downloaded as Parquet
- **THEN** the browser saves `step_tran.parquet` with the same columns and rows `spiceanalyst run --sweep` would write for that study

#### Scenario: Cancelled run's files
- **WHEN** a 9-point sweep cancelled after 4 points is downloaded as Sidecar
- **THEN** the sidecar lists points 0 to 3

### Requirement: Results from an earlier version
When a study's latest sweep ran with a version of the study that differs from the study as it now is in the editor (saved or not), its values tile SHALL show the note "These results are from an earlier version of this study." The version a result ran with SHALL be the study as the server ran it, so the note SHALL be right for results restored after a reload. Two versions SHALL be compared by content, so that the order of an object's keys does not make them differ. The note SHALL go away when the study matches that version again, and when the study is run again.

#### Scenario: Edited after the run
- **WHEN** a sweep has finished and the user changes one of its axis values
- **THEN** the study's values tile shows that its results are from an earlier version

#### Scenario: Restored results match
- **WHEN** a sweep has finished and the user, without changing the study, reloads the page and reopens the project
- **THEN** the restored values tile shows no earlier-version note

#### Scenario: Restored results from an edited study
- **WHEN** a sweep has finished, the user changes an axis value and saves, then reloads the page and reopens the project
- **THEN** the restored values tile shows that its results are from an earlier version

### Requirement: Latest results resource
The server SHALL keep each study's latest run result, identified by project path and study id, in server memory only, whatever the study's type and whether the run succeeded or failed. A result SHALL be replaced when the study runs again and SHALL be lost when the server stops.

A request for a project's latest results SHALL return one entry per study that has a kept result, keyed by study id. Each entry SHALL hold:
- `result`: the response the run request returned when the study ran:
  - an `op` study's probed values;
  - a `tran` or `ac` study's run summary;
  - for a sweep, the start response with `status` `running`, its `sweep_id` and `total`;
  - for a failed run, `status` `error` with the error message;
- `study`: the study as it was when the run started;
- `run_id`: an identifier of this result, different for every kept result: the `run_id` of a `tran` or `ac` run, the `sweep_id` of a sweep, and an identifier the server assigns for any other result.

A run request that keeps its result SHALL return, with the response described above, a `result_id` equal to that entry's `run_id`, and the entry's `result` SHALL include it, so the page that ran the study can recognise its own result among later ones.

For a sweep, the entry SHALL also give the sweep's current `state` (`running`, `done`, `cancelled` or `error`). Its points SHALL be read through the sweep's progress request.

The results SHALL hold only studies of the requested project. A project with no kept results SHALL return an empty set. A `tran` or `ac` result's `run_id`, and a sweep's `sweep_id`, SHALL work with the run and sweep requests as they did when the run returned them.

#### Scenario: Results after runs
- **WHEN** `op` study `a` and `tran` study `b` of a project have run, and `a` failed
- **THEN** the project's latest results hold `a` with status `error` and its message, and `b` with its run summary, whose `run_id` still returns waveforms

#### Scenario: Running sweep listed
- **WHEN** study `s`'s sweep is running and the project's latest results are requested
- **THEN** the entry for `s` has status `running`, its `sweep_id` and `total`, state `running`, and the study as it ran

#### Scenario: Replaced result
- **WHEN** study `a` runs, its study is edited and saved, and it runs again
- **THEN** the latest results hold only the second run, with the edited study

#### Scenario: Other projects left out
- **WHEN** studies of projects `p` and `q` have run, and `p`'s latest results are requested
- **THEN** only `p`'s studies are listed

#### Scenario: Run response names its result
- **WHEN** `op` study `a` runs and the latest results are then requested
- **THEN** the run response's `result_id` equals the `run_id` of `a`'s entry

#### Scenario: Result identifiers
- **WHEN** `op` study `a` runs twice and `tran` study `b` runs once
- **THEN** `a`'s entry has a `run_id` different from the one it had after the first run, and `b`'s entry's `run_id` equals its run summary's `run_id`

### Requirement: Restoring results on open
When the UI opens a project or loads its config, it SHALL request the project's latest results and show each one for its study as if the study had just run, for the studies that are in the loaded config:
- the study's status SHALL be set from the result;
- its values tile SHALL show its values, its error, or its sweep's points table and progress;
- its waveform tiles SHALL plot the run, or the sweep's selected point;
- a sweep that is still running SHALL be followed as one started from this page: its progress updates and its Cancel action works.

Restoring SHALL add a tile only where running would. It SHALL NOT change the layout the user has saved, apart from adding the tiles a run adds when the study's tab has none. A result for a study id that is not in the config SHALL be ignored, and so SHALL a result whose study, as it ran, has a different type from the study in the loaded config (it ran before the study's type was changed). When the request fails, the UI SHALL show the project without results and SHALL NOT report an error beyond the message area.

#### Scenario: Reload keeps a finished sweep
- **WHEN** study `s`'s 9-point sweep has finished and the user reloads the page and reopens the project
- **THEN** `s` shows `ok`, its values tile shows all nine points without a progress bar, and its downloads work

#### Scenario: Reload reattaches to a running sweep
- **WHEN** study `s`'s sweep is at point 3 of 9 and the user reloads the page and reopens the project
- **THEN** `s` shows running, its values tile shows `Point 3 of 9` or later and keeps updating, and "Cancel s" stops the sweep

#### Scenario: Reload keeps a tran run
- **WHEN** `tran` study `tr` has run and its tab has waveform tiles for `/in` and `/out`, and the user reloads the page and reopens the project
- **THEN** the tiles plot `/in` and `/out` from that run without running it again

#### Scenario: Deleted study ignored
- **WHEN** study `a` has run, its entry is removed from the config file outside the UI, and the user reopens the project
- **THEN** no tab or result for `a` is shown and the other studies' results are

#### Scenario: Result of another type ignored
- **WHEN** `tran` study `s` has run, the user changes its type to `ac` and saves, then reloads the page and reopens the project
- **THEN** `s` shows that it has not run, no tile is added to its tab, and the other studies' results are restored

### Requirement: Op sweep plot tiles
A sweep plot tile SHALL plot probe values of an `op` study's latest sweep against one of its swept axes. It SHALL behave as a waveform tile, as described in "Waveform tile", "Chart traces", "Dragging a trace", "X-groups", "Plot navigation", "Hover crosshair", "X cursors", "Y cursors", "Cursor lines", "Plot grid", "Tile side bar and layout" and "Waveform export", with the x axis (see "Op sweep plot roles") in place of time, except as stated here and in "Op sweep plot roles", "Op sweep plot x scale", "Op sweep plot cursors and readout" and "Op sweep plot export". Where they differ, those requirements govern sweep plot tiles.

**Adding.** A sweep plot tile SHALL be added only from the tab's **+ Add tile…** (see "Workspace tiles"), starting with the chosen probe as its only trace, in a new x-group of its own, at the end of the tab's bottom-right area. Running an `op` study SHALL NOT add sweep plot tiles, and SHALL update the tab's sweep plot tiles in place.

**Traces.** A sweep plot tile's traces SHALL be probes of its study, voltages in volts and currents in amperes, on value axes as in "Waveform tile". The traces menu and panel (see "Chart traces") SHALL list the study's probes, voltages and currents together.

**Data.** The tile SHALL take each curve's values from the probe values of the sweep's finished points, with no further request to the server. While the sweep runs, the tile SHALL add each point's value as the point finishes.

**Drawing.** Each curve SHALL be drawn as straight lines joining its points in x order, with a marker at each point that finished `ok`.
- A point that failed or has not finished SHALL have no marker, and the line SHALL break there: it SHALL NOT join the points on either side of it.
- On an ordinal x scale, x order is the axis's value order (see "Op sweep plot x scale").

**Status.** In place of the plot, the tile SHALL show:
- while the study has not run since the page loaded, that it has not run yet;
- while its latest run is a sweep with no finished point, the sweep's progress;
- when its latest run was a single `op` run, that sweep plots need a sweep run;
- when its latest run failed before any point ran, the error;
- when no point at the tile's slice values finished `ok`, that there is nothing to plot at those values.

**Fitting.** Fit SHALL show the axis's full x span (on an ordinal scale, every value) and the value range of the drawn curves. While the user has not zoomed or panned since the tile's x range was last fitted, the x range SHALL be fitted again whenever points finish, including those of a new run of the sweep, so it covers every finished point.

#### Scenario: Add a sweep plot
- **WHEN** a finished `op` sweep of `R1` over `1k`, `2k`, `3k` probes `/out`, and the user chooses `/out` under **+ Add tile…**
- **THEN** a sweep plot tile for `/out` is added, plotting `/out` in volts against `R1`, with a marker at each of the three points joined by lines

#### Scenario: Run does not add sweep plots
- **WHEN** an `op` sweep study's tab has only its values tile and the user runs the study
- **THEN** the values tile shows the new points table and no sweep plot tile is added

#### Scenario: Failed point breaks the line
- **WHEN** the point with `R1` = `2k` failed
- **THEN** the tile draws markers at `1k` and `3k`, with no marker and no line between them

#### Scenario: Points appear while running
- **WHEN** a sweep plot tile is shown while its sweep runs and the point for `R1` = `3k` finishes
- **THEN** the tile adds the marker for `3k` and the line to it without the user doing anything

#### Scenario: Single run
- **WHEN** a sweep plot tile's study is run with its sweep disabled
- **THEN** the tile says that sweep plots need a sweep run, in place of the plot

### Requirement: Op sweep plot roles
A sweep plot tile whose study's latest result is a sweep with at least one finished point SHALL show a role bar above its plot. It SHALL behave as in "Sweep role bar", with these differences.

**x role.** The bar SHALL have an `x` menu offering every axis, followed by the x scale menu (see "Op sweep plot x scale"); they SHALL come after the probe (shown while the family is an axis) and before the `family` menu. Exactly one axis SHALL be x.
- The `family` menu SHALL offer `none` and every axis except x. Every axis that is neither x nor the family SHALL be a slice.
- A sweep with one enabled axis SHALL show only the `x` menu and the scale menu.

**Changing roles.** Choosing an axis that already has another role SHALL swap the two roles.
- An axis that leaves x for a slice becomes a slice at its first value.
- An axis that leaves x for the family takes the family's place, and the old family axis becomes x.
- An axis that leaves a slice or the family for x makes the old x axis take its role, at its first value when that role is a slice.

**Defaults.** Until the user changes them, x SHALL be the sweep's first enabled axis, the family its second enabled axis, or `none` when it has one, and each slice SHALL be at its first value. These defaults also apply when the tile's saved roles name an axis or a value the sweep does not have.

**Family `none`.** The tile SHALL draw each visible trace as one curve against x, at the slice values, with its trace chips. Its head label SHALL name the slice values, e.g. `C1=10n`, and nothing when there are no slices.

**Family axis.** The tile SHALL draw one curve for each family value in its subset, each the selected trace's probe and kind against x, at the slice values, as in "Family view" (subset, thinning, missing points and the probe menu), "Family colours and legend" and "Family highlight and readout". A family value with no `ok` point at the slice values SHALL draw no curve, and its legend entry SHALL be marked failed, or pending while its points have not finished.

**x-groups.** Tiles in one x-group SHALL share their slice values as in "Sweep role bar". They SHALL share the x range and the X cursors only with the tiles of the group that have the same x axis and x scale; a tile that changes its x axis or scale SHALL take the x range and X cursors of the group's tiles that have the new ones, or start fitted with its cursors off when there are none.

#### Scenario: Default roles
- **WHEN** a finished `op` sweep of `R1` over `1k`, `2k`, `3k`, `C1` over `1n`, `10n` and `V1` over `1`, `5` has a sweep plot tile with no saved roles
- **THEN** its bar shows `x: R1`, `family: C1` and `slice: V1` at `1`, and the tile draws two curves against `R1`, one per `C1` value, at `V1` = `1`

#### Scenario: One axis
- **WHEN** an `op` sweep has only the axis `R1`
- **THEN** the bar shows only `x: R1` and its scale menu, and the tile draws each trace as one curve against `R1`

#### Scenario: Swap x and family
- **WHEN** the user chooses `C1` in that tile's `x` menu
- **THEN** x is `C1`, the family is `R1`, and the tile draws three curves against `C1`

#### Scenario: Several traces with family none
- **WHEN** the tile has traces `/out` and `/in` and the user chooses family `none`
- **THEN** the tile draws a `/out` curve and an `/in` curve against x, with their chips, and the old family axis becomes a slice

#### Scenario: Group shares x range by axis
- **WHEN** two sweep plot tiles are in one x-group, one with x `R1` and one with x `C1`, and the user zooms the first
- **THEN** the second tile's x range is unchanged

### Requirement: Op sweep plot x scale
A sweep plot tile's x scale SHALL be linear, logarithmic or ordinal, chosen from the role bar's scale menu.
- **Linear:** each value is placed at its number, read as a SPICE number. Tick labels SHALL be SI-prefixed numbers without a unit (for example `500`, `1k`, `1.5k`).
- **Logarithmic:** offered only when every value of the x axis is a positive number. Ticks and labels SHALL follow the log frequency axis rules of "AC waveform tiles", without a unit.
- **Ordinal:** the axis's values SHALL be placed evenly, one step apart, in axis order (the order of the axis's values as in "Sweep role bar"). Each value SHALL have a tick and, while the labels fit, a tick label showing the value (shortened as in "Sweep role bar"); when they do not fit, labels SHALL be shown at every nth tick, with the smallest n that fits.

**Availability.** Linear and logarithmic SHALL be offered only for an axis with one target whose values all read as SPICE numbers. A zipped or text axis SHALL offer ordinal only.

**Default.** The scale SHALL be linear for an axis that offers it and ordinal otherwise. When the x axis changes, the scale SHALL become the new axis's default. A saved scale that the x axis does not offer SHALL fall back to the default.

**Navigation.** Zooming, panning and fitting SHALL work on every scale as in "Plot navigation". On a logarithmic scale they SHALL work as on an AC tile's logarithmic axis. On an ordinal scale the axis is continuous between values, so the user can zoom between them.

#### Scenario: Log scale offered
- **WHEN** the x axis `R1` has values `100`, `1k`, `10k`
- **THEN** the scale menu offers linear, logarithmic and ordinal, and choosing logarithmic places the three points one decade apart

#### Scenario: Zipped axis is ordinal
- **WHEN** the x axis zips `R1` and `C1` over `(1k, 1n)`, `(2k, 2n)` and `(4k, 4n)`
- **THEN** the scale menu offers only ordinal, and the three points are evenly spaced with tick labels `1k, 1n`, `2k, 2n` and `4k, 4n`

#### Scenario: Log not offered
- **WHEN** the x axis `vin` has values `-1`, `0`, `1`
- **THEN** the scale menu offers linear and ordinal only

### Requirement: Op sweep plot cursors and readout
A sweep plot tile SHALL have the hover crosshair, X cursors and Y cursors of a waveform tile, measured in the browser from the curves' point values, with these differences.

**Values between points.** A curve's value at an x SHALL be its value at the point there, when one finished `ok` at that x. Otherwise it SHALL be interpolated linearly between the nearest `ok` points on either side, in the plotted x (on a logarithmic scale, in log x), when they are joined by a line (see "Op sweep plot tiles"). Outside the curve's span, or across a break in its line, the value SHALL be unavailable and shown as `—`.

**Readout.**
- Its first line SHALL show X1, X2, ΔX and the Y cursors, with no 1/ΔX. On an ordinal scale it SHALL show X1 and X2 as axis values and SHALL NOT show ΔX.
- Its second line SHALL show the selected curve (with a family axis) or the selected trace (with family `none`), with its values at X1 and X2, and no gate statistics.
- A value interpolated between points SHALL be prefixed with `≈`; a value at a point SHALL NOT.

**Ordinal snapping.** On an ordinal scale, the X cursors SHALL snap to the nearest value while they are dragged and when they are placed, so their values are always points.

**Point snapping.** On a linear or logarithmic scale, an X cursor dragged to within 6 pixels of a point of the curve the readout measures SHALL snap to that point's x, the nearest such point when there are several, so the readout shows its exact value. A Y cursor dragged to within 6 pixels of the value of such a point in the visible x range SHALL likewise snap to that value. Farther from every point, a cursor SHALL stay where it is dragged.

**Crosshair.** The crosshair SHALL snap as an X cursor dragged to the pointer would: on an ordinal scale to the nearest value, and on a linear or logarithmic scale to a point of the measured curve within 6 pixels. Both of its lines SHALL be drawn at the snapped x and the curve's value there, so while it is snapped neither line moves as the pointer moves. The position field SHALL show that x and value, without the `≈` mark.

#### Scenario: Value at a point
- **WHEN** X1 is at `R1` = `2k` and the selected curve's point at `2k` gives `1.25V`
- **THEN** the readout shows `1.25V` at X1, without `≈`

#### Scenario: Interpolated value
- **WHEN** X1 is at `R1` = `1.5k`, halfway between points giving `1V` at `1k` and `2V` at `2k` on a linear scale
- **THEN** the readout shows `≈1.5V` at X1

#### Scenario: Across a failed point
- **WHEN** the point at `2k` failed and X1 is at `1.5k`
- **THEN** the readout shows `—` at X1

#### Scenario: Ordinal cursors snap
- **WHEN** the x axis is ordinal and the user drags X1 to between its 2nd and 3rd values
- **THEN** X1 sits on the nearer value, and the readout shows X1 as that value and no ΔX

#### Scenario: Cursor snaps to a nearby point
- **WHEN** the x axis is linear with points at `5k` and `10k`, and the user drags X1 to 3 pixels past `10k`
- **THEN** X1 is at `10k`, and the readout shows the curve's value there without `≈`

#### Scenario: Y cursor snaps to a point's value
- **WHEN** the measured curve has a point at `2.5V` in the visible range and the user drags Y1 to 3 pixels above it
- **THEN** Y1 is at `2.5V`

#### Scenario: Crosshair stays on an ordinal value
- **WHEN** the x axis is ordinal and the pointer moves between its 2nd value and the midpoint to its 3rd
- **THEN** the crosshair's vertical and horizontal lines both stay on the 2nd value's point

### Requirement: Op sweep plot export
A sweep plot tile that is plotting a sweep SHALL offer an export menu, as in "Waveform export".
- **File names:** `<kebab-name>_op_<sanitized-probe>_vs_<sanitized-column>.<ext>`, using the x axis's first column, followed by `_by_<sanitized-column>` for the family axis's first column while the family is an axis. With family `none` and several visible traces, their sanitized probes SHALL be joined with `_`.
- **PNG:** SHALL save the tile as shown, as in "Waveform export", with the markers. Its title SHALL name the study, its type, the probes or probe, the x axis, the family axis when there is one, and the slice values. It SHALL include the legend as shown (trace chips, family chips or colour bar) and the readout as shown, in light theme colours.
- **CSV:** the menu SHALL offer **CSV (visible range)**, **CSV (whole sweep)** and, while X1 and X2 are shown, **CSV (X1–X2)**.

**CSV content.** The file SHALL be built in the browser, writing nothing on the server or under the root.
- Its header SHALL hold one column per target of the x axis, named by its column name, then one column per drawn curve: with family `none`, each visible trace in trace order, named by its probe (`<net>` or `I(<entry>)`); with a family axis, each shown family value in family order, named `<probe> <family>=<value>`, with the family axis's column names joined with `, ` (not its labels) and the full value.
- It SHALL have one row per x value in the chosen range that has at least one point at the slice values, in x order (axis order on an ordinal scale). Each x column SHALL hold the point's value text for its target, as in the points table.
- Each curve's cell SHALL hold its value at that point, at full precision in volts or amperes without a unit, or be empty when that point failed or has not finished.
- Values SHALL NOT be interpolated.

#### Scenario: CSV with a family
- **WHEN** a sweep plot tile of study `Bias` for `/out` has x `R1` over `1k`, `2k` and family `C1` over `1n`, `10n`, and the user chooses **CSV (whole sweep)**
- **THEN** the browser saves `bias_op__out_vs_R1_by_C1.csv` with header `R1,/out C1=1n,/out C1=10n` and two rows, for `1k` and `2k`

#### Scenario: CSV with several traces
- **WHEN** the tile has family `none` and visible traces `/out` and `I(R1)`
- **THEN** the CSV's header is `R1,/out,I(R1)` and the file is named `bias_op__out_I_R1__vs_R1.csv`

#### Scenario: Failed point left empty
- **WHEN** the point with `R1` = `2k` and `C1` = `10n` failed
- **THEN** the `2k` row's `/out C1=10n` cell is empty

#### Scenario: CSV keeps column names when labelled
- **WHEN** that tile's sweep ran with `{"ref": "C1", "field": "value", "label": "Comp cap"}` as the family axis
- **THEN** the CSV header is still `R1,/out C1=1n,/out C1=10n`, and the PNG title names `Comp cap`

### Requirement: Sweep axis display names
Wherever the web UI names a swept target or axis for people, it SHALL use the target's display name (see "Sweep targets"): its `label` with leading and trailing whitespace removed, or its column name when it has no `label`. A zipped axis's name SHALL be its targets' display names joined with `, `. Labels are presentation only, so a display name SHALL be resolved by column name each time it is shown:
1. when the study in the config the UI currently holds, including unsaved edits, has a sweep target with that column name, use that target's current `label`, or the column name when it has none;
2. otherwise use the `label` recorded with the run (the study as it ran, which matches the sidecar's `columns[].label`);
3. otherwise use the column name.

A label edit SHALL therefore show at once on existing tiles and tables, without running the sweep again or saving. Which axes exist, their values, their roles and their keys SHALL still come from the sweep as it ran. This SHALL apply to:
- the sweep role bar's family, slice and `x` menus, the slice steppers' accessible names and tooltips, and the head label (e.g. `Gain pot=0.5`, `point 4: Gain pot=0.5, C1=10n`);
- the family legend's chips and colour bar label, the readout, and curve tooltips;
- PNG export titles of family and sweep plot tiles;
- the sweep points table's target column headers;
- the parameter grid's axis menu, which uses the current config's labels.

Where a display name differs from the column name, the element's tooltip SHALL also give the column name. Data SHALL stay keyed by column names. Display names SHALL NOT appear in CSV headers, download file names, the sweep CSV resources' `column` parameters or headers, stored tile roles, or the sweep's data files. Values SHALL still be matched to axes by column name. A sweep without labels SHALL look exactly as before.

#### Scenario: Labelled family legend
- **WHEN** a finished `tran` sweep of `{"ref": "R1", "field": "value", "label": "Load"}` over 12 values is shown as a gradient family
- **THEN** the colour bar is labelled `Load`, the readout names `Load=<value>`, and the family export's file name ends `_by_R1.png`

#### Scenario: Zipped labels
- **WHEN** an axis zips `{"ref": "R1", "field": "value", "label": "Rload"}` and `{"ref": "C1", "field": "value"}`
- **THEN** the role bar names the axis `Rload, C1`

#### Scenario: Label edited after the run
- **WHEN** a sweep ran with `{"ref": "R1", "field": "value", "label": "Load"}`, and the user then changes that target's label to `Rload` in the Sweep section, without saving or running the sweep again
- **THEN** the existing tiles' role bar, legend, readout and head label, and the points table header, name the axis `Rload` at once, and the tiles' roles, slices and CSV headers are unchanged

#### Scenario: Label edit does not mark results stale
- **WHEN** a sweep has finished, and the user changes, sets or clears only a sweep target's `label`
- **THEN** the "These results are from an earlier version of this study." notice is not shown, while any other edit to the study (a target's `name`, a value, a range) still shows it

#### Scenario: Label cleared after the run
- **WHEN** a sweep ran with `"label": "Load"` on `R1`, and the user clears that label
- **THEN** the tiles name the axis `R1`

#### Scenario: Column no longer in the config
- **WHEN** a sweep ran with `{"ref": "R1", "field": "value", "label": "Load"}`, and the user then sets that line to Fixed, so that no target in the current config has the column name `R1`
- **THEN** the existing tiles still name the axis `Load`, the label recorded with the run, and when the run recorded no label they name it `R1`

#### Scenario: Saved roles survive a label change
- **WHEN** a tile's family is the axis on `R1`, and the user adds `"label": "Load"` to that target and runs the sweep again
- **THEN** the tile's family is still that axis, now named `Load`

### Requirement: Parameter autocomplete in expression fields
In the config panel, every field whose value may be a SPICE brace expression SHALL offer the `.param` names in scope for the study while the user types a name inside braces. These fields are:
- in the Test harness sources section: a source's DC, AC magnitude and AC phase; each stimulus parameter; each PWL point's time and value;
- in the Parameters section: each setting value input (a part entry's `value`, `dc`, AC magnitude and AC phase, each param of a part or model entry, and a `.param` entry's value);
- in the Analysis section: `tstep`, `tstop` and `tstart` of a `tran` study, and `fstart` and `fstop` of an `ac` study;
- in the Sweep section: an axis's values list and each value cell of an axis with several targets.

No other field SHALL offer these suggestions, including fields that hold names (source names, nets, refs, models, setting and `.param` names, sweep column names), an `ac` study's point count, a sweep axis's `start`, `stop`, `step` and `num`, and simulator options.

**Names in scope.** The names offered SHALL be the names of the study's `.param` entries that are not blank, in the study's order, followed by the top-level `.param` definitions of the study's netlist (as the netlist information gives them for the study's sheet) whose names the study's entries do not already have, in netlist order. Names SHALL be compared case-insensitively and each SHALL be offered once, spelled as first found. Each suggestion SHALL show the name's value as a muted note: the value of the study's last `.param` entry with that name, otherwise the netlist's value. While the netlist is unavailable, only the study's entries SHALL be offered. In a `.param` entry's own value input, that entry's name SHALL NOT be offered.

**When the list shows.** The list SHALL be evaluated after each edit of the field's text. It SHALL show when all of these hold: the caret is inside an unclosed brace (the nearest `{` or `}` before the caret is a `{`); the text between the start of the partial name and the caret is empty or a name prefix (a letter or `_`, followed by letters, digits or `_`); the partial name is not empty or the character just before the caret is the `{`; and at least one name in scope starts with the partial name, compared case-insensitively. Otherwise the list SHALL be closed. Typing a character that cannot be part of a name (for example `*`, a space or `}`) SHALL therefore close it, and typing a name character after an operator (`{2*m`) SHALL open it again, filtered by that name. Moving the caret without editing, and leaving the field, SHALL close the list. Suggestions SHALL keep the order of the names in scope.

**Picking.** Picking a suggestion SHALL replace the whole name the caret is in or after (from its start to the end of the name characters following the caret) with the suggested name. When no `}` follows the replaced name before the next `{` or the end of the text, a `}` SHALL be inserted right after the name. The caret SHALL be placed right after the inserted name. The field's text SHALL change exactly as if the user had typed it, so the edit is an unsaved edit and the field's existing handling of the new text (including its validation highlights) applies.

**Keys.** While the list shows: ↓ and ↑ SHALL move the highlight through the suggestions, wrapping; Enter and Tab SHALL pick the highlighted suggestion and keep focus in the field; Escape SHALL close the list and leave the text unchanged, and SHALL have no other effect. With no suggestion highlighted, Enter and Tab SHALL close the list and act as they do without it. No suggestion SHALL be highlighted until the user moves the highlight with the keys or the pointer. A suggestion SHALL also be picked by clicking it. While the list is closed, the keys SHALL act as they do in the field without suggestions. The field SHALL be announced as a combo box whose expanded state follows the list, as the existing suggestion pickers are.

#### Scenario: Typing a brace offers the parameters
- **WHEN** a study has `.param` entries `n` = `1` and `m` = `2`, and the user types `{` in the DC input of a test harness source
- **THEN** a suggestion list opens under the input offering `n` and `m`, in that order, with the notes `1` and `2`

#### Scenario: Picking a parameter completes the expression
- **WHEN** the list offers `n` and `m` after `{` in the DC input, and the user presses ↓ then Enter
- **THEN** the DC input holds `{n}`, the caret is between `n` and `}`, the list is closed, and the source's DC is `{n}` as an unsaved edit

#### Scenario: Typing filters the suggestions
- **WHEN** a study has `.param` entries `n`, `m` and `R_base`, and the user types `{r` in a parameter grid value input
- **THEN** only `R_base` is offered

#### Scenario: A name after an operator
- **WHEN** the user has typed `{2*` in a stimulus parameter input, and then types `m`
- **THEN** the list is closed after `*` and opens after `m` offering `m`; picking it gives `{2*m}`

#### Scenario: Caret in the middle of an expression
- **WHEN** a field holds `{n*2}` and the user places the caret after `n`, deletes it, types `m` and picks `m`
- **THEN** the field holds `{m*2}`, with no second `}`, and the caret is after `m`

#### Scenario: Escape closes without changing the text
- **WHEN** the list is open after `{` in the `tstop` input and the user presses Escape
- **THEN** the list closes and the input still holds `{`

#### Scenario: Netlist parameters are offered
- **WHEN** a study has a `.param` entry `n` = `5`, its netlist defines top-level `.param n=2 R_base=10k`, and the user types `{` in a sweep axis's values list
- **THEN** the list offers `n` with the note `5`, then `R_base` with the note `10k`

#### Scenario: A .param value does not offer itself
- **WHEN** a study has `.param` entries `n` and `m`, and the user types `{` in the value input of `m`
- **THEN** only `n` is offered

#### Scenario: Fields that do not take expressions
- **WHEN** a study has `.param` entries `n` and `m`, and the user types `{` in a source's name, a net picker, a sweep axis's `start`, or a simulator option value
- **THEN** no parameter suggestions are shown

#### Scenario: Nothing in scope
- **WHEN** a study has no `.param` entries, its netlist defines none, and the user types `{` in a DC input
- **THEN** no suggestion list is shown

### Requirement: Copy a study
Each study list entry SHALL have a copy button immediately before its delete button, showing the `content_copy` icon, with the tooltip and accessible name "Copy <study name>". Every study SHALL have one, whatever its type; a copy of a study the UI cannot edit is likewise read-only. The button SHALL be disabled under the same conditions as the row's run and delete buttons: while a run or batch is in progress, or while that study is running or sweeping. Activating it SHALL NOT run the study and SHALL NOT need a confirmation.

Copying SHALL insert a new study directly after the original in the study list and select it. The new study SHALL be a deep copy of the original's config (its type, analysis, description, sheet, probes, parameters, sweep, sources and any fields the UI does not edit), so that editing either study afterwards SHALL NOT change the other, except that:
- it SHALL get a new `id`, generated as for an added study (see "Editing and running op and tran studies");
- its `name` SHALL be `<base> (copy)`, or, when a study already has that name, `<base> (copy N)` with the lowest whole number N from 2 up that no study's name uses. `<base>` SHALL be the original's name with a trailing ` (copy)` or ` (copy N)` removed, so that copying `X (copy)` gives `X (copy 2)` (or the next free number) and never `X (copy) (copy)`. A study with no name SHALL use `Untitled` as its base. Names SHALL be compared exactly as written.

The copy SHALL NOT take the original's result, run status, sweep progress or checked state: it SHALL show that it has not run and SHALL be unchecked. Its tab SHALL be added empty, as for a new study, and SHALL NOT copy the original's tiles or layout. Copying SHALL be an unsaved edit.

#### Scenario: Copy a study
- **WHEN** the list holds studies `A`, `B` and `C`, `B` is a `tran` study with probes, parameters, sources and a sweep, and the user activates "Copy B"
- **THEN** the list shows `A`, `B`, `B (copy)`, `C`, `B (copy)` is selected and has `B`'s type, analysis, probes, parameters, sources and sweep and a different id, and the UI shows unsaved edits

#### Scenario: Copy is independent
- **WHEN** the user copies study `B` and then adds a probe to `B (copy)`
- **THEN** `B`'s probes are unchanged

#### Scenario: Next free copy number
- **WHEN** studies `B` and `B (copy)` exist and the user copies `B`
- **THEN** the new study is named `B (copy 2)`, and copying `B` again gives `B (copy 3)`

#### Scenario: Lowest free number
- **WHEN** studies `B`, `B (copy)` and `B (copy 3)` exist and the user copies `B`
- **THEN** the new study is named `B (copy 2)`

#### Scenario: Copy of a copy
- **WHEN** studies `B` and `B (copy)` exist and the user copies `B (copy)`
- **THEN** the new study is named `B (copy 2)`

#### Scenario: Copy without an existing copy
- **WHEN** study `B (copy 4)` exists, no study is named `B (copy)`, and the user copies `B (copy 4)`
- **THEN** the new study is named `B (copy)`

#### Scenario: Results and tiles not copied
- **WHEN** study `B` has run, its tab holds waveform tiles and it is checked, and the user copies it
- **THEN** `B (copy)` shows that it has not run, is unchecked, and its tab is empty, while `B` keeps its result, tiles and checked state

#### Scenario: Copy disabled while running
- **WHEN** study `B`'s sweep is running
- **THEN** the "Copy B" button is disabled, like "Delete B", and it is enabled again once the sweep ends

#### Scenario: Saved copy runs
- **WHEN** the user copies an `op` study and saves
- **THEN** the config on disk holds both studies with different ids, and `spiceanalyst run` accepts it

### Requirement: Changing a study's analysis type
For a study of type `op`, `tran` or `ac`, the first row of the Analysis section SHALL be a **Type** select offering `op`, `tran` and `ac`, showing the study's type. The select SHALL be disabled while the study is running or its sweep is running.

**Analysis.** Choosing another type SHALL set the study's `type` to it and replace its `analysis`:
- with the analysis the study last had with that type during this session, when there is one;
- otherwise with the new type's defaults: for `tran` `{"tstep": "1u", "tstop": "1m"}`, for `ac` `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}`, the same as a new study of that type;
- for `op`, the study SHALL have no `analysis` key.

Before replacing it, the UI SHALL remember the study's current analysis (as it is, unsaved edits included) under the study and the type it is leaving. This memory SHALL be kept in the page only, per study and per type, and SHALL be lost when the page is reloaded or another project is opened. Only the study's current type's analysis SHALL be saved to the config. The study's name, description, sheet, probes, parameters, sweep and sources SHALL NOT be changed by a type change (apart from removing probes the user chooses to delete, see "Invalid AC current probes after a type change"). A type change SHALL be an unsaved edit.

**Results and tiles.** When the study has a result (from a single run or a sweep, whether it succeeded or failed), choosing another type SHALL first ask the user to confirm, saying that the study's result will be cleared and its tiles removed. If the user cancels, the select SHALL show the study's type again and nothing SHALL change. If the user confirms, or when the study has no result, the UI SHALL clear the study's result and run status (it shows that it has not run) and remove every tile from the study's tab, leaving the tab in place and empty, so that the next run adds the tiles for the new type (see "Values tile", "Waveform tile" and "AC waveform tiles"). Tiles SHALL NOT be converted to the new type. Other studies' results and tiles SHALL NOT change.

**Undo.** A type change that goes ahead SHALL be one undo step (see "Undo and redo of config actions"), labelled `change <name> to <type>`. Undoing it SHALL restore the study's type and analysis as they were before the change and, when the change cleared a result, the study's result, run status and tab tiles as they were; redoing it SHALL apply the change again, clearing them again, without asking for confirmation. A cancelled confirmation SHALL record no step. Undo and redo SHALL NOT change the analyses remembered for the session.

#### Scenario: Op to tran
- **WHEN** an `op` study with probes `/out` and `R1` is selected and the user chooses `tran` in the Type select
- **THEN** the study's type is `tran`, the Analysis section shows `tstep` `1u` and `tstop` `1m`, its summary reads `.tran 1u 1m`, its probes are unchanged, and the UI shows unsaved edits

#### Scenario: Tran to op removes the analysis
- **WHEN** the user changes a `tran` study to `op` and saves
- **THEN** the saved study has `"type": "op"` and no `analysis` key, and the Analysis summary reads `.op`

#### Scenario: Analysis remembered for the session
- **WHEN** a `tran` study has `tstep` `10u` and `tstop` `5m`, and the user changes it to `ac`, edits `fstop` to `10Meg`, then changes it back to `tran`
- **THEN** the study's analysis is `{"tstep": "10u", "tstop": "5m"}` again, and changing it to `ac` once more shows `fstop` `10Meg`

#### Scenario: Memory lost on reload
- **WHEN** the user changes a `tran` study with `tstop` `5m` to `ac`, saves, reloads the page and reopens the project, and changes the study back to `tran`
- **THEN** the study's analysis is `{"tstep": "1u", "tstop": "1m"}`

#### Scenario: Only the current analysis saved
- **WHEN** the user changes a `tran` study to `ac` and saves
- **THEN** the saved study's `analysis` is `{"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}` with no transient fields

#### Scenario: Confirm clears the result and tiles
- **WHEN** `tran` study `s` has run and its tab holds two waveform tiles, and the user chooses `ac` and confirms
- **THEN** `s` shows that it has not run, its tab is still present and holds no tiles, and running it adds the AC waveform tiles for its probes

#### Scenario: Cancel changes nothing
- **WHEN** `tran` study `s` has run and the user chooses `ac` and cancels the confirmation
- **THEN** the Type select shows `tran`, the study's analysis, result and tiles are unchanged, and no unsaved edit is added

#### Scenario: No confirmation without a result
- **WHEN** study `s` has not run and its tab holds a waveform tile the user added, and the user changes its type
- **THEN** no confirmation is asked, the type changes, and the tab is emptied

#### Scenario: Sweep result cleared
- **WHEN** `op` study `s`'s sweep has finished and the user changes it to `tran` and confirms
- **THEN** its values tile and sweep plot tiles are removed and it shows that it has not run

#### Scenario: Disabled while running
- **WHEN** study `s` or its sweep is running
- **THEN** its Type select is disabled

#### Scenario: Other studies untouched
- **WHEN** studies `a` and `b` have both run and the user changes `a`'s type and confirms
- **THEN** `b`'s result and tiles are unchanged

#### Scenario: Undo a type change restores the result
- **WHEN** `tran` study `s` with `tstop` `5m` has run and its tab holds two waveform tiles, and the user changes it to `ac`, confirms, and presses Ctrl+Z with focus outside any text input
- **THEN** `s` is a `tran` study with `tstop` `5m`, it shows its result and status again, and its tab holds the same two tiles

### Requirement: Invalid AC current probes after a type change
When the user changes a study's type to `ac` (and the change goes ahead), the UI SHALL check the study's current probes against the netlist information for the study (see "Netlist introspection for pickers" and "Pickers follow the study's sheet"). A current probe SHALL be invalid for AC when it matches, case-insensitively, one of the netlist's current probe entries that is not a branch-current entry, and is not one of the study's harness sources written as `V<name>`. A probe that matches no entry SHALL NOT be reported, and when the netlist information is unavailable no check SHALL be made; such probes are still refused when the study runs (see the `cli-node-voltage` capability's AC current rule).

When at least one probe is invalid, the Analysis section SHALL show a warning banner below the Type row listing the invalid probes as `I(<entry>)`, saying that an AC study can probe only branch currents (a voltage source, a harness source, an inductor, or an E or H source), with two actions:
- **Delete invalid probes** SHALL remove exactly those entries from the study's current probes, as an unsaved edit, and close the banner.
- **Dismiss** SHALL close the banner and change nothing.

The check SHALL run only at the moment of the type change; editing probes afterwards SHALL NOT show or update the banner. The banner SHALL also close when the study's type is changed again, when another study is selected, or when another project is opened.

#### Scenario: Device currents reported
- **WHEN** a `tran` study of a netlist with `V1`, `R1` and `Q1` probes currents `V1`, `R1` and `Q1:c`, and the user changes it to `ac`
- **THEN** a banner lists `I(R1)` and `I(Q1:c)`, and not `I(V1)`

#### Scenario: Delete invalid probes
- **WHEN** the banner lists `I(R1)` and `I(Q1:c)` and the user activates **Delete invalid probes**
- **THEN** the study's current probes are `["V1"]`, the banner closes, and the UI shows unsaved edits

#### Scenario: Dismiss
- **WHEN** the banner is shown and the user activates **Dismiss**
- **THEN** the banner closes and the study's probes are unchanged

#### Scenario: Harness source is a branch
- **WHEN** a study with harness source `in` probes current `Vin` and the user changes it to `ac`
- **THEN** no banner is shown

#### Scenario: No banner without the netlist
- **WHEN** the study's netlist is unavailable and it probes current `R1`, and the user changes it to `ac`
- **THEN** no banner is shown, and running the study reports the AC current error naming `I(R1)`

#### Scenario: No banner for other types
- **WHEN** an `ac` study probing `V1` is changed to `tran`, or a study probing `R1` is changed to `op`
- **THEN** no banner is shown

### Requirement: AC source hint after a type change
When the user changes a study's type to `ac` (and the change goes ahead) and no source in the study has an AC magnitude, the Analysis section SHALL show a note saying that the study sets no AC value on any source, so unless a source in the schematic already has one the AC response will be zero, and that an AC value can be set on a test harness source or as a source part's `ac` setting. The UI cannot see AC values written in the schematic, so the note SHALL be worded as a reminder, not as an error. A source SHALL have an AC magnitude when it is a harness source whose `AC` (key matched in any case) holds a non-empty value, or a parameter entry whose `ref` designates a voltage or current source (begins with `V` or `I`, case-insensitive) and whose `ac` setting (key matched in any case) holds a non-empty magnitude, as text, as a number, or as the `mag` of an object (see "AC values on parts and sources"). The note SHALL NOT block saving or running. It SHALL go away when a source of the study gains an AC magnitude, when the study's type is changed again, when another study is selected, or when another project is opened. It SHALL NOT be shown for a study that was loaded or added as an `ac` study.

#### Scenario: Hint without AC sources
- **WHEN** a `tran` study whose harness source `in` has no `AC` and whose parameters set no `ac` is changed to `ac`
- **THEN** the Analysis section shows the note that the study sets no AC value on any source, and the study can be saved and run

#### Scenario: No hint with a harness AC
- **WHEN** a `tran` study whose harness source `in` has `"AC": "1"` is changed to `ac`
- **THEN** no note is shown

#### Scenario: No hint with a part AC
- **WHEN** a study with the parameter entry `{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}` is changed to `ac`
- **THEN** no note is shown

#### Scenario: Hint goes away
- **WHEN** the note is shown and the user enters AC `1` on a harness source
- **THEN** the note is no longer shown

### Requirement: Undo and redo of config actions
The UI SHALL keep one undo history for the open config. Every committed change to the config SHALL be an **undo step**, recording the whole config as it was just before the change, with a label. A step SHALL be either a labelled action or an edit.

**Labelled actions.** Each of these actions SHALL record exactly one step, with the label given:
- deleting a study: `delete study <name>`;
- copying a study (see "Copy a study"): `copy study <name>`, naming the original;
- changing a study's analysis type (see "Changing a study's analysis type"): `change <name> to <type>`;
- **Delete invalid probes** (see "Invalid AC current probes after a type change"): `delete invalid probes`;
- removing a voltage or current probe with its remove control: `remove probe V(<net>)` or `remove probe I(<entry>)`;
- removing a parameter entry: `remove entry <target>`;
- removing a setting line from a parameter entry: `remove setting <name> of <target>`;
- resetting a parameter or `.param` entry to netlist values (see "Reset parameters to netlist values" and ".param entry editing"): `reset <target>`;
- removing a test harness source: `remove source <name>`;
- removing a PWL or list point from a source's stimulus: `remove point <n> of <source>`;
- removing a sweep axis: `remove sweep axis <n>`;
- removing a row of a zipped sweep axis: `remove row <n> of sweep axis <n>`;
- removing a simulator option: `remove option <name>`;
- every copy from another study, whatever is chosen at a clash (Skip, Overwrite or Keep both) or when there is no clash: `copy probes from <name>`, `copy parameters from <name>` or `copy sources from <name>`, as one step;
- moving a parameter entry: `move entry <target>`; moving a source: `move source <name>`; moving a sweep axis: `move sweep axis <n>`. Each completed drag or arrow-key press SHALL be one step.

An action SHALL record a step only when it changes the config; a cancelled confirmation, a cancelled clash choice, a cancelled drag or an action that changes nothing SHALL record none.

**Edits.** Any other change to the config (typing in a field, choosing from a picker, toggling a checkbox, adding an item) SHALL be recorded as an edit step once it is committed. A change made while focus is in a text field SHALL be committed when that field's change event fires or focus leaves it (for example on Enter, a picker choice or moving to another field), not on each keystroke, so typing in one field however slowly SHALL be one step. Any other change (a checkbox, a select, a button) SHALL be committed after 500 ms with no further change, so a burst of changes to the same item SHALL be one step. A change to another field or item SHALL first commit the pending one. A pending edit SHALL also be committed before a labelled action, an undo, a redo or a save. Changes that happen together in one action (for example a ref commit that also fills the entry's params) SHALL be one step. The edit's label SHALL be:
- `edit <field>` when the change is to one study's `name`, `description` or `sheet`, or to one analysis field (`tstep`, `tstop`, `tstart`, `uic`, `variation`, `points`, `fstart`, `fstop`), e.g. `edit tstop`;
- otherwise `edit <study name>` when the change is within one study;
- `edit settings` when it is within the simulator settings;
- `edit config` otherwise.
Labels SHALL be kept this simple; they name where the change was, not what it was.

**Keys.** Pressing Ctrl+Z (Cmd+Z on macOS) SHALL undo the most recent step not yet undone; repeated presses SHALL undo earlier steps in reverse order. Pressing Ctrl+Shift+Z or Ctrl+Y (Cmd+Shift+Z on macOS) SHALL redo the most recently undone step. While focus is in a text input, a text area or editable text, these keys SHALL be left to the browser's text undo and the history SHALL NOT act. When there is nothing to undo or redo, the keys SHALL do nothing and SHALL show no message.

**What undo restores.** Undoing a step SHALL return the config to exactly the state recorded for it, which is the state just after the previous step, so no other change is reverted with it. The config SHALL show unsaved edits unless that state equals the saved config, in which case it SHALL show none. Redoing SHALL return the config to the state it had just before the undo. Any new step, an edit included, SHALL discard every step that could be redone. An undo or redo, and loading a config, SHALL NOT itself record a step.

**Studies brought back or removed.** When an undo or redo brings back a study that the current config does not have (for example undoing a study delete), the study SHALL reappear at its position in the list with the result, run status, sweep progress and checked state it had when it was removed, and its tab SHALL reappear in the pane and at the place in that pane's strip it had, with its tiles and layout as they were. When that pane no longer exists, the tab SHALL be added at the end of the active pane's strip. When an undo or redo removes a study (for example undoing a study copy, or redoing a study delete), the study's result, status, checked state and tab SHALL go as they do when the study is deleted, and SHALL be kept with the history so that a later undo or redo brings them back. Undoing a type change SHALL bring back the study's result, run status and tab tiles that the change cleared, and redoing it SHALL clear them again.

**Selection and open choices.** After an undo or redo, the selected study SHALL stay selected while it exists. When it no longer exists, the study now at its position in the list SHALL be selected, else the last study, else none. An undo or redo SHALL close an open clash choice (see "Copy clash prompt"), the invalid AC current probes banner and the AC source hint. Which row of a table is expanded or holds focus MAY be reset by an undo or redo. The analyses remembered per study and type (see "Changing a study's analysis type") SHALL NOT be changed by an undo or redo.

**Feedback.** After an undo or redo, the top bar SHALL show a short status message, "Undone: <label>" or "Reapplied: <label>", beside the unsaved changes indicator, announced politely to assistive technology. The message SHALL NOT block other controls, SHALL be replaced by a newer one, and SHALL disappear by itself after about 4 seconds. It SHALL NOT replace or dismiss an error banner.

**Runs.** While a run or batch is in progress, or any study is running or sweeping, the undo and redo keys outside text fields SHALL change nothing and SHALL show the status message "Undo is not available while studies are running." The history SHALL be kept unchanged.

**Lifetime.** The history SHALL be kept across saves. It SHALL be cleared when a config is loaded, when the config is reloaded after a save conflict, and when another project is opened. It SHALL hold at most 100 steps; recording a step beyond that SHALL drop the oldest. Workspace actions (closing tiles, removing traces, changing the layout) SHALL NOT be undo steps, and an undo or redo SHALL NOT change the workspace except to bring back or remove the tabs and tiles described above. The UI SHALL offer no undo or redo buttons.

#### Scenario: Undo a probe removal
- **WHEN** a study's current probes are `R1` and `Q1:c`, the user removes `R1`, and presses Ctrl+Z with focus outside any text input
- **THEN** the current probes are `R1` and `Q1:c` again, in that order, and the top bar shows "Undone: remove probe I(R1)"

#### Scenario: Redo
- **WHEN** the user removes source `p12`, presses Ctrl+Z, then presses Ctrl+Shift+Z
- **THEN** `p12` is back after the undo and removed again after the redo, and the top bar shows "Reapplied: remove source p12"

#### Scenario: Ctrl+Y redoes
- **WHEN** the user removes a sweep axis, presses Ctrl+Z, then presses Ctrl+Y
- **THEN** the axis is removed again

#### Scenario: Several steps in reverse order
- **WHEN** the user removes parameter entry `R1`, then removes source `p12`, then presses Ctrl+Z twice
- **THEN** the first press brings back `p12` and the second brings back `R1` at its position

#### Scenario: Undo a study delete
- **WHEN** studies `A`, `B` and `C` are listed, `B` has run, is checked, and its tab holds two waveform tiles in the second pane, and the user deletes `B`, confirms, and presses Ctrl+Z
- **THEN** the list shows `A`, `B`, `C`, `B` shows its result and status, is checked, and its tab is back in the second pane at its place with the same two tiles and layout

#### Scenario: Declined delete records nothing
- **WHEN** the user clicks delete on study `B` and cancels the confirmation, then presses Ctrl+Z
- **THEN** nothing changes and no message is shown

#### Scenario: Undo a study copy
- **WHEN** the user copies study `B`, which selects `B (copy)`, and presses Ctrl+Z
- **THEN** `B (copy)` and its tab are gone, and the study that now follows `B` in the list is selected, or `B` when it is last

#### Scenario: Undo a type change
- **WHEN** `tran` study `s` has run and its tab holds two waveform tiles, the user changes it to `ac` and confirms, and presses Ctrl+Z
- **THEN** `s` is a `tran` study with its previous analysis, its result and status are back, and its tab holds the same two tiles

#### Scenario: Undo Delete invalid probes
- **WHEN** after a change to `ac` the user activates **Delete invalid probes**, removing `R1` and `Q1:c`, and presses Ctrl+Z
- **THEN** the current probes include `R1` and `Q1:c` again and the study is still an `ac` study

#### Scenario: Undo an Overwrite copy
- **WHEN** the current study has parameter entry `R1` with `value` `1k`, the user copies parameters from a study whose `R1` has `value` `47k` and chooses Overwrite, then presses Ctrl+Z
- **THEN** `R1` has `value` `1k` again, and the top bar shows "Undone: copy parameters from <that study's name>"

#### Scenario: Undo Keep both
- **WHEN** the user copies sources and chooses Keep both, adding `p12_copy1`, then presses Ctrl+Z
- **THEN** `p12_copy1` is gone and the other sources are as before the copy

#### Scenario: Cancelled clash records nothing
- **WHEN** a copy finds a clash and the user chooses Cancel, then presses Ctrl+Z
- **THEN** nothing changes

#### Scenario: Text fields keep their own undo
- **WHEN** the user removes a probe, then types in a source's DC input and presses Ctrl+Z there
- **THEN** only the browser's text undo happens in that input and the probe is not brought back

#### Scenario: Edits and actions undone in order
- **WHEN** the user removes probe `R1`, then changes the study's `tstop` from `1m` to `5m` and leaves the input, then presses Ctrl+Z outside any text input
- **THEN** `tstop` is `1m`, `R1` is still removed, and the top bar shows "Undone: edit tstop"; a second Ctrl+Z brings `R1` back and shows "Undone: remove probe I(R1)"

#### Scenario: Typing coalesced into one step
- **WHEN** the user types `150k` into a parameter setting, character by character, leaves the input, and presses Ctrl+Z
- **THEN** the setting returns to its value before the typing in one press, and the message reads "Undone: edit <study name>"

#### Scenario: Name edit label
- **WHEN** the user renames study `A` to `Bias`, leaves the input and presses Ctrl+Z
- **THEN** the study is named `A` and the message reads "Undone: edit name"

#### Scenario: Simulator settings edit
- **WHEN** the user changes a simulator option's value, leaves the input and presses Ctrl+Z
- **THEN** the option has its previous value and the message reads "Undone: edit settings"

#### Scenario: Move is a step
- **WHEN** a study's sources are `p12`, `n12`, and the user drags `n12` above `p12`, then presses Ctrl+Z
- **THEN** the sources are `p12`, `n12` and the message reads "Undone: move source n12"

#### Scenario: New step clears redo
- **WHEN** the user removes source `p12`, presses Ctrl+Z, removes source `n12`, then presses Ctrl+Shift+Z
- **THEN** nothing is redone and `p12` is still present

#### Scenario: Edit after undo clears redo
- **WHEN** the user removes source `p12`, presses Ctrl+Z, edits a field and leaves it, then presses Ctrl+Shift+Z
- **THEN** nothing is redone and `p12` is still present

#### Scenario: Undo across a save
- **WHEN** the user removes probe `R1`, saves, and presses Ctrl+Z
- **THEN** `R1` is back and the UI shows unsaved edits; pressing Ctrl+Shift+Z removes it again and the UI shows no unsaved edits

#### Scenario: Undo back to the saved state
- **WHEN** a config with no unsaved edits has a source removed and the user presses Ctrl+Z
- **THEN** the source is back and the UI shows no unsaved edits

#### Scenario: Cleared on load and project change
- **WHEN** the user removes a probe and then reloads the config after a save conflict, loads the config, or opens another project and comes back, and presses Ctrl+Z
- **THEN** nothing changes and no message is shown, and loading recorded no step

#### Scenario: Capped at 100 steps
- **WHEN** the user makes 101 steps and then presses Ctrl+Z 101 times
- **THEN** the first 100 presses undo the last 100 steps and the 101st does nothing, so the first step stays done

#### Scenario: Not while running
- **WHEN** a batch is running, or a study's sweep is running, and the user presses Ctrl+Z outside any text input
- **THEN** the config does not change, the top bar shows "Undo is not available while studies are running.", and once the run ends Ctrl+Z undoes the most recent step

#### Scenario: Message goes away
- **WHEN** the top bar shows "Undone: remove source p12"
- **THEN** the message disappears by itself after about 4 seconds, and other controls stay usable meanwhile

#### Scenario: Selection kept
- **WHEN** study `A` is selected, the user removes one of its sweep axes and presses Ctrl+Z
- **THEN** `A` is still selected and its axis is back

#### Scenario: Workspace actions not undone
- **WHEN** the user closes a tile and presses Ctrl+Z
- **THEN** the tile is not brought back and, when there is an earlier undo step, that step is undone instead

#### Scenario: Cmd on macOS
- **WHEN** on macOS the user removes a probe, presses Cmd+Z, then Cmd+Shift+Z
- **THEN** the probe is brought back and then removed again

### Requirement: Deep link to a project
When the page's address has a `project` query parameter, the UI SHALL open the project whose root-relative schematic path equals that value, once the project list has loaded, just as if the user had selected it. It SHALL then remove the parameter from the address without reloading, so a later reload does not override the user's choice of project.

When no listed project matches, the UI SHALL show a message naming the path and SHALL leave no project selected. A project without a config SHALL open as when selected by hand, offering to create the config.

#### Scenario: Open the linked project
- **WHEN** the page is opened at `/?project=amp.kicad_sch` and `amp.kicad_sch` is listed with a config
- **THEN** the project selector shows `amp.kicad_sch`, its config is loaded, and the address no longer has the `project` parameter

#### Scenario: Linked project has no config
- **WHEN** the page is opened at `/?project=amp.kicad_sch` and `amp.kicad_sch` is listed without a config
- **THEN** `amp.kicad_sch` is selected and the UI offers to create its config

#### Scenario: Unknown project
- **WHEN** the page is opened at `/?project=missing.kicad_sch`
- **THEN** the UI shows a message naming `missing.kicad_sch` and no project is selected

### Requirement: Requests only from loopback hosts and the server's own origin
The web server SHALL answer a request only when its `Host` header names a loopback host: `127.0.0.1`, `localhost` or `[::1]`, matched without regard to case, with or without a port. A request with any other `Host`, or with none, SHALL be rejected with status 403 and `{"error": <message>}`, whatever its path, the browser UI's own files included, and SHALL have no effect.

A request whose method is not `GET`, `HEAD` or `OPTIONS` and that carries an `Origin` header SHALL be accepted only when that origin is the server's own: `http://` followed by the request's `Host`, matched without regard to case. Any other origin, including `null`, SHALL be rejected with status 403 and SHALL have no effect. A request without an `Origin` header SHALL NOT be rejected for its origin.

The browser UI served by the server, `spiceanalyst ui`, `POST /api/shutdown` with the stop token, and `spiceanalyst mcp` SHALL keep working.

#### Scenario: Loopback hosts are answered
- **WHEN** a client requests `GET /api/info` with `Host` `127.0.0.1:8000`, `localhost:8000` or `[::1]:8000`
- **THEN** the server answers it normally

#### Scenario: Rebound host is refused
- **WHEN** a request arrives with `Host` `evil.example:8000` for `GET /api/projects`, `PUT /api/projects/config` or `GET /`
- **THEN** the server answers 403 with an error message, and no config is written

#### Scenario: Missing host is refused
- **WHEN** a request arrives with no `Host` header
- **THEN** the server answers 403

#### Scenario: Cross-site write is refused
- **WHEN** a request `POST /api/projects/run` arrives with `Host` `127.0.0.1:8000` and `Origin` `https://evil.example`, or `Origin` `null`
- **THEN** the server answers 403 and no study runs

#### Scenario: The UI's own writes are accepted
- **WHEN** the browser UI served at `http://127.0.0.1:8000/` saves a config, so the request has `Host` `127.0.0.1:8000` and `Origin` `http://127.0.0.1:8000`
- **THEN** the save is accepted

#### Scenario: Local tools without an origin are accepted
- **WHEN** `spiceanalyst ui --stop` posts to `/api/shutdown` with the stop token, or `spiceanalyst mcp` saves a config, with `Host` `127.0.0.1:<port>` and no `Origin`
- **THEN** the request is accepted

#### Scenario: Cross-site reads are not blocked by origin
- **WHEN** a `GET` request has `Host` `127.0.0.1:8000` and `Origin` `https://evil.example`
- **THEN** the origin check does not reject it; the browser's same-origin policy keeps the other site from reading the answer

### Requirement: Live update stream
The server SHALL offer a server-sent events stream, `GET /api/events?page=<page id>`, to which each open page subscribes. A page id SHALL be 8 to 64 characters from `0-9`, `a-z`, `A-Z`, `-` and `_`; a request without a valid page id SHALL be rejected with status 400. The stream SHALL be served on the loopback interface only, like the rest of the API, and SHALL use the `text/event-stream` media type.

The stream SHALL carry these events, each with a JSON object as its data:
- `hello`, sent first once the stream is open: `{"page_id"}`;
- `config`, when the config of the project the page shows has changed: `{"project", "version", "origin"}`;
- `result`, when a study of the project the page shows has a new latest result: `{"project", "study", "run_id", "origin"}`;
- `action`, a UI action for the page to carry out (see the `ui-actions` capability): `{"id", "project", "action", "study", "tile", "params"}`;
- `state`, a request for the page to report what it shows (see the `ui-actions` capability): `{"id"}`.
- `stopped`, sent last when the server is shutting down normally (stopped with Ctrl+C, a terminate signal, `spiceanalyst ui --stop` or the KiCad plugin): `{}`.

`project` SHALL be the project's root-relative schematic path, in the form the project listing gives it. `version` SHALL be the config's new version (the identifier of its content), as a load would return it, or `null` when the config file no longer exists. `study` SHALL be the study id, and `run_id` the identifier of the new result in the latest results (see "Latest results resource"). `origin` SHALL be the page id of the page whose save or run caused the event, or `null` when the change did not come from a page (the MCP server, another process). An `action` or `state` event's `id` SHALL be the request id the page replies to; in an `action` event `study` and `tile` SHALL be `null` when the action does not address one, and `params` SHALL be an object.

Actions queued for a page while it had no open stream SHALL be sent right after `hello` when its stream opens.

The server SHALL send a comment line at least every 15 seconds while the stream is open, so that a broken connection is noticed. The stream SHALL end when the server shuts down, and when it shuts down normally the server SHALL send `stopped` on every open stream before ending it.

#### Scenario: Stream opens with hello
- **WHEN** a client requests `GET /api/events?page=abc12345`
- **THEN** the response has media type `text/event-stream` and its first event is `hello` with data `{"page_id": "abc12345"}`

#### Scenario: Missing page id
- **WHEN** a client requests `GET /api/events` without a page id, or with `page=a/b`
- **THEN** the request is rejected with status 400

#### Scenario: Only the shown project's events
- **WHEN** page `p1` reports that it shows project `a.kicad_sch`, and page `p2` reports `b.kicad_sch`, and the config of `a.kicad_sch` is saved through the API
- **THEN** `p1`'s stream receives a `config` event for `a.kicad_sch` and `p2`'s stream receives none

#### Scenario: Action event
- **WHEN** page `p1` shows `a.kicad_sch` with an open stream and a client posts `fit` for tile `t1` of `a.kicad_sch`
- **THEN** `p1`'s stream receives an `action` event with that action's id, project `a.kicad_sch`, action `fit`, study `null`, tile `t1` and params `{}`

#### Scenario: Queued actions after hello
- **WHEN** an action was queued for page `p1` while its stream was closed, and `p1` opens its stream again
- **THEN** the stream's first event is `hello` and the next is that `action` event

#### Scenario: Stopped event on shutdown
- **WHEN** a page's stream is open and the server is stopped with `spiceanalyst ui --stop`
- **THEN** the page receives a `stopped` event and then the stream ends

### Requirement: Page state reporting
Each page SHALL report its state to the server with `PUT /api/pages/<page id>` and a body `{"project", "version", "unsaved"}`: the root-relative schematic path of the project it shows (`null` when none), the config version it holds (`null` when it has no config loaded), and whether it has unsaved edits. A page showing a project that has no config yet (offering to create one) SHALL report that project with version `null`, so it is sent a `config` event when the config is created. Such a page counts as a page showing the project; it SHALL reply `not_found` to a UI action, saying the project has no config yet. While a page is loading the project it opened (before its config has loaded, or before the server has said the project has no config), it SHALL report project `null`, and SHALL report the project when the load ends; a page that receives a UI action or a state request while such a load is in progress SHALL finish the load before it answers. A page SHALL report when its stream opens and whenever any of the three values changes. The server SHALL reject a project path that resolves outside the root, as for other requests.

The server SHALL keep a record for each page: its page id, project, version, unsaved flag, and whether its stream is open. A record SHALL be removed when the page reports that it closes (`DELETE /api/pages/<page id>`, also accepted as `POST /api/pages/<page id>/close` so a closing page can send it as a beacon), or when the page has had no open stream and sent no report for 150 seconds. A page in a hidden tab SHALL keep reporting its state at least once a minute while its stream is closed, so that only a page that is gone stays silent that long. `GET /api/pages` SHALL list the records as `[{"page_id", "project", "version", "unsaved", "connected"}]`. These records SHALL be the server's single source for which open pages show a project.

A page SHALL count as having unsaved edits when its config differs from the one last loaded or saved, or a field's edit (such as an open description editor) has not yet been committed.

#### Scenario: State recorded
- **WHEN** page `p1` opens its stream and reports `{"project": "a.kicad_sch", "version": "17", "unsaved": false}`
- **THEN** `GET /api/pages` lists `p1` with that project, version, `unsaved` false and `connected` true

#### Scenario: Unsaved edits reported
- **WHEN** the user of page `p1` renames a study without saving
- **THEN** the server's record of `p1` has `unsaved` true, and after the user saves it has `unsaved` false and the new version

#### Scenario: Closed page forgotten
- **WHEN** the user closes the browser tab of page `p1`
- **THEN** `p1` is no longer listed by `GET /api/pages`

#### Scenario: Page gone without closing
- **WHEN** page `p1`'s tab ends without reporting that it closes (the browser crashed or was killed), and 150 seconds pass with no stream and no report from `p1`
- **THEN** `p1` is no longer listed by `GET /api/pages`, and a UI action for its project is neither queued for it nor counted as a page showing the project

#### Scenario: Page without a config reports its project
- **WHEN** page `p1` shows `a.kicad_sch`, which has no config, and offers to create one
- **THEN** `GET /api/pages` lists `p1` with project `a.kicad_sch` and version `null`

#### Scenario: Page opened for a waiting action
- **WHEN** a client posts `select_study` for `a.kicad_sch`, which has a config, with `wait_for_page` 20, and a new page opens `a.kicad_sch` from a `?project=` link
- **THEN** the page reports project `null` until its config has loaded, then reports `a.kicad_sch` with the config's version, and the action is delivered to it and answered `applied`

### Requirement: Detecting config changes
The server SHALL send a `config` event to every page whose record shows a project and holds a version that differs from that project's config file's current version, and SHALL then record that version for the page, so each change is sent to a page once. The saving page itself SHALL be recorded with the saved version and no unsaved edits, and SHALL NOT be sent an event for its own save.

- A save through `PUT /api/projects/config` SHALL send the events before its response returns.
- A change to the config file made any other way (an editor, `git checkout`, a script, or another process writing it) SHALL be detected and sent within 2 seconds, for every project shown by at least one page.
- A config file that is removed SHALL be sent as a `config` event with `version` `null`.
- When a page reports a version that already differs from the file's, it SHALL be sent a `config` event at once.

The server SHALL check only the configs of projects that open pages show, and SHALL NOT need any watcher beyond reading those files. A change SHALL be detected by the file's content, so a rewrite that leaves the modification time unchanged SHALL still be sent, and a write that leaves the content unchanged (such as a touch) SHALL NOT be.

#### Scenario: Save by another client
- **WHEN** pages `p1` and `p2` show project `a.kicad_sch`, and `p1` saves its config
- **THEN** `p2` receives a `config` event with the new version and origin `p1`, and `p1` receives none

#### Scenario: Save through the API without a page
- **WHEN** page `p1` shows `a.kicad_sch` and a client with no page id (such as the MCP server) saves its config
- **THEN** `p1` receives a `config` event with the new version and origin `null`

#### Scenario: Outside edit
- **WHEN** page `p1` shows `a.kicad_sch` and another program rewrites `a.json`
- **THEN** within 2 seconds `p1` receives a `config` event with the file's new version and origin `null`, and receives only one such event for that change

#### Scenario: Two saves within one file-time step get different versions and both are announced
- **WHEN** pages `p1` and `p2` show `a.kicad_sch`, `p1` saves a change, and then a client with no page id saves another change whose write leaves `a.json` with the same modification time as `p1`'s
- **THEN** `p2` receives a `config` event for each save, with origin `p1` and then `null`, the second with a version different from the first, and `p1` receives the second

#### Scenario: Outside rewrite with an unchanged modification time
- **WHEN** page `p1` shows `a.kicad_sch` and another program rewrites `a.json` with different content and restores its previous modification time
- **THEN** within 2 seconds `p1` receives a `config` event with the file's new version and origin `null`

#### Scenario: Unchanged content is not announced
- **WHEN** page `p1` shows `a.kicad_sch` and another program touches `a.json`, changing its modification time but not its content
- **THEN** `p1` receives no `config` event

#### Scenario: Config removed
- **WHEN** page `p1` shows `a.kicad_sch` and `a.json` is deleted
- **THEN** `p1` receives a `config` event with `version` `null`

### Requirement: Result events
When a run through the server keeps a new latest result for a study (see "Latest results resource"), including the start of a sweep, the server SHALL send a `result` event naming the project, the study and the result's `run_id` to every page whose record shows that project, except the page that started the run. A run request SHALL name the page that sent it with the `X-Spiceanalyst-Page` header; a run without it (such as one from the MCP server) SHALL be sent to every page showing the project. A result that is not kept, because a newer run of the study has replaced it, SHALL NOT be sent.

#### Scenario: Result from the MCP server
- **WHEN** page `p1` shows `a.kicad_sch` and a client with no page id runs its study `s`
- **THEN** `p1` receives a `result` event for `a.kicad_sch`, study `s`, with the `run_id` that the latest results then give for `s`

#### Scenario: Own run not echoed
- **WHEN** pages `p1` and `p2` show `a.kicad_sch` and `p1` runs study `s`
- **THEN** `p2` receives a `result` event for `s` and `p1` receives none

### Requirement: Following config changes in the page
The page SHALL handle a `config` event for the project it shows, whose origin is not itself and whose version differs from the version it holds, as follows:
- **No unsaved edits:** the page SHALL reload the config without asking and without showing a banner. It SHALL keep the selected study while that study is still in the config (else select as loading does), the tabs, panes and tiles (removing the tabs of studies no longer in the config), and the results, run statuses, checked state and followed sweeps of studies still in the config with the same type. A run or batch in progress SHALL continue. The undo history SHALL be cleared, as when the config is loaded. The page SHALL show the brief status note "Config reloaded: changed on disk" where undo messages appear.
- **Unsaved edits:** the page SHALL keep its edits and SHALL show the "changed on disk" banner, with Reload and Overwrite, at once. Its Save SHALL still be refused as a conflict until the user chooses one of them.
- **Config removed** (`version` `null`): the page SHALL keep what it shows and report in the message area that the config no longer exists on disk.
- **Config created** (the page shows the project without a config, and the version is not `null`): the page SHALL refresh the project list and load the config as when the project is selected, so it no longer offers to create one.

The page's own saves SHALL NOT cause a reload or a banner on that page, whatever order the event and the save's response arrive in.

#### Scenario: Agent edit shown live
- **WHEN** the page shows `a.kicad_sch` with study `s` selected and no unsaved edits, and the MCP server changes study `t`'s `tstop`
- **THEN** within 2 seconds the page shows the new `tstop` for `t` without a banner, `s` is still selected, the tabs and tiles are unchanged, and the page shows no unsaved edits

#### Scenario: Unsaved edits get the banner at once
- **WHEN** the user has renamed a study without saving, and the config is changed in another tab
- **THEN** the page keeps the new name and shows "The config changed on disk since it was loaded." with Reload and Overwrite, before the user presses Save

#### Scenario: Results kept across a quiet reload
- **WHEN** `tran` study `tr` has run, its tiles plot `/out`, and the config is changed outside the page while it has no unsaved edits
- **THEN** after the reload the tiles still plot `/out` from that run and `tr` still shows `ok`

#### Scenario: Own save
- **WHEN** the user saves in the page
- **THEN** the page shows no banner and does not reload

#### Scenario: Undo after a quiet reload
- **WHEN** the user made and saved edits, then the config was changed outside the page and reloaded quietly
- **THEN** Ctrl+Z does nothing until the user makes a new change

#### Scenario: Config created by the agent
- **WHEN** the page shows `a.kicad_sch` without a config, offering to create one, and the MCP server creates its config
- **THEN** within 2 seconds the page loads the new config and shows its studies, and no longer offers to create it

### Requirement: Following results in the page
When the page receives a `result` event for a study of the project it shows, it SHALL request the project's latest results and show the entry for that study as "Restoring results on open" does, replacing the result the page showed for the study, when the entry's `run_id` is the event's and differs from the result the page shows. Tiles SHALL be added only where a run adds them, and a running sweep SHALL be followed. The page SHALL ignore the event when the study is not in its config, when the entry's study type differs from the config's, or when the page is itself running that study.

#### Scenario: Run from the agent appears
- **WHEN** the page shows `a.kicad_sch` and the MCP server runs `ac` study `f`, whose tab has no tiles
- **THEN** the page shows `f` as `ok`, adds its waveform tiles, and plots the new run

#### Scenario: Sweep from another tab followed
- **WHEN** another tab starts study `s`'s sweep
- **THEN** this page shows `s` running, its progress updates, and its Cancel action works

### Requirement: Reconnecting the live update stream
When a page's stream breaks (for example the server restarts), the page SHALL reconnect, retrying at least every 5 seconds, without user action and without reloading the browser page. When its stream opens again, the page SHALL report its state and SHALL re-check the project's config version and latest results, reacting to a changed version as to a `config` event and to a result newer than the one it shows as to a `result` event.

When the browser tab has been hidden for 30 seconds, the page SHALL close its stream, so that many open tabs do not exhaust the browser's connections to the server; it SHALL then keep its server record by reporting its state at least every 60 seconds, and SHALL reopen the stream and re-check as above when the tab is shown again.

#### Scenario: Server restarted
- **WHEN** the page shows a project with no unsaved edits, the server stops, the config file is edited, and the server is started again on the same port
- **THEN** within 10 seconds of the restart the page has reloaded the edited config without a banner

#### Scenario: Back from a hidden tab
- **WHEN** the page's tab is hidden, another client saves the project's config and runs a study, and the user shows the tab again
- **THEN** the page reloads the config (or shows the banner if it has unsaved edits) and shows the new result

### Requirement: Server stopped and connection lost notices
When the page receives a `stopped` event, it SHALL stop reconnecting and SHALL show a banner saying that the spiceanalyst server has stopped and the tab can be closed. The banner SHALL say that saved study configs are kept in the project, and that run results shown in the page are not kept by the server, so studies run again after a restart. When the page has unsaved edits, the banner SHALL instead say that they could not be saved and will be lost when the tab is closed. The banner SHALL say how to start the UI again (`spiceanalyst ui <project>` or the KiCad plugin button).

When the page's stream breaks without a `stopped` event and has not reopened within 5 seconds, or a request to the server fails because the server can't be reached, the page SHALL show a banner saying that the connection to the spiceanalyst server was lost, that the page keeps trying to reconnect, and that if the server is no longer running it can be started again with `spiceanalyst ui <project>` or the KiCad plugin button. The browser's own network error text (such as "NetworkError when attempting to fetch resource" or "Failed to fetch") SHALL NOT be shown in its place. While the server can't be reached, actions that need it (save, run, export) SHALL show the same explanation when they fail. When the stream opens again on the same server root, the banner SHALL be removed and the page SHALL re-check as described in "Reconnecting the live update stream".

When the stream reopens but the server now serves a different root (another spiceanalyst server started on the same port), the page SHALL NOT report the project as missing from disk. It SHALL stop reconnecting and show a banner saying that this address now serves a different folder, naming it, and that the page should be reloaded to use that server.

#### Scenario: Server stopped intentionally
- **WHEN** the page shows a project with no unsaved edits and the user stops the server with `spiceanalyst ui --stop`
- **THEN** the page shows that the server has stopped and the tab can be closed, that saved configs are kept and run results are not, and it stops trying to reconnect

#### Scenario: Stopped with unsaved edits
- **WHEN** the page has unsaved edits and the server is stopped with Ctrl+C
- **THEN** the page's banner says the edits could not be saved and will be lost when the tab is closed

#### Scenario: Connection lost
- **WHEN** the server process ends without a normal shutdown (for example it is killed) while a page is open
- **THEN** within 10 seconds the page shows that the connection was lost, that it keeps trying to reconnect, and how to start the server again, and no browser network error text is shown

#### Scenario: Save while the server is unreachable
- **WHEN** the connection is lost and the user clicks Save
- **THEN** the page shows the connection lost explanation, not the browser's network error text, and keeps the unsaved edits

#### Scenario: Server back
- **WHEN** the connection was lost and a server for the same root starts on the same port
- **THEN** the page removes the banner and re-checks the config and results

#### Scenario: Another server on the same port
- **WHEN** the page's server stops and a server for a different root starts on the same port
- **THEN** the page says that the address now serves a different folder and to reload, and does not say the project's config no longer exists on disk

### Requirement: Derived project files stay inside the root
The server SHALL use a project file that it finds from the schematic's path — the `<name>.json` config, the `_spice` netlist of the whole design or of a sheet, the old netlist beside the schematic, and the netlist export's target — only when that path resolves inside the root, following symbolic links (including a link whose target does not exist, and a linked `_spice` folder). A symbolic link that resolves inside the root SHALL work as the file it points to: a save SHALL write the file the link points to and leave the link in place. For a path that resolves outside the root, the server SHALL NOT read the file's content, SHALL NOT write through it or into a folder it leads to, and:
- the error SHALL name the file (root-relative), say it resolves outside the project root through a symbolic link, and say what to do: replace the link with a real file or folder, or start spiceanalyst with a root that contains its target;
- loading, saving or running the project's config SHALL fail with that error; it SHALL NOT be reported as a missing config, and the file's content SHALL NOT appear in the response;
- the project listing SHALL report such a config as present (`has_config` true), as it does a config that fails to load, so that the UI shows the load error instead of offering to create a config; a link inside the root whose target does not exist SHALL still count as no config;
- creating the project's config SHALL fail with that error and write nothing;
- the project listing SHALL report the project as having no netlist for such a netlist;
- netlist information SHALL say the netlist is unavailable, with that reason, and SHALL return none of its content; the starter study of a new config SHALL get no `parameters` from it;
- netlist status and netlist export SHALL fail with that error, and export SHALL write nothing outside the root;
- an old netlist beside the schematic that resolves outside the root SHALL NOT be reported;
- the config's version SHALL NOT be computed from such a file, so no `config` event carries it.

A config whose `project` names a schematic outside the root SHALL likewise be refused, before any file outside the root is looked at, when the server resolves its netlist, with an error saying it is outside the project root and to start spiceanalyst with a root that contains it. The netlist export's temporary file SHALL have a name that cannot be predicted, so a symbolic link planted in the `_spice` folder is never written through.

#### Scenario: Config symlinked outside the root
- **WHEN** `amp/amp.json` is a symbolic link to a JSON file outside the root and a client loads the config of `amp/amp.kicad_sch`
- **THEN** the request fails with an error saying `amp/amp.json` resolves outside the project root and to replace the link or start spiceanalyst with a root that contains its target, the response holds none of the file's content, and the status is not the missing-config one

#### Scenario: Outside config listed as present
- **WHEN** `amp/amp.json` is a symbolic link to a file outside the root and the user opens the project `amp/amp.kicad_sch` in the UI
- **THEN** the listing marks it as having a config, the UI shows the load error, and it does not offer to create a config

#### Scenario: No config created over an outside link
- **WHEN** `amp/amp.json` is a symbolic link to a file outside the root and a client creates the config of `amp/amp.kicad_sch`, or saves one with Overwrite
- **THEN** the request fails with that error, the link is unchanged, and the file outside the root is unchanged

#### Scenario: Netlist symlinked outside the root
- **WHEN** `amp/_spice/amp.cir`, or the `amp/_spice` folder, is a symbolic link that resolves outside the root
- **THEN** the listing marks the project as having no netlist, netlist information says it is unavailable because the netlist resolves outside the project root, netlist status and export fail with that error, and nothing is written outside the root

#### Scenario: Planted link at the export's temporary name
- **WHEN** `amp/_spice/.amp.cir.spiceanalyst-tmp` is a symbolic link to a file outside the root and the netlist is exported
- **THEN** the export succeeds, the file outside the root is unchanged, and `amp/_spice/amp.cir` is a regular file holding the new netlist

#### Scenario: Symlink inside the root keeps working
- **WHEN** `amp/amp.json` is a symbolic link to `shared/amp.json` inside the root
- **THEN** the config loads, runs and is listed as present, and a save writes `shared/amp.json` and leaves `amp/amp.json` a link to it

### Requirement: Saved config file encoding
A config written by the server (a save, or a new project config) SHALL be encoded as UTF-8 and SHALL use LF (`\n`) line endings on every platform, so that the same config saved on Windows and on Linux has the same bytes. A config loaded by the server SHALL be read as described in "Configuration file encoding" in the `cli-node-voltage` capability.

#### Scenario: Save on Windows
- **WHEN** a config is saved through the UI on Windows
- **THEN** the written file contains no `\r\n` and decodes as UTF-8

#### Scenario: Load a config with a byte order mark
- **WHEN** a project's config begins with a UTF-8 byte order mark
- **THEN** the server loads it as it would the same config without the mark

### Requirement: Old ngspice warning
When a study runs from the web UI with an ngspice older than 47 (see "Minimum ngspice version" in the `cli-node-voltage` capability), the run request's response SHALL carry the warning as `warning`, whether the study succeeds or fails, and for a sweep in the response that starts it. The study's latest result SHALL keep it. The response SHALL have no `warning` otherwise. While a result shown in the page has a warning, the page SHALL show it once in a banner, however many results have it, with a Dismiss button. A dismissed warning SHALL be shown again when the user next runs a study.

#### Scenario: Study fails with an old ngspice
- **WHEN** ngspice is version 44 and the user runs a study that fails because it needs 47
- **THEN** the study shows its error, and the banner names 44 and 47

#### Scenario: Sweep with an old ngspice
- **WHEN** ngspice is version 44 and the user runs a sweep
- **THEN** the response that starts the sweep has one `warning`, and the banner shows it once

#### Scenario: Supported ngspice
- **WHEN** ngspice is version 47 or later, or its version can't be read
- **THEN** the response has no `warning` and no banner is shown

