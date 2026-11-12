"""FastAPI app: a thin JSON API over the project operations, plus the static browser UI."""

import atexit
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from kicadspice.web import projects, runs

STATIC_DIR = Path(__file__).parent / "static"


class CreateBody(BaseModel):
    path: str


class SaveBody(BaseModel):
    config: Any
    version: str | None = None
    overwrite: bool = False


class RunBody(BaseModel):
    path: str
    study_id: str


def create_app(root: Path) -> FastAPI:
    """Build the app serving projects under ``root``; every API path is confined to it."""
    root = Path(root)
    # Run working files live in a private scratch directory outside the root, removed on shutdown
    # (atexit covers a process that exits without running the lifespan's shutdown).
    store = runs.RunStore(runs.create_scratch(root))
    atexit.register(store.close)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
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

    @app.put("/api/projects/config")
    def put_config(path: str, body: SaveBody) -> dict[str, str]:
        return projects.save_project_config(root, path, body.config, body.version, body.overwrite)

    @app.get("/api/projects/netlist")
    def get_netlist(path: str) -> dict[str, Any]:
        return projects.netlist_info(root, path)

    @app.post("/api/projects/run")
    def run(body: RunBody) -> dict[str, Any]:
        return projects.run_project_study(root, body.path, body.study_id, store)

    @app.get("/api/runs/{run_id}/waveform")
    def waveform(
        run_id: str,
        probe: str,
        width: int = Query(ge=1, le=10000),
        t0: float | None = None,
        t1: float | None = None,
    ) -> dict[str, Any]:
        run = store.get(run_id)
        start = run.times[0] if t0 is None else t0
        stop = run.times[-1] if t1 is None else t1
        if not start < stop:
            raise projects.BadRequest("The window start t0 must be less than its end t1.")
        return run.waveform(probe, start, stop, width)

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
