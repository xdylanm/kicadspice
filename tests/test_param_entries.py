"""Per-study `.param` entries: validation, applying them through netlistmod, isolation and simulation."""

import cmath
import json
import math
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from netlistmod import SpiceNetlistError

from spiceanalyst import cli
from spiceanalyst.cli import ConfigError, main
from tests.support import library_path, localized_project, needs_sim
from tests.test_ac import SOURCE_IN, ac_study, response_at, rows
from tests.test_cli import DIVIDER_NETLIST, DIVIDER_SCHEMATIC, divider_config, op_study, write_config

ASSETS = Path(__file__).parent / "assets"
PARAM_DIR = ASSETS / "param_divider"
PARAM_NETLIST = PARAM_DIR / "_spice" / "param_divider.cir"
PARAM_SCHEMATIC = PARAM_DIR / "param_divider.kicad_sch"


def param_config(studies):
    return {"project": str(PARAM_SCHEMATIC), "studies": studies}


def prepared_text(netlist: Path, parameters: list[dict]) -> str:
    with TemporaryDirectory() as directory:
        return cli._prepare_netlist(netlist, ".op", parameters, directory).read_text()


def vout(payload, study_id):
    return {s["id"]: s for s in payload["studies"]}[study_id]["probes"]["voltage"]["/Vout"]


def run_json(tmp_path, capsys, studies, expect=0):
    config_path = write_config(tmp_path, param_config(studies))
    assert main(["run", "--json", "--output-dir", str(tmp_path / "out"), str(config_path)]) == expect
    return json.loads(capsys.readouterr().out)


# --- validation ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "entry",
    [
        {"param": "n", "ref": "R1", "value": "2"},
        {"param": "n", "model": "__RV1", "params": {"position": "0.2"}},
        {"param": "n"},
        {"param": "", "value": "2"},
        {"param": 3, "value": "2"},
        {"param": "n", "value": 2},
        {"param": "n", "value": ""},
        {"param": "n", "value": "2", "params": {"a": "1"}},
        {"param": "n", "value": "2", "dc": "1"},
        {"param": "n", "value": "2", "DC": "1"},
        {"param": "n", "value": "2", "ac": "1"},
    ],
)
def test_validation_rejects_malformed_param_entries(entry):
    with pytest.raises(ConfigError, match="parameters"):
        cli.validate_config(divider_config([op_study(parameters=[entry])]))


def test_validation_accepts_param_entry_without_checking_the_netlist():
    cli.validate_config(divider_config([op_study(parameters=[{"param": "not_in_netlist", "value": "{a*b}"}])]))


# --- applying entries ---------------------------------------------------------------------


def test_existing_param_is_replaced_in_any_case_without_duplicate():
    before = PARAM_NETLIST.read_text()
    text = prepared_text(PARAM_NETLIST, [{"param": "r_base", "value": "20k"}])
    params = [line for line in text.splitlines() if line.lower().startswith(".param")]
    assert len(params) == 1 and "R_base=20k" in params[0] and "10k" not in params[0]
    assert PARAM_NETLIST.read_text() == before


def test_new_param_is_added_after_the_last_param_line():
    lines = prepared_text(PARAM_NETLIST, [{"param": "k", "value": "3"}]).splitlines()
    last = max(i for i, line in enumerate(lines) if line.lower().startswith(".param") and "k=3" not in line)
    assert lines[last + 1] == ".param k=3"


def test_new_param_without_any_goes_right_after_the_title():
    lines = prepared_text(DIVIDER_NETLIST, [{"param": "k", "value": "2"}]).splitlines()
    assert lines[0].lower().startswith(".title")
    assert lines[1] == ".param k=2"


def test_unbraced_expression_is_refused_naming_the_param():
    with pytest.raises(SpiceNetlistError) as bad:
        prepared_text(PARAM_NETLIST, [{"param": "n", "value": "n*2"}])
    message = str(bad.value)
    assert "'n'" in message and "n*2" in message
    from netlistmod import Dialect, Netlist

    try:
        Netlist.load(PARAM_NETLIST, dialect=Dialect.NGSPICE).params.set("n", "n*2")
    except SpiceNetlistError as reason:
        assert str(reason) in message  # netlistmod's reason, unaltered


# --- simulation ---------------------------------------------------------------------------


def test_baseline_and_override_values(tmp_path, capsys):
    payload = run_json(
        tmp_path,
        capsys,
        [
            op_study("base"),
            op_study("n3", parameters=[{"param": "n", "value": "3"}]),
            op_study("k", parameters=[{"param": "k", "value": "3"}, {"ref": "R2", "value": "{k*R_base}"}]),
            op_study("case", parameters=[{"param": "r_base", "value": "20k"}]),
        ],
    )
    assert vout(payload, "base") == pytest.approx(2.5, rel=1e-3)
    assert vout(payload, "n3") == pytest.approx(2.0, rel=1e-3)  # R1 = 30k, R2 = 20k
    assert vout(payload, "k") == pytest.approx(3.0, rel=1e-3)  # R1 = 20k, R2 = 30k
    assert vout(payload, "case") == pytest.approx(2.5, rel=1e-3)  # both scale with R_base


def test_param_entry_in_a_harness_study(tmp_path, capsys):
    study = op_study(
        "h",
        parameters=[{"param": "n", "value": "3"}],
    )
    study["sources"] = [{"name": "extra", "type": "V", "nets": ["/Vout", "GND"], "DC": 0}]
    study["probes"] = {"voltage": ["VCC"], "current": ["R1"]}
    payload = run_json(tmp_path, capsys, [study])
    current = {s["id"]: s for s in payload["studies"]}["h"]["probes"]["current"]["R1"]
    assert current == pytest.approx(5 / 30e3, rel=1e-3)  # n=3 -> R1 = 30k, /Vout held at 0 V


def test_param_overrides_do_not_leak_between_studies(tmp_path, capsys):
    before = PARAM_NETLIST.read_text()
    payload = run_json(
        tmp_path,
        capsys,
        [op_study("a", parameters=[{"param": "n", "value": "3"}]), op_study("b", parameters=[{"param": "n", "value": "1"}])],
    )
    assert vout(payload, "a") == pytest.approx(2.0, rel=1e-3)
    assert vout(payload, "b") == pytest.approx(10 / 3, rel=1e-3)
    assert PARAM_NETLIST.read_text() == before


def test_rejected_value_fails_only_its_study(tmp_path, capsys):
    payload = run_json(
        tmp_path,
        capsys,
        [op_study("ok"), op_study("bad", parameters=[{"param": "n", "value": "n*2"}])],
        expect=1,
    )
    studies = {s["id"]: s for s in payload["studies"]}
    assert studies["ok"]["status"] == "ok"
    assert studies["bad"]["status"] == "error" and "'n'" in studies["bad"]["error"]


def test_undefined_name_fails_only_its_study_with_simulator_output(tmp_path, capsys):
    payload = run_json(
        tmp_path,
        capsys,
        [op_study("ok"), op_study("bad", parameters=[{"param": "R_base", "value": "{undefined_name*2}"}])],
        expect=1,
    )
    studies = {s["id"]: s for s in payload["studies"]}
    assert studies["ok"]["status"] == "ok"
    assert studies["bad"]["status"] == "error" and studies["bad"]["error"].strip()
    assert "undefined_name" in studies["bad"]["error"].lower()


# --- Sallen-Key Q set by .param overrides -------------------------------------------------

SK_F0 = 1 / (2 * math.pi * 10e3 * 10e-9)
SK_SOURCES = [
    SOURCE_IN | {"nets": ["/IN", "GND"]},
    {"name": "p12", "type": "V", "nets": ["+12V", "GND"], "DC": 12},
    {"name": "n12", "type": "V", "nets": ["GND", "-12V"], "DC": 12},
]


@pytest.fixture
def sallen_param_project(tmp_path):
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    return localized_project(ASSETS / "sallen_key_param", tmp_path / "sk", "sallen_key_param", library)


@needs_sim
def test_sallen_key_q_follows_param_overrides(sallen_param_project, tmp_path):
    def study(study_id, parameters):
        return ac_study(
            study_id,
            name=study_id,
            probes={"voltage": ["/OUT"]},
            analysis={"variation": "lin", "points": 21, "fstart": str(SK_F0 * 0.99), "fstop": str(SK_F0 * 1.01)},
            sources=SK_SOURCES,
            parameters=parameters,
        )

    studies = [
        study("set", None),
        study("n2", [{"param": "n", "value": "2"}]),
        study("m2n2", [{"param": "m", "value": "2"}, {"param": "n", "value": "2"}]),
    ]
    config = sallen_param_project.with_suffix(".json")
    config.write_text(json.dumps({"project": sallen_param_project.name, "studies": studies}))
    out = tmp_path / "out"
    assert main(["run", "--output-dir", str(out), str(config)]) == 0
    expected = {"set": 0.7071, "n2": 1.0, "m2n2": 0.8}
    for study_id, magnitude in expected.items():
        value = response_at(out / f"{study_id}_ac__OUT.csv", SK_F0)
        assert math.degrees(cmath.phase(value)) == pytest.approx(-90, abs=3), study_id
        assert abs(value) == pytest.approx(magnitude, rel=0.05), study_id
