## Context

`version_of(path)` in `src/kicadspice/web/projects.py` returns `str(path.stat().st_mtime_ns)`. It is used by load, create and save (`load_project_config`, `create_config`, `save_project_config`), by `config_version`, which the `EventHub` calls for page reports, save notifications and the 1 s watcher tick (`EventHub.check`), and indirectly by the MCP server's config writes, which send back the version they read. File clocks are coarse (NTFS often shares an mtime between two quick writes; ext4 follows the kernel tick; FAT/exFAT use 2 s steps), so two writes can share a version: stale saves are accepted and the second change is not announced (#126).

The page's JavaScript (`app.js`, `sync.js`) and the MCP server treat the version as an opaque string and compare it only for equality, so its format can change freely.

## Goals / Non-Goals

**Goals:**
- Different config contents always get different versions.
- A save, a load and the watcher agree on the version of the same bytes.
- Concurrent outside writes cause at most a spurious conflict or an extra reload, never an accepted stale save.

**Non-Goals:**
- Closing the check-then-write window inside `save_project_config` (a write landing between the conflict check and the rename); it is as before and needs file locking, which no editor would honour anyway.
- Changing how the page or the MCP server use the version.

## Decisions

**Version = content hash only.** `version_of` returns the first 16 hex digits of the SHA-256 of the file's bytes (64 bits; collisions are not a practical concern for one file's history). Alternatives: mtime + size + hash keeps announcing a save or `touch` that changes nothing, and still has a stat/read pair that is not atomic. A pure content hash is simpler, needs a single read, and gives the right answer in the A→B→A case: a page that loaded A and saves while the file is A again overwrites nothing it has not seen.

**Identical bytes keep the version.** A save that writes the same bytes, a `touch`, or an outside edit that restores the content give the same version, so no `config` event is sent and no conflict arises. Nothing changed, so nothing is announced; this is documented in docs/api.md and the spec.

**Save returns the version of the bytes it wrote.** `_write_config` reads back its private temp file (made with `mkstemp`, so no one else writes it) after writing it and before `os.replace`, and returns the hash. Reading the temp file rather than re-reading the config after the rename means a write by someone else right after ours cannot be reported as ours; reading back the file (rather than hashing the JSON string) gets the exact bytes on disk, including Windows text-mode line endings. `create_config` and `save_project_config` return that version.

**Load reads the version before the content.** `load_project_config` computes the version, then parses the file. If the file changes in between, the page holds an older version with newer content: its next save is refused as a conflict (or the watcher sends it a reload), which is safe. The opposite order could pair a new version with old content and accept a stale save.

**Watcher always hashes.** `config_version` reads and hashes each shown project's config every tick. Configs are a few KB, the tick is once a second, and only projects shown by an open page are checked, so the read costs about as much as the stat it replaces. An mtime-and-size cache in front of the hash was considered and rejected: the bug is precisely a rewrite that keeps mtime (and often size, e.g. `10k` → `20k`), so such a cache would miss the changes this fix is for.

## Risks / Trade-offs

- [An outside editor that writes in place could be read half-written] → as before with mtimes, the next tick reads the finished file, sees a different hash and sends another event; the save path writes atomically.
- [Existing tests assumed a no-op save produces a new version] → update them to save a real change.
- [On Windows a rename over a file fails while another handle has it open, and a load now opens the config to hash it] → the watcher tick, page reports and `PUT /api/projects/config` all hold `EventHub`'s order lock, so an in-process watcher read never overlaps a save's rename; the risk is a concurrent `GET /api/projects/config` load or an outside program (an editor, antivirus, an indexer) holding the file open. `_write_config` retries `os.replace` on `PermissionError` for up to about half a second on Windows; such reads take microseconds. A reader that fails to open the file mid-rename (an outside write) makes the watcher skip that project for one tick, as for any error.
- [Reading the file costs more than a stat] → negligible for small configs at 1 Hz; documented above.

## Migration Plan

None: versions are not persisted. A page loaded before an upgrade holds an mtime version, which differs from every hash, so its next report gets a `config` event and it reloads (or shows the banner if it has unsaved edits).
