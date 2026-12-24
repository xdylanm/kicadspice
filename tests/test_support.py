"""Tests for the shared test helpers."""

from pathlib import Path

import pytest

from spiceanalyst.ngspice import parse_ngspice_major
from tests import support

LIB = Path("/lib/dir/jellybean.lib")


@pytest.mark.parametrize(
    "line",
    [
        '.include "jellybean.lib"',
        ".include jellybean.lib",
        '.include "spice/jellybean.lib"',
        '.include "~/models/jellybean.lib"',
        '.include "/any/absolute/path/jellybean.lib"',
        '.lib "other/jellybean.lib"',
    ],
)
def test_localize_rewrites_each_path_form(line):
    out = support.localize_library(f"* head\n{line}\nR1 a b 1k\n", LIB)
    assert f'"{LIB}"' in out
    assert out.splitlines()[0] == "* head"
    assert out.splitlines()[2] == "R1 a b 1k"
    assert "jellybean.lib" not in out.replace(str(LIB), "")


def test_localize_keeps_directive_and_rewrites_all_matches_only():
    text = '.include "a/jellybean.lib"\n.include "other.lib"\n.include "b/jellybean.lib"\n'
    out = support.localize_library(text, LIB).splitlines()
    assert out == [f'.include "{LIB}"', '.include "other.lib"', f'.include "{LIB}"']


def test_localize_fails_when_library_not_included():
    with pytest.raises(ValueError, match="jellybean.lib"):
        support.localize_library('.include "other.lib"\n', LIB)


def test_localized_project_copies_and_leaves_source_unchanged(tmp_path):
    source = Path(__file__).parent / "assets" / "clk_pulse"
    before = (source / "_spice" / "clk_pulse.cir").read_bytes()
    schematic = support.localized_project(source, tmp_path / "copy", "clk_pulse", LIB)
    assert schematic == tmp_path / "copy" / "clk_pulse.kicad_sch"
    assert f'.include "{LIB}"' in (schematic.parent / "_spice" / "clk_pulse.cir").read_text()
    assert (source / "_spice" / "clk_pulse.cir").read_bytes() == before


def test_library_path_prefers_env_override(tmp_path, monkeypatch):
    lib = tmp_path / "custom.lib"
    lib.write_text("* x\n")
    monkeypatch.setenv("OPENJELLYBEAN_LIB", str(lib))
    assert support.library_path() == lib


def test_library_path_env_pointing_nowhere_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENJELLYBEAN_LIB", str(tmp_path / "missing.lib"))
    assert support.library_path() is None


def test_library_path_defaults_to_installed_package(monkeypatch):
    monkeypatch.delenv("OPENJELLYBEAN_LIB", raising=False)
    path = support.library_path()
    assert path is not None and path.name == "jellybean.lib"


@pytest.mark.parametrize("banner,expected", [("** ngspice-42 : Circuit", 42), ("***\n** ngspice-47.1 x", 47), ("** ngspice-46+ : x", 46), ("/opt/ngspice-44/bin", None), ("garbage", None)])
def test_parse_ngspice_major(banner, expected):
    assert parse_ngspice_major(banner) == expected


def _fake(tmp_path, banner):
    return support.shell_exe(tmp_path / "ngspice", f"echo '{banner}'\n")


@pytest.mark.parametrize("banner,reason", [("** ngspice-42 : x", "found 42"), ("hello", "not found")])
def test_sim_unavailable_for_old_or_unreadable_ngspice(tmp_path, monkeypatch, banner, reason):
    monkeypatch.setenv("NGSPICE_EXE", str(_fake(tmp_path, banner)))
    message = support.sim_unavailable_reason()
    assert message is not None and ">= 47" in message and reason in message


def test_sim_available_with_ngspice_47(tmp_path, monkeypatch):
    monkeypatch.setenv("NGSPICE_EXE", str(_fake(tmp_path, "** ngspice-47 : x")))
    monkeypatch.delenv("OPENJELLYBEAN_LIB", raising=False)
    assert support.sim_unavailable_reason() is None


def test_sim_unavailable_when_ngspice_missing(monkeypatch):
    monkeypatch.setenv("NGSPICE_EXE", "/nonexistent/ngspice")
    assert ">= 47" in support.sim_unavailable_reason()


# --- choosing the kicad-cli of a KiCad version ---


def _cli(directory: Path, output: str) -> str:
    directory.mkdir()
    return str(support.shell_exe(directory / "kicad-cli", f"echo '{output}'\n"))


@pytest.fixture
def no_kicad(monkeypatch):
    for name in ("KICAD_CLI", *map(support.kicad_cli_variable, support.KICAD_VERSIONS)):
        monkeypatch.delenv(name, raising=False)
    # Hide only kicad-cli: fake executables on Windows find Git for Windows' sh through which("git").
    which = support.shutil.which
    monkeypatch.setattr(support.shutil, "which", lambda name, *a, **k: None if name == "kicad-cli" else which(name, *a, **k))


def test_version_variable_wins_over_the_default(tmp_path, monkeypatch, no_kicad):
    monkeypatch.setenv("KICAD_CLI", _cli(tmp_path / "default", "9.0.9"))
    ten = _cli(tmp_path / "ten", "10.0.9")
    monkeypatch.setenv("KICAD_CLI_10_0", ten)
    assert support.kicad_cli_for("10.0") == ten


def test_default_kicad_cli_covers_its_own_version_only(tmp_path, monkeypatch, no_kicad):
    default = _cli(tmp_path / "default", "9.0.9")
    monkeypatch.setenv("KICAD_CLI", default)
    assert support.kicad_cli_for("9.0") == default
    with pytest.raises(pytest.skip.Exception, match="KICAD_CLI_10_0 is not set.*KiCad 9.0"):
        support.kicad_cli_for("10.0")


def test_no_kicad_skips(no_kicad):
    with pytest.raises(pytest.skip.Exception, match="KICAD_CLI_11_0"):
        support.kicad_cli_for("11.0")


@pytest.mark.parametrize("output, message", [("10.0.9", "is KiCad 10.0, not 11.0"), ("nothing", "gave no version")])
def test_requested_version_that_does_not_match_fails(tmp_path, monkeypatch, no_kicad, output, message):
    monkeypatch.setenv("KICAD_CLI_11_0", _cli(tmp_path / "eleven", output))
    with pytest.raises(pytest.fail.Exception, match=message):
        support.kicad_cli_for("11.0")


def test_requested_version_that_is_missing_fails(tmp_path, monkeypatch, no_kicad):
    monkeypatch.setenv("KICAD_CLI_11_0", str(tmp_path / "nope"))
    with pytest.raises(pytest.fail.Exception, match="could not be run"):
        support.kicad_cli_for("11.0")
