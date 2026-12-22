## 1. Describe the errors

- [ ] 1.1 `oserrors.py`: add an `example` keyword (default `"Excel"`, `None` to leave it out) to `describe_output_error`/`output_error`, and `describe_temporary_error(error, folder, what)` for a file created under kicadspice's own name in a folder
- [ ] 1.2 Unit tests in `tests/test_oserrors.py` for the netlist wording (lock without the Excel example) and the temporary-file description (no temporary name; folder causes)

## 2. kicad.py

- [ ] 2.1 `_run_export`: describe `OSError` from creating `_spice` (folder), from `mkstemp` (temporary), and from `os.replace` (the netlist, no Excel example), raised as `NetlistExportError`; keep the temporary-file cleanup
- [ ] 2.2 `_export_patched`: describe `OSError` writing a schematic copy and the project copy (read the project, then write the copy) as `NetlistExportError`
- [ ] 2.3 Tests in `tests/test_kicad.py`: `os.replace` monkeypatched to raise names the netlist and leaves no temporary file and the old netlist; a file in place of `_spice`; `mkstemp` failing; a schematic copy that cannot be written in a sheet export, with no temporary file left
- [ ] 2.4 Windows-only test holding the netlist open without sharing (`_winapi.CreateFile(path, 0x80000000, 0, 0, 3, 0, 0)`): `kicadspice run --export-netlist` and `export-netlist` print one line naming the netlist and saying it is open in another program, and no `.kicadspice-tmp` file is left
- [ ] 2.5 Test that the web UI export endpoint returns the message (and so the MCP tool, which relays it)

## 3. Checks

- [ ] 3.1 Note the error in docs/usage.md where export failures are described, if there is such a place
- [ ] 3.2 Full test suite, KiCad 10.0 tests, `openspec validate fix-locked-netlist-error --strict`, `openspec validate --specs --strict`
