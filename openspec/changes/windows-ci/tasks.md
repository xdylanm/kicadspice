## 1. Tests

- [ ] 1.1 Make the `no_kicad` fixture in `tests/test_support.py` hide only `kicad-cli` from `shutil.which`, deferring to the real lookup for other names
- [ ] 1.2 Run `tests/test_support.py` on Windows and confirm none of its tests skip for Git for Windows' `sh`

## 2. Shared setup action

- [ ] 2.1 Limit the ngspice source build and its cache in `.github/actions/setup-tests/action.yml` to Linux (`runner.os == 'Linux'`), leaving the Linux steps unchanged
- [ ] 2.2 Add Windows steps: download `ngspice-<version>_64.7z`, extract it with 7-Zip, cache the extracted `Spice64` folder per ngspice version and runner image, add `Spice64\bin` to PATH, and print `ngspice_con -v`
- [ ] 2.3 Make the version and install steps run on both platforms (bash shell)

## 3. Windows jobs

- [ ] 3.1 Add a `test-windows` job on `windows-latest` (name `test (windows)`): checkout, `setup-tests`, Node 24, `pytest -rs -m "not kicad"` teed to `pytest.log`, and the same simulation-skip check as the Linux `test` job
- [ ] 3.2 Add a `kicad-windows` job (name `kicad <X.Y> (windows)`) with a matrix of version, variable, build and installer URL for 9.0.9, 10.0.9 and 11.0.0-rc1, and `fail-fast: false`; on a pull request only 10.0 runs, on a push to `main` all three
- [ ] 3.3 In `kicad-windows`, download the installer, install it silently into a known folder, check that `bin\kicad-cli.exe` exists, print its version, and set the version's `KICAD_CLI_<X>_<Y>`
- [ ] 3.4 Run `pytest -rs -m kicad -k kicad-<X.Y>` and fail on any skipped test, as the Linux `kicad` job does
- [ ] 3.5 Set job timeouts (test: 40 min, KiCad: 30 min)

## 4. Verify in CI

- [ ] 4.1 Push the branch and open a draft pull request to run the workflow
- [ ] 4.2 Get every Windows check passing, without new skips, and the Linux checks still passing; record each Windows job's duration and install time
- [ ] 4.3 Compare the silent install with a 7-Zip extraction of the installer (time, size, and whether `kicad-cli` exports correctly); keep the faster one that works, and record the result in design.md
- [ ] 4.4 Run the workflow once as a push-to-`main` equivalent (`workflow_dispatch` or a temporary trigger) so all three Windows KiCad versions are seen passing before merge
- [ ] 4.5 Adjust timeouts from the measured durations if needed

## 5. Documentation

- [ ] 5.1 Update the CI paragraph in `README.md` to describe the Windows jobs, the ngspice Windows distribution they use, and that the Windows KiCad builds are pinned and bumped by hand
