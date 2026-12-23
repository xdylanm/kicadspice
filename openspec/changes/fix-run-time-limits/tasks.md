## 1. Running programs

- [x] 1.1 `processes.py`: `run_program` with `cwd`, `env` and `writes`; stop the tree without a session of its own; wait without delay and open to Ctrl+C; `TemporaryOutputError`
- [x] 1.2 `run_ngspice` and `_run_export` use it, with their messages unchanged; cleanup after a timeout can't fail on a locked file
- [x] 1.3 Update the version checks and the tests that use the old name

## 2. Tests

- [x] 2.1 Both functions with a wrapper whose child outlives the limit: prompt return, right error, child stopped, nothing left behind
- [x] 2.2 Ctrl+C stops the tree; temporary files that can't be created; a file released late; large output
- [x] 2.3 The new tests fail without the fix

## 3. Docs and checks

- [x] 3.1 `CHANGELOG.md`
- [ ] 3.2 Full test suite with KiCad 9.0, 10.0 and 11.0, and `openspec validate fix-run-time-limits --strict`
