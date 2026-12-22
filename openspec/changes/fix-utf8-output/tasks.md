## 1. Regression tests (fail before the fix)

- [ ] 1.1 Subprocess test: run `python -m kicadspice.cli` with stdout captured as bytes, `PYTHONIOENCODING`/`PYTHONUTF8` removed from the environment, for a command that prints a path with `μ` (e.g. `ui --stop` on a `μ` folder, and `run` on a config in a `μ` folder); assert exit 0 and that the output decodes as UTF-8 and contains the path
- [ ] 1.2 Launcher test: `kicadspice ui --no-browser` on a folder named with `μ`, with the detached server's environment stripped of `PYTHONIOENCODING`/`PYTHONUTF8`; assert the server answers, its log holds the start line as UTF-8, and it stops cleanly
- [ ] 1.3 Unit test of the helper: a non-TTY cp1252 `TextIOWrapper` is reconfigured to UTF-8 keeping its `errors`; a TTY stream and a stream without `reconfigure` are left alone
- [ ] 1.4 Plugin test: `run_launcher` passes `encoding="utf-8"` and `errors="replace"` to `run`

## 2. Implementation

- [ ] 2.1 Add `_utf8_redirected_output()` to `cli.py` and call it first in `main`
- [ ] 2.2 Decode the launcher's output as UTF-8 with replacement in `kicad_plugin/plugin.py` `run_launcher`

## 3. Verification

- [ ] 3.1 Run the full test suite against the worktree's code, and the KiCad 10.0 tests
- [ ] 3.2 Reproduce manually: `ui --no-browser` on a `μ test` folder with stdout captured, `ui --list`, `ui --stop --all`, before (fails) and after (works)
- [ ] 3.3 `openspec validate fix-utf8-output --strict`
