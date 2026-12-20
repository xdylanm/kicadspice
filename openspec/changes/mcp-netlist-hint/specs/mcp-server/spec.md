## ADDED Requirements

### Requirement: Netlist hints for agents
When a project's netlist is `missing` or `stale`, `netlist_info` SHALL add a `hint` telling the agent what to do; a `current` netlist SHALL have no `hint`. The hint SHALL name the netlist's root-relative path and:
- when kicad-cli is not known to be unavailable, tell the agent to call `export_netlist` (for a stale netlist: to export it again before relying on it);
- when the server reports kicad-cli unavailable, say that `export_netlist` cannot export it, give kicad-cli's reason, and tell the agent to ask the user to export the netlist from KiCad (Export › Netlist › SPICE, saved as the netlist path) or to set `KICAD_CLI` to the kicad-cli executable.

The `reason` `netlist_info` returns for an unreadable netlist SHALL NOT tell the agent to export it from KiCad; that advice is the web UI's, whose wording for people is unchanged.

When `run_study` fails because the server refuses the run and the study's netlist (the whole design's, or its sheet's) is `missing`, the tool error SHALL be the server's message followed by the same hint.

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
