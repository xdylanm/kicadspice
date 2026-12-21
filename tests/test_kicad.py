"""kicad-cli netlist export and the netlist's out-of-date status."""

import os
from pathlib import Path

import pytest
from netlistmod import Dialect, Netlist

from kicadspice.kicad import (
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
    schematic_files,
    sheet_netlist_path,
)
from tests.support import fake_kicad_cli, needs_kicad, shell_exe, symlink_or_skip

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


@needs_kicad
def test_real_export_of_basic_divider(tmp_path, monkeypatch):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    import shutil

    shutil.copytree(ASSETS / "basic_R_divider", tmp_path / "d")
    schematic = tmp_path / "d" / "basic_R_divider.kicad_sch"
    (tmp_path / "d" / "_spice" / "basic_R_divider.cir").unlink()
    export_netlist(schematic)
    netlist = Netlist.load(sheet_netlist_path(schematic), dialect=Dialect.NGSPICE)
    assert {"R1", "R2", "V1"} <= {e.designator for e in netlist.elements()}
    assert any(net.name.lower() == "/vout" for net in netlist.nets())
    assert netlist_status(schematic) == "current"


@needs_kicad
def test_real_export_of_unloadable_schematic(tmp_path, monkeypatch):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    bad = tmp_path / "bad.kicad_sch"
    bad.write_text("garbage")
    _netlist(bad).write_text(OLD)
    with pytest.raises(NetlistExportError, match="Failed to load schematic"):
        export_netlist(bad)
    assert sheet_netlist_path(bad).read_text() == OLD
    assert _no_temp(tmp_path)
