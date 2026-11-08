## 1. UI

- [x] 1.1 In `src/kicadspice/web/static/app.js`, remove the "Study" group (heading, "Delete study" and "Run" buttons) from the config panel template
- [x] 1.2 Add a delete button (`@click.stop="deleteStudy(s)"`, disabled while `running`, with title/aria-label) to each list entry beside the run arrow / type badge
- [x] 1.3 Adjust `deleteStudy` so selection changes only when the deleted study was the selected one
- [x] 1.4 Style the delete button in `src/kicadspice/web/static/app.css` next to `.run-one`

## 2. Verification

- [x] 2.1 Run the existing web tests (`pytest tests/test_web.py`) to confirm no API regressions
- [x] 2.2 Manually check in the browser: panel has no Study group; delete asks to confirm; cancel keeps the study; confirm removes it and marks unsaved; run arrow still works
