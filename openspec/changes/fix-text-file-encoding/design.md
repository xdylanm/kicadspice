## Context

Python's text I/O defaults to `locale.getpreferredencoding()` (cp1252 on most Windows installs) and translates `\n` to `os.linesep` on write. Several kicadspice calls rely on those defaults (`Path.read_text()`, `Path.write_text(...)`, `open(..., "w")`, `os.fdopen(handle, "w")`, `subprocess.run(..., text=True)`), so on Windows they read UTF-8 as cp1252, fail on characters cp1252 lacks, and write CRLF. Everything around kicadspice is UTF-8: KiCad writes schematics and netlists in UTF-8, ngspice 47 reads UTF-8 `.include` paths and echoes them in UTF-8, and editors save JSON as UTF-8 (some with a BOM). netlistmod (a dependency) already reads and writes bytes and keeps the encoding it detects, so netlist load/save is not affected.

## Goals / Non-Goals

**Goals:**
- Every text read in `src/kicadspice` names UTF-8; configs use `utf-8-sig` so a BOM is accepted.
- Every text write names UTF-8 and `newline="\n"`, except CSV.
- Captured ngspice and kicad-cli output is decoded as UTF-8 with `errors="replace"`, so an odd byte never crashes a run.
- Regression tests that fail on Windows before the fix and are meaningful on Linux (byte-level assertions).

**Non-Goals:**
- Changing how netlistmod reads or writes netlists.
- Standard output/standard error encoding of kicadspice itself (#144) and unwritable output paths (#146).
- How ngspice receives its command-line arguments (see Risks).
- Changing `json.dump`'s `ensure_ascii` default: UI-saved configs keep escaping non-ASCII as `\uXXXX`, so their bytes are ASCII; only the line endings change.

## Decisions

- **Explicit arguments at each call site, no helper module.** There are about fifteen call sites, each a one-line change (`encoding="utf-8"`, `newline="\n"`). A wrapper would hide which reads are strict and which replace, and would be a second way to do the same thing. Alternative considered: `PYTHONUTF8=1` / UTF-8 mode, which would not cover line endings, is a process-wide setting kicadspice does not control when imported as a library or launched by the KiCad plugin, and does not help configs with a BOM.
- **Configs: `utf-8-sig`, strict.** A BOM is common from Windows editors and harmless to strip. A config that is not UTF-8 raises `ConfigError` ("is not UTF-8 text") instead of being decoded with replacement characters, because a garbled name would otherwise be saved back by the UI.
- **Logs, raw files and captured tool output: UTF-8 with `errors="replace"`.** These are diagnostics or numeric data; a stray byte (for example a path ngspice took from its ANSI command line) must not stop a run. The old `errors="ignore"` for logs silently dropped characters; replacement shows that something was there.
- **CSV keeps `\r\n`, gains `encoding="utf-8"`.** The `csv` module writes `\r\n` on every platform when the file is opened with `newline=""`, as RFC 4180 describes, so CSVs already match across platforms; changing that would alter every existing output file. UTF-8 without a BOM is the trade-off: tools that read CSV as UTF-8 (pandas, Python, LibreOffice by default, the UI) see non-ASCII probe names correctly, while Excel on Windows opens a BOM-less CSV by double-click in the ANSI code page and garbles them (net names are normally ASCII, so this rarely shows). `utf-8-sig` was rejected because the BOM ends up inside the first header field for many CSV readers, including `csv.reader` opened as `utf-8`, which kicadspice's own MCP result code does.
- **Schematic copies for sub-sheet export** are written with `newline="\n"`: `Schematic.load` reads with universal newlines, so the text is LF already; writing LF keeps the copy byte-identical in line endings to a KiCad-saved file.

## Risks / Trade-offs

- [ngspice on Windows takes its command-line arguments in the ANSI code page] → a netlist, raw or log path containing a character outside it (such as `μ` in `%TEMP%`) is still mangled when passed on the command line, so a study whose temporary directory has such a name can still fail after the harness write is fixed. This change makes the file contents correct; how the paths are passed to ngspice is a separate problem. The simulation test with a `μ` temporary directory is marked as an expected failure on Windows (strict, so it reports when that is fixed); the same test with `é`, which the code page has, runs normally and checks that the UTF-8 `.include` path in the harness works with ngspice (before this change it was written in cp1252, which ngspice 47 also happened to accept for `é`). Two quick workarounds were tried and do not work: running ngspice in the netlist's directory with relative arguments needs `set sourcepath` for the search directory, and ngspice cannot open a `sourcepath` entry with non-ASCII characters either.
- [kicad-cli's console output encoding on Windows is not documented] → decoded as UTF-8 with replacement: no crash in any case, and correct for the UTF-8 that KiCad uses internally.
- [A config that is valid cp1252 but not UTF-8 now fails to load instead of loading garbled] → intended; the message says the file is not UTF-8.
