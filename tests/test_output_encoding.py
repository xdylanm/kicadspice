"""Redirected output is UTF-8, so printing a path or name with characters outside the ANSI code page
(Windows: cp1252 has no Greek mu, U+03BC) never crashes the command (#144)."""

import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import spiceanalyst
from spiceanalyst import cli, launcher
from tests.support import fake_kicad_cli
from tests.test_launcher import answers, make_project, wait_for

MU = "\u03bc"  # Greek small letter mu: not in cp1252, unlike the micro sign U+00B5
DIVIDER_DIR = Path(__file__).parent / "assets" / "basic_R_divider"


def plain_env(**extra: str) -> dict[str, str]:
    """This environment without the variables that force UTF-8 output, running this checkout's code."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    source = str(Path(spiceanalyst.__file__).resolve().parents[1])
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [source, env.get("PYTHONPATH")]))
    return {**env, **extra}


def spiceanalyst_cli(*args: str, env: dict[str, str]) -> subprocess.CompletedProcess[bytes]:
    """Run the CLI with stdout and stderr captured as bytes (pipes, not a console)."""
    return subprocess.run(
        [sys.executable, "-m", "spiceanalyst.cli", *args],
        capture_output=True, env=env, stdin=subprocess.DEVNULL, timeout=120,
    )


# --- the helper ---------------------------------------------------------------------------------


class FakeStream(io.TextIOWrapper):
    def __init__(self, tty: bool, encoding: str = "cp1252", errors: str = "strict"):
        super().__init__(io.BytesIO(), encoding=encoding, errors=errors)
        self._tty = tty

    def isatty(self) -> bool:
        return self._tty


def test_redirected_streams_become_utf8_keeping_their_errors(monkeypatch):
    out, err = FakeStream(False), FakeStream(False, errors="backslashreplace")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    cli._utf8_redirected_output()
    assert (out.encoding, out.errors) == ("utf-8", "strict")
    assert (err.encoding, err.errors) == ("utf-8", "backslashreplace")
    print(MU, file=out, end="")
    out.flush()
    assert out.buffer.getvalue() == MU.encode("utf-8")


def test_consoles_and_other_streams_are_left_alone(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")  # a POSIX terminal keeps its locale's encoding
    console = FakeStream(True)
    monkeypatch.setattr(sys, "stdout", console)
    monkeypatch.setattr(sys, "stderr", None)
    cli._utf8_redirected_output()
    assert console.encoding == "cp1252"
    monkeypatch.setattr(sys, "stdout", io.StringIO())  # no reconfigure()
    cli._utf8_redirected_output()


def test_windows_tty_that_is_not_a_console_becomes_utf8(monkeypatch):
    """On Windows isatty() is true for NUL and COM ports, which still encode with cp1252; a real console
    reports utf-8 (and is left alone by the encoding check)."""
    monkeypatch.setattr(sys, "platform", "win32")
    device = FakeStream(True)
    monkeypatch.setattr(sys, "stdout", device)
    monkeypatch.setattr(sys, "stderr", None)
    cli._utf8_redirected_output()
    assert device.encoding == "utf-8"


@pytest.mark.skipif(sys.platform != "win32", reason="the NUL device is Windows'")
def test_output_to_nul_with_a_mu_in_it(tmp_path):
    """`ui --stop` prints the root it looked for; NUL is a character device, so isatty() is true for it."""
    root = tmp_path / f"{MU} test"
    root.mkdir()
    with open("NUL", "w") as nul:
        result = subprocess.run(
            [sys.executable, "-m", "spiceanalyst.cli", "ui", "--stop", str(root)],
            stdout=nul, stderr=subprocess.PIPE, env=plain_env(), stdin=subprocess.DEVNULL, timeout=120,
        )
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")


# --- the command, with its output captured --------------------------------------------------------


def test_run_report_with_a_mu_in_its_names(tmp_path):
    project = tmp_path / f"10{MU} 5%"
    shutil.copytree(DIVIDER_DIR, project)
    config = project / "study.json"
    study = {"id": "dc", "name": f"{MU} divider", "type": "op", "probes": ["/Vout"]}
    config.write_text(json.dumps({"project": str(project / "basic_R_divider.kicad_sch"), "studies": [study]}),
                      encoding="utf-8")
    result = spiceanalyst_cli("run", "--output-dir", str(tmp_path / "out"), str(config), env=plain_env())
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert result.stdout.decode("utf-8").splitlines()[0] == f"== {MU} divider (op) =="


def test_detached_server_for_a_mu_folder_starts_lists_and_stops(tmp_path):
    root = tmp_path / f"{MU} test"
    make_project(root)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    # The server checks kicad-cli at start; a real one leaves its own files in TMPDIR, so use a fake.
    env = plain_env(TMPDIR=str(scratch), KICAD_CLI=str(fake_kicad_cli(tmp_path)))
    resolved = str(root.resolve())
    try:
        started = spiceanalyst_cli("ui", "--no-browser", str(root), env=env)
        assert started.returncode == 0, started.stdout.decode("utf-8", "replace") + started.stderr.decode("utf-8", "replace")
        url = started.stdout.decode("utf-8").splitlines()[0]
        port = int(url.split(":")[2].split("/")[0])
        assert answers(port)
        listed = spiceanalyst_cli("ui", "--list", env=env)
        assert listed.returncode == 0
        assert listed.stdout.decode("utf-8").splitlines() == [f"{resolved}\t{url.split('?')[0]}"]
        logs = list((Path(os.environ["SPICEANALYST_CACHE_DIR"]) / "logs").glob("server-*.log"))
        assert any(resolved in log.read_bytes().decode("utf-8") for log in logs)
        stopped = spiceanalyst_cli("ui", "--stop", str(root), env=env)
        assert stopped.returncode == 0, stopped.stderr.decode("utf-8", "replace")
        assert stopped.stdout.decode("utf-8").strip() == f"Stopped the server for {resolved}."
        assert wait_for(lambda: not answers(port), 10)
    finally:
        record = launcher.read_registry()["servers"].get(resolved)
        spiceanalyst_cli("ui", "--stop", "--all", env=env)
        if record and answers(record["port"]):  # still up: end it by its pid
            os.kill(record["pid"], 9)
