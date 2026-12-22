"""The standard workflow, end to end, for each way of running kicadspice and each KiCad version.

Each test starts from a clean copy of the opa_ckts project saved by that KiCad version (no netlist, no
config), exports with the real kicad-cli, runs the same op, tran and ac studies with ngspice, and
compares the results with values worked out from the circuit. Everything runs in separate processes,
as it does for a user. See "Testing KiCad versions" in the README.
"""

import csv
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import sysconfig
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import anyio
import pytest
from mcp import Client, StdioServerParameters

from tests.support import needs_sim
from tests.test_launcher import free_port

pytestmark = needs_sim

OPA = Path(__file__).parent / "assets" / "opa"
PLUGIN = Path(__file__).parent.parent / "kicad_plugin" / "plugin.py"
PROJECT = "opa_ckts.kicad_sch"
SUMMER, RECTIFIER = "/Inverting Sum/", "/Active Rectifier/"
CLI = [sys.executable, "-m", "kicadspice.cli"]

CORNER = 1 / (2 * math.pi * 15e3 * 10e-9)  # the summer's low-pass, R7 and C3: 1061 Hz
GATE = (2e-3, 5e-3)  # whole periods of the 1 kHz sine, after the start


def _source(name, plus, minus="GND", **values):
    return {"name": name, "type": "V", "nets": [plus, minus], **values}


RAILS = [_source("p12", "+12V", DC=12), _source("n12", "GND", "-12V", DC=12)]
SINE = {"type": "SIN", "params": {"vo": 0, "va": 1, "f": 1000}}
STUDIES = [
    {
        "id": "op", "name": "Sum", "type": "op", "probes": ["/A_PLUS_B", "/POS_A_PLUS_B"],
        "sources": [*RAILS, _source("a", "/IN_A", DC=1), _source("b", "/IN_B", DC=2)],
    },
    {
        "id": "tran", "name": "Rectify", "type": "tran", "sheet": RECTIFIER, "probes": ["/Z"],
        "sources": [*RAILS, _source("c", "/C", DC=0, stimulus=SINE)],
        "analysis": {"tstep": "5u", "tstop": "5m"},
    },
    {
        "id": "ac", "name": "Response", "type": "ac", "sheet": SUMMER, "probes": ["/Y"],
        "sources": [*RAILS, _source("a", "/A", DC=0, AC=1), _source("b", "/B", DC=0)],
        "analysis": {"variation": "dec", "points": 50, "fstart": "1", "fstop": "100k"},
    },
]
CONFIG = {"project": PROJECT, "studies": STUDIES}
SHEETS = [study.get("sheet") for study in STUDIES]


def check(op: dict[str, float], tran: tuple[float, float], ac: tuple[float, float]) -> None:
    """``op`` by probe, ``tran`` as the output's (min, max), ``ac`` as the magnitude at 10 Hz and at the corner."""
    assert op == {"/A_PLUS_B": pytest.approx(3, abs=0.01), "/POS_A_PLUS_B": pytest.approx(3, abs=0.01)}
    assert tran == (pytest.approx(0, abs=0.05), pytest.approx(1, abs=0.02))  # the positive half of the sine
    assert ac == (pytest.approx(1, abs=0.01), pytest.approx(math.sqrt(0.5), abs=0.01))


def _digests(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.glob("*.kicad_*") if p.suffix != ".kicad_prl"}


@pytest.fixture
def project(kicad_cli, tmp_path):
    """A clean copy of the project saved by this KiCad version; afterwards its KiCad files must be unchanged."""
    platform = "windows" if sys.platform == "win32" else "linux"
    source = OPA / platform / kicad_cli / "opa_ckts"
    if not source.is_dir():
        pytest.skip(f"no opa_ckts project saved by KiCad {kicad_cli} on {platform}")
    folder = tmp_path / "opa_ckts"
    folder.mkdir()
    for pattern in ("*.kicad_sch", "*.kicad_pro", "*.kicad_pcb"):
        for file in source.glob(pattern):
            shutil.copy(file, folder)
    before = _digests(folder)
    yield folder
    assert _digests(folder) == before
    assert not [p.name for p in folder.iterdir() if "kicadspice-tmp" in p.name]


@pytest.fixture
def stop_servers():
    """Stop the servers that kicadspice started in the background (the registry is private to the test)."""
    yield
    subprocess.run([*CLI, "ui", "--stop", "--all"], capture_output=True, timeout=60, check=True)


# --- kicadspice run ---


def _columns(path: str) -> list[list[float]]:
    with open(path, newline="") as handle:
        return [[float(value) for value in row] for row in list(csv.reader(handle))[1:]]


def _run_config(config: Path) -> None:
    """Run ``config`` with ``kicadspice run --export-netlist`` and check the results."""
    result = subprocess.run([*CLI, "run", "--export-netlist", "--json", str(config)], capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stdout + result.stderr
    document = json.loads(result.stdout[result.stdout.index("{") :])
    voltages = {study["id"]: study["probes"]["voltage"] for study in document["studies"]}
    output = [value for t, value in _columns(voltages["tran"]["/Z"]) if GATE[0] <= t <= GATE[1]]
    response = [(f, math.hypot(re, im)) for f, re, im in _columns(voltages["ac"]["/Y"])]

    def at(frequency):
        return min(response, key=lambda point: abs(math.log(point[0] / frequency)))[1]

    check(voltages["op"], (min(output), max(output)), (at(10), at(CORNER)))


def test_run(project):
    config = project / "opa_ckts.json"
    config.write_text(json.dumps(CONFIG))
    _run_config(config)


NON_ASCII_NAME = "opa μ 放大器"  # μ and the CJK characters are outside the Windows code page (issue #153)


def test_run_project_with_non_ascii_name(project):
    """A schematic named outside the code page still runs: ngspice reads its command line in that code page."""
    renamed = project.parent / "renamed"
    renamed.mkdir()
    for file in project.glob("*.kicad_*"):
        # As KiCad's Save As does: the top sheet's files, and the project name in the sheets' instance data.
        text = file.read_text(encoding="utf-8").replace("opa_ckts", NON_ASCII_NAME)
        (renamed / file.name.replace("opa_ckts", NON_ASCII_NAME)).write_text(text, encoding="utf-8", newline="")
    config = renamed / f"{NON_ASCII_NAME}.json"
    config.write_text(json.dumps({**CONFIG, "project": f"{NON_ASCII_NAME}.kicad_sch"}, ensure_ascii=False), encoding="utf-8")
    _run_config(config)
    assert (renamed / "_spice" / f"{NON_ASCII_NAME}.cir").is_file()


# --- kicadspice serve, and the plugin's kicadspice ui ---


def _http(base: str, method: str, path: str, body=None, query=None):
    url = f"{base}/api{path}" + (f"?{urllib.parse.urlencode(query)}" if query else "")
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        pytest.fail(f"{method} {path}: {error.code} {error.read().decode()}")


def _through_the_web_api(base: str) -> None:
    """What the page does: list, create the config, export each netlist, save the studies, run, measure."""
    assert _http(base, "GET", "/projects") == [{"path": PROJECT, "has_config": False, "has_netlist": False}]
    created = _http(base, "POST", "/projects", {"path": PROJECT})
    for sheet in SHEETS:
        assert _http(base, "POST", "/projects/netlist/export", {"path": PROJECT, "sheet": sheet})["status"] == "current"
    _http(base, "PUT", "/projects/config", {"config": CONFIG, "version": created["version"]}, {"path": PROJECT})
    runs = {}
    for study in STUDIES:
        runs[study["id"]] = _http(base, "POST", "/projects/run", {"path": PROJECT, "study_id": study["id"]})
        assert runs[study["id"]]["status"] == "ok", runs[study["id"]]

    def measure(study_id, probe, **body):
        return _http(base, "POST", f"/runs/{runs[study_id]['run_id']}/measure", {"probe": probe, **body})

    gate = measure("tran", "/Z", gate={"t0": GATE[0], "t1": GATE[1]})["gate"]
    low, corner = measure("ac", "/Y", frequencies=[10, CORNER])["values"]
    check(runs["op"]["probes"]["voltage"], (gate["min"], gate["max"]), (low["magnitude"], corner["magnitude"]))


def test_serve(project):
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    log = project.parent / "serve.log"
    with log.open("w") as output:
        server = subprocess.Popen([*CLI, "serve", "--root", str(project), "--port", str(port)], stdout=output, stderr=output)
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                urllib.request.urlopen(f"{base}/api/info", timeout=3).close()
                break
            except OSError:
                assert server.poll() is None and time.monotonic() < deadline, log.read_text()
                time.sleep(0.1)
        with urllib.request.urlopen(base, timeout=10) as page:
            assert b"<html" in page.read()
        _through_the_web_api(base)
    finally:
        server.terminate()
        server.wait(timeout=30)


def test_ui_from_the_plugin(project, tmp_path, monkeypatch, stop_servers):
    """The plugin's launcher step: only KiCad's answer (the board's project) is faked, and the browser records its URL."""
    # Where pip puts console scripts: beside python in a venv, but in Scripts\ under a Windows install.
    executable = shutil.which("kicadspice", path=sysconfig.get_path("scripts"))
    assert executable, "the kicadspice command is not installed for this Python (pip install -e .)"
    opened = tmp_path / "opened.txt"
    browser = tmp_path / "browser.py"
    browser.write_text(f"import sys\nopen({str(opened)!r}, 'w').write(sys.argv[1])\n")
    monkeypatch.setenv("BROWSER", f'"{Path(sys.executable).as_posix()}" "{browser.as_posix()}" %s')
    spec = importlib.util.spec_from_file_location("kicadspice_plugin", PLUGIN)
    plugin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin)

    plugin.run_launcher(executable, project / "opa_ckts.kicad_pro", os.environ, sys.platform)
    url = urllib.parse.urlsplit(opened.read_text())
    assert urllib.parse.parse_qs(url.query) == {"project": [PROJECT]}
    _through_the_web_api(f"{url.scheme}://{url.netloc}")


# --- kicadspice mcp ---


def test_mcp(project, stop_servers):
    """The tool calls an agent makes, over stdio."""

    async def session():
        # The SDK passes only a few variables on by default, so give the server this whole environment.
        parameters = StdioServerParameters(command=CLI[0], args=[*CLI[1:], "mcp", str(project)], env=dict(os.environ))
        async with Client(parameters) as client:

            async def call(tool, **arguments):
                result = await client.call_tool(tool, arguments)
                assert not result.is_error, f"{tool}: {[getattr(block, 'text', '') for block in result.content]}"
                return result.structured_content

            assert (await call("list_projects"))["default_project"] == PROJECT
            for sheet in SHEETS:
                exported = await call("export_netlist", **({"sheet": sheet} if sheet else {}))
                assert exported["status"] == "current"
            runs = {}
            for study in STUDIES:
                await call("upsert_study", study=study)
                runs[study["id"]] = await call("run_study", study_id=study["id"])
                assert runs[study["id"]]["status"] == "ok", runs[study["id"]]
            tran = await call("measure", run_id=runs["tran"]["run_id"], probe="/Z", gate={"t0": GATE[0], "t1": GATE[1]})
            ac = await call("measure", run_id=runs["ac"]["run_id"], probe="/Y", frequencies=[10, CORNER], magnitude="abs")
            return runs["op"], tran["gate"], ac["values"]

    op, gate, (low, corner) = anyio.run(session)
    check({v["name"]: v["value"] for v in op["values"]}, (gate["min"], gate["max"]), (low["magnitude"], corner["magnitude"]))
