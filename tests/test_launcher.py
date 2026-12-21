"""The server registry, the shutdown endpoint and the `kicadspice ui` launcher."""

import json
import os
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from kicadspice import cli, launcher
from kicadspice.web.server import create_app
from tests.support import fake_kicad_cli

# --- fixtures ---------------------------------------------------------------------------------------


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """A private cache directory, so the user's real registry is never touched."""
    path = tmp_path / "cache"
    monkeypatch.setenv("KICADSPICE_CACHE_DIR", str(path))
    return path


@pytest.fixture
def servers(cache, tmp_path_factory, monkeypatch):
    """Servers started by the launcher use ports away from 8000, and are all stopped afterwards."""
    started = []
    real_spawn = launcher._spawn

    def spawn(command, log):
        process = real_spawn(command, log)
        started.append(process)
        return process

    monkeypatch.setattr(launcher, "_spawn", spawn)
    monkeypatch.setattr(launcher, "BASE_PORT", free_port())
    monkeypatch.setenv("TMPDIR", str(tmp_path_factory.mktemp("scratch")))  # outside any project root
    yield started
    try:
        launcher.stop_servers(None, everything=True)
    finally:
        for process in started:
            if process.poll() is None:
                process.kill()
            process.wait()


def make_project(base: Path, name: str = "amp") -> Path:
    base.mkdir(parents=True, exist_ok=True)
    (base / f"{name}.kicad_pro").write_text("{}")
    (base / f"{name}.kicad_sch").write_text("(kicad_sch)")
    return base / f"{name}.kicad_pro"


def info(port: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/info", timeout=3) as response:
        return json.load(response)


def answers(port: int) -> bool:
    try:
        info(port)
    except OSError:
        return False
    return True


def wait_for(condition, timeout=15.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.1)
    return False


# --- the cache directory ----------------------------------------------------------------------------


def test_cache_dir_per_platform(tmp_path):
    home = tmp_path / "home"
    assert launcher.cache_dir({}, "linux", home) == home / ".cache" / "kicadspice"
    assert launcher.cache_dir({"XDG_CACHE_HOME": str(tmp_path / "xdg")}, "linux", home) == tmp_path / "xdg" / "kicadspice"
    assert launcher.cache_dir({}, "win32", home) == home / "AppData" / "Local" / "kicadspice"
    assert launcher.cache_dir({"LOCALAPPDATA": str(tmp_path / "local")}, "win32", home) == tmp_path / "local" / "kicadspice"


def test_cache_dir_override(tmp_path):
    env = {"KICADSPICE_CACHE_DIR": str(tmp_path / "mine"), "XDG_CACHE_HOME": "/x", "LOCALAPPDATA": "/y"}
    assert launcher.cache_dir(env, "linux", tmp_path) == tmp_path / "mine"
    assert launcher.cache_dir(env, "win32", tmp_path) == tmp_path / "mine"


# --- the registry -----------------------------------------------------------------------------------


def test_record_written_then_removed(cache, tmp_path):
    root = tmp_path / "r"
    launcher.register_server(root, 8123, "tok")
    data = launcher.read_registry()
    assert data["servers"][str(root)]["port"] == 8123 and data["servers"][str(root)]["token"] == "tok"
    assert data["servers"][str(root)]["pid"] == os.getpid()
    launcher.unregister_server(root, "tok")
    data = launcher.read_registry()
    assert data["servers"] == {} and data["last_ports"][str(root)] == 8123  # the port is remembered
    assert launcher.last_port(root) == 8123


def test_unregister_leaves_a_newer_record(cache, tmp_path):
    launcher.register_server(tmp_path, 8000, "new")
    launcher.unregister_server(tmp_path, "old")
    assert str(tmp_path) in launcher.read_registry()["servers"]


def test_concurrent_updates_keep_every_record(cache, tmp_path):
    roots = [tmp_path / f"r{i}" for i in range(12)]
    threads = [threading.Thread(target=launcher.register_server, args=(root, 9000 + i, f"t{i}")) for i, root in enumerate(roots)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert set(launcher.read_registry()["servers"]) == {str(root) for root in roots}


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes")
def test_registry_file_is_private(cache, tmp_path):
    launcher.register_server(tmp_path, 8000, "tok")
    assert stat.S_IMODE(launcher.registry_path().stat().st_mode) == 0o600


def test_stale_record_is_pruned(cache, tmp_path):
    launcher.register_server(tmp_path, free_port(), "tok")  # nothing listens there
    assert launcher.live_servers() == {}
    assert launcher.read_registry()["servers"] == {}


def test_record_of_another_root_is_stale(cache, tmp_path, root_server):
    other = tmp_path / "other"
    other.mkdir()
    launcher.register_server(other, root_server["port"], "tok")  # that port serves a different root
    assert str(other) not in launcher.live_servers()


def test_stale_lock_is_broken(cache, tmp_path):
    cache.mkdir(parents=True)
    lock = launcher.registry_path().with_name("servers.json.lock")
    lock.write_text("")
    old = time.time() - 60
    os.utime(lock, (old, old))
    launcher.register_server(tmp_path, 8000, "tok")
    assert str(tmp_path) in launcher.read_registry()["servers"]


# --- serve ------------------------------------------------------------------------------------------


@pytest.fixture
def root_server(cache, tmp_path):
    """A `kicadspice serve` subprocess on a free port, stopped at teardown."""
    root = tmp_path / "served"
    make_project(root)
    port = free_port()
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    # The server checks kicad-cli at start; a real one leaves its own files in TMPDIR, so use a fake.
    fake_cli = fake_kicad_cli(tmp_path)
    env = {**os.environ, "TMPDIR": str(scratch), "KICAD_CLI": str(fake_cli)}
    python, flags = sys.executable, 0
    if sys.platform == "win32":
        # CTRL_BREAK_EVENT is sent to a process group: give the server its own, as `kicadspice ui` does,
        # or the break also reaches every process on the test's console.
        flags = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        if sys.prefix != sys.base_prefix:
            # A venv's python.exe is a launcher that runs the base interpreter as a child. Run that interpreter
            # directly, as the launcher (and multiprocessing) does, so the Popen pid is the server's own.
            python = sys._base_executable
            env["__PYVENV_LAUNCHER__"] = sys.executable
    process = subprocess.Popen(
        [python, "-m", "kicadspice.cli", "serve", "--root", str(root), "--port", str(port)],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, creationflags=flags,
    )
    try:
        assert wait_for(lambda: answers(port) and str(root.resolve()) in launcher.read_registry()["servers"], 30)
        yield {"root": root.resolve(), "port": port, "process": process, "scratch": scratch}
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()


def shutdown(port, token=None):
    headers = {launcher.TOKEN_HEADER: token} if token is not None else {}
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/shutdown", method="POST", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def test_serve_registers_and_unregisters(root_server):
    record = launcher.read_registry()["servers"][str(root_server["root"])]
    assert record["port"] == root_server["port"] and record["pid"] == root_server["process"].pid
    assert launcher.read_registry()["last_ports"][str(root_server["root"])] == root_server["port"]
    root_server["process"].send_signal(signal.SIGTERM if sys.platform != "win32" else signal.CTRL_BREAK_EVENT)
    assert root_server["process"].wait(timeout=20) == (149 if sys.platform == "win32" else 143)  # 128 + SIGBREAK / SIGTERM
    assert launcher.read_registry()["servers"] == {}


def test_shutdown_needs_the_token(root_server):
    token = launcher.read_registry()["servers"][str(root_server["root"])]["token"]
    assert shutdown(root_server["port"]) == 403
    assert shutdown(root_server["port"], "wrong") == 403
    assert answers(root_server["port"]) and root_server["process"].poll() is None
    assert shutdown(root_server["port"], token) == 200
    assert root_server["process"].wait(timeout=20) == 0
    assert launcher.read_registry()["servers"] == {}
    assert list(root_server["scratch"].iterdir()) == []  # the scratch directory was removed


def test_token_is_not_exposed(root_server):
    token = launcher.read_registry()["servers"][str(root_server["root"])]["token"]
    port = root_server["port"]
    for path in ("/api/info", "/api/projects", "/", "/app.js", "/api/openapi.json"):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
            assert token not in response.read().decode("utf-8", "replace")


def test_shutdown_endpoint_in_app(tmp_path):
    make_project(tmp_path)
    app = create_app(tmp_path, "secret")
    app.state.server = SimpleNamespace(should_exit=False)
    with TestClient(app) as client:
        assert client.post("/api/shutdown").status_code == 403
        assert client.post("/api/shutdown", headers={launcher.TOKEN_HEADER: "nope"}).status_code == 403
        assert not app.state.server.should_exit
        assert client.post("/api/shutdown", headers={launcher.TOKEN_HEADER: "secret"}).status_code == 200
        assert app.state.server.should_exit


def test_app_without_a_token_refuses_shutdown(tmp_path):
    app = create_app(tmp_path)
    app.state.server = SimpleNamespace(should_exit=False)
    with TestClient(app) as client:
        assert client.post("/api/shutdown").status_code == 403
        assert client.post("/api/shutdown", headers={launcher.TOKEN_HEADER: ""}).status_code == 403
    assert not app.state.server.should_exit


# --- resolving a path -------------------------------------------------------------------------------


def test_resolve_project_and_schematic_files(tmp_path):
    pro = make_project(tmp_path / "boards" / "amp")
    expected = (pro.parent.resolve(), "amp.kicad_sch")
    assert launcher.resolve_target(str(pro)) == expected
    assert launcher.resolve_target(str(pro.with_suffix(".kicad_sch"))) == expected


def test_resolve_folder_with_one_project(tmp_path):
    make_project(tmp_path)
    assert launcher.resolve_target(str(tmp_path)) == (tmp_path.resolve(), "amp.kicad_sch")


def test_resolve_folder_with_several_projects(tmp_path):
    make_project(tmp_path, "a")
    make_project(tmp_path, "b")
    assert launcher.resolve_target(str(tmp_path)) == (tmp_path.resolve(), None)


def test_resolve_folder_without_schematic_or_project(tmp_path):
    (tmp_path / "x.kicad_pro").write_text("{}")
    assert launcher.resolve_target(str(tmp_path)) == (tmp_path.resolve(), None)


def test_resolve_errors(tmp_path):
    with pytest.raises(launcher.LauncherError, match="missing"):
        launcher.resolve_target(str(tmp_path / "missing"))
    notes = tmp_path / "notes.txt"
    notes.write_text("x")
    with pytest.raises(launcher.LauncherError, match="KiCad project file"):
        launcher.resolve_target(str(notes))
    (tmp_path / "lone.kicad_pro").write_text("{}")
    with pytest.raises(launcher.LauncherError, match="lone.kicad_sch"):
        launcher.resolve_target(str(tmp_path / "lone.kicad_pro"))


def test_ui_reports_errors_without_starting_a_server(cache, tmp_path, capsys):
    assert cli.main(["ui", "--no-browser", str(tmp_path / "missing")]) == 1
    assert "missing" in capsys.readouterr().err
    notes = tmp_path / "notes.txt"
    notes.write_text("x")
    assert cli.main(["ui", "--no-browser", str(notes)]) == 1
    assert launcher.read_registry()["servers"] == {}


# --- ports and starting -----------------------------------------------------------------------------


def test_candidate_order():
    ports = list(launcher.candidate_ports(8003, base=8000, is_free=lambda port: True))[:4]
    assert ports == [8003, 8000, 8001, 8002]
    assert list(launcher.candidate_ports(None, base=8000, is_free=lambda port: True))[:2] == [8000, 8001]


def test_candidates_skip_taken_ports():
    taken = {8000, 8001}
    assert list(launcher.candidate_ports(8001, base=8000, is_free=lambda port: port not in taken))[:2] == [8002, 8003]
    assert list(launcher.candidate_ports(8005, base=8000, is_free=lambda port: port not in taken))[:2] == [8005, 8002]


def test_port_free_sees_a_bound_port():
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        assert not launcher.port_free(holder.getsockname()[1])


def test_exited_server_names_the_log(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "BASE_PORT", free_port())
    monkeypatch.setattr(launcher, "server_command", lambda root, port: [sys.executable, "-c", "print('boom on startup'); raise SystemExit(3)"])
    root = tmp_path / "r"
    root.mkdir()
    with pytest.raises(launcher.LauncherError) as error:
        launcher.start_server(root.resolve())
    log = launcher.log_path(root.resolve())
    assert str(log) in str(error.value)
    assert "boom on startup" in log.read_text()


def test_early_exit_retries_the_next_port(cache, tmp_path, monkeypatch):
    attempts = []

    def command(root, port):
        attempts.append(port)
        return [sys.executable, "-c", "raise SystemExit(1)"]

    monkeypatch.setattr(launcher, "BASE_PORT", free_port())
    monkeypatch.setattr(launcher, "server_command", command)
    with pytest.raises(launcher.LauncherError):
        launcher.start_server(tmp_path.resolve())
    assert len(attempts) == launcher.START_ATTEMPTS and len(set(attempts)) == len(attempts)


def test_slow_server_times_out_and_is_ended(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "START_TIMEOUT", 0.5)
    monkeypatch.setattr(launcher, "BASE_PORT", free_port())
    monkeypatch.setattr(launcher, "server_command", lambda root, port: [sys.executable, "-c", "import time; time.sleep(60)"])
    with pytest.raises(launcher.LauncherError, match="did not answer"):
        launcher.start_server(tmp_path.resolve())


# --- the ui command ---------------------------------------------------------------------------------


def run_ui(capsys, *args):
    status = cli.main(["ui", *args])
    out = capsys.readouterr()
    return status, out.out, out.err


def test_first_run_starts_a_server_that_outlives_the_command(servers, tmp_path, capsys):
    pro = make_project(tmp_path / "amp")
    status, out, _ = run_ui(capsys, "--no-browser", str(pro))
    assert status == 0
    url = out.strip().splitlines()[0]
    assert url.endswith("/?project=amp.kicad_sch")
    port = int(url.split(":")[2].split("/")[0])
    assert info(port)["root"] == str((tmp_path / "amp").resolve())
    assert servers[0].poll() is None  # still running after the command returned
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/projects", timeout=5) as response:
        assert [p["path"] for p in json.load(response)] == ["amp.kicad_sch"]


def test_second_run_reuses_and_other_root_gets_its_own(servers, tmp_path, capsys):
    amp = make_project(tmp_path / "amp")
    filt = make_project(tmp_path / "filter", "filter")
    first = run_ui(capsys, "--no-browser", str(amp))[1].splitlines()[0]
    second = run_ui(capsys, "--no-browser", str(amp))[1].splitlines()[0]
    assert first == second and len(servers) == 1
    other = run_ui(capsys, "--no-browser", str(filt))[1].splitlines()[0]
    assert other.split("/?")[0] != first.split("/?")[0] and len(servers) == 2
    assert answers(int(first.split(":")[2].split("/")[0]))  # the first keeps running


def test_folder_with_several_projects_has_no_parameter(servers, tmp_path, capsys):
    make_project(tmp_path, "a")
    make_project(tmp_path, "b")
    url = run_ui(capsys, "--no-browser", str(tmp_path))[1].splitlines()[0]
    assert "?" not in url


def test_browser_is_opened_unless_suppressed(servers, tmp_path, capsys, monkeypatch):
    opened = []
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: opened.append(url) or True)
    pro = make_project(tmp_path / "amp")
    url = run_ui(capsys, "--no-browser", str(pro))[1].splitlines()[0]
    assert opened == []
    assert run_ui(capsys, str(pro))[1].splitlines()[0] == url
    assert opened == [url]


def test_stale_record_is_replaced_on_launch(servers, tmp_path, capsys):
    pro = make_project(tmp_path / "amp")
    root = (tmp_path / "amp").resolve()
    launcher.register_server(root, free_port(), "dead")
    url = run_ui(capsys, "--no-browser", str(pro))[1].splitlines()[0]
    assert answers(int(url.split(":")[2].split("/")[0]))
    assert len(servers) == 1


def test_port_is_kept_for_a_root(servers, tmp_path, capsys):
    pro = make_project(tmp_path / "amp")
    first = run_ui(capsys, "--no-browser", str(pro))[1].splitlines()[0]
    assert run_ui(capsys, "--stop", str(pro))[0] == 0
    assert run_ui(capsys, "--no-browser", str(pro))[1].splitlines()[0] == first


def test_start_waits_for_the_record(cache, tmp_path, monkeypatch):
    """A new server answers before its record is written; the launcher returns only once the record exists,
    so a launch or list straight after it finds the server."""
    root = tmp_path.resolve()
    port = free_port()
    monkeypatch.setattr(launcher, "candidate_ports", lambda last: iter([port]))
    monkeypatch.setattr(launcher, "_spawn", lambda command, log: SimpleNamespace(poll=lambda: None))
    monkeypatch.setattr(launcher, "serves_root", lambda p, r: True)
    timer = threading.Timer(0.3, launcher.register_server, (root, port, "late"))
    timer.start()
    try:
        assert launcher.start_server(root) == port
        assert launcher.read_registry()["servers"][str(root)]["port"] == port
    finally:
        timer.cancel()


def test_start_does_not_hang_without_a_record(cache, tmp_path, monkeypatch):
    port = free_port()
    monkeypatch.setattr(launcher, "RECORD_GRACE", 0.2)
    monkeypatch.setattr(launcher, "candidate_ports", lambda last: iter([port]))
    monkeypatch.setattr(launcher, "_spawn", lambda command, log: SimpleNamespace(poll=lambda: None))
    monkeypatch.setattr(launcher, "serves_root", lambda p, r: True)
    assert launcher.start_server(tmp_path.resolve()) == port


def test_list_and_stop(servers, tmp_path, capsys):
    amp = make_project(tmp_path / "amp")
    filt = make_project(tmp_path / "filter", "filter")
    urls = {name: run_ui(capsys, "--no-browser", str(p))[1].splitlines()[0].split("?")[0] for name, p in (("amp", amp), ("filter", filt))}
    lines = run_ui(capsys, "--list")[1].splitlines()
    assert sorted(lines) == sorted(f"{(tmp_path / n).resolve()}\t{u}" for n, u in urls.items())
    status, out, _ = run_ui(capsys, "--stop", str(amp))
    assert status == 0 and "Stopped" in out
    port = int(urls["amp"].split(":")[2].rstrip("/"))
    assert not answers(port)
    assert len(run_ui(capsys, "--list")[1].splitlines()) == 1
    assert run_ui(capsys, "--stop", "--all")[0] == 0
    assert run_ui(capsys, "--list")[1] == ""
    for process in servers:
        assert process.wait(timeout=20) == 0  # ended normally, not killed


def test_stop_with_nothing_running(cache, tmp_path, capsys):
    status, out, _ = run_ui(capsys, "--stop", str(tmp_path))
    assert status == 0 and "No kicadspice server is running" in out
    assert run_ui(capsys, "--stop", "--all")[0] == 0
    assert run_ui(capsys, "--list") == (0, "", "")


def test_all_needs_stop(cache, capsys):
    assert run_ui(capsys, "--all")[0] == 2


# --- no console window on Windows -------------------------------------------------------------------


@pytest.mark.parametrize(("platform", "present", "expected"), [("win32", True, "pythonw.exe"), ("win32", False, "python.exe"), ("linux", True, "python.exe")])
def test_server_interpreter(tmp_path, monkeypatch, platform, present, expected):
    (tmp_path / "python.exe").write_text("")
    if present:
        (tmp_path / "pythonw.exe").write_text("")
    monkeypatch.setattr(launcher.sys, "platform", platform)
    monkeypatch.setattr(launcher.sys, "executable", str(tmp_path / "python.exe"))
    assert launcher.server_interpreter() == str(tmp_path / expected)
    assert launcher.server_command(tmp_path, 8123)[:3] == [str(tmp_path / expected), "-m", "kicadspice.cli"]


# Run in a separate process, since attaching to another process's console detaches from your own.
CONSOLE_PROBE = r"""
import ctypes, sys
from ctypes import wintypes
kernel32, user32 = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("user32")
kernel32.GetConsoleWindow.restype = wintypes.HWND
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
kernel32.FreeConsole()
if not kernel32.AttachConsole(int(sys.argv[1])):
    print("error", ctypes.get_last_error())
    raise SystemExit
window = kernel32.GetConsoleWindow()
GA_ROOTOWNER = 3  # Windows Terminal: the console's pseudo window is owned by the terminal's window
print("visible" if window and any(user32.IsWindowVisible(w) for w in (window, user32.GetAncestor(window, GA_ROOTOWNER)) if w) else "hidden")
"""
ERROR_INVALID_HANDLE = 6  # AttachConsole: the process has no console


def has_visible_console(pid: int) -> bool:
    """Whether process ``pid`` is attached to a console that shows a window (classic console or Windows Terminal).
    Any failure to attach other than "the process has no console" (a wrong pid, access denied) fails the test."""
    probe = subprocess.run(
        [sys.executable, "-c", CONSOLE_PROBE, str(pid)], capture_output=True, text=True, timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW,  # type: ignore[attr-defined]
    )
    assert probe.returncode == 0, probe.stderr
    result = probe.stdout.strip()
    if result == f"error {ERROR_INVALID_HANDLE}":
        return False
    assert result in ("visible", "hidden"), f"could not inspect the console of process {pid}: {result}"
    return result == "visible"


@pytest.mark.skipif(sys.platform != "win32", reason="console windows are a Windows matter")
@pytest.mark.parametrize("interpreter", ["pythonw", "python"])
def test_server_opens_no_console_window(servers, tmp_path, monkeypatch, interpreter):
    """A server started by the launcher shows no console window. The check is per process (the server's
    console, if any, and whether it has a visible window) rather than a before/after list of windows, which
    anything else on the desktop opening a console would upset. The ``python`` case is the fallback for an
    install without ``pythonw.exe``, where the server runs in a hidden console. The regression (#122) only
    shows when the suite runs from a venv, whose ``python.exe`` is a redirector to the base interpreter."""
    if interpreter == "python":
        monkeypatch.setattr(launcher, "server_interpreter", lambda: sys.executable)
    pro = make_project(tmp_path / "amp")
    url = launcher.launch(str(pro), open_browser=False)
    port = int(url.split(":")[2].split("/")[0])
    root = (tmp_path / "amp").resolve()
    try:
        assert info(port)["root"] == str(root)
        record = launcher.read_registry()["servers"][str(root)]
        assert record["port"] == port
        # The server itself (behind a venv's redirector, its child) and the process the launcher started.
        for pid in {record["pid"], servers[0].pid}:
            assert not has_visible_console(pid), f"process {pid} has a visible console window"
        assert "kicadspice UI:" in launcher.log_path(root).read_text(errors="replace")
    finally:
        stopped = launcher.stop_servers(str(pro))
    assert stopped == 0
    assert not answers(port)
    assert str(root) not in launcher.read_registry()["servers"]
