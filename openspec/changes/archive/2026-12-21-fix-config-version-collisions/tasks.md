## 1. Content version

- [x] 1.1 In `src/kicadspice/web/projects.py`, make `version_of` return a short SHA-256 hash of the file's bytes
- [x] 1.2 Make `_write_config` return the version of the bytes it wrote (read back from its temp file before the rename), and use it in `create_config` and `save_project_config`
- [x] 1.3 In `load_project_config`, read the version before parsing the config
- [x] 1.4 On Windows, retry the config rename briefly while a reader (the watcher hashing the file) holds it open

## 2. Tests

- [x] 2.1 `tests/test_web.py`: a rewrite with the same mtime (restored with `os.utime`) gets a different version and a stale save against the first version is refused, while Overwrite succeeds; two saves of different content with the same mtime return different versions that each work for the next save; a save of identical bytes keeps the version; drop the mtime nudge in `test_save_conflict_and_explicit_overwrite`
- [x] 2.2 `tests/test_web_events.py`: the watcher tick announces a rewrite whose mtime is restored and does not announce a touch; over the live server, two saves whose writes share an mtime are both announced; make `test_save_event_reaches_the_other_page_only` and `test_unsaved_pages_in_save_response` save real changes, and remove the `_clock_past` workaround
- [x] 2.3 Run the touched test files three times and the full suite once on Windows

## 3. Docs

- [x] 3.1 `docs/api.md`: describe `version` as an opaque token identifying the config's content, unchanged by a write of the same bytes
