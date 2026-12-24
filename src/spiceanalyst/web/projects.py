"""Project operations behind the web UI: pure functions over paths inside a root directory.

A project is identified by the root-relative POSIX path of its ``.kicad_sch``; its config is the
sibling ``<name>.json`` and its netlist is resolved the way ``spiceanalyst run`` resolves it.
"""

import copy
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from netlistmod import Dialect, Formula, Netlist, SpiceNetlistError

from spiceanalyst.cli import (
    STUDY_ERRORS,
    ConfigError,
    has_active_sweep,
    load_config,
    normalized_probes,
    resolve_netlist,
    resolve_schematic,
    run_study,
    simulate_ac,
    simulate_transient,
    study_file_stem,
    validate_config,
)
from spiceanalyst.config_format import CONFIG_FORMAT, is_own_schema_url, schema_url
from spiceanalyst.currents import branch_entries, probe_entries
from spiceanalyst.kicad import (
    KicadCliError,
    NetlistExportError,
    SheetPathError,
    export_netlist,
    is_temporary_schematic,
    legacy_netlist_path,
    list_sheets,
    missing_netlist_message,
    netlist_status,
    resolve_sheet,
    sheet_netlist_path,
)
from spiceanalyst.ngspice import old_ngspice_warning
from spiceanalyst.web.runs import RunStore, StudyRunning

SCHEMATIC_SUFFIX = ".kicad_sch"
JSON_INDENT = 4
# Windows refuses to rename over a file another handle has open: a concurrent config load hashing it, or
# an outside program (an editor, antivirus, an indexer). The watcher and page reports cannot overlap a
# save (all hold EventHub's order lock). Such a moment is brief, so the rename is retried for ~0.5 s.
REPLACE_ATTEMPTS = 25
REPLACE_RETRY_SECONDS = 0.02


class ProjectError(Exception):
    """A failed project operation; ``status`` is the HTTP status the API reports for it."""

    status = 400


class PathError(ProjectError):
    status = 400


class NotFound(ProjectError):
    status = 404


class Conflict(ProjectError):
    status = 409


class InvalidConfig(ProjectError):
    status = 422


class BadRequest(ProjectError):
    status = 400


class Unavailable(ProjectError):
    status = 503


class PointLimit(ProjectError):
    """A sweep with more points than the limit, run without ``force``."""

    status = 422


def resolve_inside(root: Path, relative: str) -> Path:
    """Resolve ``relative`` under ``root``, rejecting anything that lands outside it (``..``, symlinks)."""
    if not isinstance(relative, str) or not relative or "\0" in relative:
        raise PathError("A project path is required.")
    resolved_root = root.resolve()
    candidate = (resolved_root / relative).resolve()
    if not candidate.is_relative_to(resolved_root):
        raise PathError(f"Path {relative!r} is outside the project root.")
    return candidate


def _schematic(root: Path, relative: str, *, must_exist: bool = True) -> Path:
    path = resolve_inside(root, relative)
    if path.suffix != SCHEMATIC_SUFFIX:
        raise PathError(f"Path {relative!r} is not a {SCHEMATIC_SUFFIX} schematic.")
    if must_exist and not path.is_file():
        raise NotFound(f"Schematic {relative!r} does not exist.")
    return path


def _config_path(schematic: Path) -> Path:
    return schematic.with_suffix(".json")


def _confined(path: Path, root: Path) -> Path:
    """``path`` itself when it resolves inside ``root``; else a ``PathError`` naming it.

    For a project file found from the schematic's path (its config, a netlist, the export target):
    a symbolic link to a file outside the root must not be read, reported as present or missing, or
    written through. A dangling link counts by where it points.
    """
    resolved_root = root.resolve()
    if path.resolve().is_relative_to(resolved_root):
        return path
    try:
        name = Path(os.path.normpath(path)).relative_to(resolved_root).as_posix()
    except ValueError:
        raise PathError(
            f"{path.name} is outside the project root ({path}); start spiceanalyst with a root that contains it."
        ) from None
    raise PathError(
        f"{name} resolves outside the project root (it is, or is inside, a symbolic link to a place outside it);"
        " replace the link with a real file or folder, or start spiceanalyst with a root that contains its target."
    )


def _project_config(root: Path, schematic: Path) -> Path:
    """The schematic's ``<name>.json``, refused when it resolves outside the root."""
    return _confined(_config_path(schematic), root)


def version_of(path: Path) -> str:
    """The file's version: a short SHA-256 hash of its bytes, not its mtime, so quick successive writes differ.

    Writing the same bytes again keeps the version: nothing changed, so nothing is announced.
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _inside_file(path: Path, resolved_root: Path) -> bool:
    """True when ``path`` is a regular file that resolves inside the root."""
    resolved = path.resolve()
    return resolved.is_file() and resolved.is_relative_to(resolved_root)


def list_projects(root: Path) -> list[dict[str, Any]]:
    """Each ``.kicad_sch`` under the root with a sibling ``.kicad_pro`` or config, with its config/netlist flags.

    A ``.kicad_pro`` marks a KiCad project's root schematic; a config marks one already set up for
    spiceanalyst. Sub-sheet files and KiCad autosave copies have neither, so they are left out.
    """
    resolved_root = root.resolve()
    projects = []
    for schematic in sorted(resolved_root.rglob(f"*{SCHEMATIC_SUFFIX}")):
        if is_temporary_schematic(schematic) or not _inside_file(schematic, resolved_root):
            continue
        has_config = _has_config(schematic, resolved_root)
        if not has_config and not _inside_file(schematic.with_suffix(".kicad_pro"), resolved_root):
            continue
        projects.append(
            {
                "path": schematic.relative_to(resolved_root).as_posix(),
                "has_config": has_config,
                "has_netlist": _inside_file(sheet_netlist_path(schematic), resolved_root),
            }
        )
    return projects


def _has_config(schematic: Path, resolved_root: Path) -> bool:
    """A usable config, or a ``<name>.json`` link to a place outside the root (a config that fails to load,
    like a broken one, so that no Create config is offered over it); a dangling link inside the root is none."""
    config = _config_path(schematic)
    return _inside_file(config, resolved_root) or (config.is_symlink() and not config.resolve().is_relative_to(resolved_root))


def _replace(source: str, target: Path) -> None:
    """``os.replace``, retried while the target is briefly held open by a reader (Windows only)."""
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if os.name != "nt" or attempt == REPLACE_ATTEMPTS - 1:
                raise
            time.sleep(REPLACE_RETRY_SECONDS)


def _write_config(path: Path, config: dict[str, Any]) -> str:
    """Atomically replace ``path`` with ``config`` (temp file in the same directory, then rename).

    Returns the version of the bytes written, read back from the private temp file before the rename,
    so a write by someone else just after this one is not reported as this one's.
    """
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(config, stream, indent=JSON_INDENT)
            stream.write("\n")
        version = version_of(Path(temporary))
        _replace(temporary, path)
        return version
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def stamp(config: dict[str, Any], created: bool = False) -> dict[str, Any]:
    """A copy of ``config`` that starts with ``$schema`` and ``format_version``, the other keys in order after them.

    ``$schema`` is added only for a config being created; otherwise an existing one is kept, replaced
    only when it is spiceanalyst's own schema URL (for any format) with the current format's.
    """
    schema = config.get("$schema")
    if created or is_own_schema_url(schema):
        schema = schema_url(CONFIG_FORMAT)
    stamped: dict[str, Any] = {}
    if "$schema" in config or created:
        stamped["$schema"] = schema
    stamped["format_version"] = CONFIG_FORMAT
    stamped.update({key: value for key, value in config.items() if key not in ("$schema", "format_version")})
    return stamped


def create_config(root: Path, relative: str) -> dict[str, Any]:
    """Write ``<name>.json`` beside the schematic with one empty ``op`` study; never overwrites."""
    schematic = _schematic(root, relative)
    config_path = _project_config(root, schematic)
    if config_path.exists():
        raise Conflict(f"{config_path.name} already exists.")
    study: dict[str, Any] = {"id": "op", "name": "Operating point", "type": "op", "probes": {"voltage": [], "current": []}}
    if parameters := _starter_params(root, schematic):
        study["parameters"] = parameters
    config = stamp({"project": schematic.stem, "studies": [study]}, created=True)
    return {"config": config, "version": _write_config(config_path, config)}


def load_project_config(root: Path, relative: str) -> dict[str, Any]:
    """The project's config as parsed JSON, with its version token."""
    config_path = _project_config(root, _schematic(root, relative))
    if not config_path.is_file():
        raise NotFound(f"{config_path.name} does not exist.")
    try:
        # The version first: a write in between pairs an older version with newer content, which makes
        # the next save a conflict (safe); the other order could pair a newer version with older content.
        version = version_of(config_path)
        config = load_config(config_path)
    except FileNotFoundError as error:
        raise NotFound(f"{config_path.name} does not exist.") from error
    except OSError as error:
        raise InvalidConfig(f"Cannot read config file {config_path}: {error}") from error
    except ConfigError as error:
        raise InvalidConfig(str(error)) from error
    _migrate_probes(config)
    return {"config": config, "version": version}


def _migrate_probes(config: dict[str, Any]) -> None:
    """Show list-form ``probes`` in the object form; the file changes only when the UI next saves."""
    studies = config.get("studies")
    for study in studies if isinstance(studies, list) else []:
        if isinstance(study, dict) and isinstance(study.get("probes"), list):
            study["probes"] = normalized_probes(study["probes"])


def save_project_config(
    root: Path, relative: str, config: Any, version: str | None, overwrite: bool = False
) -> dict[str, str]:
    """Validate and write ``config``; refuse when the file changed since ``version`` unless overwriting."""
    config_path = _project_config(root, _schematic(root, relative))
    if not config_path.is_file():
        raise NotFound(f"{config_path.name} does not exist.")
    if not isinstance(config, dict):
        raise InvalidConfig("Config must be a JSON object.")
    try:
        validate_config(config)
    except ConfigError as error:
        raise InvalidConfig(str(error)) from error
    config = stamp(config)
    if not overwrite and version != version_of(config_path):
        raise Conflict(f"{config_path.name} changed on disk since it was loaded.")
    # Through a link (confined above, so inside the root) to its target: the link stays a link.
    return {"version": _write_config(config_path.resolve(), config)}


def _confined_netlist(root: Path, config_path: Path, project: str, sheet: str | None = None) -> Path:
    """``resolve_netlist`` for a config's ``project``, refused (``PathError``) before it is looked at when outside the root."""
    _confined(sheet_netlist_path(resolve_schematic(config_path, project, must_exist=False), sheet), root)
    return resolve_netlist(config_path, project, sheet=sheet)


def _netlist_path(root: Path, schematic: Path, sheet: str | None = None) -> Path:
    """The netlist of ``sheet`` (the whole design when empty), resolved as ``spiceanalyst run`` resolves it.

    Both the config it reads and the netlist must resolve inside the root (``PathError`` otherwise).
    """
    config_path = _project_config(root, schematic)
    if config_path.is_file():
        try:
            project = load_config(config_path).get("project")
        except ConfigError:
            project = None
        if isinstance(project, str) and project:
            return _confined_netlist(root, config_path, project, sheet)
    sibling = _confined(sheet_netlist_path(schematic, sheet), root)
    if not sibling.is_file():
        raise ConfigError(f"{missing_netlist_message(sibling, schematic, sheet)} Export it from KiCad.")
    return sibling


def _unique_names(names: Any) -> list[str]:
    """Names in order, de-duplicated case-insensitively, first spelling kept."""
    seen: dict[str, str] = {}
    for name in names:
        seen.setdefault(name.lower(), name)
    return list(seen.values())


def _value_text(value: Any) -> str:
    """A value as written; netlistmod's ``Formula.text`` lacks its braces."""
    return "{" + value.text + "}" if isinstance(value, Formula) else value.text


def _setting_text(param: Any) -> str:
    """A parameter's setting as written."""
    return _value_text(param.value)


def _element_values(netlist: Netlist) -> dict[str, str]:
    """Designator -> the value written on its element line (``R1 a b 10k`` gives ``10k``), for the
    elements that have one; sources, diodes, subcircuit instances and the like have none."""
    values: dict[str, str] = {}
    for element in netlist.elements():
        value = getattr(element, "value", None)
        if value is not None and getattr(value, "text", None) is not None:
            values.setdefault(element.designator, _value_text(value))
    return values


def _param_settings(params: Any) -> dict[str, str]:
    """Name -> setting text in order; a repeated name (any case) keeps its first spelling and setting."""
    seen: dict[str, str] = {}
    settings: dict[str, str] = {}
    for param in params:
        if param.name.lower() not in seen:
            seen[param.name.lower()] = param.name
            settings[param.name] = _setting_text(param)
    return settings


def _param_defs(netlist: Netlist) -> dict[str, str]:
    """Top-level `.param` name -> value text in netlist order; first spelling, last assignment's value."""
    return {
        assignments[0].name: _setting_text(assignments[-1])
        for assignments in netlist.params.values()
    }


def _starter_params(root: Path, schematic: Path) -> list[dict[str, str]]:
    """`.param` entries for a new study from the netlist's definitions; empty if it can't be read."""
    try:
        netlist = Netlist.load(_netlist_path(root, schematic), dialect=Dialect.NGSPICE)
        defs = _param_defs(netlist)
    except (ConfigError, SpiceNetlistError, OSError, PathError):
        return []
    return [{"param": name, "value": value} for name, value in defs.items()]


def netlist_info(root: Path, relative: str, sheet: str | None = None) -> dict[str, Any]:
    """Net names and component designators for the pickers, or ``available: false`` with a reason.

    With a hierarchical path ``sheet``, this describes that sheet's netlist instead of the whole design's.
    """
    schematic = _schematic(root, relative)
    try:
        netlist = Netlist.load(_netlist_path(root, schematic, sheet), dialect=Dialect.NGSPICE)
        # One entry per net, spelled as written in the netlist. Net.name is the case-folded
        # canonical name and the spellings include every case variant, so offering them all
        # would list the same net several times.
        nets = [net.spellings[0] if net.spellings else net.name for net in netlist.nets()]
        components = [element.designator for element in netlist.elements()]
        currents = probe_entries(netlist)
        branch_currents = branch_entries(netlist)
        models = {
            statements[0].name: _unique_names(p.name for st in statements for p in st.params)
            for statements in netlist.models.values()
        }
        param_defs = _param_defs(netlist)
        values = _element_values(netlist)
        param_values = {
            "components": {
                element.designator: settings
                for element in netlist.elements()
                if (settings := _param_settings(element.params))
            },
            "models": {
                statements[0].name: _param_settings(p for st in statements for p in st.params)
                for statements in netlist.models.values()
            },
        }
    except (ConfigError, SpiceNetlistError, OSError, PathError) as error:
        return {"available": False, "reason": str(error)}
    return {"available": True, "nets": nets, "components": components, "currents": currents, "branch_currents": branch_currents, "models": models, "params": param_values, "param_defs": param_defs, "values": values}


def _export_paths(root: Path, relative: str, sheet: str | None = None) -> tuple[Path, Path]:
    """The schematic a project's netlist comes from and the netlist, both confined to the root.

    That is the config's ``project`` when a readable config names one (as ``spiceanalyst run``
    resolves it), else the selected schematic.
    """
    schematic = _schematic(root, relative)
    source = schematic
    config_path = _project_config(root, schematic)
    if config_path.is_file():
        try:
            project = load_config(config_path).get("project")
        except ConfigError:
            project = None
        if isinstance(project, str) and project:
            _confined(resolve_schematic(config_path, project, must_exist=False), root)
            try:
                source = resolve_schematic(config_path, project)
            except ConfigError as error:
                raise InvalidConfig(str(error)) from error
    resolved_root = root.resolve()
    source = source.resolve()
    netlist = sheet_netlist_path(source, sheet)
    if not source.is_relative_to(resolved_root):
        raise BadRequest(f"The project's schematic {source.name} is outside the project root.")
    # The export target too: kicad-cli writes its temporary file beside it, so a linked _spice folder
    # would put files outside the root.
    return source, _confined(netlist, root)


def netlist_status_info(root: Path, relative: str, kicad_cli: dict[str, Any], sheet: str | None = None) -> dict[str, Any]:
    """``{"status", "netlist", "kicad_cli"}``: missing, stale or current, and the exporter's availability.

    A missing netlist with an old one beside the schematic also has ``legacy``, that file's root-relative path.

    For a hierarchical path that doesn't resolve, the response also has a ``problem`` message.
    """
    source, netlist = _export_paths(root, relative, sheet)
    info: dict[str, Any] = {
        "status": netlist_status(source, netlist, sheet),
        "netlist": netlist.relative_to(root.resolve()).as_posix(),
        "kicad_cli": kicad_cli,
    }
    if info["status"] == "missing":
        legacy = legacy_netlist_path(source, sheet)
        if _inside_file(legacy, root.resolve()):
            info["legacy"] = legacy.relative_to(root.resolve()).as_posix()
    if sheet and sheet.strip("/"):
        try:
            resolve_sheet(source, sheet)
        except SheetPathError as error:
            info["problem"] = str(error)
    return info


def export_project_netlist(root: Path, relative: str, kicad_cli: dict[str, Any], sheet: str | None = None) -> dict[str, Any]:
    """Export the project's netlist (or one sheet's) with kicad-cli; a failure leaves the previous netlist in place."""
    source, netlist = _export_paths(root, relative, sheet)
    if not source.is_file():
        raise NotFound(f"Schematic {source.name} does not exist.")
    try:
        export_netlist(source, netlist, sheet=sheet)
    except KicadCliError as error:
        raise Unavailable(str(error)) from error
    except (NetlistExportError, OSError) as error:
        raise InvalidConfig(str(error)) from error
    return netlist_status_info(root, relative, kicad_cli, sheet)


def project_sheets(root: Path, relative: str) -> list[dict[str, Any]]:
    """The hierarchical paths of the project's design, root first (see ``kicad.list_sheets``)."""
    source, _ = _export_paths(root, relative)
    if not source.is_file():
        raise NotFound(f"Schematic {source.name} does not exist.")
    try:
        return list_sheets(source)
    except SheetPathError as error:
        raise InvalidConfig(str(error)) from error


RUNNABLE_TYPES = ("op", "tran", "ac")


def run_project_study(
    root: Path, relative: str, study_id: str, runs: RunStore | None = None, force: bool = False,
    nominal: bool = False,
) -> dict[str, Any]:
    """Run one saved study as ``spiceanalyst run --study`` would; a ``tran`` or ``ac`` run is kept in ``runs``.

    An ``op`` study returns its probed values. A ``tran`` or ``ac`` study writes no CSV files: its
    working files go in the store's scratch directory (deleted once read), and it returns a run summary.
    A study with an enabled sweep axis starts a background sweep (as ``--sweep`` would) and returns at
    once with its ``sweep_id``; more than ``POINT_LIMIT`` points need ``force``. With ``nominal``, such a
    study runs once with its ``parameters`` instead, as ``spiceanalyst run`` without ``--sweep`` would.
    The response has a ``warning`` when ngspice is older than the minimum version.
    """
    schematic = _schematic(root, relative)
    config_path = _project_config(root, schematic)
    if not config_path.is_file():
        raise NotFound(f"{config_path.name} does not exist.")
    try:
        config = load_config(config_path)
        validate_config(config)
    except ConfigError as error:
        raise InvalidConfig(str(error)) from error
    study = next((s for s in config["studies"] if s["id"] == study_id), None)
    if study is None:
        raise NotFound(f"No study with id {study_id!r} in {config_path.name}.")
    try:
        netlist_path = _confined_netlist(root, config_path, config["project"], study.get("sheet"))
    except ConfigError as error:
        raise InvalidConfig(str(error)) from error
    if study["type"] not in RUNNABLE_TYPES:
        raise BadRequest(
            f"Study {study_id!r} has type {study['type']!r}; only 'op', 'tran' and 'ac' studies can run from the UI."
        )
    project = schematic.relative_to(root.resolve()).as_posix()
    key = (project, study["id"])
    if runs is not None:
        try:
            runs.check_idle(key)
        except StudyRunning as error:
            raise Conflict(str(error)) from error
    warning = old_ngspice_warning()
    if has_active_sweep(study) and not nominal:
        if runs is None:
            raise BadRequest("Sweeps can only run through the server.")
        response = _start_sweep(runs, key, netlist_path, study, config.get("simulator"), force)
    elif study["type"] == "op":
        response = run_study(netlist_path, study, config_path.parent, config.get("simulator"))
    elif runs is None:
        raise BadRequest("Tran and AC studies can only run through the server.")
    elif study["type"] == "ac":
        response = _run_ac(runs, project, netlist_path, study, config.get("simulator"))
    else:
        response = _run_tran(runs, project, netlist_path, study, config.get("simulator"))
    if warning:
        response["warning"] = warning
    if runs is not None:
        # Kept as the study's latest result (an op result or a failure replaces the last run), so a
        # reloaded page can show it again; see project_results.
        runs.record(key, response, _as_ran(study))
    return response


def _as_ran(study: dict[str, Any]) -> dict[str, Any]:
    """The study as it ran, in the form the UI's config has it (``probes`` migrated as on load)."""
    study = copy.deepcopy(study)
    _migrate_probes({"studies": [study]})
    return study


def project_key(root: Path, relative: str) -> str:
    """The project's root-relative posix schematic path, the form that names it in results and events."""
    return _schematic(root, relative, must_exist=False).relative_to(root.resolve()).as_posix()


def config_version(root: Path, project: str) -> str | None:
    """The project's config version, or None when the config file does not exist.

    A config that resolves outside the root raises ``PathError``: no version of an outside file is published.
    """
    config_path = _project_config(root, _schematic(root, project, must_exist=False))
    try:
        return version_of(config_path)
    except FileNotFoundError:
        return None


def project_results(root: Path, relative: str, runs: RunStore) -> dict[str, Any]:
    """The project's latest result per study, as kept by ``run_project_study``."""
    schematic = _schematic(root, relative)
    project = schematic.relative_to(root.resolve()).as_posix()
    return {"results": runs.results(project)}


def _start_sweep(
    runs: RunStore, key: tuple[str, str], netlist_path: Path, study: dict[str, Any],
    simulator: dict[str, Any] | None, force: bool,
) -> dict[str, Any]:
    from spiceanalyst.sweep import POINT_LIMIT, point_count

    count = point_count(study["sweep"])
    if count > POINT_LIMIT and not force:
        raise PointLimit(
            f"Study {study['name']!r} sweeps {count} points, more than {POINT_LIMIT}; confirm to run it anyway."
        )
    try:
        return runs.start_sweep(key, study, netlist_path, simulator).head()
    except StudyRunning as error:
        raise Conflict(str(error)) from error


def _run_tran(
    runs: RunStore, project: str, netlist_path: Path, study: dict[str, Any], simulator: dict[str, Any] | None = None
) -> dict[str, Any]:
    key = (project, study["id"])
    runs.discard(key)  # a failed re-run leaves no stale result behind
    run_id = runs.new_run_id()
    work_dir = runs.work_dir(run_id)
    head = {"id": study["id"], "name": study["name"]}
    try:
        times, found = simulate_transient(
            netlist_path, study["probes"], study["analysis"], study.get("parameters", []), study.get("sources") or None, work_dir,
            simulator,
        )
        run = runs.add(key, run_id, times, found, study_file_stem(study))
    except STUDY_ERRORS as error:
        return {**head, "status": "error", "error": str(error)}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    return {**head, "status": "ok", "type": "tran", **run.summary()}


def _run_ac(
    runs: RunStore, project: str, netlist_path: Path, study: dict[str, Any], simulator: dict[str, Any] | None = None
) -> dict[str, Any]:
    key = (project, study["id"])
    runs.discard(key)  # a failed re-run leaves no stale result behind
    run_id = runs.new_run_id()
    work_dir = runs.work_dir(run_id)
    head = {"id": study["id"], "name": study["name"]}
    try:
        frequencies, found = simulate_ac(
            netlist_path, study["probes"], study["analysis"], study.get("parameters", []), study.get("sources") or None, work_dir,
            simulator,
        )
        run = runs.add_ac(key, run_id, frequencies, found, study_file_stem(study), study["analysis"]["variation"])
    except STUDY_ERRORS as error:
        return {**head, "status": "error", "error": str(error)}
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    return {**head, "status": "ok", "type": "ac", **run.summary()}
