"""The server registry and the `kicadspice ui` launcher.

Every web server records itself (root, port, pid and a private stop token) in a JSON file in the
user's cache directory. The launcher reuses a live server for a root, or starts a detached one,
and `--list` / `--stop` work from the same records.
"""

import contextlib
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import quote

LOOPBACK = "127.0.0.1"
BASE_PORT = 8000  # the first port tried for a root that has no recorded port
PORT_SPAN = 100  # BASE_PORT .. BASE_PORT + PORT_SPAN - 1
START_TIMEOUT = 30.0  # seconds to wait for a new server to answer
START_ATTEMPTS = 3  # ports tried before giving up (a port can be taken between the test and the bind)
RECORD_GRACE = 5.0  # seconds a new server that answers is given to write its registry record
PROBE_TIMEOUT = 1.0
LOCK_WAIT = 2.0
LOCK_STALE = 10.0
TOKEN_HEADER = "X-Kicadspice-Token"
PROJECT_SUFFIX = ".kicad_pro"
SCHEMATIC_SUFFIX = ".kicad_sch"


class LauncherError(Exception):
    """A launcher failure whose message is shown to the user."""


# --- the registry ---------------------------------------------------------------------------------


def cache_dir(environ: Mapping[str, str] | None = None, platform: str | None = None, home: Path | None = None) -> Path:
    """The user's kicadspice cache directory (``KICADSPICE_CACHE_DIR`` overrides it)."""
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else home
    if environ.get("KICADSPICE_CACHE_DIR"):
        return Path(environ["KICADSPICE_CACHE_DIR"])
    if platform == "win32":
        return Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local") / "kicadspice"
    return Path(environ.get("XDG_CACHE_HOME") or home / ".cache") / "kicadspice"


def registry_path() -> Path:
    return cache_dir() / "servers.json"


def log_path(root: Path) -> Path:
    """The file the detached server for ``root`` writes its output to."""
    digest = hashlib.sha1(str(root).encode("utf-8")).hexdigest()[:12]
    return cache_dir() / "logs" / f"server-{digest}.log"


def _read(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    if not isinstance(data.get("servers"), dict):
        data["servers"] = {}
    if not isinstance(data.get("last_ports"), dict):
        data["last_ports"] = {}
    return data


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold the registry's lock file (created exclusively); break one older than ``LOCK_STALE``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    deadline = time.monotonic() + LOCK_WAIT
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE:
                    lock.unlink()
                    continue
            except OSError:
                continue  # released between the failed create and the stat
            if time.monotonic() > deadline:
                raise TimeoutError(f"The registry lock {lock} is held by another process.")
            time.sleep(0.02)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            lock.unlink()


def _write(path: Path, data: dict[str, Any]) -> None:
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    fd = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)  # holds stop tokens: user-only on POSIX
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
    os.replace(temporary, path)


def update_registry(change: Callable[[dict[str, Any]], None]) -> None:
    """Apply ``change`` to the registry's data, reading and writing under the lock."""
    path = registry_path()
    with _locked(path):
        data = _read(path)
        change(data)
        _write(path, data)


def read_registry() -> dict[str, Any]:
    return _read(registry_path())


def last_port(root: Path) -> int | None:
    port = read_registry()["last_ports"].get(str(root))
    return port if isinstance(port, int) else None


def register_server(root: Path, port: int, token: str) -> None:
    """Record a server that is accepting connections, and remember its port for its root."""
    key = str(root)

    def add(data: dict[str, Any]) -> None:
        data["servers"][key] = {"port": port, "pid": os.getpid(), "token": token, "started": time.time()}
        data["last_ports"][key] = port

    update_registry(add)


def unregister_server(root: Path, token: str) -> None:
    """Remove this server's record (not a newer server's, if the root has been taken over)."""
    key = str(root)

    def remove(data: dict[str, Any]) -> None:
        record = data["servers"].get(key)
        if isinstance(record, dict) and record.get("token") == token:
            del data["servers"][key]

    with contextlib.suppress(OSError):
        update_registry(remove)


def _get_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=PROBE_TIMEOUT) as response:  # noqa: S310 - loopback http
        return json.loads(response.read().decode("utf-8"))


def serves_root(port: int, root: str) -> bool:
    """Whether the server at ``port`` answers and reports ``root``."""
    try:
        return _get_json(f"http://{LOOPBACK}:{port}/api/info").get("root") == root
    except (OSError, ValueError, AttributeError):
        return False


def live_servers() -> dict[str, dict[str, Any]]:
    """The registry's live records by root; records that do not answer, or report another root, are removed."""
    servers = read_registry()["servers"]
    live: dict[str, dict[str, Any]] = {}
    dead: dict[str, Any] = {}
    for root, record in servers.items():
        if isinstance(record, dict) and isinstance(record.get("port"), int) and serves_root(record["port"], root):
            live[root] = record
        else:
            dead[root] = record
    if dead:

        def prune(data: dict[str, Any]) -> None:
            for root, record in dead.items():
                if data["servers"].get(root) == record:
                    del data["servers"][root]

        with contextlib.suppress(OSError):
            update_registry(prune)
    return live


# --- resolving a path -----------------------------------------------------------------------------


def resolve_target(path: str) -> tuple[Path, str | None]:
    """The server root and the root-relative schematic to open (or None) for a ``ui`` PATH."""
    target = Path(path)
    if not target.exists():
        raise LauncherError(f"{path} does not exist.")
    target = target.resolve()
    if target.is_dir():
        projects = sorted(target.glob(f"*{PROJECT_SUFFIX}"))
        if len(projects) == 1 and projects[0].with_suffix(SCHEMATIC_SUFFIX).is_file():
            return target, projects[0].with_suffix(SCHEMATIC_SUFFIX).name
        return target, None
    if target.suffix.lower() not in (PROJECT_SUFFIX, SCHEMATIC_SUFFIX):
        raise LauncherError(f"{path} is not a KiCad project file (.kicad_pro or .kicad_sch) or a folder.")
    schematic = target.with_suffix(SCHEMATIC_SUFFIX)
    if not schematic.is_file():
        raise LauncherError(f"The schematic {schematic} does not exist.")
    return target.parent, schematic.name


# --- starting a server ----------------------------------------------------------------------------


def port_free(port: int) -> bool:
    """Whether 127.0.0.1:port can be bound right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if sys.platform != "win32":  # as uvicorn does; on Windows it would let a taken port bind
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((LOOPBACK, port))
        except OSError:
            return False
    return True


def candidate_ports(last: int | None, base: int | None = None, is_free: Callable[[int], bool] | None = None) -> Iterator[int]:
    """Free ports in order: the root's last port, then ``base`` (8000), then the ports above it."""
    base = BASE_PORT if base is None else base
    is_free = port_free if is_free is None else is_free
    seen: set[int] = set()
    for port in [*([last] if last else []), *range(base, base + PORT_SPAN)]:
        if port not in seen:
            seen.add(port)
            if is_free(port):
                yield port


def server_interpreter() -> str:
    """The interpreter that runs a detached server: the one kicadspice runs under, except that on Windows
    it is the ``pythonw.exe`` beside it when there is one. That is a GUI program, so no console window
    opens, also not for the base interpreter a venv's ``python.exe`` redirector would start."""
    if sys.platform == "win32":
        windowless = Path(sys.executable).with_name("pythonw.exe")
        if windowless.is_file():
            return str(windowless)
    return sys.executable


def server_command(root: Path, port: int) -> list[str]:
    """The command that runs the server, with the interpreter kicadspice itself runs under (see ``server_interpreter``)."""
    return [server_interpreter(), "-m", "kicadspice.cli", "serve", "--root", str(root), "--port", str(port)]


def _spawn(command: list[str], log: Path) -> subprocess.Popen[bytes]:
    """Start ``command`` detached from this process, its output going to ``log``."""
    log.parent.mkdir(parents=True, exist_ok=True)
    options: dict[str, Any] = {}
    if sys.platform == "win32":
        # A new, windowless console rather than DETACHED_PROCESS: Windows ignores CREATE_NO_WINDOW with
        # DETACHED_PROCESS, and a console program started by a console-less process (a venv's python.exe
        # starting the base interpreter) gets a visible console. Children inherit the hidden one instead.
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
    else:
        options["start_new_session"] = True
    with open(log, "wb") as output:
        return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, **options)


def _await_record(root: Path, port: int) -> None:
    """Wait briefly for a new server's registry record: it writes it from another thread just after it binds,
    so it can answer before the record exists, and a launch or list in that gap would not find it."""
    deadline = time.monotonic() + RECORD_GRACE
    while time.monotonic() < deadline:
        record = read_registry()["servers"].get(str(root))
        if isinstance(record, dict) and record.get("port") == port:
            return
        time.sleep(0.05)


def start_server(root: Path) -> int:
    """Start a detached server for ``root`` and return its port once it answers."""
    log = log_path(root)
    last = last_port(root)
    attempts = 0
    for port in candidate_ports(last):
        if attempts >= START_ATTEMPTS:
            break
        attempts += 1
        process = _spawn(server_command(root, port), log)
        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline:
            if serves_root(port, str(root)):
                _await_record(root, port)
                return port
            if process.poll() is not None:
                break  # exited before answering: most likely the port was taken, so try the next
            time.sleep(0.1)
        else:
            with contextlib.suppress(OSError):
                process.terminate()
            raise LauncherError(f"The server did not answer within {START_TIMEOUT:g} s. See its log: {log}")
    raise LauncherError(f"The server exited before it answered. See its log: {log}")


def ui_url(port: int, project: str | None) -> str:
    url = f"http://{LOOPBACK}:{port}/"
    return url + (f"?project={quote(project, safe='')}" if project else "")


def open_in_browser(url: str) -> bool:
    """Open ``url`` in a new tab of the user's browser; false when no browser could be opened."""
    try:
        return bool(webbrowser.open(url))
    except webbrowser.Error:
        return False


def launch(path: str, open_browser: bool = True) -> str:
    """Make sure a server runs for ``path``, open the browser on it, and return the URL."""
    root, project = resolve_target(path)
    record = live_servers().get(str(root))
    port = record["port"] if record else start_server(root)
    url = ui_url(port, project)
    if open_browser and not open_in_browser(url):
        print(f"Could not open a browser; open {url} yourself.", file=sys.stderr)
    return url


# --- list and stop --------------------------------------------------------------------------------


def list_servers() -> list[tuple[str, str]]:
    """(root, URL) for each live server."""
    return [(root, ui_url(record["port"], None)) for root, record in sorted(live_servers().items())]


def _stop_one(root: str, record: dict[str, Any]) -> bool:
    """Ask the server to shut down with its token; true once it no longer answers."""
    request = urllib.request.Request(
        f"http://{LOOPBACK}:{record['port']}/api/shutdown", method="POST", headers={TOKEN_HEADER: str(record.get("token", ""))}
    )
    try:
        with urllib.request.urlopen(request, timeout=5):  # noqa: S310 - loopback http
            pass
    except urllib.error.HTTPError:
        return False
    except OSError:
        pass  # already gone
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if not serves_root(record["port"], root):
            return True
        time.sleep(0.1)
    return False


def stop_servers(path: str | None, everything: bool = False) -> int:
    """Stop the server for ``path`` (default: the current directory) or all of them; the exit status."""
    live = live_servers()
    if everything:
        chosen = sorted(live.items())
        if not chosen:
            print("No kicadspice server is running.")
            return 0
    else:
        root = str(resolve_target(path or ".")[0])
        if root not in live:
            print(f"No kicadspice server is running for {root}.")
            return 0
        chosen = [(root, live[root])]
    status = 0
    for root, record in chosen:
        if _stop_one(root, record):
            print(f"Stopped the server for {root}.")
        else:
            print(f"Could not stop the server for {root} (port {record['port']}).", file=sys.stderr)
            status = 1
    return status


def new_token() -> str:
    return secrets.token_urlsafe(32)
