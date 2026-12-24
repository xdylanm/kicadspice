"""Text files are read as UTF-8 and written as UTF-8 with LF line endings on every platform (issue #145).

The assertions are on bytes, so they mean the same on Linux; on Windows they fail when a call falls
back to the ANSI code page or to CRLF.
"""

import json
import locale
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from spiceanalyst import cli, ngspice, preview, sweep
from spiceanalyst.rawfile import read_raw
from spiceanalyst.web import projects
from tests.support import needs_sim

ASSETS = Path(__file__).parent / "assets"
DIVIDER_NETLIST = ASSETS / "basic_R_divider" / "_spice" / "basic_R_divider.cir"
NAME = "Sum µ Ω"  # µ is in cp1252, Ω is not
SOURCES = [{"name": "in", "type": "V", "nets": ["VCC", "/Vout"], "DC": 2.5}]  # agrees with the divider


def assert_utf8_lf(path: Path) -> str:
    data = path.read_bytes()
    assert b"\r" not in data
    assert not data.startswith(b"\xef\xbb\xbf")
    return data.decode("utf-8")


def divider_config(name: str = NAME) -> dict:
    return {
        "project": str(ASSETS / "basic_R_divider" / "basic_R_divider.kicad_sch"),
        "studies": [{"id": "op", "name": name, "type": "op", "probes": ["/Vout"], "sources": SOURCES}],
    }


# --- configs ----------------------------------------------------------------------------


def test_utf8_config_round_trips_non_cp1252_name(tmp_path):
    path = tmp_path / "c.json"
    path.write_bytes(json.dumps(divider_config(), ensure_ascii=False).encode("utf-8"))
    assert cli.load_config(path)["studies"][0]["name"] == NAME


def test_config_with_bom_loads(tmp_path):
    path = tmp_path / "c.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(divider_config(), ensure_ascii=False).encode("utf-8"))
    assert cli.load_config(path)["studies"][0]["name"] == NAME


def test_config_not_utf8_is_a_config_error(tmp_path, capsys):
    path = tmp_path / "c.json"
    path.write_bytes(json.dumps(divider_config("Sum \xb5")).replace("\\u00b5", "\xb5").encode("cp1252"))
    with pytest.raises(cli.ConfigError, match="not UTF-8 text"):
        cli.load_config(path)
    assert cli.main(["run", str(path)]) != 0
    assert "not UTF-8 text" in capsys.readouterr().err


def test_ui_saved_config_is_utf8_with_lf(tmp_path):
    folder = tmp_path / "root" / "p"
    folder.mkdir(parents=True)
    path = folder / "p.json"
    config = divider_config()
    projects._write_config(path, config)
    text = assert_utf8_lf(path)
    assert json.loads(text) == config
    assert text.count("\n") > 3


def test_ui_loads_config_with_bom(tmp_path):
    root = tmp_path / "root"
    folder = root / "basic_R_divider"
    folder.mkdir(parents=True)
    for name in ("basic_R_divider.kicad_sch", "basic_R_divider.kicad_pro"):
        (folder / name).write_bytes((ASSETS / "basic_R_divider" / name).read_bytes())
    config = {"project": "basic_R_divider.kicad_sch", "studies": [{"id": "op", "name": NAME, "type": "op", "probes": []}]}
    (folder / "basic_R_divider.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(config, ensure_ascii=False).encode("utf-8"))
    loaded = projects.load_project_config(root, "basic_R_divider/basic_R_divider.kicad_sch")
    assert loaded["config"]["studies"][0]["name"] == NAME


# --- files spiceanalyst writes ------------------------------------------------------------


def test_harness_in_non_cp1252_directory_is_utf8_with_lf(tmp_path):
    work = tmp_path / "tmp μ"
    work.mkdir()
    harness, _ = cli._prepare(DIVIDER_NETLIST, ".op", [], str(work), SOURCES)
    text = assert_utf8_lf(harness)
    assert f'.include "{(work / "spiceanalyst-netlist.cir").resolve()}"' in text
    assert "μ" in text


def test_spiceinit_is_utf8_with_lf(monkeypatch, tmp_path):
    # Python stands in for ngspice: it rejects the -b -r ... arguments and exits without a raw file.
    monkeypatch.setenv("NGSPICE_EXE", sys.executable)
    netlist = tmp_path / "n.cir"
    netlist.write_text(".end\n", encoding="utf-8")
    with pytest.raises(RuntimeError):
        ngspice.run_ngspice(netlist, "op", init="set x = µΩ\nset y = 1\n")
    assert assert_utf8_lf(tmp_path / ".spiceinit").endswith("set x = µΩ\nset y = 1\n")


def test_csv_is_utf8_and_keeps_crlf_rows(tmp_path):
    path = Path(cli._write_tran_csv(tmp_path, "w.csv", "/Ω", [(0.0, 1.0), (1.0, 2.0)]))
    data = path.read_bytes()
    assert data.decode("utf-8").startswith("time,/Ω\r\n")
    assert data.count(b"\r\n") == 3


def test_ac_csv_is_utf8(tmp_path):
    path = Path(cli._write_ac_csv(tmp_path, "a.csv", "/Ω", [(1.0, 1 + 2j)]))
    assert path.read_bytes().decode("utf-8").startswith("frequency,/Ω_re,/Ω_im\r\n")


@needs_sim
def test_sweep_sidecar_is_utf8_with_lf(tmp_path, capsys):
    divider = ASSETS / "param_divider"
    config = tmp_path / "c.json"
    config.write_text(json.dumps({"project": str(divider / "param_divider.kicad_sch"), "studies": [{
        "id": "op", "name": "Div Ω", "type": "op", "probes": ["/Vout"],
        "sweep": [{"targets": [{"param": "n", "label": "n µΩ"}], "values": ["2", "4"]}],
    }]}), encoding="utf-8")
    out = tmp_path / "o"
    assert cli.main(["run", str(config), "--sweep", "--output-dir", str(out), "--json"]) == 0
    capsys.readouterr()
    (sidecar,) = out.glob("*.sweep.json")
    data = json.loads(assert_utf8_lf(sidecar))
    assert data["study"]["name"] == "Div Ω"
    assert data["columns"][0]["label"] == "n µΩ"


def test_preview_netlist_is_utf8_with_lf(monkeypatch, tmp_path):
    written = {}

    def fake_run(netlist, *args, **kwargs):
        written["bytes"] = netlist.read_bytes()
        raise RuntimeError("stop")

    monkeypatch.setattr(preview, "run_ngspice", fake_run)
    with pytest.raises(preview.PreviewError):
        preview.preview_stimulus(tmp_path, {"type": "PULSE", "params": {"v1": 0, "v2": 1, "td": 0, "tr": "1u", "tf": "1u", "pw": "1m", "per": "2m"}})
    assert b"\r" not in written["bytes"]


# --- files spiceanalyst reads -------------------------------------------------------------


def test_ngspice_log_with_utf8_path_names_it(tmp_path):
    log = tmp_path / "n.log"
    log.write_bytes("Error: Could not find include file C:/m/modèles μ/jellybean.lib\n".encode("utf-8"))
    error = ngspice._failure("ngspice failed.", log, search_dir=tmp_path)
    assert "C:/m/modèles μ/jellybean.lib" in str(error)


def test_ngspice_log_mixing_utf8_and_code_page_lines(tmp_path):
    """ngspice writes paths from files in UTF-8 and paths from its command line in the ANSI code page."""
    log = tmp_path / "n.log"
    log.write_bytes(
        "Error: Could not find include file C:/m/modèles μ/jellybean.lib\r\n".encode("utf-8")
        + "    While reading C:\\Users\\Jürgen\\n.cir\r\n".encode(locale.getencoding())
    )
    error = str(ngspice._failure("ngspice failed.", log, search_dir=tmp_path))
    assert "C:/m/modèles μ/jellybean.lib" in error
    assert "While reading C:\\Users\\Jürgen\\n.cir" in error
    assert "\r" not in error


def test_ngspice_output_line_endings_become_lf():
    assert ngspice.decode_output(b"a\r\nb\rc\n") == "a\nb\nc\n"


def test_ngspice_log_invalid_byte_is_replaced(tmp_path):
    log = tmp_path / "n.log"
    log.write_bytes(b"Error: bad \x81 path\n")  # 0x81 is neither UTF-8 nor cp1252
    assert "bad \ufffd path" in str(ngspice._failure("ngspice failed.", log, search_dir=tmp_path))


def test_preview_first_error_reads_mixed_log(tmp_path):
    log = tmp_path / "p.log"
    log.write_bytes("Error on line 3 μ\n".encode("utf-8") + "C:\\Jürgen\\p.cir\n".encode(locale.getencoding()))
    assert preview._first_error(log).endswith("Error on line 3 μ\nC:\\Jürgen\\p.cir")


def test_captured_ngspice_output_is_utf8(monkeypatch, tmp_path):
    script = tmp_path / "fake.py"
    script.write_text("import sys\nsys.stdout.buffer.write('Error: Could not find include file C:/m/μ\\xe9/x.lib\\n'.encode('utf-8') + b'\\x81\\n')\nsys.exit(1)\n", encoding="utf-8")
    launcher = tmp_path / "fake.cmd" if sys.platform == "win32" else tmp_path / "fake"
    if sys.platform == "win32":
        launcher.write_text(f'@"{sys.executable}" "{script}" %*\n@exit /b %ERRORLEVEL%\n')
    else:
        launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        launcher.chmod(0o755)
    monkeypatch.setenv("NGSPICE_EXE", str(launcher))
    netlist = tmp_path / "n.cir"
    netlist.write_text(".end\n", encoding="utf-8")
    with pytest.raises(RuntimeError) as info:
        ngspice.run_ngspice(netlist, "op")
    assert "C:/m/μé/x.lib" in str(info.value)


def test_raw_file_with_utf8_vector_name_reads(tmp_path):
    raw = tmp_path / "r.raw"
    raw.write_bytes(
        "Title: t\nDate: x\nPlotname: Operating Point\nFlags: real\nNo. Variables: 1\nNo. Points: 1\n"
        "Variables:\n\t0\tv(/µΩ)\tvoltage\nValues:\n 0\t2.5\n".encode("utf-8")
    )
    assert read_raw(raw).get_wave("v(/µΩ)") == [2.5]


# --- file names on the ngspice command line (issue #153) ---------------------------------

TRAN = {"tstep": "1u", "tstop": "10u"}
AC = {"variation": "dec", "points": 5, "fstart": "1", "fstop": "1k"}


@pytest.mark.parametrize("sources", [None, SOURCES], ids=["plain", "harness"])
@pytest.mark.parametrize("analysis", ["op", "tran", "ac"])
def test_ngspice_command_line_file_names_are_ascii(tmp_path, monkeypatch, analysis, sources):
    """ngspice on Windows reads its command line in the ANSI code page, so the names spiceanalyst gives it are ASCII."""
    netlist, commands = _non_ascii_netlist(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="could not complete"):
        if analysis == "op":
            cli.run_operating_point(netlist, ["/Vout"], [], sources)
        elif analysis == "tran":
            cli.run_transient(netlist, ["/Vout"], TRAN, [], sources)
        else:
            cli.run_ac(netlist, ["/Vout"], AC, [], sources)
    (command,) = commands
    _assert_ascii_names(command, netlist)


@pytest.mark.parametrize("analysis", ["op", "tran", "ac"])
def test_sweep_point_command_line_file_names_are_ascii(tmp_path, monkeypatch, analysis):
    netlist, commands = _non_ascii_netlist(tmp_path, monkeypatch)
    study = {"id": "s", "name": "S", "type": analysis, "probes": ["/Vout"], "sources": SOURCES,
             "sweep": [{"targets": [{"ref": "R1", "field": "value"}], "values": ["1k", "2k", "3k"]}]}
    if analysis != "op":
        study["analysis"] = TRAN if analysis == "tran" else AC
    points = list(sweep.iter_points(netlist, study, jobs=2))
    assert [point.status for point in points] == ["error"] * 3
    assert all("could not complete" in point.error for point in points)
    assert len(commands) == 3
    for command in commands:
        _assert_ascii_names(command, netlist)
    assert len({Path(command[6]).parent for command in commands}) == 3  # each point in its own directory


def _non_ascii_netlist(tmp_path, monkeypatch) -> tuple[Path, list[list[str]]]:
    """The divider as ``_spice/opa μ 放大器.cir``, and the list each ngspice command line is recorded in (ngspice fails)."""
    spice = tmp_path / "_spice"
    spice.mkdir()
    netlist = spice / "opa μ 放大器.cir"
    netlist.write_bytes(DIVIDER_NETLIST.read_bytes())
    commands = []

    def fake_run(command, timeout, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 1, b"", b"")

    monkeypatch.setenv("NGSPICE_EXE", "ngspice")
    monkeypatch.setattr(ngspice, "run_program", fake_run)
    return netlist, commands


def _assert_ascii_names(command: list[str], netlist: Path) -> None:
    assert command[1:3] == ["-b", "-r"] and command[4] == "-o"
    paths = [Path(command[i]) for i in (3, 5, 6)]
    assert all(path.name.isascii() for path in paths), paths
    assert len({path.parent for path in paths}) == 1 and paths[0].parent != netlist.parent
    assert netlist.read_bytes() == DIVIDER_NETLIST.read_bytes()


# --- simulation in a temporary directory with a non-ASCII name ---------------------------


def _run_in_temp(tmp_path, monkeypatch, capsys, folder: str) -> dict:
    temp = tmp_path / folder
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))
    config = tmp_path / "c.json"
    config.write_text(json.dumps(divider_config(), ensure_ascii=False), encoding="utf-8")
    code = cli.main(["run", str(config), "--json", "--output-dir", str(tmp_path / "out")])
    (study,) = json.loads(capsys.readouterr().out)["studies"]
    assert code == 0, study
    return study


@needs_sim
def test_study_runs_with_non_ascii_temp_dir(tmp_path, monkeypatch, capsys):
    """é is in the Windows code page, so ngspice can open the paths on its command line; the harness include is UTF-8."""
    study = _run_in_temp(tmp_path, monkeypatch, capsys, "tmp é")
    assert study["name"] == NAME
    assert study["probes"]["voltage"]["/Vout"] == pytest.approx(2.5)


@needs_sim
@pytest.mark.xfail(
    sys.platform == "win32" and locale.getencoding() != "utf-8", strict=True,
    reason="ngspice on Windows reads its command-line paths in the ANSI code page, which has no μ",
)
def test_study_runs_with_non_cp1252_temp_dir(tmp_path, monkeypatch, capsys):
    study = _run_in_temp(tmp_path, monkeypatch, capsys, "tmp μ")
    assert study["probes"]["voltage"]["/Vout"] == pytest.approx(2.5)
