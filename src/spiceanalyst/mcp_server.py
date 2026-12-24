"""The MCP server: lets an agent drive spiceanalyst through the live ``spiceanalyst serve`` for a root.

Every tool is a call to the web server's HTTP API (found or started through the launcher's registry),
so what an agent saves or runs is what the web UI shows. Nothing here simulates, parses a netlist or
validates a config. Results come back as small summaries; the samples go to files in ``_spice/data/``.
"""

import contextlib
import functools
import json
import math
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from spiceanalyst import launcher, mcp_results, ui_actions
from spiceanalyst.oserrors import OutputError, output_error

LOOPBACK = launcher.LOOPBACK
CALL_TIMEOUT = 30.0  # seconds for an ordinary API call
POLL_INTERVAL = 0.5  # seconds between looks at a running sweep
REFUSAL_GRACE = 1.0  # seconds a non-blocking run is watched for an immediate refusal
BLOCKING_GRACE = 0.25  # the least a blocking run waits, so a refusal is always reported
MAX_TIMEOUT = 3600.0
MAX_WAIT_SECONDS = 60.0
MAX_JOBS = 200
WRITE_ATTEMPTS = 3
PAGE_WAIT = 20.0  # seconds a ui_action waits for a page to connect after the browser is opened
OPEN_WINDOW = 60.0  # seconds after opening a tab for a project in which another action waits for it instead (a slow browser)
ACTION_TIMEOUT = PAGE_WAIT + 15.0  # the server's own wait (<= 5 s) and a margin

INSTRUCTIONS = """\
Drive spiceanalyst for one project root. Typical workflow: list_projects, then get_config and
netlist_info to see the studies and the netlist's nets, components and current probes; change studies
with upsert_study (delete_study, set_simulator). A new project has no config (get_config says
has_config false): upsert_study on it creates one holding only that study, and create_config creates
one with the starter op study. export_netlist when the netlist is missing or stale; run_study to
simulate and measure to read values off a finished tran or ac run (magnitude="db" for an ac
magnitude in dBV or dBA). A run returns a short
summary (ranges, not samples) and the path of a data file under the project's _spice/data/ folder:
post-process that file instead of asking for samples. Run ids last only for this session. Results
appear in the web UI too, so the user sees what you run.

To see or change what the web page shows, use ui_state (what each open page shows, with the ids of its
tiles) and ui_action (show a study, add a plot tile, switch units, fit, run in the page); ui_actions
lists the actions. Use run_study to run and read results without a page; use ui_action run when the
user should watch the run in the page. ui_action never changes the config (use upsert_study for that)
and opens a browser tab when no page shows the project."""


class ApiError(Exception):
    """The web server refused a request: its HTTP status and its message."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


# --- the link to the server -----------------------------------------------------------------------


def urllib_transport(
    port: int, method: str, path: str, query: Any, body: Any, timeout: float | None, sink: Any = None
) -> tuple[int, dict[str, str], bytes]:
    """Send one request to the loopback server; a 2xx body goes to ``sink`` (a binary file) when given."""
    url = f"http://{LOOPBACK}:{port}/api{path}" + (f"?{urlencode(query, doseq=True)}" if query else "")
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - loopback http
            headers = dict(response.headers.items())
            if sink is not None:
                shutil.copyfileobj(response, sink)
                return response.status, headers, b""
            return response.status, headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers.items()), error.read()
    except urllib.error.URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):
            raise error.reason from error
        raise


def error_message(status: int, data: bytes) -> str:
    """The server's ``{"error"}`` text (or a validation ``detail``), else the status."""
    try:
        parsed = json.loads(data.decode("utf-8"))
    except ValueError:
        parsed = None
    if isinstance(parsed, dict):
        if isinstance(parsed.get("error"), str):
            return parsed["error"]
        detail = parsed.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, list):
            return "; ".join(f"{'.'.join(str(p) for p in item.get('loc', [])[1:])}: {item.get('msg')}" for item in detail if isinstance(item, dict))
    return f"The server answered {status}."


class ServerLink:
    """Finds (or starts) the server for a root and sends it API requests.

    ``transport(port, method, path, query, body, timeout, sink)`` returns (status, headers, bytes); tests
    inject one that talks to an in-process app, in which case no server is looked up.
    """

    def __init__(self, root: Path, transport: Callable[..., tuple[int, dict[str, str], bytes]] | None = None) -> None:
        self.root = Path(root)
        self._transport = transport
        self._port: int | None = None
        self._lock = threading.Lock()

    def port(self) -> int:
        """The server's port: the cached one, a live registered server's, or a newly started one."""
        with self._lock:
            if self._port is None:
                record = launcher.live_servers().get(str(self.root))
                self._port = record["port"] if record else launcher.start_server(self.root)
            return self._port

    def url_port(self) -> int:
        """The port for a browser URL (0 when a test transport stands in for the server)."""
        return 0 if self._transport is not None else self.port()

    def recheck(self) -> None:
        """Once per tool call: forget a cached port whose server stopped or now serves another root."""
        if self._transport is not None:
            return
        with self._lock:
            if self._port is not None and not launcher.serves_root(self._port, str(self.root)):
                self._port = None

    def ready(self) -> None:
        """Find or start the server now (so a failure to start is reported to the caller)."""
        if self._transport is None:
            self.port()

    def _forget(self) -> None:
        with self._lock:
            self._port = None

    def _send(self, method: str, path: str, query: Any, body: Any, timeout: float | None, sink: Any = None) -> tuple[int, dict[str, str], bytes]:
        send = self._transport or urllib_transport
        for attempt in (1, 2):
            port = 0 if self._transport else self.port()
            if sink is not None:
                sink.seek(0)
                sink.truncate()
            try:
                return send(port, method, path, query, body, timeout, sink)
            except ConnectionRefusedError:
                if attempt == 2:
                    raise
                self._forget()  # the server is gone; the request never reached one, so it can be sent again
        raise AssertionError("unreachable")

    def request(self, method: str, path: str, query: Any = None, body: Any = None, timeout: float | None = CALL_TIMEOUT) -> Any:
        """One JSON call (``path`` is under ``/api``); an HTTP error becomes ``ApiError``."""
        status, _, data = self._send(method, path, query, body, timeout)
        if status >= 400:
            raise ApiError(status, error_message(status, data))
        return json.loads(data.decode("utf-8")) if data else None

    def download(self, path: str, query: Any, directory: Path, name: str | None = None) -> Path:
        """GET ``path`` into ``directory`` (created), as ``name`` or the server's attachment name; atomic."""
        try:
            directory.mkdir(parents=True, exist_ok=True)
            handle, temporary = tempfile.mkstemp(dir=directory, prefix=".download-")
        except OSError as error:
            raise output_error(error, directory, folder=True) from error
        try:
            with os.fdopen(handle, "w+b") as sink:
                status, headers, data = self._send("GET", path, query, None, CALL_TIMEOUT, sink)
                if status >= 400:
                    raise ApiError(status, error_message(status, data))
            if name is None:
                disposition = next((v for k, v in headers.items() if k.lower() == "content-disposition"), "")
                found = re.search(r'filename="([^"]+)"', disposition)
                name = Path(found.group(1)).name if found else ""
                if not name:
                    raise ApiError(502, "The server's download has no file name.")
            target = directory / name
            try:
                os.replace(temporary, target)
            except OSError as error:
                raise output_error(error, target) from error
            return target
        finally:
            with contextlib.suppress(OSError):
                os.unlink(temporary)


# --- runs as background jobs ----------------------------------------------------------------------


class Job:
    """One run the agent started: a background thread that posts it, follows it and saves its data."""

    def __init__(self, project: str, study_id: str) -> None:
        self.run_id = secrets.token_hex(4)
        self.project = project
        self.study_id = study_id
        self.state = "running"  # running, done or cancelled
        self.finished = threading.Event()
        self.summary: dict[str, Any] | None = None
        self.refusal: str | None = None
        self.progress: dict[str, int] | None = None
        self.kind = "single"  # single or sweep
        self.study_type: str | None = None
        self.server_run_id: str | None = None
        self.point_runs: dict[int, str] = {}

    def answer(self) -> dict[str, Any]:
        out: dict[str, Any] = {"run_id": self.run_id, "project": self.project, "state": self.state, "study": {"id": self.study_id}}
        if not self.finished.is_set():  # state and summary are final once ``finished`` is set (it is set last)
            out["state"] = "running"
            if self.progress is not None:
                out["progress"] = dict(self.progress)
            return out
        out.update(self.summary or {})
        return out


def run_job(job: Job, link: ServerLink, root: Path, request: dict[str, Any]) -> None:
    """The job thread: post the run, follow a sweep to its end, save the data and set the summary."""
    try:
        try:
            response = link.request("POST", "/projects/run", body=request, timeout=None)
        except ApiError as error:
            job.refusal = error.message
            return
        except OSError as error:
            job.refusal = f"Cannot reach the spiceanalyst server: {error}"
            return
        if "sweep" in response:
            follow_sweep(job, link, root, response)
        else:
            finish_single(job, link, root, response)
    except Exception as error:  # noqa: BLE001 - a job thread must always end its job
        job.summary = {"study": {"id": job.study_id}, "status": "error", "error": getattr(error, "message", None) or str(error)}
        job.state = "done"
    finally:
        if job.refusal is not None:  # seen by run_study when quick; otherwise run_status shows it as an error result
            job.summary = {"study": {"id": job.study_id}, "status": "error", "error": job.refusal}
            job.state = "done"
        job.finished.set()


def study_type_of(link: ServerLink, job: Job, response: dict[str, Any]) -> str | None:
    """The study's type: in the response for tran/ac and sweeps, ``op`` has probe values, else ask the server."""
    if response.get("type"):
        return response["type"]
    if response.get("status") == "ok" and "probes" in response:
        return "op"
    with contextlib.suppress(ApiError, OSError, KeyError, TypeError):
        results = link.request("GET", "/projects/results", {"path": job.project})["results"]
        return results[job.study_id]["study"]["type"]
    return None


def finish_single(job: Job, link: ServerLink, root: Path, response: dict[str, Any]) -> None:
    stype = study_type_of(link, job, response)
    job.study_type = stype
    summary = mcp_results.summarize_single(response, stype)
    if response.get("status") == "ok" and stype in ("tran", "ac") and response.get("run_id"):
        job.server_run_id = response["run_id"]
        try:
            summary.update(mcp_results.write_run_csv(link, root, job.project, response["run_id"], summary["study"], response["probes"]))
        except (ApiError, OutputError, OSError) as error:
            summary.update({"data_file": None, "data_note": f"The data file could not be saved: {getattr(error, 'message', error)}"})
    job.summary = summary
    job.state = "done"


def follow_sweep(job: Job, link: ServerLink, root: Path, response: dict[str, Any]) -> None:
    job.kind = "sweep"
    sweep_id = response["sweep"]["sweep_id"]
    stype = response.get("type")
    job.study_type = stype
    results: list[dict[str, Any]] = []
    while True:
        progress = link.request("GET", f"/sweeps/{sweep_id}", {"since": len(results)})
        results.extend(progress["results"])
        job.progress = {"done": progress["done"] - progress["failed"], "failed": progress["failed"], "total": progress["total"]}
        if progress["state"] != "running":
            break
        time.sleep(POLL_INTERVAL)
    progress["results"] = results
    summary, job.point_runs = mcp_results.summarize_sweep(response, progress, stype)
    try:
        summary.update(mcp_results.write_sweep_files(link, root, job.project, sweep_id, stype))
    except (ApiError, OutputError, OSError) as error:
        summary.update({"data_files": [], "data_note": f"The data files could not be saved: {getattr(error, 'message', error)}"})
    job.summary = summary
    job.state = "cancelled" if progress["state"] == "cancelled" else "done"


class JobRegistry:
    """The session's jobs by id, newest last, at most ``MAX_JOBS``."""

    def __init__(self) -> None:
        self._jobs: OrderedDict[str, Job] = OrderedDict()
        self._lock = threading.Lock()

    def add(self, job: Job) -> None:
        with self._lock:
            self._jobs[job.run_id] = job
            while len(self._jobs) > MAX_JOBS:
                self._jobs.popitem(last=False)

    def remove(self, job: Job) -> None:
        with self._lock:
            self._jobs.pop(job.run_id, None)

    def get(self, run_id: str) -> Job:
        with self._lock:
            job = self._jobs.get(run_id)
        if job is None:
            raise ToolError(f"No run with id {run_id!r}. Run ids last only for this MCP session; run the study again.")
        return job


# --- the tools ------------------------------------------------------------------------------------


def guarded(function: Callable[..., Any], link: "ServerLink | None" = None) -> Callable[..., Any]:
    """Turn the failures an agent can act on into tool errors that carry our message."""

    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            if link is not None:
                link.recheck()
            return function(*args, **kwargs)
        except ApiError as error:
            raise ToolError(error.message) from error
        except launcher.LauncherError as error:
            raise ToolError(str(error)) from error
        except OSError as error:
            raise ToolError(f"Cannot reach the spiceanalyst server: {error}") from error

    return wrapper


def schematic_inside(root: Path, project: str) -> Path | None:
    """The project's schematic when it is a file inside ``root``, else None."""
    resolved_root = root.resolve()
    schematic = (resolved_root / project).resolve()
    if not schematic.is_relative_to(resolved_root) or not schematic.is_file():
        return None
    return schematic


MEASURE_SCALES = ("log", "lin")
MEASURE_MAGNITUDES = ("abs", "db")


def to_db(magnitude: float | None) -> float | None:
    """20*log10 of a magnitude; None for a missing or zero one (-inf is not JSON)."""
    if magnitude is None or magnitude <= 0:
        return None
    return 20 * math.log10(magnitude)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


UNSAVED_NOTICE = (
    "The user has unsaved edits to this project in {n} open page(s) of the UI; they were notified that the file changed on disk."
)


def action_summary(pages: list[dict[str, Any]]) -> str:
    """One line for a set of per-page results: counts per status, with the first messages of failures."""
    def count(n: int) -> str:
        return f"{n} page" + ("" if n == 1 else "s")

    groups: dict[str, list[dict[str, Any]]] = {}
    for page in pages:
        groups.setdefault(page["status"], []).append(page)
    parts = []
    labels = {"applied": "shown in", "queued": "queued for", "refused": "refused in", "not_found": "not found in", "error": "failed in"}
    for status in ("applied", "queued", "refused", "not_found", "error"):
        members = groups.get(status)
        if not members:
            continue
        text = f"{labels[status]} {count(len(members))}"
        if status == "queued":
            text += " in a background tab"
        messages = list(dict.fromkeys(m["message"] for m in members if m.get("message")))
        if status != "applied" and status != "queued" and messages:
            text += ": " + "; ".join(messages)
        parts.append(text)
    if "no_answer" in groups:
        parts.append(f"no answer from {count(len(groups['no_answer']))}")
    for status, members in groups.items():  # a status this server does not know: still said
        if status not in labels and status != "no_answer":
            parts.append(f"{status} in {count(len(members))}")
    return "; ".join(parts)


def build_server(
    root: Path, default_project: str | None, link: ServerLink | None = None,
    open_browser: Callable[[str], bool] = launcher.open_in_browser,
) -> MCPServer:
    """The MCP server for ``root``; ``default_project`` is the root-relative schematic used when a tool names none.

    ``open_browser(url)`` opens the project's page when a ``ui_action`` finds none (tests inject a fake).
    """
    root = Path(root)
    link = link or ServerLink(root)
    jobs = JobRegistry()

    def guard(function: Callable[..., Any]) -> Callable[..., Any]:
        return guarded(function, link)

    server = MCPServer("spiceanalyst", instructions=INSTRUCTIONS, log_level="WARNING")
    read_only = ToolAnnotations(readOnlyHint=True)

    def resolve(project: str | None) -> str:
        if project:
            return project
        if default_project:
            return default_project
        paths = [item["path"] for item in link.request("GET", "/projects")]
        if len(paths) == 1:
            return paths[0]
        listing = ", ".join(paths) if paths else "none found"
        raise ToolError(f"Say which project to use with `project`. The root's projects: {listing}.")

    @server.tool(name="list_projects", annotations=read_only)
    @guard
    def list_projects() -> dict[str, Any]:
        """List the projects under the root (path, has_config, has_netlist) and the default project."""
        return {"root": str(root), "default_project": default_project, "projects": link.request("GET", "/projects")}

    @server.tool(name="get_config", annotations=read_only)
    @guard
    def get_config(project: str | None = None) -> dict[str, Any]:
        """The project's study configuration (studies, simulator settings), with has_config. A project with no
        config yet gives has_config false and a hint: add a study with upsert_study, which creates the config."""
        path = resolve(project)
        try:
            config = link.request("GET", "/projects/config", {"path": path})["config"]
        except ApiError as error:
            schematic = schematic_inside(root, path)
            if error.status != 404 or schematic is None:
                raise
            if schematic.with_suffix(".json").exists():  # a directory, say: upsert_study could not create it
                raise
            return {
                "project": path, "has_config": False, "config": None,
                "hint": f"{schematic.with_suffix('.json').name} does not exist yet. Add a study with upsert_study; it creates the config.",
            }
        return {"project": path, "has_config": True, "config": config}

    @server.tool(name="netlist_info", annotations=read_only)
    @guard
    def netlist_info(project: str | None = None, sheet: str | None = None) -> dict[str, Any]:
        """The netlist's nets, components, current probe entries, models, params and values, with its freshness
        (missing, stale or current). When it cannot be read the reason is returned. A missing or stale netlist
        has a `hint`: call export_netlist, or, when kicad-cli is unavailable, what to ask the user."""
        path = resolve(project)
        query = {"path": path, **({"sheet": sheet} if sheet else {})}
        info = link.request("GET", "/projects/netlist", query)
        try:
            status = link.request("GET", "/projects/netlist/status", query)
        except ApiError as error:
            if error.status != 400:  # e.g. a netlist or config that resolves outside the root: say why, softly
                raise
            status = {"status": None, "netlist": None, "problem": error.message}
        out = {"project": path, **info, "status": status.get("status"), "netlist": status.get("netlist")}
        if "reason" in out:
            out["reason"] = mcp_results.agent_reason(out["reason"])
        if status.get("problem"):
            out["problem"] = status["problem"]
        hint = mcp_results.netlist_hint(status, "the `sheet` argument")
        if hint:
            out["hint"] = hint
        return out

    @server.tool(name="export_netlist")
    @guard
    def export_netlist(project: str | None = None, sheet: str | None = None) -> dict[str, Any]:
        """Export the project's (or one sheet's) netlist with kicad-cli; returns its freshness and path."""
        path = resolve(project)
        status = link.request("POST", "/projects/netlist/export", body={"path": path, **({"sheet": sheet} if sheet else {})})
        return {"project": path, "status": status.get("status"), "netlist": status.get("netlist")}

    def study_list(config: dict[str, Any]) -> list[dict[str, Any]]:
        """Each study's id, name and type, in order."""
        studies = config.get("studies") or []
        return [{key: s.get(key) for key in ("id", "name", "type")} for s in studies if isinstance(s, dict)]

    def study_ids(config: dict[str, Any]) -> list[str]:
        return [str(s["id"]) for s in study_list(config)]

    def created_note(project: str) -> str:
        """Says the config was created, with the studies it holds when they can be read."""
        try:
            ids = ", ".join(study_ids(link.request("GET", "/projects/config", {"path": project})["config"])) or "none"
        except (ApiError, OSError, KeyError, TypeError):
            return "(The project's config was created.)"
        return f"(The project's config was created; it holds the studies: {ids}.)"

    def modify(
        project: str, change: Callable[[dict[str, Any], list[dict[str, Any]]], str], create: bool = False
    ) -> dict[str, Any]:
        """Read the config, apply ``change`` to the fresh copy and save it with the version; retry on a conflict.

        ``change(config, seeded)`` gets the studies the server seeded when this call created the config
        (an empty list otherwise).
        """
        seeded: list[dict[str, Any]] = []
        created = False
        for _ in range(WRITE_ATTEMPTS):
            try:
                loaded = link.request("GET", "/projects/config", {"path": project})
            except ApiError as error:
                if not (create and error.status == 404):
                    raise
                try:
                    loaded = link.request("POST", "/projects", body={"path": project})
                except ApiError as post_error:
                    if post_error.status == 409:  # created meanwhile by someone else: read theirs
                        continue
                    raise
                created = True
                seeded = [s for s in loaded["config"].get("studies") or [] if isinstance(s, dict)]
            config = loaded["config"]
            action = change(config, seeded)
            try:
                saved = link.request("PUT", "/projects/config", {"path": project}, {"config": config, "version": loaded["version"]})
            except ApiError as error:
                if error.status == 409:
                    continue
                if created:
                    raise ToolError(f"{error.message} {created_note(project)}") from error
                raise
            out: dict[str, Any] = {"project": project, "action": action}
            if created:
                out["created_config"] = True
                out["studies"] = study_ids(config)
            unsaved = (saved or {}).get("unsaved_pages")
            if isinstance(unsaved, int) and unsaved > 0:
                out["notice"] = UNSAVED_NOTICE.format(n=unsaved)
            return out
        raise ToolError("The config kept changing while saving; try again." + (f" {created_note(project)}" if created else ""))

    @server.tool(name="create_config", annotations=ToolAnnotations(idempotentHint=True))
    @guard
    def create_config(project: str | None = None) -> dict[str, Any]:
        """Create the project's config as the web UI does. A config needs at least one study, so it starts with the
        starter `op` study; the answer lists the studies it holds. When the project has a config already, nothing
        changes and the answer says so (created: false). upsert_study also creates a config when there is none."""
        path = resolve(project)
        try:
            config = link.request("POST", "/projects", body={"path": path})["config"]
        except ApiError as error:
            if error.status != 409:
                raise
            config = link.request("GET", "/projects/config", {"path": path})["config"]
            return {"project": path, "created": False, "studies": study_list(config),
                    "note": "The project already had a config; nothing was changed."}
        return {"project": path, "created": True, "studies": study_list(config),
                "note": "A config needs at least one study, so it starts with the starter study. Add studies with "
                "upsert_study; delete_study removes the starter study once another exists."}

    @server.tool(name="upsert_study", annotations=ToolAnnotations(idempotentHint=True))
    @guard
    def upsert_study(study: dict[str, Any], project: str | None = None) -> dict[str, Any]:
        """Add a study, or replace the one with the same id in place. `study` is one study object (id, name,
        type op|tran|ac, probes, sources, analysis, ...). When the project has no config, creates one holding only this
        study (created_config: true, with the config's `studies`)."""
        if not isinstance(study, dict) or not isinstance(study.get("id"), str) or not study["id"]:
            raise ToolError("`study` must be an object with a non-empty string `id`.")
        path = resolve(project)

        def change(config: dict[str, Any], seeded: list[dict[str, Any]]) -> str:
            # A config this call created holds the server's starter study: drop it unless it was edited since.
            studies = [s for s in config.setdefault("studies", []) if s not in seeded]
            config["studies"] = studies
            for index, existing in enumerate(studies):
                if isinstance(existing, dict) and existing.get("id") == study["id"]:
                    studies[index] = study
                    return "replaced"
            studies.append(study)
            return "added"

        out = modify(path, change, create=True)
        out["study_id"] = study["id"]
        return out

    @server.tool(name="delete_study", annotations=ToolAnnotations(destructiveHint=True))
    @guard
    def delete_study(study_id: str, project: str | None = None) -> dict[str, Any]:
        """Remove the study with this id from the project's config."""
        path = resolve(project)

        def change(config: dict[str, Any], seeded: list[dict[str, Any]]) -> str:
            studies = config.get("studies") or []
            kept = [s for s in studies if not (isinstance(s, dict) and s.get("id") == study_id)]
            if len(kept) == len(studies):
                ids = ", ".join(str(s.get("id")) for s in studies if isinstance(s, dict)) or "none"
                raise ToolError(f"No study with id {study_id!r}. The config's studies: {ids}.")
            config["studies"] = kept
            return "deleted"

        out = modify(path, change)
        out["study_id"] = study_id
        return out

    @server.tool(name="set_simulator", annotations=ToolAnnotations(idempotentHint=True))
    @guard
    def set_simulator(simulator: dict[str, Any] | None, project: str | None = None) -> dict[str, Any]:
        """Replace the config's `simulator` settings (e.g. {"compatibility": "lt"}); null or {} removes them."""
        path = resolve(project)

        def change(config: dict[str, Any], seeded: list[dict[str, Any]]) -> str:
            if simulator:
                config["simulator"] = simulator
                return "simulator set"
            config.pop("simulator", None)
            return "simulator removed"

        return modify(path, change)

    @server.tool(name="run_study")
    @guard
    def run_study(
        study_id: str,
        project: str | None = None,
        wait: bool = True,
        timeout: float = 120,
        force: bool = False,
        nominal: bool = False,
    ) -> dict[str, Any]:
        """Run a saved study. A study with a sweep runs as a sweep unless `nominal`; `force` allows more than 100
        points. With `wait` (default) returns the summary once done, or state `running` after `timeout` seconds
        (at most 3600); with wait=false returns at once with a run_id. Data goes to _spice/data/; see the path."""
        path = resolve(project)
        link.ready()
        studies = [s for s in link.request("GET", "/projects/config", {"path": path})["config"].get("studies") or [] if isinstance(s, dict)]
        ids = [str(s.get("id")) for s in studies]
        if study_id not in ids:
            raise ToolError(f"No study with id {study_id!r}. The config's studies: {', '.join(ids) or 'none'}.")
        job = Job(path, study_id)
        jobs.add(job)
        request = {"path": path, "study_id": study_id, "force": force, "nominal": nominal}
        threading.Thread(target=run_job, args=(job, link, root, request), daemon=True).start()
        seconds = max(clamp(timeout, 0, MAX_TIMEOUT), BLOCKING_GRACE) if wait else REFUSAL_GRACE
        job.finished.wait(seconds)
        if job.refusal is not None:
            jobs.remove(job)
            sheet = next((s.get("sheet") for s in studies if str(s.get("id")) == study_id), None)
            raise ToolError(with_netlist_hint(job.refusal, path, sheet))
        return job.answer()

    def with_netlist_hint(message: str, path: str, sheet: Any) -> str:
        """``message`` with the netlist hint appended when it is about the missing netlist; else unchanged."""
        query = {"path": path, **({"sheet": sheet} if isinstance(sheet, str) and sheet else {})}
        try:
            status = link.request("GET", "/projects/netlist/status", query)
        except Exception:  # noqa: BLE001 - the hint is extra; the refusal is reported either way
            return message
        if not isinstance(status, dict) or status.get("status") != "missing":
            return message
        netlist = status.get("netlist")
        if not isinstance(netlist, str) or not netlist or not (netlist in message or netlist.replace("/", "\\") in message):
            return message  # refused for something else (an invalid config, say)
        hint = mcp_results.netlist_hint(status)
        return f"{message} {hint}" if hint else message

    @server.tool(name="run_status", annotations=read_only)
    @guard
    def run_status(run_id: str, wait_seconds: float = 0) -> dict[str, Any]:
        """The state of a run started in this session: running, done or cancelled, with progress for a sweep
        and the summary once ended. `wait_seconds` (at most 60) waits for it to end first."""
        job = jobs.get(run_id)
        job.finished.wait(clamp(wait_seconds, 0, MAX_WAIT_SECONDS))
        return job.answer()

    @server.tool(name="measure", annotations=read_only)
    @guard
    def measure(
        run_id: str,
        probe: str,
        kind: str = "voltage",
        point: int | None = None,
        times: list[float] | None = None,
        gate: dict[str, float] | None = None,
        frequencies: list[float] | None = None,
        scale: str | None = None,
        magnitude: str | None = None,
    ) -> dict[str, Any]:
        """Measure a finished tran or ac run: values at up to 16 `times` and gate statistics (`gate` {t0, t1}), or
        magnitude and phase (deg) at up to 16 `frequencies`. For a sweep, `point` selects the point. `probe` is a
        net, or a current probe entry such as Q1:c with kind=current. ac runs only: `scale` is how values are
        interpolated between frequency points, "log" (in log10 f, default) or "lin" (in f); `magnitude` is "abs"
        (default; V or A) or "db" (20*log10|value|; dBV or dBA). A null magnitude or phase is a frequency outside
        the run's range; in dB, also a magnitude of exactly 0."""
        if scale is not None and scale not in MEASURE_SCALES:
            raise ToolError(f"Unknown scale {scale!r}; use 'log' or 'lin' (the frequency interpolation). "
                            "For dB, use magnitude='db'.")
        if magnitude is not None and magnitude not in MEASURE_MAGNITUDES:
            raise ToolError(f"Unknown magnitude {magnitude!r}; use 'abs' or 'db'.")
        job = jobs.get(run_id)
        if not job.finished.is_set():
            raise ToolError(f"Run {run_id} is still running; wait for it with run_status.")
        if job.summary is None or job.summary.get("status") != "ok":
            raise ToolError(f"Run {run_id} has no result to measure.")
        if job.study_type == "op":
            raise ToolError("op results have no waveform; their values are in the summary.")
        if magnitude == "db" and job.study_type != "ac":
            raise ToolError("magnitude='db' applies only to an ac run.")
        if job.kind == "sweep":
            if point is None:
                raise ToolError(f"Run {run_id} is a sweep; give `point` (0 to {job.summary['sweep']['total'] - 1}).")
            if point not in job.point_runs:
                raise ToolError(f"Point {point} of run {run_id} has no result (it failed or does not exist).")
            server_run = job.point_runs[point]
        else:
            server_run = job.server_run_id
        if not server_run:
            raise ToolError(f"Run {run_id} has no result to measure.")
        given = {"kind": kind, "times": times, "gate": gate, "frequencies": frequencies, "scale": scale}
        body = {"probe": probe, **{key: value for key, value in given.items() if value is not None}}
        try:
            out = link.request("POST", f"/runs/{server_run}/measure", body=body)
        except ApiError as error:
            if error.status == 404 and error.message.startswith(mcp_results.RUN_NOT_FOUND):
                raise ToolError("The result was replaced by a newer run of the study; run it again.") from error
            raise
        out["run_id"] = run_id
        out["unit"] = mcp_results.UNITS.get(kind, "")
        if job.study_type == "ac":
            out["phase_unit"] = "deg"
            if magnitude == "db":
                out["magnitude"] = "db"
                out["unit"] = "dB" + out["unit"]
                for value in out.get("values") or []:
                    value["magnitude"] = to_db(value.get("magnitude"))
        return out

    # --- what the web page shows: the UI action catalogue, the pages' views and actions ---
    opened_at: dict[str, float] = {}  # project -> when a browser tab was last opened for it

    @server.tool(name="ui_actions", annotations=read_only)
    @guard
    def ui_actions_tool() -> dict[str, Any]:
        """The UI action catalogue: each action `ui_action` can carry out in the web page, with its target,
        tile kind, study types, parameter schema and description. Opens no browser."""
        return ui_actions.load()

    @server.tool(name="ui_state", annotations=read_only)
    @guard
    def ui_state(project: str | None = None) -> dict[str, Any]:
        """What each open web page shows: its project, selected study, studies with status, panes and tabs, and
        tiles with their ids, kinds, titles, traces and settings (use the ids with `ui_action`). Without
        `project`, every page is listed whatever it shows. Opens no browser."""
        return link.request("POST", "/ui/state", body={"project": project} if project else {}, timeout=ACTION_TIMEOUT)

    def post_action(body: dict[str, Any], wait: float | None) -> dict[str, Any]:
        return link.request("POST", "/ui/actions", body={**body, **({"wait_for_page": wait} if wait else {})}, timeout=ACTION_TIMEOUT)

    @server.tool(
        name="ui_action",
        description="Carry out an action in the web page(s) showing the project, as the user's own clicks would: "
        "show a study, add a plot tile, switch units, fit, run. Use `ui_state` for tile ids. `study` or `tile` is the "
        "target the action names; `params` are its parameters. Opens a browser tab when no page shows the project. "
        "Never changes the config. Actions:\n" + ui_actions.describe(),
    )
    @guard
    def ui_action(action: str, project: str | None = None, study: str | None = None, tile: str | None = None,
                  params: dict[str, Any] | None = None) -> dict[str, Any]:
        problem = ui_actions.validate(action, study, tile, params)
        if problem:
            raise ToolError(problem)
        path = resolve(project)
        link.ready()
        body = {"project": path, "action": action, "study": study, "tile": tile, "params": params or {}}
        answer = post_action(body, None)
        prefix = ""
        if not answer["pages"]:
            key = answer["project"]
            if any(p.get("project") == key for p in link.request("GET", "/pages")):
                answer = post_action(body, PAGE_WAIT)  # a record that has just appeared
            else:
                recent = key in opened_at and time.monotonic() - opened_at[key] < OPEN_WINDOW
                url = launcher.ui_url(link.url_port(), key)
                try:
                    failure = None if recent or open_browser(url) else launcher.browser_failure(url)
                except launcher.BrowserUnavailable as error:
                    failure = launcher.browser_failure(url, error)
                if failure:
                    return {"project": key, "action": action, "pages": [], "summary": failure}
                if not recent:
                    opened_at[key] = time.monotonic()
                    prefix = "opened a browser; "
                answer = post_action(body, PAGE_WAIT)
                if not answer["pages"]:
                    summary = f"{prefix or 'a browser was opened earlier; '}no page connected within {PAGE_WAIT:g} seconds ({url})"
                    return {"project": key, "action": action, "pages": [], "summary": summary}
        pages = answer["pages"]
        return {"project": answer["project"], "action": action, "pages": pages, "summary": prefix + action_summary(pages)}

    return server


def serve_stdio(root: Path, default_project: str | None) -> None:
    """Serve the MCP protocol on standard input and output until the client disconnects."""
    build_server(root, default_project).run("stdio")


__all__: Sequence[str] = ["ApiError", "ServerLink", "build_server", "serve_stdio"]
