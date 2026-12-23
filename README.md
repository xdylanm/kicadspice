# kicadspice

Interactive SPICE simulation for KiCad schematics, using ngspice. KiCad keeps the schematic and its symbol models. kicadspice reads the netlist KiCad exports, keeps the studies to run (operating point, transient, AC, and parameter sweeps) in a JSON config beside the schematic, and never changes the schematic. Run them from the command line, in a browser UI, from a KiCad toolbar button, or through an AI agent.

> **Beta.** Single runs and parameter sweeps of `op`, `tran` and `ac` studies work and are tested on Linux and Windows with KiCad 9, 10 and 11. macOS is untested. The configuration format may still change before 1.0; configs carry a format version, so a change is detected. Report problems and ideas on the [issue tracker](https://github.com/xdylanm/kicadspice/issues); [CONTRIBUTING.md](https://github.com/xdylanm/kicadspice/blob/main/CONTRIBUTING.md) says how to send changes.

## Install

```bash
uv tool install kicadspice
```

(or `pipx install kicadspice`, or `pip install kicadspice` in a virtual environment). You also need ngspice 47 or later, and KiCad 9 or later for `kicad-cli`. Before the first PyPI release: `uv tool install git+https://github.com/xdylanm/kicadspice`. The [usage guide](https://github.com/xdylanm/kicadspice/blob/main/docs/usage.md#installation) has the steps for Linux and Windows.

## Documentation

* [Usage guide](https://github.com/xdylanm/kicadspice/blob/main/docs/usage.md): the [overview](https://github.com/xdylanm/kicadspice/blob/main/docs/usage.md#overview), [installation](https://github.com/xdylanm/kicadspice/blob/main/docs/usage.md#installation), a [quick start](https://github.com/xdylanm/kicadspice/blob/main/docs/usage.md#quick-start), and the reference for the config, the web UI and the agent interface
* [HTTP API](https://github.com/xdylanm/kicadspice/blob/main/docs/api.md)
* [Design principles](https://github.com/xdylanm/kicadspice/blob/main/docs/design.md)
* [Developer guide](https://github.com/xdylanm/kicadspice/blob/main/docs/developers.md): tests and continuous integration
* [Contributing](https://github.com/xdylanm/kicadspice/blob/main/CONTRIBUTING.md): reporting issues and sending changes
* [Changelog](https://github.com/xdylanm/kicadspice/blob/main/CHANGELOG.md)
