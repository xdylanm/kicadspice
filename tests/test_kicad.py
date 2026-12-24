"""kicad-cli netlist export and the netlist's out-of-date status."""

import os
from pathlib import Path

import pytest
from netlistmod import Dialect, Netlist

from spiceanalyst.kicad import (
    CHECKING,
    TEMP_SUFFIX,
    VERSION_TIMEOUT,
    KicadCliError,
    NetlistExportError,
    export_netlist,
    find_kicad_cli,
    kicad_cli_info,
    netlist_status,
    legacy_netlist_path,
    missing_netlist_message,
    kicad_cli_major_minor,
    list_sheets,
    schematic_files,
    schematic_generator_version,
    sheet_netlist_path,
)
from tests.support import KICAD_VERSIONS, fake_kicad_cli, shell_exe, symlink_or_skip

ASSETS = Path(__file__).parent / "assets"
OLD = ".title old\nR9 x 0 1\n.end\n"


@pytest.fixture
def project(tmp_path):
    sch = tmp_path / "p.kicad_sch"
    sch.write_text("(kicad_sch)\n")
    return sch


def _netlist(schematic: Path) -> Path:
    """The schematic's ``_spice`` netlist path, with ``_spice`` created so a test can write it."""
    path = sheet_netlist_path(schematic)
    path.parent.mkdir(exist_ok=True)
    return path


def _no_temp(directory: Path) -> bool:
    return not any(p.name.endswith(TEMP_SUFFIX) for p in directory.iterdir())


# --- locating kicad-cli ---


def test_kicad_cli_env_wins_over_path(tmp_path, monkeypatch):
    on_path = tmp_path / "bin"
    on_path.mkdir()
    on_path_cli = shell_exe(on_path / "kicad-cli", "")
    fake = fake_kicad_cli(tmp_path)
    monkeypatch.setenv("PATH", str(on_path))
    monkeypatch.setenv("KICAD_CLI", str(fake))
    assert find_kicad_cli() == str(fake)
    monkeypatch.delenv("KICAD_CLI")
    assert os.path.normcase(find_kicad_cli()) == os.path.normcase(on_path_cli)


def test_missing_kicad_cli_names_env_var(tmp_path, monkeypatch, project):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(KicadCliError, match="KICAD_CLI"):
        export_netlist(project)
    assert not sheet_netlist_path(project).exists()
    info = kicad_cli_info()
    assert info["available"] is False and "KICAD_CLI" in info["reason"]


def test_kicad_cli_env_pointing_nowhere(tmp_path, monkeypatch):
    monkeypatch.setenv("KICAD_CLI", str(tmp_path / "nope"))
    info = kicad_cli_info()
    assert info["available"] is False and "KICAD_CLI" in info["reason"]


def test_kicad_cli_info_reports_version(tmp_path, monkeypatch):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    assert kicad_cli_info() == {"available": True, "version": "9.9.9"}


def test_kicad_cli_version_timeout_is_checking_not_unavailable(tmp_path, monkeypatch):
    slow = shell_exe(tmp_path / "slow-kicad-cli", 'if [ "$1" = version ]; then exec sleep 3; fi\n')
    monkeypatch.setenv("KICAD_CLI", str(slow))
    info = kicad_cli_info(timeout=0.3)
    assert info == {"available": False, "checking": True, "reason": CHECKING}


def test_kicad_cli_version_failure_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("KICAD_CLI", str(shell_exe(tmp_path / "bad-kicad-cli", "exit 4\n")))
    info = kicad_cli_info()
    assert info["available"] is False and "status 4" in info["reason"] and "checking" not in info


def test_version_timeout_allows_a_slow_appimage_start():
    assert VERSION_TIMEOUT >= 20


# --- export ---


def test_export_replaces_target(tmp_path, monkeypatch, project):
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    _netlist(project).write_text(OLD)
    project.with_name("p.src.cir").write_text(".title new\nR1 a 0 1k\n.end\n")
    assert export_netlist(project) == tmp_path / "_spice" / "p.cir"
    assert "R1 a 0 1k" in (tmp_path / "_spice" / "p.cir").read_text()
    assert _no_temp(tmp_path)
    assert "sch export netlist --format spice -o" in calls.read_text()


def test_export_does_not_write_through_a_planted_temp_link(tmp_path, monkeypatch, project):
    """The temporary file has a fresh name, so a link planted at a guessable one is never written through."""
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    outside = tmp_path / "outside.txt"
    outside.write_text("keep me")
    netlist = _netlist(project)
    planted = netlist.with_name(f".{netlist.name}{TEMP_SUFFIX}")
    symlink_or_skip(planted, outside)
    export_netlist(project)
    assert outside.read_text() == "keep me"
    assert planted.is_symlink() and not netlist.is_symlink()
    assert "R1 a 0 1k" in netlist.read_text()
    planted.unlink()
    assert _no_temp(netlist.parent)


@pytest.mark.parametrize(
    "body, expected",
    [
        ('echo "Failed to load schematic"; exit 3\n', r"exit status 3\).*Failed to load schematic"),
        ('printf "partial" > "$OUT"; echo boom >&2; exit 1\n', r"exit status 1\).*boom"),
        (': > "$OUT"\n', "without writing a netlist"),
        ("exit 0\n", "without writing a netlist"),
    ],
)
def test_failed_export_keeps_old_netlist(tmp_path, monkeypatch, project, body, expected):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, body)))
    target = _netlist(project)
    target.write_text(OLD)
    before = target.read_bytes()
    with pytest.raises(NetlistExportError, match=f"(?s){expected}"):
        export_netlist(project)
    assert target.read_bytes() == before
    assert _no_temp(tmp_path)


def test_export_timeout_keeps_old_netlist(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, 'printf x > "$OUT"; exec sleep 5\n')))
    target = _netlist(project)
    target.write_text(OLD)
    with pytest.raises(NetlistExportError, match="timed out"):
        export_netlist(project, timeout=0.5)
    assert target.read_text() == OLD
    assert _no_temp(tmp_path)


def test_export_creates_spice_folder_and_leaves_old_netlist(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    old = tmp_path / "p.cir"
    old.write_text(OLD)
    assert not (tmp_path / "_spice").exists()
    written = export_netlist(project)
    assert written == tmp_path / "_spice" / "p.cir"
    assert [p.name for p in (tmp_path / "_spice").iterdir()] == ["p.cir"]
    assert old.read_text() == OLD
    assert _no_temp(tmp_path) and _no_temp(tmp_path / "_spice")


# --- status ---


def _age(path: Path, seconds: int) -> None:
    stamp = path.stat().st_mtime - seconds
    os.utime(path, (stamp, stamp))


def test_status_missing_stale_current(project):
    assert netlist_status(project) == "missing"
    netlist = _netlist(project)
    netlist.write_text(OLD)
    _age(project, 100)
    assert netlist_status(project) == "current"
    _age(netlist, 200)
    assert netlist_status(project) == "stale"


def test_status_missing_when_only_old_netlist(project):
    (project.parent / "p.cir").write_text(OLD)
    assert netlist_status(project) == "missing"


def test_missing_message_names_old_netlist_only_when_present(tmp_path, project):
    netlist = sheet_netlist_path(project)
    plain = missing_netlist_message(netlist, project)
    assert str(netlist) in plain and "does not exist" in plain and "p.cir beside" not in plain and "move" not in plain
    old = legacy_netlist_path(project)
    assert old == tmp_path / "p.cir"
    old.write_text(OLD)
    hinted = missing_netlist_message(netlist, project)
    assert str(netlist) in hinted and str(old) in hinted and "_spice" in hinted and "Export" in hinted and "move p.cir" in hinted


def test_missing_message_for_a_sheet(tmp_path, project):
    (tmp_path / "p.amp.cir").write_text(OLD)
    netlist = sheet_netlist_path(project, "/amp/")
    assert netlist == tmp_path / "_spice" / "p.amp.cir"
    message = missing_netlist_message(netlist, project, "/amp/")
    assert str(tmp_path / "p.amp.cir") in message and "_spice" in message
    assert "p.amp.cir" not in missing_netlist_message(sheet_netlist_path(project), project)


def test_export_makes_netlist_current(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    _netlist(project).write_text(OLD)
    _age(sheet_netlist_path(project), 100)
    assert netlist_status(project) == "stale"
    export_netlist(project)
    assert netlist_status(project) == "current"


def _sheet(name: str) -> str:
    return f'  (sheet (property "Sheetname" "s") (property "Sheetfile" "{name}"))\n'


def test_sub_sheets_followed_recursively(tmp_path):
    top = tmp_path / "top.kicad_sch"
    (tmp_path / "sub").mkdir()
    top.write_text("(kicad_sch\n" + _sheet("sub/a.kicad_sch") + _sheet("sub/a.kicad_sch") + _sheet("gone.kicad_sch") + ")\n")
    (tmp_path / "sub" / "a.kicad_sch").write_text("(kicad_sch\n" + _sheet("b.kicad_sch") + ")\n")
    # b refers back to a: a loop
    (tmp_path / "sub" / "b.kicad_sch").write_text("(kicad_sch\n" + _sheet("a.kicad_sch") + ")\n")
    files = schematic_files(top)
    assert [p.name for p in files] == ["top.kicad_sch", "a.kicad_sch", "b.kicad_sch"]
    netlist = _netlist(top)
    netlist.write_text(OLD)
    for p in files:
        _age(p, 100)
    assert netlist_status(top) == "current"
    os.utime(tmp_path / "sub" / "b.kicad_sch")  # two levels down, saved after the netlist
    _age(netlist, 10)
    assert netlist_status(top) == "stale"


# --- the real kicad-cli ---


def test_real_export_of_basic_divider(tmp_path, monkeypatch, kicad_cli):
    import shutil

    shutil.copytree(ASSETS / "basic_R_divider", tmp_path / "d")
    schematic = tmp_path / "d" / "basic_R_divider.kicad_sch"
    (tmp_path / "d" / "_spice" / "basic_R_divider.cir").unlink()
    export_netlist(schematic)
    netlist = Netlist.load(sheet_netlist_path(schematic), dialect=Dialect.NGSPICE)
    assert {"R1", "R2", "V1"} <= {e.designator for e in netlist.elements()}
    assert any(net.name.lower() == "/vout" for net in netlist.nets())
    assert netlist_status(schematic) == "current"


def test_real_export_of_unloadable_schematic(tmp_path, monkeypatch, kicad_cli):
    bad = tmp_path / "bad.kicad_sch"
    bad.write_text("garbage")
    _netlist(bad).write_text(OLD)
    with pytest.raises(NetlistExportError, match="Failed to load schematic"):
        export_netlist(bad)
    assert sheet_netlist_path(bad).read_text() == OLD
    assert _no_temp(tmp_path)


# --- a schematic saved by a newer KiCad ---


def _saved_by(path: Path, version: str | None) -> Path:
    field = f'\t(generator_version "{version}")\n' if version else ""
    path.write_text(f'(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n{field}\t(uuid "u")\n)\n')
    return path


def _versioned_cli(directory: Path, version_body: str, export: str = 'echo "Failed to load schematic"; exit 3\n',
                   calls: Path | None = None) -> Path:
    log = f'echo "$@" >> "{calls.as_posix()}"\n' if calls else ""
    return shell_exe(directory / "vcli", log + f'if [ "$1" = version ]; then {version_body}; fi\nOUT=$7\n' + export)


@pytest.mark.parametrize("name", ["9.0", "10.0", "11.0"])
def test_generator_version_of_saved_projects(name):
    for platform in ("linux", "windows"):
        path = ASSETS / "opa" / platform / name / "opa_ckts" / "opa_ckts.kicad_sch"
        assert schematic_generator_version(path) == tuple(int(n) for n in name.split("."))


def test_generator_version_unknown(tmp_path):
    assert schematic_generator_version(_saved_by(tmp_path / "a.kicad_sch", None)) is None
    assert schematic_generator_version(_saved_by(tmp_path / "b.kicad_sch", "x")) is None
    assert schematic_generator_version(tmp_path / "missing.kicad_sch") is None


@pytest.mark.parametrize(
    "body, expected",
    [
        ("echo 10.0.9; exit 0", (10, 0)),
        ("echo 11.0.0; exit 0", (11, 0)),
        ("echo 10.0.9; exit 1", None),
        ("exit 0", None),
        ("echo nonsense; exit 0", None),
    ],
)
def test_kicad_cli_major_minor(tmp_path, body, expected):
    assert kicad_cli_major_minor(str(_versioned_cli(tmp_path, body))) == expected


def test_failed_export_of_newer_schematic_names_both_versions(tmp_path, monkeypatch):
    sch = _saved_by(tmp_path / "p.kicad_sch", "11.0")
    monkeypatch.setenv("KICAD_CLI", str(_versioned_cli(tmp_path, "echo 10.0.9; exit 0")))
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(sch)
    message = str(caught.value)
    assert message.startswith("p.kicad_sch was saved by KiCad 11.0, but kicad-cli is from KiCad 10.0")
    assert "Use kicad-cli from KiCad 11.0 or later (set KICAD_CLI to its path)." in message
    assert "exit status 3" in message and "Failed to load schematic" in message


@pytest.mark.parametrize("saved, cli", [("10.0", "10.0.9"), ("9.0", "10.0.9"), (None, "10.0.9"), ("11.0", None)])
def test_failed_export_without_newer_schematic_is_usual_error(tmp_path, monkeypatch, saved, cli):
    sch = _saved_by(tmp_path / "p.kicad_sch", saved)
    version = f"echo {cli}; exit 0" if cli else "exit 1"
    monkeypatch.setenv("KICAD_CLI", str(_versioned_cli(tmp_path, version)))
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(sch)
    assert "saved by" not in str(caught.value)
    assert str(caught.value).startswith("kicad-cli could not export the netlist of p.kicad_sch (exit status 3)")


def test_newest_sheet_file_version_is_used(tmp_path, monkeypatch):
    shutil_copy = __import__("shutil").copytree
    shutil_copy(ASSETS / "opa" / "linux" / "10.0" / "opa_ckts", tmp_path / "d")
    top = tmp_path / "d" / "opa_ckts.kicad_sch"
    child = next(p for p in schematic_files(top) if p != top)
    child.write_text(child.read_text().replace('(generator_version "10.0")', '(generator_version "11.0")', 1))
    monkeypatch.setenv("KICAD_CLI", str(_versioned_cli(tmp_path, "echo 10.0.9; exit 0")))
    with pytest.raises(NetlistExportError, match=f"{child.name} was saved by KiCad 11.0"):
        export_netlist(top)


def test_failed_sheet_export_of_newer_schematic_names_both_versions(tmp_path, monkeypatch):
    import shutil

    shutil.copytree(ASSETS / "opa" / "linux" / "11.0" / "opa_ckts", tmp_path / "d")
    top = tmp_path / "d" / "opa_ckts.kicad_sch"
    sheet = list_sheets(top)[1]["path"]
    monkeypatch.setenv("KICAD_CLI", str(_versioned_cli(tmp_path, "echo 10.0.9; exit 0")))
    with pytest.raises(NetlistExportError, match="saved by KiCad 11.0, but kicad-cli is from KiCad 10.0"):
        export_netlist(top, sheet=sheet)
    assert _no_temp(top.parent)


def test_successful_export_checks_the_version_once(tmp_path, monkeypatch):
    sch = _saved_by(tmp_path / "p.kicad_sch", "11.0")
    calls = tmp_path / "calls.txt"
    export = 'echo ".title x" > "$OUT"; echo "R1 a 0 1k" >> "$OUT"\n'
    monkeypatch.setenv("KICAD_CLI", str(_versioned_cli(tmp_path, "echo 10.0.9; exit 0", export, calls)))
    export_netlist(sch)
    export_netlist(sch)
    assert [line.split()[0] for line in calls.read_text().splitlines()] == ["version", "sch", "sch"]


def test_real_export_names_newer_saving_version(tmp_path, monkeypatch, kicad_cli):
    """Each saved opa_ckts project exports unless a newer KiCad saved it, which fails with both versions named."""
    import shutil

    cli = tuple(int(n) for n in kicad_cli.split("."))
    platform = "windows" if os.name == "nt" else "linux"
    for version in KICAD_VERSIONS:
        shutil.copytree(ASSETS / "opa" / platform / version / "opa_ckts", tmp_path / version)
        schematic = tmp_path / version / "opa_ckts.kicad_sch"
        if tuple(int(n) for n in version.split(".")) > cli:
            with pytest.raises(NetlistExportError) as caught:
                export_netlist(schematic)
            assert f"saved by KiCad {version}, but kicad-cli is from KiCad {kicad_cli}" in str(caught.value)
        else:
            export_netlist(schematic)
            assert sheet_netlist_path(schematic).is_file()


# --- files that cannot be written (#154) ---


class _Denied(PermissionError):
    winerror = 5  # ERROR_ACCESS_DENIED, as MoveFileEx reports a target another program holds open


def _held_netlist(monkeypatch, cause: str):
    """Make the final replace fail as it does for a netlist held open, with the description giving ``cause``."""
    from spiceanalyst import oserrors

    def refuse(source, target):
        raise _Denied(13, "Access is denied", str(source), None, str(target))

    monkeypatch.setattr(os, "replace", refuse)
    monkeypatch.setattr(oserrors, "WINDOWS", True)
    monkeypatch.setattr(oserrors, "_probe_write", lambda path: {"locked": 32, "denied": 5}[cause])


def test_netlist_that_cannot_be_replaced_names_the_netlist(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    target = _netlist(project)
    target.write_text(OLD)
    _held_netlist(monkeypatch, "locked")
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(project)
    assert str(caught.value) == f"Cannot write {target}: it is open in another program; close it there and run again."
    assert TEMP_SUFFIX not in str(caught.value)
    assert target.read_text() == OLD
    assert _no_temp(target.parent)


def test_netlist_refused_by_permissions(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    target = _netlist(project)
    target.write_text(OLD)
    _held_netlist(monkeypatch, "denied")
    with pytest.raises(NetlistExportError, match="^Cannot write .*p.cir: permission denied.$"):
        export_netlist(project)
    assert _no_temp(target.parent)


def test_folder_where_the_netlist_goes(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    target = _netlist(project)
    target.mkdir()
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(project)
    assert str(caught.value) == f"Cannot write {target}: {target} is a folder."
    assert _no_temp(target.parent)


def test_file_in_the_way_of_the_spice_folder(tmp_path, monkeypatch, project):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    blocker = tmp_path / "_spice"
    blocker.write_text("x")
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(project)
    assert str(caught.value) == f"Cannot create the output folder {blocker}: {blocker} is a file, not a folder."


def test_temporary_netlist_that_cannot_be_created_names_the_netlist(tmp_path, monkeypatch, project):
    import tempfile

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    target = _netlist(project)

    def refuse(dir, prefix, suffix):
        raise PermissionError(13, "Permission denied", str(Path(dir) / f"{prefix}x{suffix}"))

    monkeypatch.setattr(tempfile, "mkstemp", refuse)
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(project)
    assert str(caught.value) == f"Cannot write the netlist p.cir in {target.parent}: permission denied."


@pytest.mark.skipif(os.name != "nt", reason="on POSIX a rename over a read-only file succeeds")
def test_read_only_netlist(tmp_path, monkeypatch, project):
    import stat

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    target = _netlist(project)
    target.write_text(OLD)
    os.chmod(target, stat.S_IREAD)
    try:
        with pytest.raises(NetlistExportError) as caught:
            export_netlist(project)
    finally:
        os.chmod(target, stat.S_IREAD | stat.S_IWRITE)
    assert str(caught.value) == f"Cannot write {target}: the file is read-only."
    assert target.read_text() == OLD
    assert _no_temp(target.parent)


@pytest.mark.skipif(os.name != "nt", reason="Windows file locking")
@pytest.mark.parametrize("command", ["run", "export-netlist"])
def test_netlist_held_open_by_another_program(tmp_path, monkeypatch, capsys, project, command):
    import _winapi
    import json

    from spiceanalyst.cli import main

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    target = _netlist(project)
    target.write_text(OLD)
    config = tmp_path / "p.json"
    study = {"id": "dc", "name": "DC", "type": "op", "probes": ["/a"]}
    config.write_text(json.dumps({"project": str(project), "studies": [study]}))
    args = ["run", "--export-netlist", str(config)] if command == "run" else ["export-netlist", str(project)]
    # Open it as a program that does not share it would: no other process can write or replace it.
    handle = _winapi.CreateFile(str(target), 0x80000000, 0, 0, 3, 0, 0)
    try:
        code = main(args)
    finally:
        _winapi.CloseHandle(handle)
    captured = capsys.readouterr()
    line = f"Cannot write {target}: it is open in another program; close it there and run again."
    if command == "run":
        line = "Netlist export failed, so no study was run: " + line
    assert code != 0
    assert captured.err == line + "\n" and captured.out == ""
    assert target.read_text() == OLD
    assert _no_temp(target.parent)
