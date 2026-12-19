## Context

A config's `project` is interpreted in exactly one place: `cli.resolve_schematic(config_path, project)`. It joins the value to the config's folder and returns it as the schematic path. Every consumer goes through it, directly or via `resolve_netlist`:

- **`kicadspice run`:**
  - `plan_netlists`, then the `--export-netlist` loop;
  - the missing-netlist message;
  - the default output folder `<schematic dir>/_spice/data`.
- **Web UI (`web/projects.py`):**
  - `_netlist_path`, which is the netlist the parameters panel and runs read;
  - `_export_paths`, which feeds netlist status, Export netlist and the sheet list.

`create_config` writes `{"project": schematic.name}`.

So `"project": "amp.kicad_pro"` gives a `.kicad_pro` "schematic". The netlist name only uses the stem (`_spice/amp.cir`), so runs work. Export then hands `amp.kicad_pro` to kicad-cli, which fails with "Failed to load schematic" (#97).

## Goals / Non-Goals

**Goals:**
- `project` is the project name. `name`, `name.kicad_pro` and the legacy `name.kicad_sch` all resolve to `name.kicad_sch`.
- A clear error, before kicad-cli runs, when a name or `.kicad_pro` has no schematic.
- New configs use the bare name; legacy configs behave exactly as before.

**Non-Goals:**
- Rewriting existing configs to the bare name. That's a possible follow-up.
- Changing `kicadspice export-netlist`, which takes a schematic path, or the launcher's `PATH` argument.
- Changing how the web UI lists or identifies projects: still by `.kicad_sch`, and `?project=amp.kicad_sch` deep links stay as they are.

## Decisions

### 1. One resolver, three forms

`resolve_schematic` becomes:

```python
def resolve_schematic(config_path: Path, project: str) -> Path:
    path = Path(project)
    if not path.is_absolute():
        path = config_path.parent / path
    if project.endswith(".kicad_sch"):
        return path                                   # legacy: unchanged, no new check
    if project.endswith(".kicad_pro"):
        schematic = path.with_suffix(".kicad_sch")
    else:
        schematic = path.with_name(path.name + ".kicad_sch")  # append, never replace: amp.v2 -> amp.v2.kicad_sch
    if not schematic.is_file():
        raise ConfigError(f"The project {project!r} has no schematic: {schematic} does not exist.")
    return schematic
```

- **Exact lower-case suffixes (`str.endswith`).** `Path.suffix` would treat `amp.v2` as having the suffix `.v2`, so the code uses `str.endswith` instead.
- **The `.kicad_pro` file is not required to exist.** kicadspice reads only the schematic.
- **Why the existence check lives in the resolver:**
  - Every caller then gets the same message, before kicad-cli runs.
  - `validate_config` stays structural, with no filesystem access, as it is today.
  - It runs early in `run`: `plan_netlists` resolves first, so the run fails before any study runs, whether or not `--export-netlist` is given.
- **Why the legacy form gets no check:** the issue requires it to behave "exactly as before". Today a missing legacy schematic surfaces later, as a missing netlist or a kicad-cli error, and that stays.

**Alternative considered: check the schematic only where it is read (export, sheets).** That would let `run` work for a bare name whose schematic is gone as long as the netlist exists. Rejected: a config that names a project with no schematic is broken, and one rule at resolution time is simpler to explain and test.

### 2. Web: surface the resolver's error as a 422

- **`_export_paths`:** today it calls `resolve_schematic` without catching errors, so the new `ConfigError` would become a 500. It will catch `ConfigError` and raise `InvalidConfig` (422, `{"error": message}`, the status the web UI already uses for config problems). The UI already shows that response for netlist status and export.
- **`_netlist_path`:** its callers already catch `ConfigError`, so it needs no change.

### 3. `create_config` writes `schematic.stem`

It writes the bare name always, whether or not a `.kicad_pro` exists. The bare name resolves to the same schematic either way.

### 4. Docs

`docs/usage.md`:
- the config reference says `project` is the project name;
- the examples (`basic_R_divider`, `slew`, `binaryclockdiv`, `bjt_inverter`) use bare names;
- one short note lists the `.kicad_pro` and legacy `.kicad_sch` forms and the append rule.

## Risks / Trade-offs

- **[A value that used to be read as a schematic path is now appended to]:** an extensionless or other-extension value used to be taken literally as a schematic path. Any such config was already broken: kicad-cli can't load a non-`.kicad_sch` file, and the netlist would come from that odd stem. → No working config changes meaning.
- **[`run` now fails for a bare name whose schematic is missing, even when the netlist exists]:** This is a deliberate decision (1). The message names the expected schematic, so it's easy to fix.
- **[Tests use `"project": "x"` in pure validation calls]** (`tests/test_sweep.py`): `validate_config` doesn't resolve, so they're unaffected.

## Migration Plan

None required. Existing configs keep working, and new ones use the bare name. Converting old configs is optional, by hand or in a later change.
