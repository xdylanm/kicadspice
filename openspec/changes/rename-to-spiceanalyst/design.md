## Context

See proposal.md for the motivation. Three things constrain the approach:

- Names are stored outside the repository: `$schema` in users' configs, the server registry in the cache folder, browser storage, KiCad's plugins folders, and agents' MCP settings.
- The schema URL contains both the repository name and the package path (`.../xdylanm/kicadspice/main/src/kicadspice/schemas/config-v1.schema.json`). Moving the package breaks that path whether or not GitHub redirects the repository.
- PyPI cannot rename a project, and its trusted publishers are tied to the repository name.

## Goals / Non-Goals

**Goals:**
- One reviewable change in which behavior differs only by name.
- Nobody on 0.1.0 is left with an unexplained failure.

**Non-Goals:**
- Running old and new installs side by side.
- Restructuring modules for future engines or netlist sources.
- Rewriting git history, archived OpenSpec changes, or the 0.1.0 changelog entry.

## Decisions

### 1. A clean break, without aliases
The old command, variables and import package are not kept. With 0.1.0 a day old, aliases would be permanent code and documentation for almost nobody. *Alternative:* accept the old names with a warning for one release; rejected for that reason.

### 2. Only the new schema URL
The code, schema, docs and test configs refer only to the URL under `xdylanm/spiceanalyst`. The config check already accepts any string as `$schema` and does not use it, so a config with the old URL still loads and runs. On save it is kept, like any other reference the user wrote. The only loss is that an editor may not find the schema until the user changes the line, which the upgrade notes ask for. *Alternative:* recognise the old URL and replace it on save; rejected as a permanent special case for very few configs.

### 3. The final `kicadspice` release only explains the rename
`compat/kicadspice/` holds a small package, version 0.1.1, with no dependencies. Its `kicadspice` command prints the message to standard error and exits with status 1, whatever its arguments. An old KiCad plugin that runs `kicadspice ui` therefore shows the message in its error dialog. *Alternatives:*
- depend on `spiceanalyst` and forward the command: this is an alias (decision 1), and hides the rename;
- depend on it with no command: `uv tool` refuses a package without a command.

It is built and uploaded once by hand. Teaching `release.yml` about a second package for a single upload is not worth it. It stays outside the main sdist, whose contents are an explicit list.

### 4. Cache and browser state start fresh
The registry holds running servers and last-used ports, and browser storage is tied to a port. Migrating either is more code than the loss justifies: panel sizes and plot layouts. A 0.1.0 server still running is invisible to the new launcher, so the upgrade note says to stop it first.

### 5. Specs: deltas for behavior, one sweep for the name
Only requirements whose behavior changes get deltas. The name alone appears in most specs, and full `MODIFIED` copies of them would bury the real changes. The sweep edits `openspec/specs/` directly, headings and purposes included, in its own commit. The deltas add requirements, or modify one whose heading does not contain the name, so they apply cleanly before or after the sweep.

### 6. Sweep by script, review by exception
Three case-preserving replacements (`kicadspice`, `KICADSPICE`, `Kicadspice`) after `git mv`, then a search for the old name in any case. What may remain: archived changes, this change, the 0.1.0 changelog entry, the upgrade notes, `compat/kicadspice/`, and the tests that check the old name is gone. Moves, sweep and hand edits are separate commits, so git follows the renames.

## Risks / Trade-offs

- [A 0.1.0 plugin folder left in KiCad gives two buttons] → The upgrade note says to delete it; its button shows the rename message once `kicadspice` 0.1.1 is installed.
- [Someone takes `spiceanalyst` on PyPI first] → The name is free as of 2026-12-24. Publish a rehearsal and the release soon; a pending publisher does not reserve a name.
- [A later repository named `kicadspice` breaks GitHub's redirects] → Never reuse that name under the account.
- [An editable install still points at the old package] → Reinstall the development environment after the move.
- [The name was not checked as a trademark] → Known gap; web, PyPI, npm and GitHub searches found no conflict.

## Migration Plan

1. Merge the change once CI passes. Rename the GitHub repository at the same time, because the new links work only after that.
2. PyPI's trusted publisher for `spiceanalyst` is set up (2026-12-24). Check that it names the repository `spiceanalyst`, workflow `release.yml` and environment `pypi`; add TestPyPI's the same way with environment `testpypi`, and rehearse.
3. Tag `v0.2.0`.
4. After a clean install of `spiceanalyst` from PyPI works, upload `kicadspice` 0.1.1.

**Rollback:** before step 3, revert the merge and rename the repository back. After step 3 the way is forward only: PyPI versions cannot be reused.
