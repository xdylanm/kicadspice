## 1. CI

- [x] 1.1 Add a `python-version` input (default 3.13) to `.github/actions/setup-tests/action.yml`
- [x] 1.2 Run `test` and `test-windows` in `ci.yml` on Python 3.13 and 3.14, with the version in the check name and `fail-fast: false`
- [x] 1.3 Update the CI paragraph in `docs/developers.md`

## 2. Verify

- [x] 2.1 Run the tests not marked `kicad` locally on Python 3.14
