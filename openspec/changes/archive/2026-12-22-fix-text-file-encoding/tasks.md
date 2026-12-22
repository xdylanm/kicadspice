## 1. Reads

- [x] 1.1 `cli.load_config`: read with `encoding="utf-8-sig"`; turn `UnicodeDecodeError` into a `ConfigError` saying the file is not UTF-8 text
- [x] 1.2 `ngspice.decode_output(bytes)`: decode each line as UTF-8, else in the locale encoding with `errors="replace"`; use it in `ngspice._log_tail`, `ngspice._failure` and `preview._first_error` (reading bytes)
- [x] 1.3 `rawfile.read_raw`: read as UTF-8 with `errors="replace"`
- [x] 1.4 Captured output: ngspice (`ngspice.run_ngspice`) as bytes decoded with `decode_output`; kicad-cli (`kicad.kicad_cli_info`, `kicad.kicad_cli_major_minor`, netlist export) with `encoding="utf-8", errors="replace"`

## 2. Writes

- [x] 2.1 `cli._prepare` harness and `ngspice.run_ngspice` `.spiceinit`: `encoding="utf-8", newline="\n"`
- [x] 2.2 `preview.preview_stimulus` netlist and `sweep` sidecar JSON: `encoding="utf-8", newline="\n"`
- [x] 2.3 `web.projects._write_config` and `launcher._write`: `encoding="utf-8", newline="\n"` on the `os.fdopen` stream
- [x] 2.4 `kicad` schematic copies for sub-sheet export: add `newline="\n"`
- [x] 2.5 CSV writers in `cli` (tran, ac) and `sweep` (op sweep CSV): add `encoding="utf-8"`, keep `newline=""`

## 3. Tests and docs

- [x] 3.1 Config tests: UTF-8 non-cp1252 study name round-trips through `load_config`; a BOM config loads; a non-UTF-8 config is a config error
- [x] 3.2 Write tests: harness in a directory named with `μ` is UTF-8 with no CRLF; `.spiceinit`, sweep sidecar, UI-saved config and CSVs have the expected bytes
- [x] 3.3 Read tests: an ngspice log with a UTF-8 path gives that path in the error; a log mixing a UTF-8 line and a code-page line shows both correctly (also through `preview._first_error`); an undecodable byte is replaced; a raw file with a UTF-8 vector name reads
- [x] 3.4 Simulation tests (gated by `needs_sim`): a study with sources runs with the temporary directory named with `é` (in the Windows code page); with `μ` it is marked an expected failure on Windows unless the locale encoding is UTF-8, where ngspice takes command-line paths in the ANSI code page (see design Risks)
- [x] 3.5 Note the UTF-8 encoding of configs and output files in `docs/usage.md`
- [x] 3.6 Run the full suite and the KiCad 10.0 tests; reproduce the issue manually before and after
