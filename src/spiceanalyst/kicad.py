"""KiCad integration: exporting a project's SPICE netlist with kicad-cli, and its out-of-date status.

The exported netlist is KiCad's output as is; spiceanalyst never edits it (netlistmod edits only the
simulated copies). The user's schematic files are never modified either. A sheet of a hierarchy is
exported from temporary copies of its files that carry instance data with the sheet as the root
(see "Exporting a sheet" below); those copies are removed when the export ends.
"""

import contextlib
import functools
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

from spiceanalyst.oserrors import describe_output_error, describe_temporary_error
from spiceanalyst.processes import TemporaryOutputError, run_program
from spiceanalyst.schematic import Schematic, SchematicError, apply_edits, quote

MIN_KICAD_VERSION = (9, 0)
EXPORT_TIMEOUT = 60.0
# A KiCad AppImage's first start can take well over 5 s (issue #115).
VERSION_TIMEOUT = 20.0
OUTPUT_TAIL_LINES = 20
TEMP_SUFFIX = ".spiceanalyst-tmp"
# Sub-folder of the project schematic's directory that holds everything spiceanalyst generates.
SPICE_DIR = "_spice"
# Temporary schematic copies made while a sheet is exported; kicad-cli only loads names ending in .kicad_sch.
SCHEMATIC_TEMP_SUFFIX = TEMP_SUFFIX + ".kicad_sch"
NOT_FOUND = (
    "kicad-cli was not found on PATH or in KiCad's usual install folders; install KiCad 9 or later, "
    "or set KICAD_CLI to its path."
)
# The kicad-cli of the KiCad that started the plugin: a preference, unlike KICAD_CLI (see find_kicad_cli).
PLUGIN_KICAD_CLI = "SPICEANALYST_KICAD_CLI"
CHECKING = "kicad-cli is starting or slow to respond; checking again."


class KicadCliError(RuntimeError):
    """kicad-cli cannot be found or started, or is too old."""


class NetlistExportError(RuntimeError):
    """kicad-cli ran but did not produce a netlist, or the export could not be prepared."""


class SheetPathError(NetlistExportError):
    """A hierarchical path that does not name a sheet of the design, or a placement that can't be determined."""


def _path_key(path: str) -> str:
    """One spelling per file: resolves links and Windows 8.3 short names (``KICAD-~1.EXE``)."""
    return os.path.normcase(os.path.realpath(path))


def _is_executable(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.X_OK)


def _version_key(name: str) -> tuple[int, ...]:
    """``(10, 0)`` for a folder named ``10.0``; ``()`` for a name that is not a version."""
    match = re.fullmatch(r"(\d+)(?:\.(\d+))?", name)
    return tuple(int(part) for part in match.groups() if part is not None) if match else ()


def installed_kicad_clis(
    environ: Mapping[str, str] | None = None, platform: str | None = None, applications: Path = Path("/Applications")
) -> list[str]:
    r"""The kicad-cli of each KiCad in its standard install folders, by version folder from oldest to newest.

    Windows: ``%ProgramFiles%\KiCad\<version>\bin`` and ``%LOCALAPPDATA%\Programs\KiCad\<version>\bin``
    (sorted together by ``<version>``). macOS: ``KiCad.app`` in ``/Applications/KiCad`` and any other
    ``/Applications/KiCad*`` folder. Linux: none (packages put kicad-cli on PATH).
    """
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    found: list[tuple[tuple[int, ...], int, str]] = []
    if platform == "win32":
        roots = []
        if environ.get("ProgramFiles"):
            roots.append(Path(environ["ProgramFiles"]) / "KiCad")
        if environ.get("LOCALAPPDATA"):
            roots.append(Path(environ["LOCALAPPDATA"]) / "Programs" / "KiCad")
        for rank, root in enumerate(roots):
            try:
                folders = list(root.iterdir())
            except OSError:
                continue
            for folder in folders:
                cli = folder / "bin" / "kicad-cli.exe"
                if cli.is_file():
                    found.append((_version_key(folder.name), rank, str(cli)))
    elif platform == "darwin":
        try:
            folders = sorted(p for p in applications.iterdir() if p.name.startswith("KiCad"))
        except OSError:
            folders = []
        for rank, folder in enumerate(folders):
            cli = folder / "KiCad.app" / "Contents" / "MacOS" / "kicad-cli"
            if cli.is_file():
                found.append((_version_key(folder.name[len("KiCad"):].strip(" -_")), rank, str(cli)))
    found.sort(key=lambda item: (item[0], item[1]))
    return [cli for _, _, cli in found]


def _standard_kicad_clis() -> list[str]:
    """Hook for the standard install folders of this machine (tests replace it)."""
    return installed_kicad_clis()


def _candidates() -> tuple[list[str], list[str]]:
    """The preferred kicad-cli candidates (the plugin's, PATH's) and the standard installs, each path once."""
    seen: set[str] = set()

    def fresh(path: str) -> bool:
        key = _path_key(path)
        if key in seen:
            return False
        seen.add(key)
        return True

    preferred: list[str] = []
    hint = os.environ.get(PLUGIN_KICAD_CLI, "").strip()
    if hint and _is_executable(hint) and fresh(hint):
        preferred.append(hint)
    on_path = shutil.which("kicad-cli")
    if on_path and fresh(on_path):
        preferred.append(on_path)
    standard = [path for path in _standard_kicad_clis() if fresh(path)]
    return preferred, standard


Version = tuple[int, int] | None
VersionLookup = Callable[[str], Version]


def _too_old(version: Version) -> bool:
    """Whether a kicad-cli version is known to be below the minimum."""
    return version is not None and version < MIN_KICAD_VERSION


def _too_old_message(executable: str, version: tuple[int, int]) -> str:
    return (
        f"kicad-cli is from KiCad {version[0]}.{version[1]} ({executable}), but spiceanalyst needs KiCad "
        f"{MIN_KICAD_VERSION[0]}.{MIN_KICAD_VERSION[1]} or later; install a newer KiCad, or set KICAD_CLI to its kicad-cli."
    )


def find_kicad_cli(schematic: Path | None = None, version_of: VersionLookup | None = None) -> str:
    """The kicad-cli to use, for exporting ``schematic`` when given. ``version_of`` looks up a version.

    ``KICAD_CLI`` always wins. Otherwise the candidates are the plugin's kicad-cli
    (``SPICEANALYST_KICAD_CLI``), the one on PATH, then KiCad's standard installs. For a schematic whose
    saved version is known, the first of the plugin's and PATH's that can read it is used, else the
    first standard install, oldest version folder first, that can, else the first candidate (whose failure then names the versions).
    Without a known saved version: the plugin's, PATH's, else the newest install.

    A candidate known to be older than ``MIN_KICAD_VERSION`` is used only when all are; the caller checks for that.
    """
    version_of = version_of or functools.cache(cached_major_minor)
    configured = os.environ.get("KICAD_CLI")
    if configured:
        if not _is_executable(configured):
            raise KicadCliError(f"KICAD_CLI is set to {configured!r}, which is not an executable file.")
        return configured
    preferred, standard = _candidates()
    if not preferred and not standard:
        raise KicadCliError(NOT_FOUND)
    saved = _saved_version(Path(schematic))[0] if schematic is not None else None
    if saved is None:
        candidates = preferred + standard[::-1]
        if schematic is None and len(candidates) == 1:  # no choice to make, so don't run it
            return candidates[0]
    else:
        # Oldest version folder first, so the first install new enough is the oldest one and newer ones aren't run.
        candidates = preferred + standard
        for candidate in candidates:
            version = version_of(candidate)
            if version is not None and version >= max(saved, MIN_KICAD_VERSION):
                return candidate
    return next((candidate for candidate in candidates if not _too_old(version_of(candidate))), candidates[0])


def kicad_cli_info(timeout: float | None = None) -> dict[str, Any]:
    """``{"available": True, "version"}`` from ``kicad-cli version``, or ``{"available": False, "reason"}``.

    A version check that outlasts ``timeout`` (default ``VERSION_TIMEOUT``) says nothing about whether
    kicad-cli works, so it gives ``{"available": False, "checking": True, "reason"}`` instead.
    """
    limit = VERSION_TIMEOUT if timeout is None else timeout
    check = functools.cache(lambda executable: _run_version(executable, limit))  # one answer for choosing and reporting
    try:
        executable = find_kicad_cli(version_of=lambda path: check(path).version)
    except KicadCliError as error:
        return {"available": False, "reason": str(error)}
    found = check(executable)
    if found.timed_out:
        return {"available": False, "checking": True, "reason": CHECKING}
    if found.problem:
        return {"available": False, "reason": found.problem}
    if _too_old(found.version):
        return {"available": False, "reason": _too_old_message(executable, found.version)}
    return {"available": True, "version": found.text}


GENERATOR_VERSION = re.compile(r'\(generator_version\s+"(\d+)\.(\d+)')
HEADER_BYTES = 4096


def schematic_generator_version(path: Path) -> tuple[int, int] | None:
    """(major, minor) of the KiCad that saved the schematic file, from its ``generator_version``; None if unknown."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            header = handle.read(HEADER_BYTES)
    except OSError:
        return None
    match = GENERATOR_VERSION.search(header)
    return (int(match.group(1)), int(match.group(2))) if match else None


def _parse_version(output: str) -> Version:
    """(major, minor) from the output of ``kicad-cli version``."""
    match = re.match(r"\s*(\d+)\.(\d+)", output)
    return (int(match.group(1)), int(match.group(2))) if match else None


def kicad_cli_major_minor(executable: str, timeout: float | None = None) -> tuple[int, int] | None:
    """(major, minor) from ``executable version``; None when it fails, times out or prints no version."""
    return _run_version(executable, VERSION_TIMEOUT if timeout is None else timeout).version


class VersionCheck(NamedTuple):
    """What ``kicad-cli version`` said."""

    version: Version = None  # None when unknown
    timed_out: bool = False
    text: str = ""  # its first line
    problem: str = ""  # why it could not be run, or how it failed


def _run_version(executable: str, timeout: float) -> VersionCheck:
    try:
        completed = run_program([executable, "version"], timeout)
    except subprocess.TimeoutExpired:
        return VersionCheck(timed_out=True)
    except (OSError, subprocess.SubprocessError) as error:
        return VersionCheck(problem=f"kicad-cli could not be run: {error}")
    if completed.returncode != 0:
        return VersionCheck(problem=f"kicad-cli version exited with status {completed.returncode}.")
    output = completed.stdout.decode("utf-8", errors="replace").strip()
    return VersionCheck(_parse_version(output), text=output.splitlines()[0] if output else "")


_VERSIONS: dict[tuple[str, int, int], tuple[int, int] | None] = {}
_VERSIONS_LOCK = threading.Lock()


def cached_major_minor(executable: str) -> tuple[int, int] | None:
    """``kicad_cli_major_minor(executable)``, remembered by path, modification time and size for this process.

    A ``kicad-cli version`` can take seconds (an AppImage's first start, longer). A check that times out
    is not remembered, so the next call tries again.
    """
    try:
        stat = os.stat(executable)
    except OSError:
        return None
    key = (_path_key(executable), stat.st_mtime_ns, stat.st_size)
    with _VERSIONS_LOCK:
        if key in _VERSIONS:
            return _VERSIONS[key]
    check = _run_version(executable, VERSION_TIMEOUT)
    if not check.timed_out:
        with _VERSIONS_LOCK:
            _VERSIONS[key] = check.version
    return check.version


def clear_version_cache() -> None:
    with _VERSIONS_LOCK:
        _VERSIONS.clear()


def _saved_version(schematic: Path) -> tuple[tuple[int, int] | None, Path]:
    """The newest KiCad version that saved any of the schematic's files, and that file; None when unknown."""
    saved: tuple[int, int] | None = None
    newest = schematic
    for path in schematic_files(schematic):
        version = schematic_generator_version(path)
        if version is not None and (saved is None or version > saved):
            saved, newest = version, path
    return saved, newest


def _checked_note(executable: str, version_of: VersionLookup) -> str:
    """The other kicad-cli candidates and their versions, when KICAD_CLI does not decide; "" when there are none."""
    if os.environ.get("KICAD_CLI"):
        return ""
    preferred, standard = _candidates()
    key = _path_key(executable)
    others = [path for path in preferred + standard if _path_key(path) != key]
    if not others:
        return ""
    described = []
    for path in others:
        version = version_of(path)
        described.append(f"{path} (KiCad {version[0]}.{version[1]})" if version else f"{path} (version unknown)")
    return f" Also checked: {', '.join(described)}."


def _newer_schematic_note(executable: str, schematic: Path, version_of: VersionLookup) -> str:
    """Why a failed export may be a KiCad version mismatch, or "" when the schematic is not known to be newer."""
    saved, newest = _saved_version(schematic)
    if saved is None:
        return ""
    installed = version_of(executable)
    if installed is None or saved <= installed:
        return ""
    return (
        f"{newest.name} was saved by KiCad {saved[0]}.{saved[1]}, but kicad-cli is from KiCad "
        f"{installed[0]}.{installed[1]} and can't read files from newer versions. Use kicad-cli from KiCad "
        f"{saved[0]}.{saved[1]} or later (set KICAD_CLI to its path).{_checked_note(executable, version_of)}\n"
    )


def _tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-OUTPUT_TAIL_LINES:])


def export_netlist(
    schematic: Path, netlist: Path | None = None, timeout: float = EXPORT_TIMEOUT, sheet: str | None = None
) -> Path:
    """Export ``schematic``'s SPICE netlist, or that of the sheet at hierarchical path ``sheet``, and return it.

    The default target is ``sheet_netlist_path(schematic, sheet)``: ``_spice/<name>.cir`` in the
    schematic's directory for the whole design; ``_spice/`` is created when missing. kicad-cli writes a
    hidden temporary file in the same directory as the target, which then
    replaces the target in one rename, so the target is always either the complete old or the complete
    new netlist. On any failure the temporary files are removed and the target is left as it was.

    A schematic that is itself a sheet file placed once in another design is exported as that sheet
    (``_placement``); one placed more than once fails with a ``SheetPathError``.

    A kicad-cli older than ``MIN_KICAD_VERSION`` fails with a ``KicadCliError`` before anything is written.
    """
    schematic = Path(schematic)
    target = Path(netlist) if netlist is not None else sheet_netlist_path(schematic, sheet)
    names = sheet_names(sheet)
    # One lookup for this export: a check that times out isn't remembered, and must not be waited for twice.
    version_of = functools.cache(cached_major_minor)
    executable = find_kicad_cli(schematic, version_of)

    def check_version() -> None:
        if _too_old(version := version_of(executable)):
            raise KicadCliError(_too_old_message(executable, version))

    if names:
        prefix, sub_sheet = _placement(schematic, strict=True)
        resolved = _resolve(schematic, names, prefix)
        check_version()
        return _export_patched(executable, version_of, schematic, resolved.file, resolved.instance_path, sub_sheet, target, timeout)
    prefix, sub_sheet = _placement(schematic, strict=False)
    check_version()
    if sub_sheet:
        return _export_patched(executable, version_of, schematic, schematic, prefix, True, target, timeout)
    return _run_export(executable, version_of, schematic, schematic.name, target, timeout)


def _run_export(
    executable: str, version_of: VersionLookup, source: Path, label: str, target: Path, timeout: float,
    original: Path | None = None, copies: Iterable[Path] = (),
) -> Path:
    """Run kicad-cli on ``source`` into ``target`` through a temporary file; ``label`` names it in errors.

    ``original`` is the schematic whose files a failure is checked against for a newer KiCad version
    (``source`` itself when omitted; a temporary copy's original otherwise). ``copies`` are the temporary
    copies that kicad-cli reads and the caller then removes.
    """
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise NetlistExportError(describe_output_error(error, target.parent, folder=True)) from error
    # A fresh, private name (mkstemp creates it with O_EXCL): a fixed name could be planted as a symlink
    # that kicad-cli would write through. kicad-cli overwrites the empty file, on Windows too.
    try:
        handle, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=TEMP_SUFFIX)
    except OSError as error:
        raise NetlistExportError(describe_temporary_error(error, target.parent, f"the netlist {target.name}")) from error
    os.close(handle)
    temporary = Path(name)
    command = [executable, "sch", "export", "netlist", "--format", "spice", "-o", str(temporary), str(source)]
    try:
        try:
            completed = run_program(command, timeout, writes=(temporary, *copies))
        except subprocess.TimeoutExpired:
            raise NetlistExportError(f"kicad-cli timed out exporting {label} after {timeout:g} s.") from None
        except TemporaryOutputError as error:
            raise NetlistExportError(str(error)) from error
        except OSError as error:
            raise KicadCliError(f"kicad-cli could not be started: {error}") from error
        output = _tail((completed.stdout + b"\n" + completed.stderr).decode("utf-8", errors="replace"))
        if completed.returncode != 0:
            message = _newer_schematic_note(executable, original or source, version_of)
            message += f"kicad-cli could not export the netlist of {label} (exit status {completed.returncode})."
            raise NetlistExportError(message + (f"\n{output}" if output else ""))
        if not temporary.is_file() or temporary.stat().st_size == 0:
            message = f"kicad-cli exited without writing a netlist for {label}."
            raise NetlistExportError(message + (f"\n{output}" if output else ""))
        try:
            os.replace(temporary, target)
        except OSError as error:
            # The error names the temporary file too; describe the netlist only (issue #154).
            raise NetlistExportError(describe_output_error(error, target, example=None)) from error
    finally:
        _remove(temporary)
    return target


def _remove(path: Path) -> None:
    """Remove a temporary file; one that is still locked stays, rather than hide how the export ended."""
    with contextlib.suppress(PermissionError):
        path.unlink(missing_ok=True)


# --- hierarchical paths ---


def sheet_names(sheet: str | None) -> tuple[str, ...]:
    """The sheet names of a hierarchical path; ``()`` for the root (``None``, ``""`` or ``"/"``)."""
    return tuple(name for name in (sheet or "").strip("/").split("/") if name)


def canonical_sheet_path(sheet: str | None) -> str:
    """A hierarchical path in canonical form: ``/`` for the root, else ``/a/b/``."""
    names = sheet_names(sheet)
    return "/" + "".join(f"{name}/" for name in names)


_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


def _netlist_name(schematic: Path, sheet: str | None) -> str:
    names = sheet_names(sheet)
    return schematic.stem + "".join("." + _UNSAFE.sub("_", name) for name in names) + ".cir"


def sheet_netlist_path(schematic: Path, sheet: str | None = None) -> Path:
    """Where the netlist of ``sheet`` (the whole design when empty) of ``schematic`` is written.

    It is ``_spice/<stem>.cir`` or ``_spice/<stem>.<sheet names>.cir`` in the schematic's directory.
    """
    schematic = Path(schematic)
    return schematic.parent / SPICE_DIR / _netlist_name(schematic, sheet)


def legacy_netlist_path(schematic: Path, sheet: str | None = None) -> Path:
    """Where netlists were kept before the ``_spice`` folder: the same name, beside the schematic."""
    schematic = Path(schematic)
    return schematic.parent / _netlist_name(schematic, sheet)


def missing_netlist_message(netlist: Path, schematic: Path, sheet: str | None = None) -> str:
    """``netlist`` does not exist; names an old netlist beside the schematic when there is one."""
    message = f"{netlist} does not exist."
    legacy = legacy_netlist_path(schematic, sheet)
    if legacy.is_file():
        message += (
            f" Found {legacy} beside the schematic: netlists now live in the {SPICE_DIR} folder."
            f" Export the netlist again, or move {legacy.name} into {SPICE_DIR}/."
        )
    return message


@dataclass
class ResolvedSheet:
    """A placement of a sheet: its hierarchical path, instance path and sheet file."""

    path: str
    instance_path: str
    file: Path


def _load(path: Path) -> Schematic:
    try:
        return Schematic.load(path)
    except (SchematicError, OSError) as error:
        raise SheetPathError(f"Cannot read schematic {path.name}: {error}") from error


def _placement(schematic: Path, strict: bool) -> tuple[str, bool]:
    """The instance path that ``schematic``'s own symbols are placed at, and whether it is a sub-sheet file.

    A root schematic (its symbols' instance data starts at its own uuid, or it has none) gives
    ``/<uuid>``. A sheet file placed exactly once in another design gives that placement's path.
    Placed more than once, it raises ``SheetPathError``. A file that can't be parsed counts as a
    root when ``strict`` is false, so kicad-cli reports the problem as before.
    """
    try:
        sch = Schematic.load(schematic)
    except (SchematicError, OSError) as error:
        if strict:
            raise SheetPathError(f"Cannot read schematic {schematic.name}: {error}") from error
        return "", False
    own = f"/{sch.uuid}" if sch.uuid else ""
    paths = {p.value for p in sch.instance_paths()}
    if not paths or own in paths or sch.is_kicad6_format():
        return own, False
    if len(paths) > 1:
        raise SheetPathError(
            f"{schematic.name} is a sheet that is placed more than once in its design, so spiceanalyst cannot tell "
            "which placement to export. Open the root schematic as the project and set the study's hierarchical "
            "path (its 'sheet') to the placement you want."
        )
    return next(iter(paths)), True


def _sheet_file(parent: Path, reference: str) -> Path:
    return parent.parent / reference


def _resolve(schematic: Path, names: tuple[str, ...], prefix: str) -> ResolvedSheet:
    """Follow ``names`` down from ``schematic``, whose own placement is ``prefix``."""
    current, instance_path, walked = Path(schematic), prefix, "/"
    for name in names:
        sheets = _load(current).sheets()
        matches = [s for s in sheets if s.name == name]
        here = walked
        if not matches:
            available = ", ".join(sorted(s.name for s in sheets)) or "none"
            raise SheetPathError(
                f"Hierarchical path {canonical_sheet_path('/'.join(names))} does not resolve: no sheet named "
                f"{name!r} is placed in {here} (sheets placed there: {available})."
            )
        if len(matches) > 1:
            raise SheetPathError(
                f"Hierarchical path {canonical_sheet_path('/'.join(names))} does not resolve: the sheet name "
                f"{name!r} is not unique in {here}."
            )
        instance_path = f"{instance_path}/{matches[0].uuid}"
        current = _sheet_file(current, matches[0].file)
        walked = f"{walked}{name}/"
        if not current.is_file():
            raise SheetPathError(f"Sheet {walked} refers to {matches[0].file}, which does not exist.")
    return ResolvedSheet(canonical_sheet_path("/".join(names)), instance_path, current)


def resolve_sheet(schematic: Path, sheet: str | None) -> ResolvedSheet:
    """The placement of the sheet at hierarchical path ``sheet`` of ``schematic``; raises ``SheetPathError``."""
    prefix, _ = _placement(Path(schematic), strict=True)
    return _resolve(Path(schematic), sheet_names(sheet), prefix)


def list_sheets(schematic: Path) -> list[dict[str, Any]]:
    """The design's hierarchical paths, root first, then depth first with siblings by name.

    Each entry is ``{"path", "file"}``, plus ``"missing": True`` for a sheet whose file is not found
    (nothing below it is listed). Raises ``SheetPathError`` when the root can't be read.
    """
    schematic = Path(schematic)
    entries: list[dict[str, Any]] = [{"path": "/", "file": schematic.name}]

    def walk(path: Path, hierarchical: str, chain: tuple[Path, ...]) -> None:
        try:
            sheets = Schematic.load(path).sheets()
        except (SchematicError, OSError):
            return
        for ref in sorted(sheets, key=lambda r: r.name):
            child = _sheet_file(path, ref.file)
            entry: dict[str, Any] = {"path": f"{hierarchical}{ref.name}/", "file": ref.file}
            if not child.is_file():
                entry["missing"] = True
                entries.append(entry)
                continue
            entries.append(entry)
            key = child.resolve()
            if key not in chain:
                walk(child, entry["path"], chain + (key,))

    _load(schematic)
    walk(schematic, "/", (schematic.resolve(),))
    return entries


# --- exporting a sheet ---


def _export_patched(
    executable: str, version_of: VersionLookup, schematic: Path, top: Path, prefix: str, sub_sheet: bool, target: Path,
    timeout: float,
) -> Path:
    """Export the sheet in ``top`` placed at instance path ``prefix`` as the root, from patched copies.

    Every file of the sheet's subtree is copied into ``schematic``'s directory. In each copy, every
    instance path that is ``prefix`` or below it gets a sibling entry rewritten to start at the
    sheet's own uuid instead, and each sheet file reference points at the copy of that file.
    """
    directory = Path(schematic).parent
    token = secrets.token_hex(4)
    top_sch = _load(top)
    if not top_sch.uuid:
        raise SheetPathError(f"Sheet file {top.name} has no uuid, so it cannot be exported as a sheet.")
    new_root = f"/{top_sch.uuid}"

    # The subtree's files, each once, and the name of each one's copy.
    order: list[Path] = []
    copies: dict[Path, str] = {}
    loaded: dict[Path, Schematic] = {}
    pending = [Path(top)]
    while pending:
        path = pending.pop(0)
        key = path.resolve()
        if key in copies:
            continue
        sch = top_sch if key == Path(top).resolve() else _load(path)
        if sch.is_kicad6_format():
            raise SheetPathError(
                f"{path.name} was saved in the KiCad 6 format, which keeps instance data in a 'symbol_instances' "
                "list. Open the project in KiCad 9 or later and save it, then export again."
            )
        copies[key] = f".{path.stem}.{token}-{len(order)}{SCHEMATIC_TEMP_SUFFIX}"
        order.append(path)
        loaded[key] = sch
        for ref in sch.sheets():
            child = _sheet_file(path, ref.file)
            if not child.is_file():
                raise SheetPathError(f"{path.name} refers to sheet file {ref.file}, which does not exist.")
            pending.append(child)

    written: list[Path] = []
    try:
        for path in order:
            key = path.resolve()
            sch = loaded[key]
            edits: list[tuple[int, int, str]] = []
            for entry in sch.instance_paths():
                if entry.value == prefix or entry.value.startswith(prefix + "/"):
                    rewritten = new_root + entry.value[len(prefix) :]
                    node_text = sch.text[entry.node.start : entry.node.end]
                    offset = entry.atom.start - entry.node.start
                    copy_text = node_text[:offset] + quote(rewritten) + node_text[offset + entry.atom.end - entry.atom.start :]
                    edits.append((entry.node.end, entry.node.end, "\n" + sch.indentation(entry.node) + copy_text))
            for ref in sch.sheets():
                if ref.file_atom is not None:
                    child_key = _sheet_file(path, ref.file).resolve()
                    edits.append((ref.file_atom.start, ref.file_atom.end, quote(copies[child_key])))
            copy_path = directory / copies[key]
            try:
                copy_path.write_text(apply_edits(sch.text, edits), encoding="utf-8", newline="\n")
            except OSError as error:  # a partly written copy is removed by _remove_companions
                raise _copy_error(error, directory, path) from error
            written.append(copy_path)
        top_copy = directory / copies[Path(top).resolve()]
        project = _project_file(schematic, sub_sheet)
        if project is not None:
            project_copy = top_copy.with_suffix(".kicad_pro")
            settings = project.read_bytes()
            try:
                project_copy.write_bytes(settings)
            except OSError as error:
                raise _copy_error(error, directory, project) from error
            written.append(project_copy)
        label = schematic.name if top == schematic else f"{top.name} (a sheet of {schematic.name})"
        return _run_export(executable, version_of, top_copy, label, target, timeout, original=schematic, copies=written)
    finally:
        for path in written:
            _remove(path)
        _remove_companions(directory, token)


def _copy_error(error: OSError, directory: Path, original: Path) -> NetlistExportError:
    """The export error for a temporary copy of ``original`` that cannot be written in ``directory``."""
    return NetlistExportError(describe_temporary_error(error, directory, f"a temporary copy of {original.name}"))


def _remove_companions(directory: Path, token: str) -> None:
    """Remove files that kicad-cli wrote beside this export's copies: KiCad 10 and later save a ``.kicad_prl``.

    ``token`` is random for each export, so only files named after this export's own copies match.
    """
    for path in directory.iterdir():
        if f".{token}-" in path.name and TEMP_SUFFIX in path.name and path.is_file():
            _remove(path)


def _project_file(schematic: Path, sub_sheet: bool) -> Path | None:
    """The ``.kicad_pro`` whose settings a sheet export uses: the project's own, or the only one beside a sub-sheet file."""
    own = Path(schematic).with_suffix(".kicad_pro")
    if own.is_file():
        return own
    if sub_sheet:
        candidates = [p for p in Path(schematic).parent.glob("*.kicad_pro") if not p.name.startswith(".")]
        if len(candidates) == 1:
            return candidates[0]
    return None


def is_temporary_schematic(path: Path) -> bool:
    """True for spiceanalyst's own temporary schematic copies."""
    return Path(path).name.endswith(SCHEMATIC_TEMP_SUFFIX)


def schematic_files(schematic: Path) -> list[Path]:
    """The schematic and every sub-sheet file it references, recursively, each once; missing files skipped."""
    seen: set[Path] = set()
    ordered: list[Path] = []
    pending = [Path(schematic)]
    while pending:
        path = pending.pop()
        key = path.resolve()
        if key in seen or not path.is_file() or is_temporary_schematic(path):
            continue
        seen.add(key)
        ordered.append(path)
        try:
            sheets = Schematic.load(path).sheets()
        except (SchematicError, OSError):
            continue
        for ref in sheets:
            if ref.file:
                pending.append(_sheet_file(path, ref.file))
    return ordered


def netlist_status(schematic: Path, netlist: Path | None = None, sheet: str | None = None) -> str:
    """``missing``, ``stale`` (a schematic file is newer than the netlist) or ``current``.

    For a sheet, the files are the sheet's own file and those below it. When the hierarchical path
    doesn't resolve, an existing netlist counts as ``stale`` so that the user is prompted to export.
    """
    target = Path(netlist) if netlist is not None else sheet_netlist_path(schematic, sheet)
    try:
        exported = target.stat().st_mtime_ns
    except OSError:
        return "missing"
    if sheet_names(sheet):
        try:
            top = resolve_sheet(Path(schematic), sheet).file
        except SheetPathError:
            return "stale"
    else:
        top = Path(schematic)
    for path in schematic_files(top):
        try:
            if path.stat().st_mtime_ns > exported:
                return "stale"
        except OSError:
            continue
    return "current"
