"""The server registry and the `spiceanalyst ui` launcher.

Every web server records itself (root, port, pid and a private stop token) in a JSON file in the
user's cache directory. The launcher reuses a live server for a root, or starts a detached one,
and `--list` / `--stop` work from the same records.
"""

import contextlib
import hashlib
import http.client
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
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
STOP_TIMEOUT = 15.0  # seconds a server is given to close its port after it is asked to stop
LOCK_WAIT = 2.0
LOCK_STALE = 10.0
IO_ATTEMPTS = 20  # tries for a registry read or replace that Windows refuses while another process has the file open
IO_DELAY = 0.025  # seconds between those tries
WINDOWS = sys.platform == "win32"  # where PermissionError on the registry files is usually transient
TOKEN_HEADER = "X-Spiceanalyst-Token"
PROJECT_SUFFIX = ".kicad_pro"
SCHEMATIC_SUFFIX = ".kicad_sch"


class LauncherError(Exception):
    """A launcher failure whose message is shown to the user."""


# --- the registry ---------------------------------------------------------------------------------


def cache_dir(environ: Mapping[str, str] | None = None, platform: str | None = None, home: Path | None = None) -> Path:
    """The user's spiceanalyst cache directory (``SPICEANALYST_CACHE_DIR`` overrides it)."""
    environ = os.environ if environ is None else environ
    platform = sys.platform if platform is None else platform
    home = Path.home() if home is None else home
    if environ.get("SPICEANALYST_CACHE_DIR"):
        return Path(environ["SPICEANALYST_CACHE_DIR"])
    if platform == "win32":
        return Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local") / "spiceanalyst"
    return Path(environ.get("XDG_CACHE_HOME") or home / ".cache") / "spiceanalyst"


def registry_path() -> Path:
    return cache_dir() / "servers.json"


def log_path(root: Path) -> Path:
    """The file the detached server for ``root`` writes its output to."""
    digest = hashlib.sha1(str(root).encode("utf-8")).hexdigest()[:12]
    return cache_dir() / "logs" / f"server-{digest}.log"


def _retrying(action: Callable[[], Any]) -> Any:
    """Run ``action``, retrying a ``PermissionError`` on Windows (a file briefly held open by another process)."""
    for _ in range(IO_ATTEMPTS - 1):
        try:
            return action()
        except PermissionError:
            if not WINDOWS:
                raise
            time.sleep(IO_DELAY)
    return action()  # the last try: its error is raised


def _read(path: Path, strict: bool = False) -> dict[str, Any]:
    """The registry's data. A missing file, or one that is not valid JSON, is an empty registry.

    Any other read error is retried (on Windows) and then raised when ``strict`` (an update must not
    overwrite records it could not read), or gives an empty registry otherwise.
    """
    try:
        data = json.loads(_retrying(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        data = {}
    except ValueError:
        data = {}  # writes are atomic, so this is outside damage; its records cannot be recovered
    except OSError:
        if strict:
            raise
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
    """Hold the registry's lock file (created exclusively); break one older than ``LOCK_STALE``.

    On Windows, creating the lock while another holder is deleting it fails with ``PermissionError``;
    that is waited out like a held lock. On POSIX it means the cache directory is not writable, so it
    is raised at once.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    deadline = time.monotonic() + LOCK_WAIT
    cause: OSError | None = None
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            break
        except FileExistsError:
            cause = None
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE:
                    lock.unlink()
                    continue
            except FileNotFoundError:
                continue  # released between the failed create and the stat
            except OSError as error:
                cause = error  # e.g. Windows refusing to delete a stale lock another process has open
        except PermissionError as error:
            if not WINDOWS:
                raise
            cause = error  # the lock is being deleted by its holder
        if time.monotonic() > deadline:
            if cause is None:
                raise TimeoutError(f"The registry lock {lock} is held by another process.")
            raise TimeoutError(f"The registry lock {lock} could not be taken: {cause}") from cause
        time.sleep(0.02)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            _retrying(lock.unlink)


def _write(path: Path, data: dict[str, Any]) -> None:
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        fd = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)  # holds stop tokens: user-only on POSIX
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2)
        _retrying(lambda: os.replace(temporary, path))  # Windows refuses while a reader has the registry open
    except BaseException:
        with contextlib.suppress(OSError):
            temporary.unlink()
        raise


def update_registry(change: Callable[[dict[str, Any]], None]) -> None:
    """Apply ``change`` to the registry's data, reading and writing under the lock.

    Raises ``OSError`` (writing nothing) when the lock cannot be taken or the registry cannot be read.
    """
    path = registry_path()
    with _locked(path):
        data = _read(path, strict=True)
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
    """The interpreter that runs a detached server: the one spiceanalyst runs under, except that on Windows
    it is the ``pythonw.exe`` beside it when there is one. That is a GUI program, so no console window
    opens, also not for the base interpreter a venv's ``python.exe`` redirector would start."""
    if sys.platform == "win32":
        windowless = Path(sys.executable).with_name("pythonw.exe")
        if windowless.is_file():
            return str(windowless)
    return sys.executable


def server_command(root: Path, port: int) -> list[str]:
    """The command that runs the server, with the interpreter spiceanalyst itself runs under (see ``server_interpreter``)."""
    return [server_interpreter(), "-m", "spiceanalyst.cli", "serve", "--root", str(root), "--port", str(port)]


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


# --- opening the browser ---------------------------------------------------------------------------

# The desktop session's variables a browser opener needs, and the only ones recovered for it.
SESSION_VARIABLES = (
    "DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
    "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "XDG_DATA_DIRS",
)
RUNTIME_BASE = Path("/run/user")  # systemd's per-user runtime folders, /run/user/<uid>
SESSION_QUERY_TIMEOUT = 2.0  # seconds for `systemctl --user show-environment`
OPENER_WAIT = 5.0  # seconds xdg-open is given to exit; still running after that counts as opened
# What runs `systemctl --user show-environment`, finds xdg-open and starts it, unless a caller injects its
# own (tests replace them).
session_query: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run
opener_popen: Callable[..., subprocess.Popen[bytes]] = subprocess.Popen
opener_lookup: Callable[..., str | None] = shutil.which


class BrowserUnavailable(Exception):
    """Raised by ``open_in_browser`` when no browser opened and the reason is known. The message is that
    reason, in lower case, as it follows "could not open a browser (" in the messages people see."""


def _has_display(env: Mapping[str, str]) -> bool:
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))


def needs_session(env: Mapping[str, str], platform: str) -> bool:
    """True when the desktop session's variables must be recovered to open a browser: on Linux, with no
    display in ``env``, outside an SSH session (where a tab on the machine's own screen is not expected),
    and with no ``BROWSER`` set (the user's own choice of browser command, which ``webbrowser`` honours)."""
    if not platform.startswith("linux") or _has_display(env) or env.get("BROWSER"):
        return False
    return not (env.get("SSH_CONNECTION") or env.get("SSH_TTY"))


def session_environment(
    env: Mapping[str, str], uid: int | None = None, runtime_base: Path = RUNTIME_BASE,
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> dict[str, str]:
    """The desktop session's variables that ``env`` lacks: the allow-listed ``SESSION_VARIABLES`` from the
    user's systemd session, then the standard runtime folder and session bus for those still missing.
    A variable ``env`` already has is never returned."""
    uid = os.getuid() if uid is None else uid  # only called on Linux
    run = session_query if run is None else run
    defaults: dict[str, str] = {}
    runtime = env.get("XDG_RUNTIME_DIR") or ""
    if not runtime and (runtime_base / str(uid)).is_dir():
        runtime = defaults["XDG_RUNTIME_DIR"] = str(runtime_base / str(uid))
    if runtime and not env.get("DBUS_SESSION_BUS_ADDRESS") and (Path(runtime) / "bus").exists():
        defaults["DBUS_SESSION_BUS_ADDRESS"] = f"unix:path={Path(runtime) / 'bus'}"
    found: dict[str, str] = {}
    try:  # systemctl needs the runtime folder or the bus to reach the user manager
        answer = run(["systemctl", "--user", "show-environment"], env={**env, **defaults}, stdin=subprocess.DEVNULL,
                     capture_output=True, text=True, timeout=SESSION_QUERY_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        answer = None
    if answer is not None and answer.returncode == 0:
        for line in answer.stdout.splitlines():
            name, sep, value = line.partition("=")
            if sep and name in SESSION_VARIABLES and value and not value.startswith(("$'", '"')):  # quoted or escaped: skipped
                found[name] = value
    merged = {**defaults, **found}
    return {name: value for name, value in merged.items() if not env.get(name)}


def _xdg_open(url: str, env: Mapping[str, str], popen: Callable[..., subprocess.Popen[bytes]]) -> bool:
    """Open ``url`` with xdg-open under ``env``, detached from this process's stdio (the MCP protocol runs on it)."""
    opener = opener_lookup("xdg-open", path=env.get("PATH"))
    if not opener:
        raise BrowserUnavailable("xdg-open is not installed")
    try:
        process = popen([opener, url], env=dict(env), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as error:
        raise BrowserUnavailable(f"xdg-open could not be started: {error}") from error
    try:
        status = process.wait(timeout=OPENER_WAIT)
    except subprocess.TimeoutExpired:  # it runs the browser in the foreground: opened, and left running
        threading.Thread(target=process.wait, daemon=True).start()  # reaped when it exits
        return True
    if status != 0:
        raise BrowserUnavailable(f"xdg-open failed with exit status {status}")
    return True


def open_in_browser(
    url: str, env: Mapping[str, str] | None = None, platform: str | None = None,
    popen: Callable[..., subprocess.Popen[bytes]] | None = None,
    run: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> bool:
    """Open ``url`` in a new tab of the user's browser; false when no browser could be opened.

    A Linux process started without the desktop session's variables (by an app launcher, say) recovers
    them (``session_environment``) and opens the URL with xdg-open under them; this process's own
    environment is left alone. When that finds no display, ``webbrowser`` is tried as before. On Linux
    with a display and no ``BROWSER``, xdg-open is used too (its output kept off the terminal), and
    ``webbrowser`` when it is not installed. Raises
    ``BrowserUnavailable`` when no browser opened for a known reason.
    """
    env = os.environ if env is None else env
    if needs_session(env, sys.platform if platform is None else platform):
        merged = {**env, **session_environment(env, run=run)}
        if _has_display(merged):
            return _xdg_open(url, merged, opener_popen if popen is None else popen)
        if not _webbrowser_open(url):
            raise BrowserUnavailable("no desktop session was found: DISPLAY and WAYLAND_DISPLAY are not set")
        return True
    if (platform or sys.platform).startswith("linux") and _has_display(env) and not env.get("BROWSER") \
            and opener_lookup("xdg-open", path=env.get("PATH")):
        # xdg-open keeps the browser's own messages (GTK warnings) out of this terminal
        return _xdg_open(url, env, opener_popen if popen is None else popen)
    return _webbrowser_open(url)


def _webbrowser_open(url: str) -> bool:
    try:
        return bool(webbrowser.open(url))
    except webbrowser.Error:
        return False


def browser_failure(url: str, error: BrowserUnavailable | None = None) -> str:
    """The message for a browser that did not open: the reason when known, and the URL to open."""
    return f"could not open a browser{f' ({error})' if error else ''}; open {url} yourself"


def launch(path: str, open_browser: bool = True) -> str:
    """Make sure a server runs for ``path``, open the browser on it, and return the URL."""
    root, project = resolve_target(path)
    record = live_servers().get(str(root))
    port = record["port"] if record else start_server(root)
    url = ui_url(port, project)
    if open_browser:
        try:
            failure = None if open_in_browser(url) else browser_failure(url)
        except BrowserUnavailable as error:
            failure = browser_failure(url, error)
        if failure:
            print(failure[0].upper() + failure[1:] + ".", file=sys.stderr)
    return url


# --- list and stop --------------------------------------------------------------------------------


def list_servers() -> list[tuple[str, str]]:
    """(root, URL) for each live server."""
    return [(root, ui_url(record["port"], None)) for root, record in sorted(live_servers().items())]


def _answered_by_another(port: int, root: str) -> bool:
    """Whether something other than the server for ``root`` answers at ``port``. No answer is not one: a
    port that is closing can still accept a connection and then reset or drop it."""
    try:
        return _get_json(f"http://{LOOPBACK}:{port}/api/info").get("root") != root
    except urllib.error.HTTPError:
        return True
    except (OSError, http.client.HTTPException):
        return False
    except (ValueError, AttributeError):  # not spiceanalyst's JSON
        return True


def _stop_one(root: str, record: dict[str, Any]) -> bool:
    """Ask the server to shut down with its token; true once its port is closed (or something other than
    a server for ``root`` answers there).

    The port is tested by binding it: that fails while the server still listens, and the bind answers at once,
    where Windows takes about 2 s to refuse a connection."""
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
    deadline = time.monotonic() + STOP_TIMEOUT
    while time.monotonic() < deadline:
        if port_free(record["port"]) or _answered_by_another(record["port"], root):
            # The server closes its port before it removes its record, so remove it here in case it has not yet.
            unregister_server(Path(root), str(record.get("token", "")))
            return True
        time.sleep(0.1)
    return False


def stop_servers(path: str | None, everything: bool = False) -> int:
    """Stop the server for ``path`` (default: the current directory) or all of them; the exit status."""
    live = live_servers()
    if everything:
        chosen = sorted(live.items())
        if not chosen:
            print("No spiceanalyst server is running.")
            return 0
    else:
        root = str(resolve_target(path or ".")[0])
        if root not in live:
            print(f"No spiceanalyst server is running for {root}.")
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
