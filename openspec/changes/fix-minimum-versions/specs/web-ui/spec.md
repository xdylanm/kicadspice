## ADDED Requirements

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

## MODIFIED Requirements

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
