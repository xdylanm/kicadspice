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

**KiCad from the official Windows installer, unpacked, pinned per version.** The Windows KiCad job runs one version per matrix entry. A workflow-level map gives each version's exact build and installer URL:
- 9.0.9 and 10.0.9 from the release assets of `KiCad/kicad-source-mirror` on GitHub;
- 11.0.0-rc1 from `downloads.kicad.org`, since release candidates aren't published there.

The job downloads the installer and unpacks it with 7-Zip into `C:\kicad`. It leaves out the symbol, footprint and 3D-model libraries, the demos and NSIS's own plugin folder. It sets `KICAD_CLI_<X>_<Y>` to `C:\kicad\bin\kicad-cli.exe` and prints `kicad-cli version`.

*Measured on the first CI runs (KiCad 10.0.9, a 929 MB installer):*
- The silent install (`/S /D=<dir>`) returned after 5–9 s having installed nothing. No `kicad-cli.exe` was in the target folder, under Program Files or under LocalAppData, even after waiting for any relaunched installer process.
- Unpacking everything took 64 s and 4.6 GB.
- Unpacking without the libraries and demos takes 16 s and 636 MB, and its `kicad-cli` exports netlists and passes the workflow tests.

*Alternatives:*
- Chocolatey: it lags releases and has no release candidates.
- Finding the newest build at run time by scraping the download pages: fragile, and the result can change under a re-run.
- Debugging the installer's silent mode: unpacking is faster and smaller, so there's nothing to gain.

*Trade-offs:*
- Unlike the Linux PPA, which follows the latest patch release of each series, the Windows pins must be bumped by hand. 11.0.0-rc1 must become 11.0.0 at the final release, which #95 already calls for.
- An unpacked KiCad has no registry entries or Start-menu items. `kicad-cli` needs neither, but a test that relied on an installed KiCad would not see one.

**Which versions run when.** On a pull request, only KiCad 10.0 (the latest stable) runs on Windows. On a push to `main`, all three run. The matrix is filtered by event, and the Linux `kicad` jobs still run all three every time. This keeps the per-PR cost to one installer download while still testing every version on Windows before a release.

**No cache for KiCad.** An installed KiCad is several GB with its libraries. The Actions cache is 10 GB per repository by default (raising it is billed, and entries unused for 7 days are evicted), and the ngspice and pip caches share it. Each installer is about 1 GB, and a download from GitHub's release CDN takes under a minute.

**A smaller KiCad.** The installer has no documented switch for leaving out the libraries, and NSIS has no general component option. Unpacking with 7-Zip and excluding the library folders does the same job (see above).

**Skip checks in bash.** The Windows jobs run pytest and the skip checks with `shell: bash` (Git Bash on the runner). This lets the `pytest … | tee pytest.log` and `grep` steps match the Linux jobs exactly. `bash` on Windows runners sets `pipefail`, so a pytest failure still fails the step.

**Finding the `kicadspice` command.** The plugin workflow test looked for `kicadspice` beside `python.exe`. That holds in a venv, but under a Windows Python install, as on the runner, console scripts go to `Scripts\`. It now looks in `sysconfig.get_path("scripts")`, which is right for both.

**Fixture fix.** `no_kicad` in `tests/test_support.py` patches `support.shutil.which` to return `None` for every name. `support._windows_sh()` finds Git for Windows' `sh` through `shutil.which("git")`, so under that fixture every fake executable skips on Windows. The fixture will return `None` only for `kicad-cli` and defer to the real `which` otherwise. The tests then mean what they say on both platforms.

**Job names.** The Linux jobs keep their names, `test` and `kicad <X.Y>`, so existing check names don't change. The new ones are `test (windows)` and `kicad <X.Y> (windows)`.

## Risks / Trade-offs

- [A future installer changes its layout, so `bin\kicad-cli.exe` isn't where the job expects, or needs a file from an excluded folder] → the job checks that `kicad-cli.exe` exists and prints its version before running tests, and the workflow tests export real projects, so either fails the check clearly.
- [A pinned download disappears (e.g. the rc1 is removed after 11.0.0 ships)] → that version's check fails at the download step, which names the URL; bump the pin.
- [Windows runners are slower] → measured on the first full run: `test (windows)` took under 5 min, and the KiCad checks 2½–6 min. 11.0.0-rc1 is the slowest because its download from `downloads.kicad.org` took 3½ min, against under 10 s from GitHub. Both Windows jobs have a 20 min timeout, as the Linux `kicad` job does.
- [Timing-sensitive web tests are flaky on shared Windows runners] → they were made deterministic for #120; any new flake is fixed in the test, not retried.
- [~3 GB of installer downloads per CI run] → acceptable for now; revisit with caching if it becomes a problem.

## Open Questions

None.
