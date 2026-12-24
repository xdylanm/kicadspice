"""Current probing: the probes object, current entry resolution, and currents from ngspice."""

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from netlistmod import Dialect, Netlist

from spiceanalyst import cli, currents
from spiceanalyst.cli import ConfigError, main, probe_lists, validate_config
from spiceanalyst.web import projects
from spiceanalyst.web.server import create_app
from tests.support import ngspice_major_version

ASSETS = Path(__file__).parent / "assets"
DIVIDER_SCHEMATIC = ASSETS / "basic_R_divider" / "basic_R_divider.kicad_sch"
DIVIDER_NETLIST = ASSETS / "basic_R_divider" / "_spice" / "basic_R_divider.cir"
BJT_SCHEMATIC = ASSETS / "bjt_inverter" / "bjt_inverter.kicad_sch"
BJT_NETLIST = ASSETS / "bjt_inverter" / "_spice" / "bjt_inverter.cir"
_major = ngspice_major_version()
needs_ngspice = pytest.mark.skipif(_major is None or _major < 47, reason="ngspice >= 47 is required")

# One of each supported element type, all at the top level, plus a subcircuit instance.
EVERY_TYPE = """.title every current-probeable element
.model dn D
.model qn NPN bf=150
.model nm NMOS level=1 vto=1
.model nj NJF
.subckt load a b
RL a b 1k
.ends
V1 vcc 0 5
I1 vcc a 1m
R1 a 0 1k
C1 vcc 0 1n
L1 vcc l 1u
R2 l 0 1k
D1 vcc d dn
R3 d 0 1k
Q1 vcc b 0 qn
R4 vcc b 100k
M1 vcc vcc 0 0 nm
J1 vcc 0 0 nj
B1 e 0 I=1m
R5 e 0 1k
E1 f 0 a 0 1
R6 f 0 1k
F1 g 0 V1 2
R7 g 0 1k
G1 h 0 a 0 1m
R8 h 0 1k
H1 k 0 V1 10
R9 k 0 1k
XU1 vcc 0 load
.end
"""
EVERY_ENTRY = [
    "V1", "I1", "R1", "C1", "L1", "D1", "Q1:c", "Q1:b", "Q1:e", "M1:d", "M1:g", "M1:s", "M1:b",
    "J1:d", "J1:g", "J1:s", "B1", "E1", "F1", "G1", "H1",
]


def netlist(text: str = EVERY_TYPE) -> Netlist:
    return Netlist.from_text(text, dialect=Dialect.NGSPICE)


def config(studies: list[dict], project: str = str(DIVIDER_SCHEMATIC)) -> dict:
    return {"project": project, "studies": studies}


def op(probes, **extra) -> dict:
    return {"id": "op", "name": "Op", "type": "op", "probes": probes, **extra}


# --- probes object ----------------------------------------------------------------------


def test_probe_lists_reads_both_forms():
    assert probe_lists({"probes": ["/a", "/b"]}) == (["/a", "/b"], [])
    assert probe_lists({"probes": {"voltage": ["/a"], "current": ["R1"]}}) == (["/a"], ["R1"])
    assert probe_lists({"probes": {"current": ["R1"]}}) == ([], ["R1"])
    assert probe_lists({"probes": {}}) == ([], [])


@pytest.mark.parametrize(
    ("probes", "named"),
    [
        ({"current": "R1"}, "probes.current"),
        ({"power": ["R1"]}, "'power'"),
        ({"voltage": ["/a", ""]}, "probes.voltage"),
        ("R1", "'probes'"),
        (["/a", 3], "'probes'"),
    ],
)
def test_malformed_probes_rejected(probes, named):
    with pytest.raises(ConfigError) as error:
        validate_config(config([op(probes)]))
    assert "'Op'" in str(error.value) and named in str(error.value)


def test_probes_object_and_list_accepted():
    validate_config(config([op(["/Vout"])]))
    validate_config(config([op({"voltage": ["/Vout"], "current": ["R1"]})]))


# --- entry resolution ------------------------------------------------------------------


def test_every_supported_type_resolves():
    vectors = currents.resolve(netlist(), EVERY_ENTRY)
    by_entry = {v.entry: v.vector for v in vectors}
    assert by_entry["V1"] == "v1" and by_entry["L1"] == "l1" and by_entry["E1"] == "e1" and by_entry["H1"] == "h1"
    assert by_entry["R1"] == "@r1[i]" and by_entry["I1"] == "@i1[current]" and by_entry["D1"] == "@d1[id]"
    assert by_entry["Q1:c"] == "@q1[ic]" and by_entry["M1:b"] == "@m1[ib]" and by_entry["J1:g"] == "@j1[ig]"


def test_entries_match_case_insensitively():
    assert [v.vector for v in currents.resolve(netlist(), ["r1", "q1:C"])] == ["@r1[i]", "@q1[ic]"]


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ("R99", "no element 'R99'"),
        ("XU1", "subcircuit instance"),
        ("Q1", "'Q1:c', 'Q1:b', 'Q1:e'"),
        ("Q1:d", "no terminal 'd'"),
        ("R1:a", "without a terminal"),
    ],
)
def test_unresolvable_entries(entry, message):
    with pytest.raises(currents.CurrentProbeError) as error:
        currents.resolve(netlist(), [entry])
    assert entry in str(error.value) and message in str(error.value)


def test_harness_source_resolves_to_its_branch():
    assert currents.resolve(netlist(), ["Vp12"], ["p12"])[0].vector == "vp12"


def test_probe_entries_expand_transistors_and_skip_subcircuits():
    entries = currents.probe_entries(netlist())
    assert entries[:3] == ["V1", "I1", "R1"]
    assert {"Q1:c", "Q1:b", "Q1:e", "M1:d", "J1:s"} <= set(entries)
    assert not any(e.startswith("XU1") for e in entries) and "Q1" not in entries


def test_branch_entries_are_the_ac_probeable_subset():
    entries = currents.branch_entries(netlist())
    assert entries == ["V1", "L1", "E1", "H1"]
    all_entries = currents.probe_entries(netlist())
    assert set(entries) <= set(all_entries)
    assert entries == [e for e in all_entries if e in entries]  # same order


def test_save_line_only_for_device_currents():
    assert currents.save_line(currents.resolve(netlist(), ["V1", "L1"])) is None
    line = currents.save_line(currents.resolve(netlist(), ["V1", "R1", "R1", "Q1:c"]))
    assert line == ".save all @r1[i] @q1[ic]"


def test_simulated_copy_keeps_topology(tmp_path):
    path, vectors = cli._prepare(DIVIDER_NETLIST, ".op", [], str(tmp_path), currents=["R1", "V1"])
    source = Netlist.load(DIVIDER_NETLIST, dialect=Dialect.NGSPICE)
    copy = Netlist.load(path, dialect=Dialect.NGSPICE)
    assert copy.signature() == source.signature()
    assert ".save all @r1[i]" in path.read_text()
    assert [v.entry for v in vectors] == ["R1", "V1"]


# --- simulation --------------------------------------------------------------------------


@needs_ngspice
def test_divider_currents_and_sign():
    result = cli.run_operating_point(DIVIDER_NETLIST, {"voltage": ["/Vout"], "current": ["R1", "V1"]})
    assert result["voltage"]["/Vout"] == pytest.approx(2.5)
    assert result["current"]["R1"] == pytest.approx(250e-6)
    assert result["current"]["V1"] == pytest.approx(-250e-6)


@needs_ngspice
def test_every_entry_produces_a_current(tmp_path):
    path = tmp_path / "every.cir"
    path.write_text(EVERY_TYPE)
    result = cli.run_operating_point(path, {"current": EVERY_ENTRY})
    assert list(result["current"]) == EVERY_ENTRY
    assert result["current"]["R1"] == pytest.approx(1e-3)  # I1 drives 1 mA into R1
    assert result["current"]["Q1:c"] > 0 and result["current"]["Q1:b"] > 0


@needs_ngspice
def test_transistor_currents_in_tran():
    found = cli.run_transient(BJT_NETLIST, {"current": ["Q1:c", "Q1:b"]}, {"tstep": 1e-8, "tstop": 5e-7})
    assert set(found["current"]) == {"Q1:c", "Q1:b"}
    assert len(found["current"]["Q1:c"]) > 1


@needs_ngspice
def test_harness_source_current(tmp_path):
    path = tmp_path / "load.cir"
    path.write_text(".title load\nR1 a 0 1k\n.end\n")
    sources = [{"name": "p", "type": "V", "nets": ["a", "0"], "DC": 2}]
    result = cli.run_operating_point(path, {"current": ["Vp"]}, sources=sources)
    assert result["current"]["Vp"] == pytest.approx(-2e-3)


@needs_ngspice
def test_missing_current_vector_fails_the_study(tmp_path):
    # Stands in for a model that lacks a terminal current: ngspice warns and leaves the vector out.
    path = tmp_path / "c.cir"
    path.write_text(".title c\nV1 a 0 1\nR1 a 0 1k\n.end\n")
    vectors = [currents.CurrentVector("R1", "@r1[nosuch]")]
    with pytest.raises(LookupError) as error:
        cli._read_probes(_raw_for(path, tmp_path), [], vectors, "operating-point", lambda w: float(w[0]))
    assert "I(R1)" in str(error.value)


def _raw_for(path: Path, tmp_path: Path):
    from spiceanalyst.ngspice import run_ngspice
    from spiceanalyst.rawfile import read_raw

    work = tmp_path / "work"
    work.mkdir()
    copy = work / path.name
    copy.write_text(path.read_text().replace(".end", ".op\n.end"))
    return read_raw(run_ngspice(copy, "operating-point analysis"))


@needs_ngspice
def test_unresolvable_entry_isolated_to_its_study(tmp_path, capsys):
    studies = [op({"current": ["X9"]}), {**op({"current": ["R1"]}), "id": "ok"}]
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config(studies)))
    assert main(["run", "--json", "--output-dir", str(tmp_path), str(path)]) == 1
    bad, good = json.loads(capsys.readouterr().out)["studies"]
    assert bad["status"] == "error" and "X9" in bad["error"]
    assert good["probes"]["current"]["R1"] == pytest.approx(250e-6)


# --- CLI output --------------------------------------------------------------------------


@needs_ngspice
def test_text_output_labels_currents(tmp_path, capsys):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config([op({"voltage": ["/Vout"], "current": ["R1"]})])))
    assert main(["run", "--output-dir", str(tmp_path), str(path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[1:] == ["/Vout: 2.5 V", "I(R1): 0.00025 A"]


@needs_ngspice
def test_tran_csv_for_a_current(tmp_path, capsys):
    study = {
        "id": "tran", "name": "T", "type": "tran", "probes": {"current": ["Q1:c"]},
        "analysis": {"tstep": 1e-8, "tstop": 5e-7},
    }
    path = tmp_path / "c.json"
    path.write_text(json.dumps(config([study], str(BJT_SCHEMATIC))))
    assert main(["run", "--json", "--output-dir", str(tmp_path), str(path)]) == 0
    written = json.loads(capsys.readouterr().out)["studies"][0]["probes"]
    assert written == {"voltage": {}, "current": {"Q1:c": str(tmp_path / "t_tran_I_Q1_c_.csv")}}
    assert (tmp_path / "t_tran_I_Q1_c_.csv").read_text().splitlines()[0] == "time,I(Q1:c)"


# --- server ------------------------------------------------------------------------------


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    for name in ("basic_R_divider", "bjt_inverter"):
        shutil.copytree(ASSETS / name, base / name)
    return base


DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"
INVERTER = "bjt_inverter/bjt_inverter.kicad_sch"


def test_load_migrates_list_probes_without_writing(root):
    path = root / DIVIDER.replace(".kicad_sch", ".json")
    path.write_text(json.dumps({"project": "basic_R_divider.kicad_sch", "studies": [op(["/Vout"])]}))
    before = path.read_bytes()
    loaded = projects.load_project_config(root, DIVIDER)
    assert loaded["config"]["studies"][0]["probes"] == {"voltage": ["/Vout"], "current": []}
    assert path.read_bytes() == before
    assert loaded["version"] == projects.version_of(path)
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert json.loads(path.read_text())["studies"][0]["probes"] == {"voltage": ["/Vout"], "current": []}


def test_create_writes_object_probes(root):
    (root / DIVIDER.replace(".kicad_sch", ".json")).unlink(missing_ok=True)
    created = projects.create_config(root, DIVIDER)
    assert created["config"]["studies"][0]["probes"] == {"voltage": [], "current": []}


def test_netlist_info_lists_current_entries(root):
    assert projects.netlist_info(root, DIVIDER)["currents"] == ["R1", "R2", "V1"]
    assert {"Q1:c", "Q1:b", "Q1:e"} <= set(projects.netlist_info(root, INVERTER)["currents"])


@needs_ngspice
def test_current_run_data_routes(root):
    path = root / INVERTER.replace(".kicad_sch", ".json")
    study = {
        "id": "tran", "name": "T", "type": "tran", "probes": {"voltage": ["/Vout"], "current": ["Q1:c"]},
        "analysis": {"tstep": "1n", "tstop": "500n"},
    }
    path.write_text(json.dumps({"project": "bjt_inverter.kicad_sch", "studies": [study]}))
    with TestClient(create_app(root)) as client:
        summary = client.post("/api/projects/run", json={"path": INVERTER, "study_id": "tran"}).json()
        assert summary["status"] == "ok", summary
        assert set(summary["probes"]) == {"voltage", "current"} and "Q1:c" in summary["probes"]["current"]
        run_id = summary["run_id"]
        wave = client.get(f"/api/runs/{run_id}/waveform", params={"probe": "Q1:c", "kind": "current", "width": 100})
        assert wave.status_code == 200 and wave.json()["kind"] == "current"
        assert max(wave.json()["values"]) == pytest.approx(summary["probes"]["current"]["Q1:c"]["max"])
        assert client.get(f"/api/runs/{run_id}/waveform", params={"probe": "Q1:c", "width": 100}).status_code == 404
        assert client.get(f"/api/runs/{run_id}/waveform", params={"probe": "/Vout", "width": 100}).status_code == 200
        bad = client.get(f"/api/runs/{run_id}/waveform", params={"probe": "Q1:c", "kind": "power", "width": 100})
        assert bad.status_code == 400 and "power" in bad.json()["error"]
        measured = client.post(f"/api/runs/{run_id}/measure", json={"probe": "Q1:c", "kind": "current", "times": [1e-7]})
        assert measured.status_code == 200 and measured.json()["kind"] == "current"
        csv = client.get(f"/api/runs/{run_id}/csv", params={"probe": "Q1:c", "kind": "current"})
        assert csv.status_code == 200
        assert 'filename="t_tran_I_Q1_c_.csv"' in csv.headers["content-disposition"]
        assert csv.text.splitlines()[0] == "time,I(Q1:c)"
