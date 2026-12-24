"""How a too-old KiCad or ngspice reaches the user: the command line, the web UI and the MCP server (#162)."""

import json
from importlib import resources

import pytest

from spiceanalyst.cli import main
from tests.mcp_support import copy_assets, make_env
from tests.support import fake_ngspice, needs_sim, real_ngspice_body, shell_exe
from tests.test_mcp import DIVIDER, RC

SWEEP = "step_r1"


@pytest.fixture
def root(tmp_path):
    return copy_assets(tmp_path / "root", "basic_R_divider", "rc_lowpass", sweep=True)


@pytest.fixture
def old_kicad(tmp_path, monkeypatch):
    cli = shell_exe(tmp_path / "old-kicad-cli", 'if [ "$1" = version ]; then echo 8.0.9; exit 0; fi\necho x > "$7"\n')
    monkeypatch.setenv("KICAD_CLI", str(cli))
    return str(cli)


def _old_ngspice(tmp_path, monkeypatch, **options):
    monkeypatch.setenv("NGSPICE_EXE", str(fake_ngspice(tmp_path, "44.2", **options)))


def _assert_warning(text):
    assert text.count("ngspice 44 (") == 1 and "older than 47" in text


# --- KiCad ---


def test_cli_export_with_an_old_kicad(root, old_kicad, capsys):
    netlist = root / "basic_R_divider" / "_spice" / "basic_R_divider.cir"
    before = netlist.read_bytes()
    assert main(["export-netlist", str(root / DIVIDER)]) == 1
    err = capsys.readouterr().err
    assert f"KiCad 8.0 ({old_kicad})" in err and "9.0 or later" in err
    assert main(["run", "--export-netlist", str(root / "basic_R_divider" / "basic_R_divider.json")]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "no study was run" in captured.err and "9.0 or later" in captured.err
    assert netlist.read_bytes() == before


def test_web_and_mcp_export_with_an_old_kicad(root, old_kicad):
    (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").unlink()
    with make_env(root, DIVIDER) as env:
        response = env.client.post("/api/projects/netlist/export", json={"path": DIVIDER})
        assert response.status_code == 503 and f"KiCad 8.0 ({old_kicad})" in response.json()["error"]
        status = env.client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()
        assert status["status"] == "missing"
        assert status["kicad_cli"] == {"available": False, "reason": response.json()["error"]}
        error, message = env.call("export_netlist")
        assert error and "9.0 or later" in message
        error, info = env.call("netlist_info")
        assert not error and "cannot export it" in info["hint"] and "9.0 or later" in info["hint"]


# --- ngspice ---


@pytest.mark.parametrize("as_json", [False, True])
def test_cli_failed_run_with_an_old_ngspice(root, tmp_path, monkeypatch, capsys, as_json):
    _old_ngspice(tmp_path, monkeypatch)
    config = root / "basic_R_divider" / "basic_R_divider.json"
    assert main(["run", str(config), "--output-dir", str(tmp_path / "out")] + (["--json"] if as_json else [])) == 1
    captured = capsys.readouterr()
    _assert_warning(captured.err)
    assert "needs a newer ngspice" in captured.out and "older than" not in captured.out
    if as_json:
        assert all(study["status"] == "error" for study in json.loads(captured.out)["studies"])


@needs_sim
def test_cli_sweep_with_an_old_ngspice_works_and_warns_once(root, tmp_path, monkeypatch, capsys):
    calls = tmp_path / "calls.txt"
    _old_ngspice(tmp_path, monkeypatch, body=real_ngspice_body(), calls=calls)
    config = root / "rc_lowpass" / "rc_lowpass.json"
    command = ["run", str(config), "--study-id", SWEEP, "--sweep", "--jobs", "4", "--json", "--output-dir", str(tmp_path / "out")]
    assert main(command) == 0
    captured = capsys.readouterr()
    _assert_warning(captured.err)
    assert json.loads(captured.out)["studies"][0]["status"] == "ok"
    arguments = calls.read_text().split()
    assert arguments.count("-v") == 1 and arguments.count("-b") > 1


@needs_sim
def test_no_warning_with_a_supported_ngspice(root, tmp_path, capsys):
    assert main(["run", str(root / "basic_R_divider" / "basic_R_divider.json"), "--output-dir", str(tmp_path / "out")]) == 0
    assert "Warning" not in capsys.readouterr().err
    with make_env(root, DIVIDER) as env:
        assert "warning" not in env.client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"}).json()
        assert "warning" not in env.call("run_study", study_id="op")[1]


@pytest.mark.parametrize(("project", "study"), [(DIVIDER, "op"), (RC, SWEEP)])
def test_web_and_mcp_failed_run_with_an_old_ngspice(root, tmp_path, monkeypatch, project, study):
    """An op study, and a tran study run once."""
    _old_ngspice(tmp_path, monkeypatch)
    with make_env(root, project) as env:
        body = {"path": project, "study_id": study, "nominal": True}
        response = env.client.post("/api/projects/run", json=body).json()
        assert response["status"] == "error" and "needs a newer ngspice" in response["error"]
        _assert_warning(response["warning"])
        kept = env.client.get("/api/projects/results", params={"path": project}).json()["results"][study]["result"]
        assert kept["warning"] == response["warning"]
        error, result = env.call("run_study", study_id=study, nominal=True)
        assert not error and result["status"] == "error" and result["warning"] == response["warning"]


def test_web_and_mcp_failed_sweep_with_an_old_ngspice(root, tmp_path, monkeypatch):
    calls = tmp_path / "calls.txt"
    _old_ngspice(tmp_path, monkeypatch, calls=calls)
    with make_env(root, RC) as env:
        error, result = env.call("run_study", study_id=SWEEP)
        assert not error and result["status"] == "error" and result["sweep"]["failed"] == result["sweep"]["total"] > 1
        _assert_warning(result["warning"])
        assert "older than 47" not in json.dumps(result["sweep"])
        kept = env.client.get("/api/projects/results", params={"path": RC}).json()["results"][SWEEP]["result"]
        assert kept["status"] == "running" and kept["warning"] == result["warning"]
    assert calls.read_text().split().count("-v") == 1


@needs_sim
def test_web_and_mcp_run_with_an_old_ngspice_that_works(root, tmp_path, monkeypatch):
    _old_ngspice(tmp_path, monkeypatch, body=real_ngspice_body())
    with make_env(root, DIVIDER) as env:
        error, result = env.call("run_study", study_id="op")
    assert not error and result["status"] == "ok" and result["values"]
    _assert_warning(result["warning"])


def test_page_shows_the_warning_of_a_result_in_one_banner():
    app = (resources.files("spiceanalyst.web") / "static" / "app.js").read_text(encoding="utf-8")
    assert '<div v-if="runWarning" class="banner error run-warning" role="status">' in app
    assert '@click="warningDismissed = true">Dismiss' in app
    assert "Object.values(results).find((r) => r.warning)" in app
    assert "warningDismissed.value = false;" in app  # shown again by the next run
