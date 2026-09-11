"""Command-line interface tests."""

from pathlib import Path

import pytest

from kicadspice import cli
from kicadspice.cli import main
from spicelib.raw.raw_classes import SpiceReadException


DIVIDER_NETLIST = (
    Path(__file__).parent / "assets" / "basic_R_divider" / "basic_R_divider.cir"
)


def test_operating_point_reports_kicad_node(capsys):
    original_contents = DIVIDER_NETLIST.read_bytes()

    assert main(["op", str(DIVIDER_NETLIST), "/Vout"]) == 0

    captured = capsys.readouterr()
    assert captured.out == "/Vout: 2.5 V\n"
    assert captured.err == ""
    assert DIVIDER_NETLIST.read_bytes() == original_contents


def test_operating_point_reports_hierarchical_node(tmp_path, capsys):
    netlist = tmp_path / "hierarchical.cir"
    netlist.write_text(
        ".title hierarchical divider\n"
        "R1 /sub/Vin 0 1k\n"
        "V1 /sub/Vin 0 DC 5\n"
        ".end\n"
    )

    assert main(["op", str(netlist), "/sub/Vin"]) == 0

    captured = capsys.readouterr()
    assert captured.out == "/sub/Vin: 5 V\n"
    assert captured.err == ""


def test_operating_point_rejects_missing_netlist(capsys):
    assert main(["op", "missing.cir", "/Vout"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot read netlist" in captured.err


def test_operating_point_rejects_unknown_node(capsys):
    assert main(["op", str(DIVIDER_NETLIST), "/missing"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "/missing" in captured.err


def test_operating_point_reports_simulation_failure(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "run_operating_point",
        lambda *_: (_ for _ in ()).throw(RuntimeError("ngspice failed")),
    )

    assert main(["op", str(DIVIDER_NETLIST), "/Vout"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Operating-point simulation failed" in captured.err


def test_operating_point_reports_raw_result_failure(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "run_operating_point",
        lambda *_: (_ for _ in ()).throw(SpiceReadException("invalid raw file")),
    )

    assert main(["op", str(DIVIDER_NETLIST), "/Vout"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Could not read operating-point results" in captured.err


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--version"])

    captured = capsys.readouterr()
    assert error.value.code == 0
    assert captured.out == "kicadspice 0.1\n"