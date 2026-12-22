## Context

Python picks the encoding of `sys.stdout` and `sys.stderr` at start. On Windows a console stream writes UTF-16 to the console and handles any character, but a file or pipe uses the ANSI code page (cp1252 here), with `errors="strict"` for stdout. `sys.stderr` uses `backslashreplace`, so it never raises but mangles the text. Every `print` of a path or user text to a redirected stdout can therefore raise `UnicodeEncodeError` (#144). The detached server started by `launcher.start_server` runs `python -m kicadspice.cli serve` with stdout and stderr sent to a log file, so it dies on its first line when the root has a `μ` in it.

The MCP server (`mcp_server.serve_stdio` → FastMCP `run("stdio")`) does not use `sys.stdout`'s text layer: the SDK's `stdio_server` re-wraps the binary `sys.stdout.buffer` in its own UTF-8 `TextIOWrapper`, and points fd 1 at stderr while serving.

## Goals / Non-Goals

**Goals:**
- No kicadspice command fails because of the characters it prints, in any subcommand, including the detached server.
- Redirected output is UTF-8, so other programs (the KiCad plugin, scripts, CI logs) can read it.
- Console output and the MCP protocol stream are unchanged.

**Non-Goals:**
- File encodings and line endings of config, harness and log files (#145); errors for unwritable paths (#146).
- Changing how a console is written to.

## Decisions

**One call at the top of `cli.main`.** `main` is the single entry point of the `kicadspice` script and of `python -m kicadspice.cli`, which is also how the launcher starts the detached server. A helper `_utf8_redirected_output()` reconfigures `sys.stdout` and `sys.stderr` with `reconfigure(encoding="utf-8")`, keeping each stream's `errors` handler, when the stream's encoding is not already UTF-8 and, on POSIX only, it is not a TTY. This fixes every print at once, so no call site has to be found and wrapped.
- *Alternative: set `PYTHONIOENCODING=utf-8` (or `PYTHONUTF8=1`) in the environment the launcher gives the detached server.* That fixes only the server, not `run` or `ui --stop` when a user or a program captures their output. UTF-8 mode would also change `open()`'s default encoding and other behaviour of the server, which is #145's concern.
- *Alternative: `errors="replace"` on the ANSI code page.* It avoids the crash but loses the characters, and a reader cannot recover the path.
- *Why skip consoles:* on Windows a console stream is already Unicode-safe and reports `utf-8` (`_WindowsConsoleIO`), so the encoding check alone leaves it as it is. `isatty()` is not used on Windows: it is also true for the `NUL` device and COM ports, which still encode with cp1252, so `kicadspice ui --list > NUL` would still crash. On POSIX a terminal's encoding comes from its locale, and writing UTF-8 to a non-UTF-8 terminal would garble it, so there a TTY is left as it is.
- *Why keep `errors`:* stdout stays strict and stderr keeps `backslashreplace`, as Python sets them; with UTF-8 the only strict failures left are lone surrogates, which kicadspice does not print.

**The MCP stream is unaffected.** The SDK writes to `sys.stdout.buffer` through its own UTF-8 wrapper; reconfiguring the outer `TextIOWrapper` first (nothing has been written yet) does not change the buffer. The existing MCP stdio tests cover that the protocol still works.

**The KiCad plugin reads the launcher's output as UTF-8.** `plugin.run_launcher` used `text=True`, which decodes with the locale encoding (cp1252 under KiCad on Windows). Now that kicadspice writes UTF-8 to the pipe, the plugin must decode it as UTF-8, or a launcher error naming `10μ` would show as mojibake, and some UTF-8 bytes (0x81, 0x8D, 0x8F, 0x90, 0x9D) are undefined in cp1252 and would raise `UnicodeDecodeError` in the plugin. It passes `encoding="utf-8", errors="replace"`.

## Risks / Trade-offs

- [A program that read kicadspice's redirected output on Windows as cp1252 now sees UTF-8 bytes for non-ASCII text] → Before this change such text either crashed kicadspice (most non-Latin-1 characters) or was rare; ASCII output is byte-for-byte the same. The KiCad plugin, the one known consumer, is updated.
- [`reconfigure` is unavailable when a stream is replaced by an object without it, e.g. in tests or embedding] → The helper skips streams that are `None`, lack `reconfigure`, or raise when checked or reconfigured (e.g. closed).
- [A server started by an older installed kicadspice] → Out of scope; the fix applies once the new version is installed.
