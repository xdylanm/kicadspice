# kicadspice KiCad plugin

A PCB editor toolbar button (KiCad 9 and later) that opens the kicadspice web
UI on the open project. It runs your installed `kicadspice ui <project>`, so kicadspice itself must be
installed as a command first.

## Install by hand

1. Copy this `kicad_plugin` folder into KiCad's plugins folder, for example as
   `kicadspice`:
   * Linux: `~/.local/share/kicad/<version>/plugins/kicadspice/`
   * Windows: `%USERPROFILE%\Documents\KiCad\<version>\plugins\kicadspice\`

   where `<version>` is `9.0`, `10.0` or `11.0`.
2. In KiCad, turn on Preferences > Preferences > Plugins > **Enable KiCad API**.
   Each KiCad version has its own preferences: turn it on in every version you use.
   On Linux, check the Python interpreter shown on that page.
3. Restart KiCad and open a board. The first time, KiCad builds the plugin's
   Python environment and installs `kicad-python`, which can take a minute.
   The **Open in kicadspice** button then appears on the toolbar.
4. Optional, KiCad 11 only: for the button in the schematic editor too, change
   `"scopes": ["pcb"]` to `"scopes": ["pcb", "schematic"]` in `plugin.json` and
   restart KiCad. Not in KiCad 9 or 10, where it stops the PCB button working
   until KiCad is restarted.

The plugin tells kicadspice which kicad-cli belongs to the KiCad you clicked in
(as `KICADSPICE_KICAD_CLI`), so with several KiCad versions installed the
netlist is exported with a kicad-cli that can read the project. A `KICAD_CLI`
you set yourself still wins.

If kicadspice is not found, set `KICADSPICE_EXE` to the full path of the
`kicadspice` executable. See the "KiCad plugin" section of
[docs/usage.md](../docs/usage.md) for details and troubleshooting.
