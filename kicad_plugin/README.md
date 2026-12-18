# kicadspice KiCad plugin

A PCB editor toolbar button (KiCad 9 and later) that opens the kicadspice web UI
on the open board's project. It runs your installed `kicadspice ui <project>`,
so kicadspice itself must be installed as a command first.

## Install by hand

1. Copy this `kicad_plugin` folder into KiCad's plugins folder, for example as
   `kicadspice`:
   * Linux: `~/.local/share/kicad/9.0/plugins/kicadspice/`
   * Windows: `%USERPROFILE%\Documents\KiCad\9.0\plugins\kicadspice\`
2. In KiCad, turn on Preferences > Preferences > Plugins > **Enable KiCad API**.
   On Linux, check the Python interpreter shown on that page.
3. Restart KiCad and open a board. The first time, KiCad builds the plugin's
   Python environment and installs `kicad-python`, which can take a minute.
   The **Open in kicadspice** button then appears on the toolbar.

If kicadspice is not found, set `KICADSPICE_EXE` to the full path of the
`kicadspice` executable. See the "KiCad PCB editor plugin" section of
[docs/usage.md](../docs/usage.md) for details and troubleshooting.
