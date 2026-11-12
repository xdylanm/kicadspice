"""Web UI tests: project operations and the HTTP API."""

import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kicadspice import cli
from kicadspice.web import projects
from kicadspice.web.server import create_app

ASSETS = Path(__file__).parent / "assets"
needs_ngspice = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice is not installed")

DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"


@pytest.fixture
def root(tmp_path):
    """A scratch project root holding copies of two assets."""
    base = tmp_path / "root"
    for name in ("basic_R_divider", "bjt_inverter"):
        shutil.copytree(ASSETS / name, base / name)
    return base


@pytest.fixture
def client(root):
    return TestClient(create_app(root))


def config_file(root: Path) -> Path:
    return root / DIVIDER.replace(".kicad_sch", ".json")


# --- root confinement -------------------------------------------------------------------


def test_resolve_inside_rejects_dotdot(root):
    with pytest.raises(projects.PathError):
        projects.resolve_inside(root, "../outside.kicad_sch")


def test_resolve_inside_rejects_symlink_escape(root, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)
    with pytest.raises(projects.PathError):
        projects.resolve_inside(root, "link/x.kicad_sch")


def test_api_rejects_escaping_path(client, tmp_path):
    (tmp_path / "x.kicad_sch").write_text("")
    response = client.get("/api/projects/config", params={"path": "../x.kicad_sch"})
    assert response.status_code == 400
    assert "outside" in response.json()["error"]


# --- listing ----------------------------------------------------------------------------


def test_list_projects_flags(root):
    (root / "bjt_inverter" / "bjt_inverter.json").unlink()
    (root / "bjt_inverter" / "bjt_inverter.cir").unlink()
    listing = {p["path"]: p for p in projects.list_projects(root)}
    assert listing[DIVIDER] == {"path": DIVIDER, "has_config": True, "has_netlist": True}
    bjt = listing["bjt_inverter/bjt_inverter.kicad_sch"]
    assert bjt["has_config"] is False and bjt["has_netlist"] is False


def test_list_projects_skips_symlinked_schematics_outside_root(root, tmp_path):
    outside = tmp_path / "outside.kicad_sch"
    outside.write_text("")
    (root / "evil.kicad_sch").symlink_to(outside)
    assert "evil.kicad_sch" not in [p["path"] for p in projects.list_projects(root)]


# --- create -----------------------------------------------------------------------------


def test_create_config_is_valid_and_runnable_by_cli(root):
    config_file(root).unlink()
    created = projects.create_config(root, DIVIDER)
    written = json.loads(config_file(root).read_text())
    assert written == created["config"]
    assert written["project"] == "basic_R_divider.kicad_sch"
    assert [s["type"] for s in written["studies"]] == ["op"]
    cli.validate_config(written)


def test_create_config_never_overwrites(root):
    before = config_file(root).read_text()
    with pytest.raises(projects.Conflict):
        projects.create_config(root, DIVIDER)
    assert config_file(root).read_text() == before


def test_create_config_requires_schematic(root):
    with pytest.raises(projects.NotFound):
        projects.create_config(root, "nope/nope.kicad_sch")


# --- load/save --------------------------------------------------------------------------

RICH = {
    "project": "basic_R_divider.kicad_sch",
    "description": "keep me",
    "studies": [
        {"id": "op", "name": "DC", "type": "op", "probes": ["/Vout"]},
        {
            "id": "tran",
            "name": "T",
            "type": "tran",
            "probes": ["/Vout"],
            "analysis": {"tstep": 1e-6, "tstop": 1e-3},
            "sources": [{"name": "s", "type": "V", "nets": ["/Vout", "GND"]}],
        },
    ],
}


def test_round_trip_preserves_unedited_content(root):
    config_file(root).write_text(json.dumps(RICH))
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["studies"][0]["name"] = "Renamed"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    written = json.loads(config_file(root).read_text())
    expected = json.loads(json.dumps(RICH))
    expected["studies"][0]["name"] = "Renamed"
    assert written == expected


def test_save_invalid_config_is_not_written(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_text()
    bad = {"project": "x.kicad_sch", "studies": [loaded["config"]["studies"][0]] * 2}
    with pytest.raises(projects.InvalidConfig, match="Duplicate study id"):
        projects.save_project_config(root, DIVIDER, bad, loaded["version"])
    assert config_file(root).read_text() == before


def _with_tran_study(config: dict, analysis: dict) -> dict:
    tran = {"id": "tran", "name": "Transient", "type": "tran", "probes": ["/Vout"], "analysis": analysis}
    return {**config, "studies": [*config["studies"], tran]}


def test_save_tran_study_with_string_analysis_round_trips(root):
    loaded = projects.load_project_config(root, DIVIDER)
    config = _with_tran_study(loaded["config"], {"tstep": "1u", "tstop": "1m", "uic": True, "extra": 3})
    projects.save_project_config(root, DIVIDER, config, loaded["version"])
    assert json.loads(config_file(root).read_text()) == config


def test_save_rejects_tran_study_with_split_tstep(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_text()
    config = _with_tran_study(loaded["config"], {"tstep": "1 u", "tstop": "1m"})
    with pytest.raises(projects.InvalidConfig, match=r"'analysis\.tstep' value '1 u': not a single SPICE value"):
        projects.save_project_config(root, DIVIDER, config, loaded["version"])
    assert config_file(root).read_text() == before


def test_save_conflict_and_explicit_overwrite(root):
    loaded = projects.load_project_config(root, DIVIDER)
    external = json.loads(config_file(root).read_text())
    external["description"] = "external edit"
    config_file(root).write_text(json.dumps(external))
    # Guarantee a different mtime even on coarse-grained filesystems.
    stat = config_file(root).stat()
    os.utime(config_file(root), ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    with pytest.raises(projects.Conflict):
        projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert json.loads(config_file(root).read_text())["description"] == "external edit"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"], overwrite=True)
    assert json.loads(config_file(root).read_text()) == loaded["config"]


def test_save_returns_new_version_usable_for_next_save(root):
    loaded = projects.load_project_config(root, DIVIDER)
    saved = projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    projects.save_project_config(root, DIVIDER, loaded["config"], saved["version"])


def test_save_writes_four_space_indent(root):
    loaded = projects.load_project_config(root, DIVIDER)
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert '\n    "project"' in config_file(root).read_text()


# --- netlist ----------------------------------------------------------------------------


def test_netlist_info_lists_nets_and_components(root):
    info = projects.netlist_info(root, DIVIDER)
    assert info["available"] is True
    assert "/Vout" in info["nets"]
    assert {"R1", "R2", "V1"} <= set(info["components"])


def test_netlist_info_lists_each_net_once_as_written(root):
    nets = projects.netlist_info(root, DIVIDER)["nets"]
    assert nets == ["VCC", "/Vout", "0"]
    assert len({n.lower() for n in nets}) == len(nets)


def test_netlist_info_missing_netlist(root):
    (root / "basic_R_divider" / "basic_R_divider.cir").unlink()
    info = projects.netlist_info(root, DIVIDER)
    assert info["available"] is False
    assert info["reason"]


# --- run --------------------------------------------------------------------------------


@needs_ngspice
def test_run_op_study_returns_voltage(root):
    result = projects.run_project_study(root, DIVIDER, "op")
    assert result["status"] == "ok"
    assert result["probes"]["/Vout"] == pytest.approx(2.5)


def test_run_rejects_unsupported_study_type(root):
    rich = json.loads(json.dumps(RICH))
    rich["studies"][1]["type"] = "ac"
    config_file(root).write_text(json.dumps(rich))
    with pytest.raises(projects.InvalidConfig, match="'ac'"):
        projects.run_project_study(root, DIVIDER, "tran")


def test_run_tran_needs_a_run_store(root):
    config_file(root).write_text(json.dumps(RICH))
    with pytest.raises(projects.BadRequest):
        projects.run_project_study(root, DIVIDER, "tran")


def test_run_unknown_study(root):
    with pytest.raises(projects.NotFound):
        projects.run_project_study(root, DIVIDER, "nope")


def test_run_reports_error_for_absent_probe(root, monkeypatch):
    def failing(*_args, **_kwargs):
        raise LookupError("Node '/X' is not present in the operating-point results.")

    monkeypatch.setattr(cli, "run_operating_point", failing)
    result = projects.run_project_study(root, DIVIDER, "op")
    assert result["status"] == "error"
    assert "/X" in result["error"]


# --- HTTP -------------------------------------------------------------------------------


def test_api_projects_and_config(client):
    listing = client.get("/api/projects").json()
    assert DIVIDER in [p["path"] for p in listing]
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert loaded["config"]["studies"][0]["id"] == "op"
    saved = client.put(
        "/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": loaded["version"]}
    )
    assert saved.status_code == 200 and saved.json()["version"]


def test_api_status_codes(client, root):
    assert client.post("/api/projects", json={"path": DIVIDER}).status_code == 409
    assert client.post("/api/projects", json={"path": "nope.kicad_sch"}).status_code == 404
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    stale = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": "0"})
    assert stale.status_code == 409
    invalid = client.put(
        "/api/projects/config", params={"path": DIVIDER}, json={"config": {"studies": []}, "version": loaded["version"]}
    )
    assert invalid.status_code == 422
    assert "project" in invalid.json()["error"]


def test_api_create_201(client, root):
    config_file(root).unlink()
    response = client.post("/api/projects", json={"path": DIVIDER})
    assert response.status_code == 201
    assert response.json()["config"]["studies"][0]["id"] == "op"


def test_api_netlist_and_run_errors(client, root):
    assert client.get("/api/projects/netlist", params={"path": DIVIDER}).json()["available"] is True
    response = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "nope"})
    assert response.status_code == 404
    assert "nope" in response.json()["error"]


def test_api_info_reports_resolved_root(client, root):
    response = client.get("/api/info")
    assert response.status_code == 200
    assert response.json() == {"root": str(root.resolve())}


def test_index_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "<title>" in response.text


# --- serve command ----------------------------------------------------------------------


def test_serve_missing_root_fails(tmp_path, capsys):
    assert cli.main(["serve", "--root", str(tmp_path / "missing")]) == 1
    assert "missing" in capsys.readouterr().err


def test_serve_binds_loopback_only(root, monkeypatch, capsys):
    import uvicorn

    calls = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: calls.update(kwargs))
    assert cli.main(["serve", "--root", str(root), "--port", "8123"]) == 0
    assert calls["host"] == "127.0.0.1" and calls["port"] == 8123
    assert "http://127.0.0.1:8123/" in capsys.readouterr().out


def test_serve_has_no_host_option(root):
    with pytest.raises(SystemExit):
        cli.main(["serve", "--root", str(root), "--host", "0.0.0.0"])


def test_run_does_not_import_web_dependencies():
    import subprocess
    import sys

    code = "import sys, kicadspice.cli; sys.exit(1 if 'uvicorn' in sys.modules or 'fastapi' in sys.modules else 0)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_round_trip_preserves_source_dc_ac_keys(root):
    config = json.loads(config_file(root).read_text())
    config["studies"][0]["parameters"] = [{"ref": "V1", "DC": "5", "ac": "1"}, {"ref": "R1", "Dc": "2"}]
    config_file(root).write_text(json.dumps(config))
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["description"] = "edited"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    written = json.loads(config_file(root).read_text())
    assert written["studies"][0]["parameters"] == config["studies"][0]["parameters"]


def test_round_trip_preserves_op_sources_and_rejects_bad_dc(root):
    config = json.loads(config_file(root).read_text())
    config["studies"][0]["sources"] = [
        {"name": "p5", "type": "V", "nets": ["VCC", "GND"], "DC": 5},
        {"name": "p3", "type": "V", "nets": ["/Vout", "GND"], "DC": "450m"},
        {"name": "s", "type": "V", "nets": ["/Vout", "GND"], "stimulus": {"type": "SIN", "params": {"vo": 0, "va": 1, "f": 8}}},
    ]
    config_file(root).write_text(json.dumps(config))
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["description"] = "edited"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert json.loads(config_file(root).read_text())["studies"][0]["sources"] == config["studies"][0]["sources"]

    before = config_file(root).read_text()
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["studies"][0]["sources"][1]["DC"] = "abc!"
    with pytest.raises(projects.InvalidConfig, match="'p3'.*'DC'"):
        projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert config_file(root).read_text() == before


# --- tran runs, run store and waveform data -----------------------------------------------

INVERTER = "bjt_inverter/bjt_inverter.kicad_sch"  # its config has tran study "tran" probing /Vin and /Vout, tstop 2u


def snapshot(base: Path) -> dict[str, int]:
    return {str(p.relative_to(base)): p.stat().st_mtime_ns for p in base.rglob("*") if p.is_file()}


def run_tran(client) -> dict:
    response = client.post("/api/projects/run", json={"path": INVERTER, "study_id": "tran"})
    assert response.status_code == 200
    return response.json()


def waveform(client, run_id: str, **params):
    return client.get(f"/api/runs/{run_id}/waveform", params={"probe": "/Vout", "width": 500, **params})


def test_scratch_is_outside_root_and_removed_on_shutdown(root):
    with TestClient(create_app(root)) as client:
        scratch = client.app.state.runs.scratch
        assert scratch.is_dir()
        assert not scratch.is_relative_to(root.resolve())
    assert not scratch.exists()


@needs_ngspice
def test_tran_run_returns_summary_and_writes_nothing_under_root(root):
    before = snapshot(root)
    with TestClient(create_app(root)) as client:
        result = run_tran(client)
        assert list(client.app.state.runs.scratch.iterdir()) == []  # work files deleted once read
    assert result["status"] == "ok" and result["type"] == "tran"
    assert result["run_id"]
    assert result["t1"] == pytest.approx(2e-6)
    assert result["points"] > 0
    assert set(result["probes"]) == {"/Vin", "/Vout"}
    vout = result["probes"]["/Vout"]
    assert vout["min"] <= vout["max"]
    assert snapshot(root) == before


@needs_ngspice
def test_waveform_full_resolution_and_decimated(root):
    with TestClient(create_app(root)) as client:
        summary = run_tran(client)
        full = waveform(client, summary["run_id"], width=10000).json()
        assert full["decimated"] is False
        assert full["points"] == summary["points"] == len(full["time"])
        assert full["t0"] == summary["t0"] and full["t1"] == summary["t1"]
        assert min(full["values"]) == summary["probes"]["/Vout"]["min"]
        small = waveform(client, summary["run_id"], width=5).json()
        assert small["decimated"] is True and len(small["time"]) <= 12
        assert max(small["values"]) == summary["probes"]["/Vout"]["max"]
        assert waveform(client, summary["run_id"], probe="/vout").json()["probe"] == "/Vout"


@needs_ngspice
def test_waveform_errors(root):
    with TestClient(create_app(root)) as client:
        run_id = run_tran(client)["run_id"]
        missing = waveform(client, run_id, probe="/nope")
        assert missing.status_code == 404 and "/nope" in missing.json()["error"]
        assert waveform(client, "deadbeef").status_code == 404
        assert waveform(client, run_id, t0=1e-6, t1=1e-6).status_code == 400
        assert waveform(client, run_id, width=0).status_code == 422
        assert waveform(client, run_id, width=10001).status_code == 422


@needs_ngspice
def test_rerun_discards_previous_run(root):
    with TestClient(create_app(root)) as client:
        first = run_tran(client)["run_id"]
        second = run_tran(client)["run_id"]
        assert first != second
        assert waveform(client, second).status_code == 200
        assert waveform(client, first).status_code == 404


@needs_ngspice
def test_failed_rerun_discards_previous_run(root):
    with TestClient(create_app(root)) as client:
        first = run_tran(client)["run_id"]
        path = root / INVERTER.replace(".kicad_sch", ".json")
        config = json.loads(path.read_text())
        next(s for s in config["studies"] if s["id"] == "tran")["probes"] = ["/nope"]
        path.write_text(json.dumps(config))
        failed = run_tran(client)
        assert failed["status"] == "error" and "/nope" in failed["error"]
        assert waveform(client, first).status_code == 404


def test_serve_refuses_scratch_inside_root(root, monkeypatch, capsys):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(root))
    assert cli.main(["serve", "--root", str(root)]) == 1
    assert "inside the project root" in capsys.readouterr().err
    assert not list(root.glob("kicadspice-*"))
