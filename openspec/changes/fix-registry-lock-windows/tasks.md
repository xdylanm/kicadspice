## 1. Registry I/O

- [ ] 1.1 Add `WINDOWS`, `IO_ATTEMPTS`, `IO_DELAY` and a helper that retries an operation on `PermissionError` on Windows, then re-raises
- [ ] 1.2 Split `_read` into strict (under the lock: missing file is empty, corrupt JSON is empty, other `OSError` retried then raised) and lenient (`read_registry`: retried, then empty) modes; use strict in `update_registry`
- [ ] 1.3 In `_locked`, treat `PermissionError` from the exclusive create as "held" on Windows (raise at once on POSIX); when `LOCK_WAIT` runs out, raise a `TimeoutError` naming the lock and the last cause
- [ ] 1.4 In `_locked`, let a failing stale-lock `unlink` fall through to the deadline check and sleep instead of looping immediately
- [ ] 1.5 In `_write`, retry `os.replace` through the helper and remove the temporary file if writing or replacing fails

## 2. Tests

- [ ] 2.1 `PermissionError` from the lock's exclusive create is retried on Windows (monkeypatched `os.open`), and raised at once on POSIX
- [ ] 2.2 A persistent lock `PermissionError` times out with a message naming the lock and the cause
- [ ] 2.3 A stale lock whose `unlink` fails transiently is still broken
- [ ] 2.4 `os.replace` failing transiently is retried; a persistent failure raises and leaves no temporary file
- [ ] 2.5 A transient read error under the lock is retried, and a persistent one fails the update without wiping other records; a missing file and corrupt JSON are treated as empty
- [ ] 2.6 Keep `test_concurrent_updates_keep_every_record`; run `tests/test_launcher.py` at least 20 times on Windows with unhandled thread exceptions as errors, then the full suite once
