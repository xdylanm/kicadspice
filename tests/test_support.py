"""Tests for the shared test helpers."""

import stat
from pathlib import Path

import pytest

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
    before = (source / "clk_pulse.cir").read_bytes()
    schematic = support.localized_project(source, tmp_path / "copy", "clk_pulse", LIB)
    assert schematic == tmp_path / "copy" / "clk_pulse.kicad_sch"
    assert f'.include "{LIB}"' in schematic.with_suffix(".cir").read_text()
    assert (source / "clk_pulse.cir").read_bytes() == before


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


@pytest.mark.parametrize("banner,expected", [("** ngspice-42 : Circuit", 42), ("ngspice-47.1 x", 47), ("garbage", None)])
def test_parse_ngspice_major(banner, expected):
    assert support.parse_ngspice_major(banner) == expected


def _fake(tmp_path, banner):
    exe = tmp_path / "ngspice"
    exe.write_text(f"#!/bin/sh\necho '{banner}'\n")
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    return exe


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
