## Why

kicadspice has Windows-specific code paths (`ngspice_con` lookup, windowless child processes, the background server's interpreter, registry locking), and the suite now passes on Windows 11 locally, but CI runs only on Ubuntu. A Windows regression is found only when someone runs the tests by hand on a Windows machine. Release readiness for 0.1.0 (#95) asks for a Windows CI job, and for the KiCad tests to run on each OS.

## What Changes

- Add a Windows test job that runs the same tests as the Linux `test` job (everything not marked `kicad`) on `windows-latest`. It uses Python 3.13, Node 24 and ngspice 47 from the official Windows distribution, with `ngspice_con.exe` on PATH. As on Linux, a simulation test skipped for a missing ngspice or model library fails the job.
- Add a Windows KiCad job per supported KiCad version (9.0, 10.0, 11.0). Each installs that version from KiCad's official Windows installer, names its `kicad-cli` in `KICAD_CLI_<X>_<Y>`, and runs the tests marked `kicad` for that version, including the end-to-end workflow tests on the Windows `opa_ckts` assets. Any skipped test fails the job, as on Linux. Each version reports its own check, and one version's failure doesn't cancel the others. To keep pull requests quick, only KiCad 10.0 (the latest stable) runs on Windows for a pull request; all three run on a push to `main`.
- Fix a test fixture: `no_kicad` in `tests/test_support.py` replaces `shutil.which` for every name, so the lookup of Git for Windows' `sh` (used to run fake executables) also fails, and 4 tests skip on Windows. It should hide only `kicad-cli`.
- Update the README's CI description to include the Windows jobs.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ci-merge-gate`: CI also runs the suite on Windows with the Windows ngspice distribution, and the per-version KiCad tests run on Windows as well as Linux.

## Impact

- `.github/workflows/ci.yml`: two new jobs (`test-windows`, and `kicad-windows` with a matrix of versions).
- `.github/actions/`: Windows setup for Python, ngspice and the package, sharing what the Linux setup action does where it can.
- `tests/test_support.py`: the `no_kicad` fixture.
- `README.md`: the CI paragraph.
- CI time and bandwidth: each Windows KiCad check downloads an installer of about 1 GB. The checks run in parallel with the Linux ones.
- Depends on the Windows `opa_ckts` assets (#134); this branch is based on that one.
