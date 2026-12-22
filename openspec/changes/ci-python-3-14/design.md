## Decisions

- **A matrix on the two test jobs, not on every job.** The KiCad jobs already multiply by KiCad version, and the Windows ones download about 1 GB each; a Python matrix there would double that for little extra coverage.
- **Both platforms.** Process, file and console handling differ on Windows, and so do Python's changes to them.
- **`python-version` input with a default of 3.13** in `setup-tests`, so the KiCad jobs need no change.
