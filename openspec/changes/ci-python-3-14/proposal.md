## Why

kicadspice supports Python 3.13 and later and its package metadata lists 3.13 and 3.14, but CI runs only 3.13. Release readiness for 0.1.0 (#95) asks for both.

## What Changes

- The `test` and `test (windows)` jobs run once each on Python 3.13 and 3.14. Their checks become `test (3.13)`, `test (3.14)`, `test (3.13, windows)` and `test (3.14, windows)`.
- The `kicad` and `package` jobs stay on 3.13, the minimum: they test KiCad versions and the built files, which don't depend on the Python version.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ci-merge-gate`: the tests that don't need KiCad run on each supported Python version.

## Impact

- `.github/workflows/ci.yml`, `.github/actions/setup-tests/action.yml` (a `python-version` input) and `docs/developers.md`.
- Branch protection, once enabled, must require the new check names.
- Two more jobs per CI run, in parallel with the others.
