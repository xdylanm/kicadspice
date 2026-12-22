## 1. Version mismatch message

- [x] 1.1 Add a reader for a schematic file's `generator_version` (major, minor), returning nothing when it is absent or malformed; verify with unit tests on the 9.0, 10.0 and 11.0 `opa_ckts` files and on text without the field.
- [x] 1.2 Read kicad-cli's major.minor from `kicad-cli version` with the executable the export used, returning nothing on failure or timeout; verify with unit tests using fake kicad-cli scripts (prints `10.0.9`, `11.0.0`, fails, prints nothing).
- [x] 1.3 On a failed export, for a whole design and for a sheet, add the newer-KiCad explanation when the newest `generator_version` of the original schematic files is newer than kicad-cli; verify with unit tests using a fake kicad-cli that fails, covering newer, equal, unknown and sheet cases, and checking that the exit status and output are still in the message.
- [x] 1.4 Check that a successful export does not run `kicad-cli version`; verify with a fake kicad-cli that records its calls.

## 2. Real kicad-cli and docs

- [x] 2.1 Add a `kicad`-marked test, run once per KiCad version by the `kicad_cli` fixture, that exports every saved `opa_ckts` project for the platform (`tests/assets/opa/<platform>/<version>/`): those saved by a newer KiCad than kicad-cli fail with the message naming both versions, and the rest export. It must not skip when no newer project exists (the CI KiCad jobs fail on skips). Verify it passes locally with KiCad 9.0, 10.0 and 11.0.
- [x] 2.2 Add a short note on the message to the netlist export section of `docs/usage.md`; verify it reads correctly.
- [x] 2.3 Run the full test suite and verify it passes.
