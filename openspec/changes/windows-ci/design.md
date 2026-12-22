## Context

`.github/workflows/ci.yml` has two jobs, both on Ubuntu:
- `test` runs `pytest -m "not kicad"` and fails if a simulation test was skipped.
- `kicad` runs `pytest -m kicad -k kicad-<X.Y>` once per KiCad version (9.0, 10.0, 11.0), installing each from KiCad's Ubuntu PPA, and fails on any skip.

Both use the composite action `.github/actions/setup-tests`, which sets up Python 3.13, builds ngspice 47 from source (cached per runner image) and installs the package with its dev extras. Node 24 comes from `actions/setup-node` in the `test` job.

On Windows 11 the whole suite passes locally (Python 3.14, ngspice 47 `ngspice_con`, Node 24, KiCad 9.0.9, 10.0.9 and 11.0.0-rc1). The only Windows-specific skips are:
- tests that need symlink rights (Developer Mode or admin);
- two that only make sense on POSIX;
- 4 tests skipped by a fixture bug (see Decisions).

GitHub's Windows runners run as administrator and come with Git for Windows (bash and `sh`) and 7-Zip.

## Goals / Non-Goals

**Goals:**
- A Windows check that runs the same non-KiCad tests as the Linux `test` job, with the same rule for simulation skips.
- A Windows check per KiCad version that runs the KiCad and workflow tests on the Windows `opa_ckts` assets, with the same rule for skips as the Linux `kicad` job.
- No Windows-only skips caused by the tests themselves.

**Non-Goals:**
- Testing more than one Python version (Python 3.13 is the supported minimum; a 3.14 run is a separate #95 item).
- Testing the KiCad plugin button or a real browser on Windows; those stay manual.
- Branch protection, or making the checks required.

## Decisions

**Platform-aware shared setup action.** `setup-tests` gains Windows steps, selected with `runner.os`, rather than adding a second action. Python version, pip caching and the package install stay in one place for both platforms. On Linux nothing changes. On Windows the action does the following instead of building from source:
- downloads `ngspice-<version>_64.7z` from the ngspice SourceForge release folder;
- extracts it with 7-Zip;
- caches the extracted `Spice64` folder per ngspice version and runner image;
- adds `Spice64\bin` to PATH;
- prints `ngspice_con -v`.

*Alternative:* a separate `setup-tests-windows` action. Rejected because it would duplicate the Python and package steps.

**KiCad from the official Windows installer, pinned per version.** The Windows KiCad matrix names an exact build and its download URL per version:
- 9.0.9 and 10.0.9 from the release assets of `KiCad/kicad-source-mirror` on GitHub;
- 11.0.0-rc1 from `downloads.kicad.org`, since release candidates aren't published there.

The job downloads the installer and runs it silently (`/S /D=<dir>`). It sets `KICAD_CLI_<X>_<Y>` to `<dir>\bin\kicad-cli.exe` and prints `kicad-cli version`.

*Alternatives:*
- Chocolatey: it lags releases and has no release candidates.
- Finding the newest build at run time by scraping the download pages: fragile, and the result can change under a re-run.
- Extracting `kicad-cli` from the installer with 7-Zip instead of installing: faster, but which files `kicad-cli` needs at run time is undocumented. Worth trying later if the install step is too slow.

*Trade-off:* unlike the Linux PPA, which follows the latest patch release of each series, the Windows pins must be bumped by hand. 11.0.0-rc1 must become 11.0.0 at the final release, which #95 already calls for.

**Which versions run when.** On a pull request, only KiCad 10.0 (the latest stable) runs on Windows. On a push to `main`, all three run. The matrix is filtered by event, and the Linux `kicad` jobs still run all three every time. This keeps the per-PR cost to one installer download while still testing every version on Windows before a release.

**No cache for KiCad.** An installed KiCad is several GB with its libraries. The Actions cache is 10 GB per repository by default (raising it is billed, and entries unused for 7 days are evicted), and the ngspice and pip caches share it. Each installer is about 1 GB, and a download from GitHub's release CDN takes under a minute.

**A smaller KiCad.** The installer has no documented switch for leaving out the symbol, footprint and 3D-model libraries; NSIS has no generic component option. The first CI runs compare the install against extracting the installer with 7-Zip and keeping only the program files `kicad-cli` needs. If the extraction exports netlists correctly and is clearly faster or smaller, the job uses it; otherwise it keeps the silent install.

**Skip checks in bash.** The Windows jobs run pytest and the skip checks with `shell: bash` (Git Bash on the runner). This lets the `pytest … | tee pytest.log` and `grep` steps match the Linux jobs exactly. `bash` on Windows runners sets `pipefail`, so a pytest failure still fails the step.

**Fixture fix.** `no_kicad` in `tests/test_support.py` patches `support.shutil.which` to return `None` for every name. `support._windows_sh()` finds Git for Windows' `sh` through `shutil.which("git")`, so under that fixture every fake executable skips on Windows. The fixture will return `None` only for `kicad-cli` and defer to the real `which` otherwise. The tests then mean what they say on both platforms.

**Job names.** The Linux jobs keep their names, `test` and `kicad <X.Y>`, so existing check names don't change. The new ones are `test (windows)` and `kicad <X.Y> (windows)`.

## Risks / Trade-offs

- [The installer's silent options differ from standard NSIS, or it installs somewhere else] → the job checks that `kicad-cli.exe` exists and prints its version before running tests, so a wrong location fails early with a clear message.
- [A pinned download disappears (e.g. the rc1 is removed after 11.0.0 ships)] → that version's check fails at the download step, which names the URL; bump the pin.
- [Windows runners are slower; the full non-KiCad suite took several minutes locally] → set job timeouts generously (test: 40 min, KiCad: 30 min) and adjust after the first runs.
- [Timing-sensitive web tests are flaky on shared Windows runners] → they were made deterministic for #120; any new flake is fixed in the test, not retried.
- [~3 GB of installer downloads per CI run] → acceptable for now; revisit with caching if it becomes a problem.

## Open Questions

- Whether 7-Zip extraction of the installer is enough to run `kicad-cli` (see "A smaller KiCad"), to be settled by the first CI runs.
