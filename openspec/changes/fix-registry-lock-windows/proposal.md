## Why

On Windows the server registry lock can fail with `PermissionError` instead of waiting, so a concurrent `register_server` / `unregister_server` raises and its record is lost ([#121](https://github.com/xdylanm/kicadspice/issues/121)). Two `kicadspice serve` / `ui` processes starting or stopping together can then crash or leave a server unregistered. The same transient errors can hit the registry's replace and read, and a failed read under the lock is treated as an empty registry, which would overwrite every other record.

Source: https://github.com/xdylanm/kicadspice/issues/121

## What Changes

- Taking the registry lock retries, on Windows, when creating the lock file fails with `PermissionError` (a lock file that another holder has just deleted), until the existing lock wait runs out. Breaking a stale lock tolerates the same error. When the wait runs out, the error names the lock file and the underlying cause.
- Writing the registry retries a transient `PermissionError` from the atomic replace on Windows a few times, and removes its temporary file if the write fails.
- Reading the registry under the lock distinguishes a missing file (empty registry), a corrupt file (empty registry, overwritten) and an OS error (retried briefly on Windows, then the update fails) so an update never overwrites records it could not read.
- Lock-free reads (`read_registry`) stay lenient, but get the same short retry.
- Deterministic tests for each retry path and for the no-clobber rule.

## Capabilities

### New Capabilities

### Modified Capabilities
- `ui-launcher`: the "Server registry" requirement gains explicit rules that concurrent updates stay safe on Windows (transient errors retried, no lost records) and that an update which cannot read the registry fails instead of overwriting it.

## Impact

- `src/kicadspice/launcher.py`: `_read`, `_locked`, `_write`, `update_registry`, `read_registry`.
- `tests/test_launcher.py`: new tests; the existing concurrency test is kept.
- No new dependencies; no change to the registry file format or the CLI.
