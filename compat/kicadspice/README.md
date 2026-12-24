# kicadspice is now spiceanalyst

The project was renamed. This last `kicadspice` release holds only a command that says so; it simulates nothing.

```bash
uv tool uninstall kicadspice
uv tool install spiceanalyst
```

Your study configs work as they are. For the KiCad plugin, the environment variables and the MCP server, see [Upgrading from kicadspice](https://github.com/xdylanm/spiceanalyst/blob/main/docs/usage.md#upgrading-from-kicadspice).
