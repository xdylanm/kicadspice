## Context

`launcher.py` keeps a JSON registry (`servers.json`) of running servers in the user's cache directory. `update_registry` takes a lock by creating `servers.json.lock` with `O_CREAT | O_EXCL`, reads the file, applies a change, writes a temporary file and `os.replace`s it over the registry. On Windows:

- Creating a file whose previous instance is delete-pending (another holder just unlinked the lock) fails with `PermissionError`, not `FileExistsError`. It escaped `_locked`, so the update was lost (#121; `test_concurrent_updates_keep_every_record` fails intermittently).
- `os.replace` fails with `PermissionError` while another process has `servers.json` open (Python opens files without `FILE_SHARE_DELETE`).
- Reading can fail transiently for the same reason (or antivirus/indexer handles). `_read` mapped every `OSError` to an empty registry, so a writer under the lock would then drop every other record.

Callers already handle `OSError` from `update_registry`: `serve` prints a warning when registering fails; unregistering and pruning suppress it.

## Goals / Non-Goals

**Goals:** no lost records under concurrent updates on Windows; transient errors retried within bounded time; an update never overwrites records it could not read; useful error when the lock cannot be taken.

**Non-Goals:** a different locking mechanism (`msvcrt.locking`, `fcntl`), new dependencies, changes to the registry format, the pid issue in #120.

## Decisions

1. **Treat `PermissionError` as transient on Windows only.** A module flag `WINDOWS = sys.platform == "win32"` gates it. On POSIX, `PermissionError` from the exclusive create means the cache directory is not writable, which retrying cannot fix; it is raised at once so the user sees the real cause rather than a timeout after `LOCK_WAIT`. On Windows an unwritable directory is indistinguishable from delete-pending, so it is retried until `LOCK_WAIT` and the `TimeoutError` then says the lock "could not be taken" and includes the last `PermissionError` (also chained as `__cause__`). Alternative: retry everywhere — rejected because it hides a real permissions problem on POSIX behind a 2 s wait.

2. **Stale-lock breaking.** A failing `unlink` of a stale lock (`PermissionError` on Windows when another process holds or is deleting it) no longer loops straight back; it falls through to the normal deadline check and sleep, so it cannot spin forever. A lock that vanished between the failed create and the `stat` still retries at once.

3. **Short bounded retry for replace and read.** A helper retries an operation on `PermissionError` (Windows only) up to `IO_ATTEMPTS = 20` times, `IO_DELAY = 0.025` s apart (about 0.5 s), then re-raises. This is shorter than `LOCK_WAIT` since readers hold the file only for a single read. The write removes its temporary file on any failure.

4. **Strict read under the lock, lenient read outside it.** `_read(path, strict)`: a missing file is an empty registry in both modes. An `OSError` other than "missing" is retried (Windows) and then raised in strict mode, so `update_registry` fails without writing; in lenient mode (`read_registry`, used by `last_port`, `live_servers` and the launcher's lookup) it falls back to an empty registry as before — those callers only lose a hint (a remembered port, a reusable server) and never write the full data back. `live_servers` prunes through `update_registry`, which only deletes records it saw, so it cannot clobber either.

5. **Corrupt JSON is treated as empty and overwritten, in both modes.** Writes are atomic (`os.replace`), so a concurrent writer never leaves a partial file; corrupt content can only come from outside (a hand edit, disk damage). Its records cannot be recovered, and refusing to write would leave every future `serve` unable to register. Alternative: fail, or keep a backup — rejected as more machinery than the case warrants; records are rebuilt as servers re-register.

## Risks / Trade-offs

- [A persistent `PermissionError` on Windows now costs up to `LOCK_WAIT` (2 s) before failing] → the error message names the lock and the cause; callers already report or suppress `OSError`.
- [A lenient read can still briefly miss a live server after 0.5 s of failures] → only means `ui` may start a server rather than reuse one, as before; no data is written from it.
- [The lock is still advisory and file-based] → unchanged; out of scope.
