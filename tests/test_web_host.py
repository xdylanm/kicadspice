"""The server answers only loopback Host names, and refuses state-changing requests from other origins."""

import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spiceanalyst import launcher
from spiceanalyst.web import server
from spiceanalyst.web.server import _host_name, create_app

ASSETS = Path(__file__).parent / "assets"
DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"


@pytest.fixture
def root(tmp_path):
    shutil.copytree(ASSETS / "basic_R_divider", tmp_path / "basic_R_divider")
    return tmp_path


@pytest.fixture
def client(root):
    with TestClient(create_app(root), base_url="http://127.0.0.1:8000") as c:
        yield c


def config_text(root):
    return (root / "basic_R_divider" / "basic_R_divider.json").read_text()


@pytest.mark.parametrize(
    "host, name",
    [
        ("127.0.0.1:8000", "127.0.0.1"),
        ("LOCALHOST:8001", "localhost"),
        ("localhost", "localhost"),
        ("[::1]:8000", "[::1]"),
        ("[::1]", "[::1]"),
        ("evil.example:8000", "evil.example"),
        ("::1", "::1"),
        ("", ""),
    ],
)
def test_host_name(host, name):
    assert _host_name(host) == name


@pytest.mark.parametrize("host", ["127.0.0.1:8000", "localhost:8000", "[::1]:8000", "LocalHost:8000", "127.0.0.1"])
def test_loopback_hosts_are_answered(client, host):
    response = client.get("/api/info", headers={"Host": host})
    assert response.status_code == 200


@pytest.mark.parametrize("path", ["/api/projects", "/api/info", "/", "/index.html"])
def test_rebound_host_is_refused(client, path):
    response = client.get(path, headers={"Host": "evil.example:8000"})
    assert response.status_code == 403
    assert "127.0.0.1" in response.json()["error"]


def test_rebound_host_cannot_write(client, root):
    before = config_text(root)
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    config = {**loaded["config"], "studies": []}
    response = client.put(
        "/api/projects/config",
        params={"path": DIVIDER},
        json={"config": config, "version": loaded["version"], "overwrite": True},
        headers={"Host": "evil.example:8000"},
    )
    assert response.status_code == 403
    assert config_text(root) == before


def test_testserver_is_only_allowed_by_the_test_fixture():
    # The production list never names the test client's host; conftest adds it for the tests.
    assert "testserver" in server.ALLOWED_HOSTS
    assert "testserver" not in {"127.0.0.1", "localhost", "[::1]"}


@pytest.mark.parametrize("origin", ["https://evil.example", "null", "http://127.0.0.1:9999", "http://evil.example:8000"])
def test_cross_site_write_is_refused(client, root, origin):
    before = config_text(root)
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    response = client.put(
        "/api/projects/config",
        params={"path": DIVIDER},
        json={"config": {**loaded["config"], "studies": []}, "version": loaded["version"], "overwrite": True},
        headers={"Origin": origin},
    )
    assert response.status_code == 403
    assert config_text(root) == before
    run = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "op"}, headers={"Origin": origin})
    assert run.status_code == 403
    assert client.get("/api/projects/results", params={"path": DIVIDER}).json()["results"] == {}


@pytest.mark.parametrize("origin", ["http://127.0.0.1:8000", "HTTP://127.0.0.1:8000", None])
def test_own_origin_or_no_origin_may_write(client, origin):
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    headers = {"Origin": origin} if origin else {}
    response = client.put(
        "/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": loaded["version"]}, headers=headers
    )
    assert response.status_code == 200


def test_own_origin_under_localhost_may_write(client):
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    response = client.put(
        "/api/projects/config",
        params={"path": DIVIDER},
        json={"config": loaded["config"], "version": loaded["version"]},
        headers={"Host": "localhost:8000", "Origin": "http://localhost:8000"},
    )
    assert response.status_code == 200


def test_cross_site_read_is_not_refused_by_origin(client):
    response = client.get("/api/projects", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers  # the browser keeps the other site from reading it


def _raw_request(port, path, host=None, method="GET"):
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method)
    if host is not None:
        request.add_unredirected_header("Host", host)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_real_server_refuses_a_rebound_host_and_the_launcher_still_works(tmp_path):
    """Against a real `spiceanalyst serve`, without the test fixture's allowance."""
    project = tmp_path / "amp"
    shutil.copytree(ASSETS / "basic_R_divider", project)
    port = launcher.start_server(project.resolve())
    try:
        assert launcher.serves_root(port, str(project.resolve()))
        status, body = _raw_request(port, "/api/projects", host="evil.example")
        assert status == 403 and "127.0.0.1" in json.loads(body)["error"]
        assert _raw_request(port, "/api/projects", host=f"localhost:{port}")[0] == 200
        assert _raw_request(port, "/")[0] == 200
    finally:
        launcher.stop_servers(str(project), everything=False)
    assert not launcher.serves_root(port, str(project.resolve()))


def test_serve_module_runs_without_the_test_host(tmp_path):
    """The fixture only patches this process; a subprocess sees the production list."""
    code = "from spiceanalyst.web import server; print(sorted(server.ALLOWED_HOSTS))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "['127.0.0.1', '[::1]', 'localhost']"
