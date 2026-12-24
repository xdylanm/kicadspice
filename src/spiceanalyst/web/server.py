"""FastAPI app: a thin JSON API over the project operations, plus the static browser UI."""

import asyncio
import atexit
import contextlib
import logging
import hmac
import json
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from spiceanalyst import ui_actions
from spiceanalyst.harness import netlistmod_ready, stimulus_functions_json
from spiceanalyst.kicad import kicad_cli_info
from spiceanalyst.preview import PreviewError, preview_stimulus
from spiceanalyst.simulator import compatibility_json
from spiceanalyst.web import events, projects, runs
from spiceanalyst.web.cli_status import KicadCliMonitor

STATIC_DIR = Path(__file__).parent / "static"
KICAD_CLI_TTL = 60.0  # seconds between kicad-cli availability checks
KICAD_CLI_GRACE = 1.0  # how long a status request waits for a check while nothing is known yet
# A sweep's data files, as `spiceanalyst run --sweep` writes them, and their media types.
SWEEP_FILES = {"parquet": "application/vnd.apache.parquet", "sidecar": "application/json", "csv": "text/csv"}


# The only Host names the server answers (any port): its own loopback names. A request naming another
# host, as a page on a rebound domain does (DNS rebinding), is refused. Read per request, so tests can
# add the test client's host.
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _host_name(host: str) -> str:
    """The host part of a Host header value, lower-cased, without the port; an IPv6 literal keeps its brackets."""
    host = host.strip().lower()
    if host.startswith("["):
        return host[: host.find("]") + 1] if "]" in host else host
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


class LocalOnlyMiddleware:
    """Refuse requests that a page on another site could make through the user's browser.

    Every request must name a loopback host (``ALLOWED_HOSTS``); a request that can change state and
    carries an ``Origin`` must come from the server's own origin, ``http://`` + its Host. Clients that
    send no ``Origin`` (the launcher, ``spiceanalyst mcp``, curl) are not refused for it.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http":
            headers = {key.decode("latin-1").lower(): value.decode("latin-1") for key, value in scope["headers"]}
            host = headers.get("host", "")
            problem = None
            if _host_name(host) not in ALLOWED_HOSTS:
                problem = (
                    f"This spiceanalyst server only answers requests for 127.0.0.1, localhost or [::1], "
                    f"not {host or 'a request without a Host header'!r}."
                )
            elif scope["method"] not in SAFE_METHODS:
                origin = headers.get("origin")
                if origin is not None and origin.strip().lower() != f"http://{host.strip().lower()}":
                    problem = f"Requests from {origin!r} may not change anything on this spiceanalyst server."
            if problem is not None:
                await JSONResponse({"error": problem}, status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


class NoCacheStaticFiles(StaticFiles):
    """Static files that the browser revalidates on every load.

    Without a Cache-Control header browsers cache the UI's modules heuristically, so after an
    upgrade or edit a page can keep running stale JavaScript and CSS, even across reloads. With
    ``no-cache`` the browser still keeps its copy but checks the ETag first (a 304 when unchanged).
    """

    async def get_response(self, path: str, scope: Any) -> Any:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


class CreateBody(BaseModel):
    path: str


class ExportBody(BaseModel):
    path: str
    sheet: str | None = None


class SaveBody(BaseModel):
    config: Any
    version: str | None = None
    overwrite: bool = False


class RunBody(BaseModel):
    path: str
    study_id: str
    force: bool = False  # run a sweep of more than the point limit
    nominal: bool = False  # run a swept study once at its parameters


class PageBody(BaseModel):
    project: str | None = None
    version: str | None = None
    unsaved: bool = False


WATCH_SECONDS = 1.0  # between checks of the shown configs for outside edits
PING_SECONDS = 15.0  # between comment lines on an idle event stream
STREAM_POLL = 0.5  # how often a stream looks for shutdown and disconnects


def _page_header(value: str | None) -> str | None:
    """The page named by ``X-Spiceanalyst-Page``, or None when absent or malformed."""
    return value if events.valid_page_id(value) else None


class Gate(BaseModel):
    t0: float
    t1: float


class MeasureBody(BaseModel):
    probe: str
    kind: str = "voltage"
    times: list[float] | None = None  # tran runs
    gate: Gate | None = None  # tran runs
    options: dict[str, Any] | None = None  # tran runs
    frequencies: list[float] | None = None  # ac runs
    scale: str | None = None  # ac runs: "log" (default) or "lin"


class TraceRef(BaseModel):
    probe: str
    kind: str = "voltage"


class WaveformsBody(BaseModel):
    traces: list[TraceRef] = Field(min_length=1, max_length=16)
    t0: float | None = None  # tran runs
    t1: float | None = None
    f0: float | None = None  # ac runs
    f1: float | None = None
    scale: str | None = None  # ac runs: "log" (default) or "lin"
    width: int = Field(ge=1, le=10000)


class CurvesBody(BaseModel):
    probe: str
    kind: str = "voltage"
    points: list[int] = Field(min_length=1)
    width: int = Field(ge=1, le=10000)
    t0: float | None = None  # tran sweeps
    t1: float | None = None
    f0: float | None = None  # ac sweeps
    f1: float | None = None
    scale: str | None = None  # ac sweeps: "log" (default) or "lin"


class UiActionBody(BaseModel):
    project: str
    action: str
    study: str | None = None
    tile: str | None = None
    params: Any = None  # checked by ui_actions.validate (an object)
    wait_for_page: float | None = None


class UiStateBody(BaseModel):
    project: str | None = None


MAX_REPLY_BYTES = 262144
REPLY_STATUSES = ("applied", "not_found", "refused", "error")


class PreviewBody(BaseModel):
    stimulus: Any
    DC: Any = None
    width: int = Field(default=200, ge=1, le=2000)
    params: dict[str, str] | None = None


MAX_MEASURE_TIMES = 16


def _kind(kind: str) -> None:
    """Reject a probe kind other than 'voltage' or 'current' as a bad request."""
    try:
        runs.check_kind(kind)
    except runs.InvalidKind as error:
        raise projects.BadRequest(str(error)) from error

MEASURE_OPTIONS: frozenset[str] = frozenset()  # none yet; edge timing etc. will add keys here


def _only(run: runs.Run | runs.AcRun, given: dict[str, Any]) -> None:
    """Reject parameters of the other run type: time fields on an AC run, frequency fields on a tran run."""
    foreign = ("t0", "t1", "times", "gate", "options") if run.type == "ac" else ("f0", "f1", "frequencies", "scale")
    for name in foreign:
        if given.get(name) is not None:
            raise projects.BadRequest(f"{name!r} does not apply to a {run.type} run.")


def _log_scale(scale: str | None) -> bool:
    if scale in (None, "log"):
        return True
    if scale == "lin":
        return False
    raise projects.BadRequest(f"Unknown scale {scale!r}; use 'log' or 'lin'.")


def _ac_window(run: runs.AcRun, f0: float | None, f1: float | None, log: bool) -> tuple[float, float]:
    start = run.frequency[0] if f0 is None else f0
    stop = run.frequency[-1] if f1 is None else f1
    if not start < stop:
        raise projects.BadRequest("The window start f0 must be less than its end f1.")
    if log and start <= 0:
        raise projects.BadRequest("A logarithmic window must start above 0 Hz; use scale 'lin'.")
    return start, stop


def create_app(root: Path, stop_token: str | None = None) -> FastAPI:
    """Build the app serving projects under ``root``; every API path is confined to it.

    ``stop_token`` enables ``POST /api/shutdown`` for a request carrying it; without one the
    endpoint always refuses. ``serve`` puts its uvicorn server in ``app.state.server``.
    """
    root = Path(root)
    # Run working files live in a private scratch directory outside the root, removed on shutdown
    # (atexit covers a process that exits without running the lifespan's shutdown).
    store = runs.RunStore(runs.create_scratch(root))
    atexit.register(store.close)

    hub = events.EventHub(lambda project: projects.config_version(root, project))

    # kicad-cli availability, checked in the background so status polling stays cheap (see cli_status).
    cli_monitor = KicadCliMonitor(kicad_cli_info, ttl=KICAD_CLI_TTL, grace=KICAD_CLI_GRACE)

    async def watch() -> None:
        while True:
            await asyncio.sleep(WATCH_SECONDS)
            try:
                await asyncio.to_thread(hub.check)
            except Exception:  # one failed tick must not end change detection
                logging.getLogger(__name__).exception("Checking configs for outside changes failed")

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # netlistmod builds its grammar on first use (~10 s); do it now so the first preview or
        # save does not wait for it.
        threading.Thread(target=netlistmod_ready, daemon=True).start()
        # A KiCad AppImage can take many seconds to answer its first `kicad-cli version`.
        cli_monitor.start()
        hub.loop = asyncio.get_running_loop()
        watcher = asyncio.create_task(watch())
        try:
            yield
        finally:
            watcher.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await watcher
            hub.close()
            store.close()

    app = FastAPI(title="spiceanalyst", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)
    app.state.runs = store
    app.state.kicad_cli = cli_monitor
    app.add_middleware(LocalOnlyMiddleware)
    app.state.events = hub

    def stopping() -> bool:
        server = getattr(app.state, "server", None)
        return hub.closed or (server is not None and server.should_exit)

    hub.stopping = stopping

    @app.exception_handler(projects.ProjectError)
    def _project_error(_: Request, error: projects.ProjectError) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=error.status)

    @app.exception_handler(runs.InvalidRequest)
    def _invalid_request(_: Request, error: runs.InvalidRequest) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=400)

    @app.exception_handler(runs.RunNotFound)
    def _run_not_found(_: Request, error: runs.RunNotFound) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=404)

    # Plain `def` handlers run in FastAPI's thread pool, so ngspice never blocks the event loop.
    @app.get("/api/info")
    def info() -> dict[str, str]:
        # The UI keys its browser-stored layouts by root, since one port can serve different roots over time.
        return {"root": str(root.resolve())}

    @app.post("/api/shutdown")
    def shutdown(request: Request) -> Any:
        given = request.headers.get("x-spiceanalyst-token", "")
        if not stop_token or not hmac.compare_digest(given.encode(), stop_token.encode()):
            return JSONResponse({"error": "A valid stop token is required."}, status_code=403)
        server = getattr(app.state, "server", None)
        if server is None:
            return JSONResponse({"error": "This app is not running under `spiceanalyst serve`."}, status_code=409)
        server.should_exit = True
        return {"status": "stopping"}

    @app.get("/api/projects")
    def list_projects() -> list[dict[str, Any]]:
        return projects.list_projects(root)

    @app.post("/api/projects", status_code=201)
    def create_project(body: CreateBody) -> dict[str, Any]:
        return projects.create_config(root, body.path)

    @app.get("/api/projects/config")
    def get_config(path: str) -> dict[str, Any]:
        return projects.load_project_config(root, path)

    @app.put("/api/projects/config", dependencies=[Depends(netlistmod_ready)])
    def put_config(
        path: str, body: SaveBody, page: str | None = Header(default=None, alias="X-Spiceanalyst-Page")
    ) -> dict[str, Any]:
        with hub.saving():
            saved = projects.save_project_config(root, path, body.config, body.version, body.overwrite)
            unsaved = hub.notify_config(projects.project_key(root, path), saved["version"], _page_header(page))
        return {**saved, "unsaved_pages": unsaved}

    @app.get("/api/projects/netlist", dependencies=[Depends(netlistmod_ready)])
    def get_netlist(path: str, sheet: str | None = None) -> dict[str, Any]:
        return projects.netlist_info(root, path, sheet)

    @app.get("/api/projects/netlist/status")
    def get_netlist_status(path: str, sheet: str | None = None) -> dict[str, Any]:
        return projects.netlist_status_info(root, path, cli_monitor.status(), sheet)

    @app.get("/api/projects/sheets")
    def get_sheets(path: str) -> list[dict[str, Any]]:
        return projects.project_sheets(root, path)

    @app.post("/api/projects/netlist/export")
    def post_netlist_export(body: ExportBody) -> dict[str, Any]:
        # The export goes ahead whatever the last check said ("checking" included); it has its own timeout.
        # Its returned status is discarded (built again below with the outcome recorded), so don't
        # ask the monitor here: that could wait for a check that has just started.
        try:
            projects.export_project_netlist(root, body.path, {}, body.sheet)
        except projects.Unavailable as error:
            cli_monitor.record_unavailable(str(error))
            raise
        # With nothing known yet this starts a check (waiting at most the grace after it started), so a
        # fast kicad-cli's version is in the response; a slow one is recorded as available without it.
        cli_monitor.status()
        cli_monitor.record_available()
        return projects.netlist_status_info(root, body.path, cli_monitor.status(), body.sheet)

    @app.post("/api/projects/run", dependencies=[Depends(netlistmod_ready)])
    def run(body: RunBody, page: str | None = Header(default=None, alias="X-Spiceanalyst-Page")) -> dict[str, Any]:
        response = projects.run_project_study(root, body.path, body.study_id, store, body.force, body.nominal)
        key = (projects.project_key(root, body.path), body.study_id)
        run_id = store.result_id(key)
        sweep = response.get("sweep")
        ident = response.get("run_id") or (sweep.get("sweep_id") if isinstance(sweep, dict) else None)
        # Sent only for a result that was kept: not when a newer run of the study replaced it already.
        if run_id is not None and ident in (None, run_id):
            hub.publish_result(key[0], key[1], run_id, _page_header(page))
        return response

    @app.get("/api/projects/results")
    def results(path: str) -> dict[str, Any]:
        return projects.project_results(root, path, store)

    @app.get("/api/events")
    async def event_stream(request: Request, page: str = "") -> StreamingResponse:
        if not events.valid_page_id(page):
            raise projects.BadRequest("A page id of 8 to 64 letters, digits, '-' or '_' is required (page=...).")

        async def frames() -> AsyncIterator[str]:
            queue: asyncio.Queue[str | None] = asyncio.Queue()
            queued = hub.attach(page, queue)
            try:
                yield "retry: 2000\n\n" + events.frame("hello", {"page_id": page}) + "".join(queued)
                quiet = 0.0
                while not stopping():
                    try:
                        item = await asyncio.wait_for(queue.get(), STREAM_POLL)
                    except asyncio.TimeoutError:
                        if await request.is_disconnected():
                            return
                        quiet += STREAM_POLL
                        if quiet >= PING_SECONDS:
                            quiet = 0.0
                            yield ": ping\n\n"
                        continue
                    if item is events.CLOSED:
                        if hub.closed or stopping():
                            yield events.frame("stopped", {})
                        return
                    quiet = 0.0
                    yield item
                yield events.frame("stopped", {})  # the server is stopping: the page need not reconnect
            finally:
                hub.detach(page, queue)

        return StreamingResponse(
            frames(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )

    def _page_id(page_id: str) -> str:
        if not events.valid_page_id(page_id):
            raise projects.BadRequest("A page id of 8 to 64 letters, digits, '-' or '_' is required.")
        return page_id

    @app.put("/api/pages/{page_id}")
    def put_page(page_id: str, body: PageBody) -> dict[str, str]:
        project = projects.project_key(root, body.project) if body.project else None
        hub.report(_page_id(page_id), project, body.version, body.unsaved)
        return {"status": "ok"}

    @app.delete("/api/pages/{page_id}")
    @app.post("/api/pages/{page_id}/close")
    def close_page(page_id: str) -> dict[str, str]:
        hub.forget(_page_id(page_id))
        return {"status": "ok"}

    @app.post("/api/ui/actions")
    def ui_action(body: UiActionBody) -> dict[str, Any]:
        problem = ui_actions.validate(body.action, body.study, body.tile, body.params)
        if problem:
            raise projects.BadRequest(problem)
        entry = ui_actions.find(body.action) or {}
        project = projects.project_key(root, body.project)
        wait = body.wait_for_page
        if wait is not None and not 0 <= wait <= events.WAIT_FOR_PAGE_MAX:
            raise projects.BadRequest(f"wait_for_page must be between 0 and {events.WAIT_FOR_PAGE_MAX:g} seconds.")
        action = {"action": body.action, "study": body.study or None, "tile": body.tile or None,
                  "params": {} if body.params is None else body.params}
        return hub.send_action(project, action, entry["delivery"], wait)

    @app.post("/api/ui/state")
    def ui_state(body: UiStateBody) -> dict[str, Any]:
        project = projects.project_key(root, body.project) if body.project else None
        return hub.request_state(project)

    @app.post("/api/ui/replies/{request_id}")
    async def ui_reply(request_id: str, request: Request,
                       page: str | None = Header(default=None, alias="X-Spiceanalyst-Page")) -> dict[str, str]:
        raw = await request.body()
        page_id = _page_header(page)
        try:
            body = json.loads(raw) if len(raw) <= MAX_REPLY_BYTES else None
        except ValueError:
            body = None
        if page_id is None or not isinstance(body, dict) or not isinstance(body.get("status"), str):
            raise projects.BadRequest("A reply needs the X-Spiceanalyst-Page header and a JSON body with a status.")
        if body["status"] not in REPLY_STATUSES:
            raise projects.BadRequest(f"A reply's status must be one of {', '.join(REPLY_STATUSES)}.")
        if not hub.reply(request_id, page_id, body):
            raise HTTPException(status_code=404, detail="No such request for this page.")
        return {"status": "ok"}

    @app.get("/api/pages")
    def list_pages() -> list[dict[str, Any]]:
        return hub.pages()

    @app.get("/api/sweeps/{sweep_id}")
    def sweep_progress(sweep_id: str, since: int = Query(default=0, ge=0)) -> dict[str, Any]:
        return store.progress(sweep_id, since)

    @app.post("/api/sweeps/{sweep_id}/cancel")
    def sweep_cancel(sweep_id: str) -> dict[str, Any]:
        return store.cancel(sweep_id)

    @app.get("/api/sweeps/{sweep_id}/files/{kind}")
    def sweep_file(sweep_id: str, kind: str) -> FileResponse:
        if kind not in SWEEP_FILES:
            raise projects.BadRequest(f"Unknown sweep file {kind!r}; use 'parquet', 'sidecar' or 'csv'.")
        path = store.sweep_file(sweep_id, kind)
        return FileResponse(path, media_type=SWEEP_FILES[kind], filename=path.name)

    @app.post("/api/sweeps/{sweep_id}/curves")
    def curves(sweep_id: str, body: CurvesBody) -> dict[str, Any]:
        _kind(body.kind)
        if len(body.points) > runs.MAX_CURVES:
            raise projects.BadRequest(f"Name at most {runs.MAX_CURVES} points; got {len(body.points)}.")
        study_type = store.sweep(sweep_id).study["type"]
        if study_type == "ac":
            for name in ("t0", "t1"):
                if getattr(body, name) is not None:
                    raise projects.BadRequest(f"{name!r} does not apply to an ac sweep.")
            return store.curves(sweep_id, body.probe, body.kind, body.points, body.width, body.f0, body.f1, _log_scale(body.scale))
        for name in ("f0", "f1", "scale"):
            if getattr(body, name) is not None:
                raise projects.BadRequest(f"{name!r} does not apply to a {study_type} sweep.")
        return store.curves(sweep_id, body.probe, body.kind, body.points, body.width, body.t0, body.t1)

    @app.get("/api/sweeps/{sweep_id}/curves/csv")
    def curves_csv(
        sweep_id: str,
        probe: str,
        point: list[int] = Query(),
        kind: str = "voltage",
        column: list[str] = Query(default=[]),
        f0: float | None = None,
        f1: float | None = None,
    ) -> StreamingResponse:
        _kind(kind)
        if len(point) > runs.MAX_CURVES:
            raise projects.BadRequest(f"Name at most {runs.MAX_CURVES} points; got {len(point)}.")
        name, rows = store.curves_csv(sweep_id, probe, kind, point, column, f0, f1)
        return StreamingResponse(rows, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/runs/{run_id}/waveform")
    def waveform(
        run_id: str,
        probe: str,
        width: int = Query(ge=1, le=10000),
        t0: float | None = None,
        t1: float | None = None,
        kind: str = "voltage",
    ) -> dict[str, Any]:
        run = store.get(run_id)
        if isinstance(run, runs.AcRun):
            raise projects.BadRequest(f"Run {run_id} is an AC run; use POST /api/runs/{run_id}/waveforms.")
        _kind(kind)
        start = run.times[0] if t0 is None else t0
        stop = run.times[-1] if t1 is None else t1
        if not start < stop:
            raise projects.BadRequest("The window start t0 must be less than its end t1.")
        return run.waveform(probe, start, stop, width, kind)

    @app.post("/api/runs/{run_id}/waveforms")
    def waveforms(run_id: str, body: WaveformsBody) -> dict[str, Any]:
        run = store.get(run_id)
        for trace in body.traces:
            _kind(trace.kind)
        _only(run, body.model_dump())
        if isinstance(run, runs.AcRun):
            log = _log_scale(body.scale)
            f0, f1 = _ac_window(run, body.f0, body.f1, log)
            return run.waveforms([(t.probe, t.kind) for t in body.traces], f0, f1, body.width, log)
        start = run.times[0] if body.t0 is None else body.t0
        stop = run.times[-1] if body.t1 is None else body.t1
        if not start < stop:
            raise projects.BadRequest("The window start t0 must be less than its end t1.")
        return run.waveforms([(t.probe, t.kind) for t in body.traces], start, stop, body.width)

    @app.post("/api/runs/{run_id}/measure")
    def measure(run_id: str, body: MeasureBody) -> dict[str, Any]:
        run = store.get(run_id)
        _kind(body.kind)
        _only(run, body.model_dump())
        if isinstance(run, runs.AcRun):
            frequencies = body.frequencies or []
            if len(frequencies) > MAX_MEASURE_TIMES:
                raise projects.BadRequest(f"At most {MAX_MEASURE_TIMES} frequencies can be measured in one request.")
            return run.measure(body.probe, frequencies, _log_scale(body.scale), body.kind)
        times = body.times or []
        unknown = sorted(set(body.options or {}) - MEASURE_OPTIONS)
        if unknown:
            raise projects.BadRequest(f"Unsupported measurement option {unknown[0]!r}.")
        if len(times) > MAX_MEASURE_TIMES:
            raise projects.BadRequest(f"At most {MAX_MEASURE_TIMES} times can be measured in one request.")
        gate = None
        if body.gate is not None:
            if not body.gate.t0 < body.gate.t1:
                raise projects.BadRequest("The gate start t0 must be less than its end t1.")
            gate = (body.gate.t0, body.gate.t1)
        return run.measure(body.probe, times, gate, body.kind)

    @app.get("/api/runs/{run_id}/csv")
    def csv(
        run_id: str,
        probe: list[str] = Query(),
        t0: float | None = None,
        t1: float | None = None,
        kind: list[str] = Query(default=["voltage"]),
        f0: float | None = None,
        f1: float | None = None,
    ) -> StreamingResponse:
        run = store.get(run_id)
        _only(run, {"t0": t0, "t1": t1, "f0": f0, "f1": f1})
        for k in kind:
            _kind(k)
        if len(kind) == 1:
            kind = kind * len(probe)
        elif len(kind) != len(probe):
            raise projects.BadRequest(
                f"Give kind once, or once per probe: got {len(kind)} kinds for {len(probe)} probes."
            )
        traces = list(zip(probe, kind))
        if isinstance(run, runs.AcRun):
            _ac_window(run, f0, f1, log=False)
            lower, upper = f0, f1
        else:
            start = run.times[0] if t0 is None else t0
            stop = run.times[-1] if t1 is None else t1
            if not start < stop:
                raise projects.BadRequest("The window start t0 must be less than its end t1.")
            lower, upper = t0, t1
        name = run.csv_name(traces)  # raises RunNotFound before the response starts
        return StreamingResponse(
            run.csv_rows(traces, lower, upper),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    @app.get("/api/simulator")
    def simulator_choices() -> dict[str, Any]:
        return {"compatibility": compatibility_json()}

    @app.get("/api/stimulus/functions")
    def stimulus_functions() -> list[dict[str, Any]]:
        return stimulus_functions_json()

    @app.post("/api/stimulus/preview", dependencies=[Depends(netlistmod_ready)])
    def stimulus_preview(body: PreviewBody) -> Any:
        try:
            return preview_stimulus(store.scratch, body.stimulus, body.DC, body.width, body.params)
        except PreviewError as error:
            return JSONResponse({"error": str(error)}, status_code=422)

    app.mount("/", NoCacheStaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
