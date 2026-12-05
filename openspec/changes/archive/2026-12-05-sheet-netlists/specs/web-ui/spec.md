## ADDED Requirements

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
The netlist introspection, out-of-date status and export endpoints SHALL accept an optional hierarchical path. With one, they SHALL work on that sheet's netlist. Without one, they SHALL work on the whole design's netlist, as before. The UI SHALL pass the selected study's `sheet`, including its unsaved value, so that the net, component, current, model and parameter pickers, the parameter autopopulation, the reset to netlist values, and the test harness source warnings all use the netlist of the selected study's sheet. When the selected study's sheet changes, the UI SHALL reload the netlist information for the new sheet. Running a study SHALL use the study's sheet netlist, as `kicadspice run --study-id` would.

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

## MODIFIED Requirements

### Requirement: Project listing
The server SHALL list every `.kicad_sch` file under the root as a project, giving its root-relative path and, for each, whether a sibling `<name>.json` config exists and whether a sibling `<name>.cir` netlist exists. kicadspice's own temporary schematic copies, made while a sheet is exported, SHALL NOT be listed.

#### Scenario: Schematic with config and netlist
- **WHEN** the root contains `basic_R_divider/basic_R_divider.kicad_sch`, `.json` and `.cir`
- **THEN** the listing includes that project marked as having a config and a netlist

#### Scenario: Schematic without config
- **WHEN** a schematic has no sibling `.json`
- **THEN** the listing includes it marked as having no config, so the UI can offer to create one

#### Scenario: Temporary copies not listed
- **WHEN** the projects are listed while a sheet export has temporary schematic copies in the project's directory
- **THEN** the listing does not include them

### Requirement: Netlist export and out-of-date flag
For the open project, the server SHALL report the status (`missing`, `stale` or `current`) of the netlist for a hierarchical path, the whole design when none is given, together with whether kicad-cli is available, its version, or the reason it is not. The server SHALL also export that netlist on request, by the rules of netlist export. Both SHALL be confined to the server root: a schematic or netlist path outside the root SHALL be refused, and nothing SHALL be written outside it. A failed export SHALL return the error and leave the previous netlist in place.

The netlist the UI checks and exports SHALL be the selected study's: the netlist of the study's sheet, including an unsaved `sheet`, or the whole design's when the study has none or no study is selected. When a project is open, the UI SHALL show an **Export netlist** button in the header. Its tooltip SHALL name the netlist file it writes. While that netlist is `missing` or `stale`, the UI SHALL show a banner saying so with the same action, and SHALL highlight the header button:
- for `missing`: "No netlist yet";
- for `stale`: "The schematic was saved after the netlist was exported".

While kicad-cli is unavailable, the button SHALL be disabled, its tooltip and the banner SHALL give the reason and mention `KICAD_CLI`, and the banner SHALL still tell the user to export from KiCad.

The UI SHALL re-check the status about every 5 seconds while the page is visible, when the window regains focus, and when the selected study or its sheet changes, so that saving the schematic in KiCad flags the netlist without a page reload. It SHALL stop checking while the page is hidden. While an export runs, the button SHALL show progress and SHALL NOT accept another click. After a successful export, the UI SHALL reload the netlist's nets and components for the pickers, and clear the banner. After a failed export, it SHALL show the error. The UI SHALL NOT export automatically, and SHALL NOT change the config or any unsaved edits.

#### Scenario: Schematic saved in KiCad
- **WHEN** a project with a current netlist is open and the user saves its schematic in KiCad
- **THEN** within a few seconds the banner shows the netlist is out of date and the Export netlist button is highlighted, with no page reload

#### Scenario: Export from the UI
- **WHEN** the user clicks Export netlist on a stale project
- **THEN** the netlist file is rewritten, the banner disappears, and a net added in the schematic is offered by the probe picker

#### Scenario: Export with no netlist yet
- **WHEN** a project has no `.cir` and the user clicks Export netlist in the "No netlist yet" banner
- **THEN** the netlist is written, and the pickers offer its nets and components instead of free text only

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
- **THEN** `hier.amp.cir` is written, `hier.cir` is not touched, and the button's tooltip named `hier.amp.cir`

#### Scenario: Status follows the selected study
- **WHEN** `hier.cir` is current, `hier.amp.cir` is missing, and the user selects a study on `/amp/`
- **THEN** the "No netlist yet" banner is shown without waiting for the next periodic check

### Requirement: Config panel sections
For a study of type `op`, `tran` or `ac`, the config panel SHALL show the Name and Description fields first, followed by the Sheet field when it applies (see "Study sheet picker"). It SHALL then show these sections, each only when it applies, in this order: **Analysis** (`tran` and `ac` studies only), **Probes**, **Parameters** and **Test harness sources**.

Each section SHALL start with a title bar holding, from left to right:
- an expand/collapse toggle;
- the section title;
- a short summary of the section's contents, in muted text at the same size as the title;
- the section's actions, right-aligned.

The only section actions SHALL be the copy-from actions (see "Copy from menu"). A title bar SHALL NOT hold a control that adds an item. When the summary does not fit, it SHALL be cut short with an ellipsis, and its full text SHALL be its tooltip. The title and actions SHALL stay visible.

The summaries SHALL be:
- **Analysis**: the analysis line the run would use. For `tran` that is `.tran <tstep> <tstop>`, followed by ` <tstart>` when `tstart` is set and ` uic` when `uic` is true, e.g. `.tran 1u 100m`. For `ac` it is `.ac <variation> <points> <fstart> <fstop>`, e.g. `.ac dec 20 10 1Meg`.
- **Probes**: `(<n>V, <m>I)`, counting voltage and current probes, e.g. `(4V, 2I)` or `(0V, 0I)`.
- **Parameters**: `(<n>)`, counting entries that name a `ref`, `model` or `param`, e.g. `(4)` or `(0)`.
- **Test harness sources**: `(<n>)`, counting sources.

A summary SHALL follow the study's current, unsaved contents. An analysis value that is missing SHALL be shown as `?`.

Activating the toggle SHALL collapse an expanded section so that only its title bar shows, or expand a collapsed one. The toggle SHALL be a button with an accessible name that says which it does (e.g. "Collapse Probes", "Expand Probes") and SHALL report its state through `aria-expanded`. Collapsing SHALL NOT change the study. Whether each section is collapsed SHALL be remembered by the browser per section, not per study or per project. It SHALL apply to every study and SHALL persist across reloads. All sections SHALL start expanded in a browser with nothing remembered.

#### Scenario: Analysis comes first
- **WHEN** a `tran` study is selected
- **THEN** the panel shows Name, Description, then the Analysis, Probes, Parameters and Test harness sources sections in that order

#### Scenario: Sheet field before the sections
- **WHEN** a `tran` study of a hierarchical project is selected
- **THEN** the panel shows Name, Description, Sheet, then the Analysis, Probes, Parameters and Test harness sources sections in that order

#### Scenario: No Analysis section for op
- **WHEN** an `op` study is selected
- **THEN** the panel shows the Probes, Parameters and Test harness sources sections and no Analysis section

#### Scenario: Summaries follow the study
- **WHEN** a `tran` study has `tstep` `1u` and `tstop` `5m`, voltage probes `/IN` and `/OUT`, current probe `R1`, one parameter entry and no sources
- **THEN** the title bars show `.tran 1u 5m`, `(2V, 1I)`, `(1)` and `(0)`, and adding a voltage probe changes the Probes summary to `(3V, 1I)` before saving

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
