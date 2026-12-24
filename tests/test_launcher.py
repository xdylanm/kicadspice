"""The server registry, the shutdown endpoint and the `spiceanalyst ui` launcher."""

import json
import os
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from spiceanalyst import cli, launcher
from spiceanalyst.web.server import create_app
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
    monkeypatch.setenv("SPICEANALYST_CACHE_DIR", str(path))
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
    assert launcher.cache_dir({}, "linux", home) == home / ".cache" / "spiceanalyst"
    assert launcher.cache_dir({"XDG_CACHE_HOME": str(tmp_path / "xdg")}, "linux", home) == tmp_path / "xdg" / "spiceanalyst"
    assert launcher.cache_dir({}, "win32", home) == home / "AppData" / "Local" / "spiceanalyst"
    assert launcher.cache_dir({"LOCALAPPDATA": str(tmp_path / "local")}, "win32", home) == tmp_path / "local" / "spiceanalyst"


def test_cache_dir_override(tmp_path):
    env = {"SPICEANALYST_CACHE_DIR": str(tmp_path / "mine"), "XDG_CACHE_HOME": "/x", "LOCALAPPDATA": "/y"}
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


def failing(real, should_fail, times=None):
    """Wrap ``real`` so calls for which ``should_fail(*args)`` holds raise PermissionError (``times`` times, or always)."""
    calls = {"failed": 0}

    def wrapper(*args, **kwargs):
        if should_fail(*args) and (times is None or calls["failed"] < times):
            calls["failed"] += 1
            raise PermissionError(13, "Permission denied", str(args[0]))
        return real(*args, **kwargs)

    wrapper.calls = calls
    return wrapper


def registry_on_disk():
    """The registry's records, read without the (possibly patched) launcher or pathlib."""
    with open(launcher.registry_path(), encoding="utf-8") as handle:
        return set(json.load(handle)["servers"])


def is_lock(path, *rest):
    return str(path).endswith(".lock")


def is_registry(path, *rest):
    return Path(path) == launcher.registry_path()


def test_lock_permission_error_is_retried_on_windows(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "WINDOWS", True)
    fake = failing(os.open, is_lock, times=2)  # the lock file is being deleted by its previous holder
    monkeypatch.setattr(launcher.os, "open", fake)
    launcher.register_server(tmp_path, 8000, "tok")
    assert fake.calls["failed"] == 2
    assert str(tmp_path) in launcher.read_registry()["servers"]


def test_lock_permission_error_is_raised_at_once_on_posix(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "WINDOWS", False)
    fake = failing(os.open, is_lock)  # an unwritable cache directory: waiting cannot help
    monkeypatch.setattr(launcher.os, "open", fake)
    started = time.monotonic()
    with pytest.raises(PermissionError):
        launcher.register_server(tmp_path, 8000, "tok")
    assert fake.calls["failed"] == 1 and time.monotonic() - started < launcher.LOCK_WAIT


def test_lock_that_cannot_be_taken_names_the_cause(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "WINDOWS", True)
    monkeypatch.setattr(launcher, "LOCK_WAIT", 0.1)
    monkeypatch.setattr(launcher.os, "open", failing(os.open, is_lock))
    with pytest.raises(TimeoutError, match=r"servers\.json\.lock could not be taken: .*Permission denied") as raised:
        launcher.register_server(tmp_path, 8000, "tok")
    assert isinstance(raised.value.__cause__, PermissionError)


def test_stale_lock_that_resists_deletion_is_broken(cache, tmp_path, monkeypatch):
    cache.mkdir(parents=True)
    lock = launcher.registry_path().with_name("servers.json.lock")
    lock.write_text("")
    old = time.time() - 60
    os.utime(lock, (old, old))
    fake = failing(Path.unlink, is_lock, times=1)  # Windows: another process still has it open
    monkeypatch.setattr(launcher.Path, "unlink", fake)
    launcher.register_server(tmp_path, 8000, "tok")
    assert fake.calls["failed"] == 1
    assert str(tmp_path) in launcher.read_registry()["servers"]


def test_stale_lock_that_cannot_be_deleted_times_out_with_the_cause(cache, tmp_path, monkeypatch):
    cache.mkdir(parents=True)
    lock = launcher.registry_path().with_name("servers.json.lock")
    lock.write_text("")
    old = time.time() - 60
    os.utime(lock, (old, old))
    monkeypatch.setattr(launcher, "LOCK_WAIT", 0.1)
    monkeypatch.setattr(launcher.Path, "unlink", failing(Path.unlink, is_lock))
    outcome = {}

    def register():
        try:
            launcher.register_server(tmp_path, 8000, "tok")
        except Exception as error:  # noqa: BLE001 - checked below
            outcome["error"] = error

    thread = threading.Thread(target=register, daemon=True)  # a lock loop that ignores the deadline would never end
    thread.start()
    thread.join(timeout=10)
    assert not thread.is_alive(), "taking the lock ignored LOCK_WAIT"
    error = outcome.get("error")
    assert isinstance(error, TimeoutError) and isinstance(error.__cause__, PermissionError)
    assert "servers.json.lock could not be taken" in str(error) and "Permission denied" in str(error)


def test_replace_is_retried_on_windows(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "WINDOWS", True)
    fake = failing(os.replace, lambda source, target: True, times=2)  # a reader has servers.json open
    monkeypatch.setattr(launcher.os, "replace", fake)
    launcher.register_server(tmp_path, 8000, "tok")
    assert fake.calls["failed"] == 2
    assert str(tmp_path) in launcher.read_registry()["servers"]
    assert list(cache.glob("*.tmp")) == []


def test_failed_replace_leaves_no_temporary_file(cache, tmp_path, monkeypatch):
    launcher.register_server(tmp_path / "a", 8000, "a")
    monkeypatch.setattr(launcher, "WINDOWS", True)
    monkeypatch.setattr(launcher, "IO_ATTEMPTS", 3)
    monkeypatch.setattr(launcher.os, "replace", failing(os.replace, lambda source, target: True))
    with pytest.raises(PermissionError):
        launcher.register_server(tmp_path / "b", 8001, "b")
    assert list(cache.glob("*.tmp")) == []
    assert registry_on_disk() == {str(tmp_path / "a")}


def test_transient_read_error_under_the_lock_is_retried(cache, tmp_path, monkeypatch):
    launcher.register_server(tmp_path / "a", 8000, "a")
    monkeypatch.setattr(launcher, "WINDOWS", True)
    fake = failing(Path.read_text, is_registry, times=2)
    monkeypatch.setattr(launcher.Path, "read_text", fake)
    launcher.register_server(tmp_path / "b", 8001, "b")
    assert fake.calls["failed"] == 2
    assert registry_on_disk() == {str(tmp_path / "a"), str(tmp_path / "b")}


@pytest.mark.parametrize("windows", [True, False])
def test_unreadable_registry_is_not_overwritten(cache, tmp_path, monkeypatch, windows):
    launcher.register_server(tmp_path / "a", 8000, "a")
    monkeypatch.setattr(launcher, "WINDOWS", windows)
    monkeypatch.setattr(launcher, "IO_ATTEMPTS", 3)
    monkeypatch.setattr(launcher.Path, "read_text", failing(Path.read_text, is_registry))
    with pytest.raises(PermissionError):
        launcher.register_server(tmp_path / "b", 8001, "b")
    assert launcher.read_registry()["servers"] == {}  # a lock-free read stays lenient
    assert registry_on_disk() == {str(tmp_path / "a")}
    assert not launcher.registry_path().with_name("servers.json.lock").exists()


def test_corrupt_registry_is_replaced(cache, tmp_path):
    cache.mkdir(parents=True)
    launcher.registry_path().write_text("{not json", encoding="utf-8")
    assert launcher.read_registry()["servers"] == {}
    launcher.register_server(tmp_path, 8000, "tok")
    assert set(launcher.read_registry()["servers"]) == {str(tmp_path)}


# --- serve ------------------------------------------------------------------------------------------


@pytest.fixture
def root_server(cache, tmp_path):
    """A `spiceanalyst serve` subprocess on a free port, stopped at teardown."""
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
        # CTRL_BREAK_EVENT is sent to a process group: give the server its own, as `spiceanalyst ui` does,
        # or the break also reaches every process on the test's console.
        flags = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
        if sys.prefix != sys.base_prefix:
            # A venv's python.exe is a launcher that runs the base interpreter as a child. Run that interpreter
            # directly, as the launcher (and multiprocessing) does, so the Popen pid is the server's own.
            python = sys._base_executable
            env["__PYVENV_LAUNCHER__"] = sys.executable
    process = subprocess.Popen(
        [python, "-m", "spiceanalyst.cli", "serve", "--root", str(root), "--port", str(port)],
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
    monkeypatch.setattr(launcher, "needs_session", lambda env, platform: False)  # as with a display, also in CI
    monkeypatch.setenv("BROWSER", "fake-browser")  # the webbrowser path, whether or not a display is set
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
    assert status == 0 and "No spiceanalyst server is running" in out
    assert run_ui(capsys, "--stop", "--all")[0] == 0
    assert run_ui(capsys, "--list") == (0, "", "")


class ResettingPort:
    """A port that, like a server's while it closes on Windows, accepts connections and resets them, until ``close``
    or until it has reset ``limit`` of them."""

    def __init__(self, limit=None):
        self.limit = limit
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.listener.settimeout(0.05)
        self.port = self.listener.getsockname()[1]
        self.resets = 0
        self.closed_at = None
        self._closing = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while not self._closing.is_set() and self.resets != self.limit:
            try:
                connection, _ = self.listener.accept()
            except OSError:  # none yet (a timeout), or the client has already gone
                continue
            # Closing with a zero linger time sends a reset (the struct is two shorts on Windows, two ints elsewhere).
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0))
            connection.close()
            self.resets += 1
        self.closed_at = time.monotonic()
        self.listener.close()

    def close(self):
        self._closing.set()
        self._thread.join()


def test_stop_waits_while_the_port_resets_connections(cache, tmp_path):
    """A reset is not proof that the server is gone (#167): a request sent then could be reset too."""
    stub = ResettingPort(limit=3)  # the shutdown request and two checks
    try:
        assert launcher._stop_one(str(tmp_path), {"port": stub.port, "token": "tok"})
        assert stub.closed_at is not None and stub.resets == 3
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection(("127.0.0.1", stub.port), timeout=10)
    finally:
        stub.close()


def test_stop_fails_when_the_port_never_closes(cache, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "STOP_TIMEOUT", 0.5)
    launcher.register_server(tmp_path, 1, "tok")
    stub = ResettingPort()
    try:
        assert not launcher._stop_one(str(tmp_path), {"port": stub.port, "token": "tok"})
    finally:
        stub.close()
    assert str(tmp_path) in launcher.read_registry()["servers"]


@pytest.mark.parametrize("registered", ["tok", "newer"])
def test_stop_removes_only_the_stopped_servers_record(cache, tmp_path, registered):
    port = free_port()
    launcher.register_server(tmp_path, port, registered)
    assert launcher._stop_one(str(tmp_path), {"port": port, "token": "tok"})
    assert (str(tmp_path) in launcher.read_registry()["servers"]) == (registered == "newer")


@pytest.mark.parametrize(("status", "body", "stopped"), [
    (200, b'{"root": "another"}', True), (200, b"<html>", True), (200, b"[]", True), (404, b"", True), (200, None, False),
])
def test_stop_when_the_port_answers(cache, tmp_path, monkeypatch, status, body, stopped):
    """Another server's answer means the one being stopped is gone; its own answer (body None) means it is not."""
    if not stopped:
        monkeypatch.setattr(launcher, "STOP_TIMEOUT", 0.5)
    content = json.dumps({"root": str(tmp_path)}).encode() if body is None else body

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_POST(self):  # the shutdown request, accepted by the old server before it closed
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert launcher._stop_one(str(tmp_path), {"port": server.server_port, "token": "tok"}) is stopped
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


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
    assert launcher.server_command(tmp_path, 8123)[:3] == [str(tmp_path / expected), "-m", "spiceanalyst.cli"]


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
        assert "spiceanalyst UI:" in launcher.log_path(root).read_text(errors="replace")
    finally:
        stopped = launcher.stop_servers(str(pro))
    assert stopped == 0
    assert not answers(port)
    assert str(root) not in launcher.read_registry()["servers"]


# --- opening the browser without the desktop session's variables ------------------------------------

SYSTEMD_ENVIRONMENT = "\n".join([
    "HOME=/home/user", "LANG=en_US.UTF-8", "PATH=/systemd/bin", "SSH_AUTH_SOCK=/run/user/1000/keyring/ssh",
    "DISPLAY=:1", "XAUTHORITY=/run/user/1000/gdm/Xauthority", "XDG_RUNTIME_DIR=/run/user/1000",
    "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus", "XDG_CURRENT_DESKTOP=ubuntu:GNOME",
    "XDG_SESSION_TYPE=x11", "XDG_DATA_DIRS=$'/usr/share\\\\:odd'",
]) + "\n"


class FakeRun:
    """Stands in for subprocess.run of `systemctl --user show-environment`."""

    def __init__(self, stdout="", returncode=0, error=None):
        self.stdout, self.returncode, self.error, self.calls = stdout, returncode, error, []

    def __call__(self, command, **options):
        self.calls.append((command, options))
        if self.error:
            raise self.error
        return subprocess.CompletedProcess(command, self.returncode, self.stdout, "")


class FakeProcess:
    def __init__(self, status):
        self.status = status

    def wait(self, timeout=None):
        if self.status is None:  # still running: a bounded wait times out, the reaper's unbounded one ends
            if timeout is not None:
                raise subprocess.TimeoutExpired("xdg-open", timeout)
            return 0
        return self.status


class FakePopen:
    """Stands in for subprocess.Popen of xdg-open; no process is started."""

    def __init__(self, status=0):
        self.status, self.calls = status, []

    def __call__(self, command, **options):
        self.calls.append((command, options))
        return FakeProcess(self.status)


def runtime(tmp_path, uid=1000, bus=True):
    base = tmp_path / "run-user"
    (base / str(uid)).mkdir(parents=True)
    if bus:
        (base / str(uid) / "bus").touch()
    return base


@pytest.fixture
def xdg_open(tmp_path, monkeypatch):
    """A PATH folder in which a fake lookup finds `xdg-open` (on every platform; nothing is run)."""
    folder = tmp_path / "bin"

    def lookup(name, path=None):
        return str(folder / name) if name == "xdg-open" and path == str(folder) else None

    monkeypatch.setattr(launcher, "opener_lookup", lookup)
    return folder


def test_session_environment_takes_only_session_variables_from_systemd(tmp_path):
    run = FakeRun(SYSTEMD_ENVIRONMENT)
    found = launcher.session_environment({"PATH": "/usr/bin", "HOME": "/home/user"}, uid=1000,
                                         runtime_base=runtime(tmp_path), run=run)
    assert found == {
        "DISPLAY": ":1", "XAUTHORITY": "/run/user/1000/gdm/Xauthority", "XDG_RUNTIME_DIR": "/run/user/1000",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME",
        "XDG_SESSION_TYPE": "x11",
    }  # no PATH, LANG or SSH_AUTH_SOCK; the $'…' value is skipped
    command, options = run.calls[0]
    assert command == ["systemctl", "--user", "show-environment"]
    base = tmp_path / "run-user" / "1000"
    assert options["env"]["XDG_RUNTIME_DIR"] == str(base)  # defaulted so systemctl reaches the user manager
    assert options["env"]["DBUS_SESSION_BUS_ADDRESS"] == f"unix:path={base / 'bus'}"
    assert options["timeout"] == launcher.SESSION_QUERY_TIMEOUT and options["stdin"] == subprocess.DEVNULL


def test_session_environment_skips_quoted_values_and_other_variables(tmp_path):
    output = "\n".join([
        "MOTD=$'line one\\nline two'", "PS1=\"quoted\"", "DISPLAY=\":1\"", "WAYLAND_DISPLAY=$'wayland\\n0'",
        "XDG_CURRENT_DESKTOP=GNOME", "not a variable line", "",
    ])
    found = launcher.session_environment({"PATH": "/usr/bin"}, uid=1000, runtime_base=tmp_path / "none", run=FakeRun(output))
    assert found == {"XDG_CURRENT_DESKTOP": "GNOME"}


def test_session_environment_never_returns_a_variable_already_set(tmp_path):
    env = {"PATH": "/usr/bin", "XDG_RUNTIME_DIR": "/elsewhere", "XDG_CURRENT_DESKTOP": "KDE"}
    found = launcher.session_environment(env, uid=1000, runtime_base=runtime(tmp_path), run=FakeRun(SYSTEMD_ENVIRONMENT))
    assert "XDG_RUNTIME_DIR" not in found and "XDG_CURRENT_DESKTOP" not in found
    assert found["DISPLAY"] == ":1"


@pytest.mark.parametrize("run", [FakeRun(returncode=1), FakeRun(error=FileNotFoundError("systemctl")),
                                 FakeRun(error=subprocess.TimeoutExpired("systemctl", 5))])
def test_session_environment_falls_back_to_the_runtime_folder(tmp_path, run):
    found = launcher.session_environment({"PATH": "/usr/bin"}, uid=1000, runtime_base=runtime(tmp_path), run=run)
    base = tmp_path / "run-user" / "1000"
    assert found == {"XDG_RUNTIME_DIR": str(base), "DBUS_SESSION_BUS_ADDRESS": f"unix:path={base / 'bus'}"}


def test_session_environment_without_runtime_folder_or_bus(tmp_path):
    assert launcher.session_environment({}, uid=1000, runtime_base=tmp_path / "none", run=FakeRun(returncode=1)) == {}
    found = launcher.session_environment({}, uid=1000, runtime_base=runtime(tmp_path, bus=False), run=FakeRun(returncode=1))
    assert set(found) == {"XDG_RUNTIME_DIR"}


@pytest.mark.parametrize("env, platform, needed", [
    ({}, "linux", True),
    ({"DISPLAY": ":0"}, "linux", False),
    ({"WAYLAND_DISPLAY": "wayland-0"}, "linux", False),
    ({"SSH_CONNECTION": "1.2.3.4 5 6.7.8.9 22"}, "linux", False),
    ({"SSH_TTY": "/dev/pts/3"}, "linux", False),
    ({"BROWSER": "firefox"}, "linux", False),
    ({}, "darwin", False),
    ({}, "win32", False),
])
def test_needs_session(env, platform, needed):
    assert launcher.needs_session(env, platform) is needed


def test_open_recovers_the_session_and_runs_xdg_open(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"DISPLAY": ":1", "XDG_RUNTIME_DIR": "/run/user/1000"})
    env = {"PATH": str(xdg_open), "HOME": "/home/user"}
    popen = FakePopen(0)
    assert launcher.open_in_browser("http://127.0.0.1:8000/", env=env, platform="linux", popen=popen) is True
    command, options = popen.calls[0]
    assert command == [str(xdg_open / "xdg-open"), "http://127.0.0.1:8000/"]
    assert options["env"] == {**env, "DISPLAY": ":1", "XDG_RUNTIME_DIR": "/run/user/1000"}
    assert options["stdin"] == options["stdout"] == options["stderr"] == subprocess.DEVNULL
    assert options["start_new_session"] is True
    assert env == {"PATH": str(xdg_open), "HOME": "/home/user"}  # the caller's environment is unchanged


def test_open_does_not_change_the_process_environment(xdg_open, monkeypatch):
    for name in launcher.SESSION_VARIABLES + ("SSH_CONNECTION", "SSH_TTY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", str(xdg_open))
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"DISPLAY": ":1"})
    before = dict(os.environ)
    assert launcher.open_in_browser("http://x/", platform="linux", popen=FakePopen(0)) is True
    assert dict(os.environ) == before


def test_open_counts_a_running_xdg_open_as_opened(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"DISPLAY": ":1"})
    assert launcher.open_in_browser("http://x/", env={"PATH": str(xdg_open)}, platform="linux", popen=FakePopen(None))


def test_open_reports_a_failing_xdg_open(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"DISPLAY": ":1"})
    with pytest.raises(launcher.BrowserUnavailable, match="xdg-open failed with exit status 3"):
        launcher.open_in_browser("http://x/", env={"PATH": str(xdg_open)}, platform="linux", popen=FakePopen(3))


def test_open_reaps_a_running_xdg_open(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"DISPLAY": ":1"})
    reaped = threading.Event()

    class Running:
        calls = 0

        def wait(self, timeout=None):
            Running.calls += 1
            if timeout is not None:
                raise subprocess.TimeoutExpired("xdg-open", timeout)
            reaped.set()
            return 0

    def popen(command, **options):
        return Running()

    assert launcher.open_in_browser("http://x/", env={"PATH": str(xdg_open)}, platform="linux", popen=popen) is True
    assert reaped.wait(5) and Running.calls == 2


def test_open_reports_a_missing_xdg_open(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"DISPLAY": ":1"})
    popen = FakePopen(0)
    with pytest.raises(launcher.BrowserUnavailable, match="xdg-open is not installed"):
        launcher.open_in_browser("http://x/", env={"PATH": "/elsewhere"}, platform="linux", popen=popen)
    assert popen.calls == []


@pytest.mark.parametrize("answer", [False, launcher.webbrowser.Error("no browser")])
def test_open_without_a_desktop_session_reports_it(xdg_open, monkeypatch, answer):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {"XDG_RUNTIME_DIR": "/run/user/1000"})
    tried = []

    def webbrowser_open(url):
        tried.append(url)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(launcher.webbrowser, "open", webbrowser_open)
    popen = FakePopen(0)
    with pytest.raises(launcher.BrowserUnavailable, match="no desktop session was found"):
        launcher.open_in_browser("http://x/", env={"PATH": str(xdg_open)}, platform="linux", popen=popen)
    assert popen.calls == [] and tried == ["http://x/"]


def test_open_without_a_desktop_session_falls_back_to_webbrowser(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher, "session_environment", lambda env, run: {})
    opened = []
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: opened.append(url) or True)
    popen = FakePopen(0)
    assert launcher.open_in_browser("http://x/", env={"PATH": str(xdg_open), "TERM": "linux"}, platform="linux", popen=popen)
    assert opened == ["http://x/"] and popen.calls == []


@pytest.mark.parametrize("env, platform", [
    ({"SSH_TTY": "/dev/pts/1"}, "linux"), ({"BROWSER": "w3m"}, "linux"), ({"DISPLAY": ":0", "BROWSER": "w3m"}, "linux"),
    ({"DISPLAY": ":0"}, "darwin"), ({}, "darwin"), ({}, "win32"),
])
def test_open_uses_webbrowser_when_no_recovery_is_needed(env, platform, monkeypatch):
    opened = []
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: opened.append(url) or True)
    monkeypatch.setattr(launcher, "session_environment", lambda *a, **k: pytest.fail("no recovery expected"))
    popen = FakePopen(0)
    assert launcher.open_in_browser("http://x/", env=env, platform=platform, popen=popen) is True
    assert opened == ["http://x/"] and popen.calls == []


def test_open_with_a_display_uses_xdg_open_off_the_terminal(xdg_open, monkeypatch):
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: pytest.fail("webbrowser not expected"))
    monkeypatch.setattr(launcher, "session_environment", lambda *a, **k: pytest.fail("no recovery expected"))
    env = {"PATH": str(xdg_open), "DISPLAY": ":0"}
    popen = FakePopen(0)
    assert launcher.open_in_browser("http://x/", env=env, platform="linux", popen=popen) is True
    command, options = popen.calls[0]
    assert command == [str(xdg_open / "xdg-open"), "http://x/"]
    assert options["stdin"] == options["stdout"] == options["stderr"] == subprocess.DEVNULL


def test_open_with_a_display_and_no_xdg_open_uses_webbrowser(xdg_open, monkeypatch):
    opened = []
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: opened.append(url) or True)
    popen = FakePopen(0)
    env = {"PATH": "/elsewhere", "WAYLAND_DISPLAY": "wayland-0"}
    assert launcher.open_in_browser("http://x/", env=env, platform="linux", popen=popen) is True
    assert opened == ["http://x/"] and popen.calls == []


def test_launch_prints_why_the_browser_did_not_open(servers, tmp_path, capsys, monkeypatch):
    def unavailable(url):
        raise launcher.BrowserUnavailable("no desktop session was found: DISPLAY and WAYLAND_DISPLAY are not set")

    monkeypatch.setattr(launcher, "open_in_browser", unavailable)
    pro = make_project(tmp_path / "amp")
    status, out, err = run_ui(capsys, str(pro))
    url = out.splitlines()[0]
    assert status == 0
    assert err.splitlines()[0] == f"Could not open a browser (no desktop session was found: DISPLAY and WAYLAND_DISPLAY are not set); open {url} yourself."
    monkeypatch.setattr(launcher, "open_in_browser", lambda url: False)
    assert run_ui(capsys, str(pro))[2].splitlines()[0] == f"Could not open a browser; open {url} yourself."
