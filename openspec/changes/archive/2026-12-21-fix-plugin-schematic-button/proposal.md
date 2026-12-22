## Why

[#138](https://github.com/xdylanm/kicadspice/issues/138) reported two things. The kicadspice button didn't appear in KiCad 10's PCB editor: the cause was that **Enable KiCad API** was off in KiCad 10's own preferences, which each KiCad version keeps separately. The docs don't say that. And KiCad 11 shows plugin buttons in the schematic editor too, but kicadspice's action declares only the PCB editor, so the button is missing where most simulation work happens. Both are 0.1.0 items (#95, "KiCad 11: plugin button in the schematic editor").

Source: https://github.com/xdylanm/kicadspice/issues/138

## What Changes

- `plugin.json`'s action declares the schematic editor as well (`"scopes": ["pcb", "schematic"]`), so KiCad 11 shows the button in both editors. KiCad 9 and 10 keep showing it in the PCB editor only.
- The plugin finds the project from the open board, and otherwise from the open schematic. A KiCad whose API can't list schematics (9, 10) is treated as having none. With neither open it reports "No board or schematic open".
- Docs (`docs/usage.md` plugin section, `kicad_plugin/README.md`, the plugin's own help texts): install notes per KiCad version (a table of 9.0, 10.0 and 11.0 with the Linux and Windows plugins folders and the editors that show the button); **Enable KiCad API** must be turned on in each KiCad version; "No button" troubleshooting names the per-version setting. The usage section is renamed from "KiCad PCB editor plugin" to "KiCad plugin", and the plugin's guide hint follows.
- With the user's re-test in KiCad 9, 10 and 11 (button shown in 11's schematic editor and opening the UI; 9 and 10 still showing the PCB button), this covers every open item of #95's "KiCad 11: plugin button in the schematic editor" section: Button, Older versions, RC1 check and Docs.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `kicad-plugin`: "Plugin package" (the action's scopes) and "Open the board's project" (the schematic as a second source of the project, with scenarios for the schematic editor and for nothing open). The spec's Purpose is updated at archive to mention the schematic editor in KiCad 11.

## Impact

- `kicad_plugin/plugin.json`, `kicad_plugin/plugin.py`, `kicad_plugin/README.md`, `docs/usage.md`.
- `tests/test_kicad_plugin.py`.
- No change to kicadspice itself. The real button can only be checked in KiCad: the user re-tests with KiCad 9, 10 and 11.
