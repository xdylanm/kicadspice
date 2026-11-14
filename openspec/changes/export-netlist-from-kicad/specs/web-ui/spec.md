## ADDED Requirements

### Requirement: Netlist export and out-of-date flag
For the open project, the server SHALL report the netlist status (`missing`, `stale` or `current`) together with whether kicad-cli is available, its version, or the reason it is not. The server SHALL also export the netlist on request, by the rules of netlist export. Both SHALL be confined to the server root: a schematic or netlist path outside the root SHALL be refused, and nothing SHALL be written outside it. A failed export SHALL return the error and leave the previous netlist in place.

When a project is open, the UI SHALL show an **Export netlist** button in the header. While the netlist is `missing` or `stale`, the UI SHALL show a banner saying so with the same action, and SHALL highlight the header button:
- for `missing`: "No netlist yet";
- for `stale`: "The schematic was saved after the netlist was exported".

While kicad-cli is unavailable, the button SHALL be disabled, its tooltip and the banner SHALL give the reason and mention `KICAD_CLI`, and the banner SHALL still tell the user to export from KiCad.

The UI SHALL re-check the status about every 5 seconds while the page is visible, and when the window regains focus, so that saving the schematic in KiCad flags the netlist without a page reload. It SHALL stop checking while the page is hidden. While an export runs, the button SHALL show progress and SHALL NOT accept another click. After a successful export, the UI SHALL reload the netlist's nets and components for the pickers, and clear the banner. After a failed export, it SHALL show the error. The UI SHALL NOT export automatically, and SHALL NOT change the config or any unsaved edits.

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
