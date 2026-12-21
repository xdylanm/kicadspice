## Why

A project config's version is only the file's mtime (`str(path.stat().st_mtime_ns)`). Two writes that land within one step of the filesystem's file clock keep the same version, so a stale save can be accepted and overwrite a change (a lost update), and the second change is never announced to open pages. On Windows 11 (NTFS) two quick writes shared an mtime 147 times in 200; ext4 follows the kernel tick and FAT/exFAT use 2 s steps. Source: [#126](https://github.com/xdylanm/kicadspice/issues/126).

## What Changes

- A config's version identifies the file's content (a short hash of its bytes) instead of its mtime. It stays an opaque string to the page and the MCP server, so the API shape is unchanged; only the token's value changes.
- A save's conflict check, the save response's version, the `config` event's version and the watcher's change detection all use the content version, so two writes with different content always get different versions, however close together.
- Writing the same bytes again (a save that changes nothing, `touch`, or an outside edit that restores the content) keeps the version: there is nothing to announce or to conflict with.
- The version returned by a save is the version of the bytes that save wrote, and a load reads the version before the content, so a concurrent outside write can cause at most a spurious conflict or reload, never an accepted stale save.
- docs/api.md describes the version as an opaque content token.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "Load and save a project config", "Live update stream" and "Detecting config changes" describe the version as identifying the config file's content rather than its modification state, with scenarios for two writes within one file-time step.

## Impact

- `src/kicadspice/web/projects.py`: `version_of`, `_write_config`, `create_config`, `load_project_config`, `save_project_config`.
- The MCP server's config writes (`mcp_server.py`) pass the version through unchanged and need no code change.
- `docs/api.md`; tests in `tests/test_web.py` and `tests/test_web_events.py`.
- No change to the page's JavaScript: it compares versions only for equality.
