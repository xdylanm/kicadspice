"""Project files found from the schematic's path (config, netlists, export target) stay inside the root (#128)."""

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spiceanalyst.web import projects
from spiceanalyst.web.server import create_app
from tests.support import fake_kicad_cli, symlink_or_skip

ASSETS = Path(__file__).parent / "assets"
DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"
SECRET = {"auths": {"registry.example": {"auth": "c2VjcmV0"}}}


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    shutil.copytree(ASSETS / "basic_R_divider", base / "basic_R_divider")
    return base


@pytest.fixture
def client(root):
    return TestClient(create_app(root))


@pytest.fixture
def outside(tmp_path):
    """A JSON file outside the root, standing in for credentials."""
    path = tmp_path / "elsewhere" / "config.json"
    path.parent.mkdir()
    path.write_text(json.dumps(SECRET))
    return path


def config_file(root: Path) -> Path:
    return root / DIVIDER.replace(".kicad_sch", ".json")


@pytest.fixture
def linked_config(root, outside):
    """The divider's config replaced by a symlink to the outside file."""
    config = config_file(root)
    config.unlink()
    symlink_or_skip(config, outside)
    return config


def assert_refused(response, name="basic_R_divider.json"):
    assert response.status_code == 400
    body = response.text
    error = response.json()["error"]
    assert f"{name} resolves outside the project root" in error
    assert "replace the link with a real file or folder, or start spiceanalyst with a root that contains its target" in error
    assert "c2VjcmV0" not in body and "registry.example" not in body


def assert_untouched(link: Path, outside: Path):
    assert link.is_symlink() and link.resolve() == outside.resolve()
    assert json.loads(outside.read_text()) == SECRET


# --- the helper ---------------------------------------------------------------------------------


def test_confined_accepts_inside_and_refuses_outside_links(root, tmp_path):
    folder = root / "basic_R_divider"
    symlink_or_skip(folder / "inside.json", folder / "basic_R_divider.json")
    assert projects._confined(folder / "inside.json", root) == folder / "inside.json"
    symlink_or_skip(folder / "out.json", tmp_path / "x.json")  # dangling, and outside
    with pytest.raises(projects.PathError, match="basic_R_divider/out.json resolves outside the project root"):
        projects._confined(folder / "out.json", root)
    symlink_or_skip(folder / "gone.json", folder / "missing.json")  # dangling, inside
    assert projects._confined(folder / "gone.json", root) == folder / "gone.json"


# --- the config -----------------------------------------------------------------------------------


def test_load_refuses_a_config_linked_outside(client, linked_config, outside):
    assert_refused(client.get("/api/projects/config", params={"path": DIVIDER}))
    assert_untouched(linked_config, outside)


def test_dangling_outside_link_is_refused_not_missing(client, root, tmp_path):
    config = config_file(root)
    config.unlink()
    symlink_or_skip(config, tmp_path / "nowhere.json")
    assert_refused(client.get("/api/projects/config", params={"path": DIVIDER}))
    assert_refused(client.post("/api/projects", json={"path": DIVIDER}))
    assert config.is_symlink() and not (tmp_path / "nowhere.json").exists()


def test_create_refuses_a_config_linked_outside(client, linked_config, outside):
    assert_refused(client.post("/api/projects", json={"path": DIVIDER}))
    assert_untouched(linked_config, outside)


def test_save_refuses_a_config_linked_outside(client, linked_config, outside):
    config = {"project": "basic_R_divider", "studies": [{"id": "op", "name": "op", "type": "op", "probes": {"voltage": [], "current": []}}]}
    response = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": config, "version": None, "overwrite": True})
    assert_refused(response)
    assert_untouched(linked_config, outside)


def test_run_refuses_a_config_linked_outside(client, linked_config, outside):
    assert_refused(client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"}))
    assert_untouched(linked_config, outside)


def test_netlist_calls_refuse_a_config_linked_outside(client, linked_config):
    info = client.get("/api/projects/netlist", params={"path": DIVIDER}).json()
    assert info["available"] is False and "resolves outside the project root" in info["reason"]
    assert_refused(client.get("/api/projects/netlist/status", params={"path": DIVIDER}))


def test_config_version_refuses_a_config_linked_outside(root, linked_config):
    with pytest.raises(projects.PathError):
        projects.config_version(root, DIVIDER)


def test_listing_counts_an_outside_config_as_present(root, linked_config):
    """Like a broken config: listed as present, so no Create config is offered over it; loading it fails."""
    listing = {p["path"]: p for p in projects.list_projects(root)}
    assert listing[DIVIDER]["has_config"] is True


def test_outside_config_alone_still_lists_the_project(root, linked_config):
    (root / "basic_R_divider" / "basic_R_divider.kicad_pro").unlink()
    listing = {p["path"]: p for p in projects.list_projects(root)}
    assert listing[DIVIDER]["has_config"] is True


def test_dangling_inside_link_is_no_config(root, tmp_path):
    config = config_file(root)
    config.unlink()
    symlink_or_skip(config, root / "missing.json")
    listing = {p["path"]: p for p in projects.list_projects(root)}
    assert listing[DIVIDER]["has_config"] is False


def test_config_linked_inside_the_root_works(client, root):
    config = config_file(root)
    shared = root / "shared" / "divider.json"
    shared.parent.mkdir()
    config.rename(shared)
    symlink_or_skip(config, shared)
    loaded = client.get("/api/projects/config", params={"path": DIVIDER})
    assert loaded.status_code == 200
    listing = {p["path"]: p for p in client.get("/api/projects").json()}
    assert listing[DIVIDER]["has_config"] is True
    body = loaded.json()
    body["config"]["description"] = "edited through the link"
    saved = client.put("/api/projects/config", params={"path": DIVIDER}, json=body)
    assert saved.status_code == 200
    assert config.is_symlink() and config.resolve() == shared.resolve()  # the link survives the save
    assert json.loads(shared.read_text())["description"] == "edited through the link"
    reloaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert reloaded["version"] == saved.json()["version"]
    run = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": body["config"]["studies"][0]["id"]})
    assert run.status_code == 200


def test_config_project_outside_the_root_is_refused_for_netlists(client, root, tmp_path):
    other = tmp_path / "other"
    shutil.copytree(ASSETS / "basic_R_divider", other)
    config = config_file(root)
    data = json.loads(config.read_text())
    data["project"] = str(other / "basic_R_divider.kicad_sch")
    config.write_text(json.dumps(data))
    info = client.get("/api/projects/netlist", params={"path": DIVIDER}).json()
    assert info["available"] is False and "outside the project root" in info["reason"]
    assert "start spiceanalyst with a root that contains it" in info["reason"]
    response = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": data["studies"][0]["id"]})
    assert response.status_code == 400 and "outside the project root" in response.json()["error"]
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER})
    assert status.status_code == 400 and "outside the project root" in status.json()["error"]


# --- netlists -------------------------------------------------------------------------------------


@pytest.fixture
def outside_netlist(tmp_path):
    folder = tmp_path / "elsewhere_spice"
    shutil.copytree(ASSETS / "basic_R_divider" / "_spice", folder)
    return folder


def test_netlist_file_linked_outside(client, root, outside_netlist):
    netlist = root / "basic_R_divider" / "_spice" / "basic_R_divider.cir"
    netlist.unlink()
    symlink_or_skip(netlist, outside_netlist / "basic_R_divider.cir")
    check_netlist_refused(client, root, "basic_R_divider/_spice/basic_R_divider.cir")


def test_spice_folder_linked_outside(client, root, outside_netlist):
    folder = root / "basic_R_divider" / "_spice"
    shutil.rmtree(folder)
    symlink_or_skip(folder, outside_netlist, target_is_directory=True)
    check_netlist_refused(client, root, "basic_R_divider/_spice/basic_R_divider.cir")


def check_netlist_refused(client, root, name):
    listing = {p["path"]: p for p in client.get("/api/projects").json()}
    assert listing[DIVIDER]["has_netlist"] is False
    info = client.get("/api/projects/netlist", params={"path": DIVIDER}).json()
    assert info["available"] is False and info["reason"].startswith(f"{name} resolves outside the project root")
    assert set(info) == {"available", "reason"}
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER})
    assert status.status_code == 400 and name in status.json()["error"]


def test_export_writes_nothing_through_a_linked_spice_folder(root, tmp_path, monkeypatch):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    client = TestClient(create_app(root))
    schematic = root / DIVIDER
    schematic.with_name("basic_R_divider.src.cir").write_text(".title new\nR1 a 0 1k\n.end\n")
    elsewhere = tmp_path / "empty"
    elsewhere.mkdir()
    folder = root / "basic_R_divider" / "_spice"
    shutil.rmtree(folder)
    symlink_or_skip(folder, elsewhere, target_is_directory=True)
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 400 and "resolves outside the project root" in response.json()["error"]
    assert list(elsewhere.iterdir()) == []


def test_old_netlist_linked_outside_is_not_reported(client, root, outside_netlist):
    folder = root / "basic_R_divider"
    (folder / "_spice" / "basic_R_divider.cir").unlink()
    symlink_or_skip(folder / "basic_R_divider.cir", outside_netlist / "basic_R_divider.cir")
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()
    assert status["status"] == "missing" and "legacy" not in status


def test_starter_study_ignores_a_netlist_linked_outside(client, root, outside_netlist):
    config_file(root).unlink()
    netlist = root / "basic_R_divider" / "_spice" / "basic_R_divider.cir"
    netlist.unlink()
    target = outside_netlist / "basic_R_divider.cir"
    target.write_text(".title outside\n.param secret=42\nR1 a 0 {secret}\n.end\n")
    symlink_or_skip(netlist, target)
    created = client.post("/api/projects", json={"path": DIVIDER})
    assert created.status_code == 201
    assert "parameters" not in created.json()["config"]["studies"][0]
