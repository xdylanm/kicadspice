## Why

On Windows, Python encodes stdout with the ANSI code page (cp1252) when it goes to a file or a pipe instead of a console. Printing a path or name with a character cp1252 lacks (`μ`, `Ω`, CJK) then raises `UnicodeEncodeError`. The detached web server started by `kicadspice ui` and the KiCad plugin crashes on its first line of output for a project in a folder such as `opa#3 10μ 5%`, and `kicadspice run` and `kicadspice ui --stop` crash when their output is captured (#144).

## What Changes

- The `kicadspice` command writes its standard output and standard error as UTF-8 whenever they are not a console (a file or a pipe), whatever the platform's default encoding. Console output is unchanged.
- This covers every subcommand, including the detached server that `kicadspice ui` starts with its output sent to a log file.
- `kicadspice mcp` keeps its protocol stream as it is (the MCP SDK already writes UTF-8 to the stdout buffer).
- The KiCad plugin decodes the output of `kicadspice ui` as UTF-8, replacing bytes it cannot decode, so a launcher error naming such a path is shown correctly and never crashes the plugin.

## Capabilities

### New Capabilities
- `cli-output-encoding`: the encoding of the `kicadspice` command's standard output and standard error when they are redirected.

### Modified Capabilities
- `kicad-plugin`: the plugin decodes the launcher's output as UTF-8.

## Impact

- `src/kicadspice/cli.py` (`main`), `kicad_plugin/plugin.py` (`run_launcher`).
- Tests: `tests/test_cli.py` or a new test module, `tests/test_launcher.py`, `tests/test_kicad_plugin.py`.
- No new dependencies. Programs that read kicadspice's redirected output on Windows now get UTF-8 instead of cp1252; text with only ASCII characters is unchanged.
