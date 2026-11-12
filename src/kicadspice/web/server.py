"""FastAPI app: a thin JSON API over the project operations, plus the static browser UI."""

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from kicadspice.web import projects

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
    app = FastAPI(title="kicadspice", docs_url="/api/docs", openapi_url="/api/openapi.json")

    @app.exception_handler(projects.ProjectError)
    def _project_error(_: Request, error: projects.ProjectError) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=error.status)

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
        return projects.run_project_study(root, body.path, body.study_id)

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app
