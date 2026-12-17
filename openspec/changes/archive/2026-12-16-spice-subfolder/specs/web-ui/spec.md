## MODIFIED Requirements

### Requirement: Project listing
The server SHALL list as a project each `.kicad_sch` file under the root that has a sibling `<name>.kicad_pro` (the root schematic of a KiCad project) or a sibling `<name>.json` config, giving its root-relative path and, for each, whether a sibling `<name>.json` config exists and whether its netlist `_spice/<name>.cir` exists (see the `netlist-export` capability's sheet netlist names). A `<name>.cir` beside the schematic SHALL NOT count as a netlist. A `.kicad_sch` file inside a `_spice` folder SHALL NOT be listed. A `.kicad_sch` with neither sibling, such as a sub-sheet file or a KiCad autosave copy, SHALL NOT be listed. A `.kicad_pro` without a sibling `<name>.kicad_sch` SHALL NOT be listed. kicadspice's own temporary schematic copies, made while a sheet is exported, SHALL NOT be listed. Leaving a schematic out of the listing SHALL NOT stop the other project operations from accepting its path.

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

### Requirement: Netlist introspection for pickers
For a project whose netlist resolves (by the same convention as `kicadspice run`), the server SHALL return the netlist's net names, its component designators, its models (each `.model` defined at the top level of the netlist, by name as written, with the names of the parameters written on its card, in card order), and its current probe entries: the designator of each element that can be probed for current, and, for a transistor, one entry per terminal (for example `Q1:c`, `Q1:b`, `Q1:e`), as defined by the `current-probing` capability. It SHALL also return the parameter values as written in the netlist: for each component that has named parameters on its element line (for example `XRV1 … POT_OJ R=100k POS=0.2`), those parameters, and for each model it lists, the parameters on its card, each as name to setting text in card order. A setting SHALL be returned exactly as written, without reinterpreting it (`100k` stays `100k`, `0.5u` stays `0.5u`), and a brace expression SHALL keep its braces (`{2*rr}`). A parameter written more than once on the same element or model SHALL be returned once, with its first spelling and its first setting. Components without named parameters SHALL be left out of the values. It SHALL also return the netlist's top-level `.param` definitions, each as name, spelled as written, to value text, in netlist order. The value SHALL be the one that takes effect (the last assignment when a name is assigned more than once, matched case-insensitively), returned as written by the same rule as parameter settings (a brace expression keeps its braces). `.param` definitions inside subcircuits or in included libraries SHALL be left out. A netlist without top-level `.param` definitions SHALL return none. It SHALL also return each component's value as written on its element line (the `10k` of `R1 a b 10k`, a brace expression keeping its braces), keyed by designator, for the components that have one; components without a value on their line (for example sources, diodes and subcircuit instances) SHALL be left out. The netlist SHALL be the project's `_spice` netlist; a netlist beside the schematic SHALL NOT be read. When the netlist is absent or cannot be read, the response SHALL say it is unavailable (with the reason) rather than fail the request. When it is absent and an old netlist of the same name exists beside the schematic, the reason SHALL name that file and say netlists now live in `_spice/` (export again or move it), as the `netlist-export` capability's "Netlists from before the _spice folder" requires.

#### Scenario: Nets and components listed
- **WHEN** the UI requests the netlist information for `basic_R_divider`
- **THEN** the response includes the net `/Vout`, the components `R1`, `R2` and `V1`, and the current probe entries `R1`, `R2` and `V1`

#### Scenario: Transistor terminals listed
- **WHEN** the UI requests the netlist information for a netlist containing bipolar transistor `Q1` and subcircuit instance `XU1`
- **THEN** the current probe entries include `Q1:c`, `Q1:b` and `Q1:e`, and no entry for `XU1`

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

### Requirement: Netlist export and out-of-date flag
For the open project, the server SHALL report the status (`missing`, `stale` or `current`) of the netlist for a hierarchical path, the whole design when none is given, together with whether kicad-cli is available, its version, or the reason it is not. The netlist SHALL be the one in the project's `_spice` folder. The server SHALL also export that netlist on request, by the rules of netlist export, creating the `_spice` folder when it is missing. When the netlist is `missing` and an old netlist of the same name exists beside the schematic, the status SHALL also give that old file's root-relative path. Both SHALL be confined to the server root: a schematic or netlist path outside the root SHALL be refused, and nothing SHALL be written outside it. A failed export SHALL return the error and leave the previous netlist in place.

The netlist the UI checks and exports SHALL be the selected study's: the netlist of the study's sheet, including an unsaved `sheet`, or the whole design's when the study has none or no study is selected. When a project is open, the UI SHALL show an **Export netlist** button in the header. Its tooltip SHALL name the netlist file it writes. While that netlist is `missing` or `stale`, the UI SHALL show a banner saying so with the same action, and SHALL highlight the header button:
- for `missing`: "No netlist yet", and, when an old netlist exists beside the schematic, a message naming it and saying netlists now live in `_spice/`: export again or move it there;
- for `stale`: "The schematic was saved after the netlist was exported".

While kicad-cli is unavailable, the button SHALL be disabled, its tooltip and the banner SHALL give the reason and mention `KICAD_CLI`, and the banner SHALL still tell the user to export from KiCad, saving the netlist as the file the status names (in `_spice/`).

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
