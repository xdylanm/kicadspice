## 1. Styling

- [ ] 1.1 In `src/kicadspice/web/static/app.css`, add a rule so text inputs inside `.src` labels (`.param .src`, `.analysis .src`) use the body font size and `var(--text)` color, and leave the caption label rules unchanged. Verify in the browser that the source DC, part DC/AC and Analysis `tstep`/`tstop`/`tstart` values match the net name and parameter value inputs.
- [ ] 1.2 Keep the warning state: make sure inputs in `.param .src.warn` still use `var(--warn-text)` on the warning background. Verify by giving a non-V/I part a DC value and checking that the field still shows the warning colors.
- [ ] 1.3 Check the dark theme and the narrow config panel. Verify the values use the dark theme's normal text color and the source row's DC value is not clipped badly at default panel width.

## 2. Tests

- [ ] 2.1 Add a test in `tests/test_web.py` that reads the packaged `app.css` (located relative to the `kicadspice.web` package, no absolute paths) and checks that the `.src` input reset rule sets the normal text color and font size. Verify that it passes with the change and fails if the rule is removed.
- [ ] 2.2 Run the full suite with `NGSPICE_EXE=~/.local/opt/ngspice/bin/ngspice pytest -q --no-header --tb=short -rfE --disable-warnings` and verify that every test passes.
