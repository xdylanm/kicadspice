"""The config's simulator settings: validation, rendering, and their effect on ngspice runs."""

import json
import re
from pathlib import Path

import pytest

from spiceanalyst import cli
from spiceanalyst.cli import ConfigError, main, run_operating_point, validate_config
from spiceanalyst.ngspice import run_ngspice
from spiceanalyst.simulator import (
    COMPAT_DIALECTS,
    COMPATIBILITY_VALUES,
    SimulatorError,
    options_line,
    simulator_init,
    validate_simulator,
)
from tests.support import needs_sim

DIODE = ".title dut\nV1 in 0 DC 5\nR1 in d 1k\nD1 d 0 DM\n.model DM D(IS=1e-14)\n.end\n"
DIODE_NO_SUPPLY = ".title dut\nR1 in d 1k\nD1 d 0 DM\n.model DM D(IS=1e-14)\n.end\n"


def _config(simulator=None, studies=None):
    data = {"project": "p.kicad_sch", "studies": studies or [{"id": "op", "name": "OP", "type": "op", "probes": ["d"]}]}
    if simulator is not None:
        data["simulator"] = simulator
    return data


# --- validation ---


@pytest.mark.parametrize("simulator", [None, {}, {"compatibility": "psa"}, {"compatibility": "a"}, {"compatibility": "ltpsa"},
                                       {"options": {}}, {"options": {"reltol": "1e-4", "method": "gear", "klu": True,
                                                                     "itl1": 500, "gmin": 1e-12, "tol": "{t}"}}])
def test_valid_settings_accepted(simulator):
    validate_config(_config(simulator))


def test_unknown_key_names_path_and_accepted_keys():
    with pytest.raises(ConfigError, match=r"simulator\.compat'.*'compatibility', 'options'"):
        validate_config(_config({"compat": "psa"}))


def test_simulator_must_be_object():
    with pytest.raises(ConfigError, match="'simulator' field that must be an object"):
        validate_config(_config(["psa"]))


@pytest.mark.parametrize("mode", ["pspice", "PSA", "spa", "", "ns", 1, None])
def test_unrecognised_compatibility_rejected(mode):
    with pytest.raises(ConfigError, match=r"simulator\.compatibility.*accepted values are ps, hs"):
        validate_config(_config({"compatibility": mode}))


@pytest.mark.parametrize("name", ["", "1x", "re-ltol", "a b"])
def test_bad_option_name_rejected(name):
    with pytest.raises(ConfigError, match="invalid option name"):
        validate_config(_config({"options": {name: "1"}}))


@pytest.mark.parametrize("value", [False, None, "", " ", [], {}, ["1"], "1e-4 abstol=1", "a=b", "(1 2)", "1\n2"])
def test_bad_option_value_rejected(value):
    with pytest.raises(ConfigError, match=r"simulator\.options\.reltol"):
        validate_config(_config({"options": {"reltol": value}}))


def test_options_must_be_object():
    with pytest.raises(SimulatorError, match="simulator.options' field"):
        validate_simulator({"options": ["reltol=1"]})


def test_accepted_values_cover_every_dialect():
    flags = [flag for flag, _ in COMPAT_DIALECTS]
    assert set(COMPATIBILITY_VALUES) == set(flags) | {f + "a" for f in flags} | {"a"}


# --- rendering ---


def test_init_renders_mode_or_nothing():
    assert simulator_init({"compatibility": "psa"}) == "set ngbehavior=psa\n"
    assert simulator_init({"options": {"klu": True}}) == ""
    assert simulator_init(None) == ""


def test_options_line():
    simulator = {"options": {"reltol": "1e-4", "method": "gear", "klu": True, "itl1": 500}}
    assert options_line(simulator) == ".options reltol=1e-4 method=gear klu itl1=500"
    assert options_line({"options": {}}) is None
    assert options_line(None) is None


# --- the simulated netlist ---


def test_options_go_into_the_copy_not_the_project(tmp_path):
    netlist = tmp_path / "p.cir"
    netlist.write_text(DIODE)
    before = netlist.read_bytes()
    simulator = {"options": {"reltol": "1e-4", "klu": True}}
    out = tmp_path / "out"
    out.mkdir()
    plain = cli._prepare_netlist(netlist, ".op", [], str(out), None, simulator)
    assert ".options reltol=1e-4 klu" in plain.read_text()
    harness_dir = tmp_path / "harness"
    harness_dir.mkdir()
    netlist.write_text(DIODE_NO_SUPPLY)
    before = netlist.read_bytes()
    sources = [{"name": "in", "type": "V", "nets": ["in", "0"], "DC": 5}]
    harness = cli._prepare_netlist(netlist, ".op", [], str(harness_dir), sources, simulator)
    assert harness.name == "spiceanalyst-harness.cir"
    assert ".options reltol=1e-4 klu" in (harness_dir / "spiceanalyst-netlist.cir").read_text()
    assert netlist.read_bytes() == before


# --- ngspice runs ---


@pytest.fixture
def logs(monkeypatch):
    """Record each ngspice run's log text."""
    seen: list[str] = []
    real = cli.run_ngspice

    def recording(netlist, description, timeout=300.0, init="", **kwargs):
        try:
            return real(netlist, description, timeout, init)
        finally:
            log = netlist.with_suffix(".log")
            seen.append(log.read_text(errors="ignore") if log.is_file() else "")

    monkeypatch.setattr(cli, "run_ngspice", recording)
    return seen


def _modes(log: str) -> str:
    match = re.search(r"Compatibility modes selected: (.*)|(No compatibility mode selected)", log)
    assert match, log[-2000:]
    return match.group(1).strip() if match.group(1) else ""


@needs_sim
def test_option_takes_effect_in_harness_run(tmp_path):
    netlist = tmp_path / "p.cir"
    netlist.write_text(DIODE_NO_SUPPLY + "")
    sources = [{"name": "in", "type": "V", "nets": ["in", "0"], "DC": 5}]
    cold = run_operating_point(netlist, ["d"], sources=sources)["voltage"]["d"]
    hot = run_operating_point(netlist, ["d"], sources=sources, simulator={"options": {"temp": 100}})["voltage"]["d"]
    assert hot < cold - 0.05


@needs_sim
def test_config_option_overrides_netlist_option(tmp_path):
    netlist = tmp_path / "p.cir"
    netlist.write_text(DIODE.replace(".end", ".options temp=27\n.end"))
    reference = run_operating_point(netlist, ["d"])["voltage"]["d"]
    hot = run_operating_point(netlist, ["d"], simulator={"options": {"temp": 100}})["voltage"]["d"]
    assert hot < reference - 0.05


@needs_sim
def test_cli_run_applies_mode_to_every_study_and_ignores_project_init(tmp_path, logs, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".spiceinit").write_text("set ngbehavior=lt\n")
    monkeypatch.setenv("HOME", str(home))
    project = tmp_path / "proj"
    project.mkdir()
    (project / "_spice").mkdir()
    (project / "_spice" / "p.cir").write_text(DIODE)
    (project / ".spiceinit").write_text("set ngbehavior=hs\n")
    studies = [
        {"id": "op", "name": "OP", "type": "op", "probes": ["d"]},
        {"id": "tran", "name": "T", "type": "tran", "probes": ["d"], "analysis": {"tstep": "1u", "tstop": "10u"}},
    ]
    config = project / "p.json"
    config.write_text(json.dumps(_config({"compatibility": "psa"}, studies)))
    assert main(["run", "--output-dir", str(tmp_path / "out"), str(config)]) == 0
    assert [_modes(log) for log in logs] == ["ps a", "ps a"]
    config.write_text(json.dumps(_config(None, studies[:1])))
    assert main(["run", "--output-dir", str(tmp_path / "out"), str(config)]) == 0
    assert _modes(logs[-1]) == ""  # neither the project's nor the home .spiceinit is read
    assert (project / ".spiceinit").read_text() == "set ngbehavior=hs\n"
    assert sorted(p.name for p in project.iterdir()) == [".spiceinit", "_spice", "p.json"]
    assert sorted(p.name for p in (project / "_spice").iterdir()) == ["p.cir"]


@needs_sim
def test_ac_run_ignores_home_init_file(tmp_path, logs, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".spiceinit").write_text("set ngbehavior=lt\n")
    monkeypatch.setenv("HOME", str(home))
    project = tmp_path / "proj"
    project.mkdir()
    (project / "_spice").mkdir()
    (project / "_spice" / "p.cir").write_text(DIODE)
    study = {
        "id": "ac", "name": "AC", "type": "ac", "probes": ["d"],
        "analysis": {"variation": "dec", "points": 2, "fstart": "10", "fstop": "1k"},
    }
    config = project / "p.json"
    config.write_text(json.dumps(_config(None, [study])))
    assert main(["run", "--output-dir", str(tmp_path / "out"), str(config)]) == 0
    assert _modes(logs[-1]) == ""


def _expected_flags(value: str) -> list[str]:
    dialect = value[:-1] if value.endswith("a") and value != "a" else ("" if value == "a" else value)
    flags = {"ltps": ["ps", "lt"]}.get(dialect, [dialect] if dialect else [])
    return flags + (["a"] if value.endswith("a") else [])


@needs_sim
@pytest.mark.parametrize("value", COMPATIBILITY_VALUES)
def test_every_accepted_mode_is_recognised_by_ngspice(tmp_path, value):
    netlist = tmp_path / "m.cir"
    netlist.write_text(DIODE.replace(".end", ".op\n.end"))
    run_ngspice(netlist, "mode check", init=simulator_init({"compatibility": value}))
    assert _modes(netlist.with_suffix(".log").read_text()).split() == _expected_flags(value)
