"""FastAPI app: a thin JSON API over the project operations, plus the static browser UI."""

import atexit
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from kicadspice.harness import netlistmod_ready, stimulus_functions_json
from kicadspice.kicad import kicad_cli_info
from kicadspice.preview import PreviewError, preview_stimulus
from kicadspice.simulator import compatibility_json
from kicadspice.web import projects, runs

STATIC_DIR = Path(__file__).parent / "static"
KICAD_CLI_TTL = 60.0  # seconds between kicad-cli availability checks


class CreateBody(BaseModel):
    path: str


class SaveBody(BaseModel):
    config: Any
    version: str | None = None
    overwrite: bool = False


class RunBody(BaseModel):
    path: str
    study_id: str


class Gate(BaseModel):
    t0: float
    t1: float


class MeasureBody(BaseModel):
    probe: str
    kind: str = "voltage"
    times: list[float] = []
    gate: Gate | None = None
    options: dict[str, Any] = {}


class TraceRef(BaseModel):
    probe: str
    kind: str = "voltage"


class WaveformsBody(BaseModel):
    traces: list[TraceRef] = Field(min_length=1, max_length=16)
    t0: float | None = None
    t1: float | None = None
    width: int = Field(ge=1, le=10000)


class PreviewBody(BaseModel):
    stimulus: Any
    DC: Any = None
    width: int = Field(default=200, ge=1, le=2000)


MAX_MEASURE_TIMES = 16


def _kind(kind: str) -> None:
    """Reject a probe kind other than 'voltage' or 'current' as a bad request."""
    try:
        runs.check_kind(kind)
    except runs.InvalidKind as error:
        raise projects.BadRequest(str(error)) from error

MEASURE_OPTIONS: frozenset[str] = frozenset()  # none yet; edge timing etc. will add keys here


def create_app(root: Path) -> FastAPI:
    """Build the app serving projects under ``root``; every API path is confined to it."""
    root = Path(root)
    # Run working files live in a private scratch directory outside the root, removed on shutdown
    # (atexit covers a process that exits without running the lifespan's shutdown).
    store = runs.RunStore(runs.create_scratch(root))
    atexit.register(store.close)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # netlistmod builds its grammar on first use (~10 s); do it now so the first preview or
        # save does not wait for it.
        threading.Thread(target=netlistmod_ready, daemon=True).start()
        yield
        store.close()

    app = FastAPI(title="kicadspice", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)
    app.state.runs = store

    @app.exception_handler(projects.ProjectError)
    def _project_error(_: Request, error: projects.ProjectError) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=error.status)

    @app.exception_handler(runs.RunNotFound)
    def _run_not_found(_: Request, error: runs.RunNotFound) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=404)

    # Plain `def` handlers run in FastAPI's thread pool, so ngspice never blocks the event loop.
    @app.get("/api/info")
    def info() -> dict[str, str]:
        # The UI keys its browser-stored layouts by root, since one port can serve different roots over time.
        return {"root": str(root.resolve())}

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
    def put_config(path: str, body: SaveBody) -> dict[str, str]:
        return projects.save_project_config(root, path, body.config, body.version, body.overwrite)

    @app.get("/api/projects/netlist", dependencies=[Depends(netlistmod_ready)])
    def get_netlist(path: str) -> dict[str, Any]:
        return projects.netlist_info(root, path)

    # kicad-cli availability, re-checked at most once a minute so status polling stays cheap.
    cli_cache: dict[str, Any] = {"at": -1e9, "info": None}

    def kicad_cli(fresh: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if fresh or cli_cache["info"] is None or now - cli_cache["at"] > KICAD_CLI_TTL:
            cli_cache.update(at=now, info=kicad_cli_info())
        return cli_cache["info"]

    @app.get("/api/projects/netlist/status")
    def get_netlist_status(path: str) -> dict[str, Any]:
        return projects.netlist_status_info(root, path, kicad_cli())

    @app.post("/api/projects/netlist/export")
    def post_netlist_export(body: CreateBody) -> dict[str, Any]:
        try:
            return projects.export_project_netlist(root, body.path, kicad_cli())
        except projects.Unavailable:
            kicad_cli(fresh=True)
            raise

    @app.post("/api/projects/run", dependencies=[Depends(netlistmod_ready)])
    def run(body: RunBody) -> dict[str, Any]:
        return projects.run_project_study(root, body.path, body.study_id, store)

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
        start = run.times[0] if body.t0 is None else body.t0
        stop = run.times[-1] if body.t1 is None else body.t1
        if not start < stop:
            raise projects.BadRequest("The window start t0 must be less than its end t1.")
        return run.waveforms([(t.probe, t.kind) for t in body.traces], start, stop, body.width)

    @app.post("/api/runs/{run_id}/measure")
    def measure(run_id: str, body: MeasureBody) -> dict[str, Any]:
        run = store.get(run_id)
        _kind(body.kind)
        unknown = sorted(set(body.options) - MEASURE_OPTIONS)
        if unknown:
            raise projects.BadRequest(f"Unsupported measurement option {unknown[0]!r}.")
        if len(body.times) > MAX_MEASURE_TIMES:
            raise projects.BadRequest(f"At most {MAX_MEASURE_TIMES} times can be measured in one request.")
        gate = None
        if body.gate is not None:
            if not body.gate.t0 < body.gate.t1:
                raise projects.BadRequest("The gate start t0 must be less than its end t1.")
            gate = (body.gate.t0, body.gate.t1)
        return run.measure(body.probe, body.times, gate, body.kind)

    @app.get("/api/runs/{run_id}/csv")
    def csv(
        run_id: str,
        probe: list[str] = Query(),
        t0: float | None = None,
        t1: float | None = None,
        kind: list[str] = Query(default=["voltage"]),
    ) -> StreamingResponse:
        run = store.get(run_id)
        for k in kind:
            _kind(k)
        if len(kind) == 1:
            kind = kind * len(probe)
        elif len(kind) != len(probe):
            raise projects.BadRequest(
                f"Give kind once, or once per probe: got {len(kind)} kinds for {len(probe)} probes."
            )
        start = run.times[0] if t0 is None else t0
        stop = run.times[-1] if t1 is None else t1
        if not start < stop:
            raise projects.BadRequest("The window start t0 must be less than its end t1.")
        traces = list(zip(probe, kind))
        name = run.csv_name(traces)  # raises RunNotFound before the response starts
        return StreamingResponse(
            run.csv_rows(traces, t0, t1),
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
            return preview_stimulus(store.scratch, body.stimulus, body.DC, body.width)
        except PreviewError as error:
            return JSONResponse({"error": str(error)}, status_code=422)

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
