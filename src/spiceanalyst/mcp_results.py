"""Result summaries and data files for the MCP server.

Summaries are built from the web server's own responses (never from samples); the bulk data is
fetched from the server's download endpoints and saved under the project's ``_spice/data/``
folder, where ``spiceanalyst run`` writes its output.
"""

import csv
from pathlib import Path
from typing import TYPE_CHECKING, Any

from spiceanalyst.cli import sanitize_probe_name, study_file_stem
from spiceanalyst.currents import label

if TYPE_CHECKING:
    from spiceanalyst.mcp_server import ApiError, ServerLink

UNITS = {"voltage": "V", "current": "A"}
MAX_FAILED_POINTS = 20
REPLACED = "The run's data was replaced by a newer run of the study."
RUN_NOT_FOUND = "No run with id"  # the start of the server's message for a run it no longer holds
SWEEP_NOT_FOUND = "No sweep with id"


PEOPLE_EXPORT_ADVICE = " Export it from KiCad."  # ends the server's reason for a missing netlist; meant for the web UI


def agent_reason(reason: Any) -> Any:
    """The server's reason a netlist can't be read, without the advice meant for people (the hint replaces it)."""
    if isinstance(reason, str) and reason.endswith(PEOPLE_EXPORT_ADVICE):
        return reason[: -len(PEOPLE_EXPORT_ADVICE)]
    return reason


def netlist_hint(status: dict[str, Any], sheet_field: str = "the study's `sheet`") -> str | None:
    """What an agent should do about a ``missing`` or ``stale`` netlist, from a netlist status response; else None.

    A sheet path that doesn't resolve (the response's ``problem``) is reported as such, naming ``sheet_field``
    as what to fix: exporting can't help. kicad-cli counts as unavailable only when the server says so and is
    not still checking it; otherwise ``export_netlist`` reports for itself.
    """
    state = status.get("status")
    if state not in ("missing", "stale"):
        return None
    problem = status.get("problem")
    if isinstance(problem, str) and problem:
        return f"{problem.rstrip('.')}. Fix the sheet path ({sheet_field}); exporting the netlist cannot help until it resolves."
    path = status.get("netlist") or "the project's netlist"
    if state == "missing":
        what, action = f"The netlist {path} has not been exported", "export it"
    else:
        what, action = f"The netlist {path} is older than the schematic", "export it again before relying on it"
    kicad_cli = status.get("kicad_cli")
    if isinstance(kicad_cli, dict) and kicad_cli.get("available") is False and not kicad_cli.get("checking"):
        reason = str(kicad_cli.get("reason") or "kicad-cli was not found").rstrip(".")
        advice = f" Ask the user to export it from KiCad (Export › Netlist › SPICE) and save it as {path}"
        advice += "." if "KICAD_CLI" in reason else ", or to set KICAD_CLI to the kicad-cli executable."
        return f"{what}, and export_netlist cannot export it: kicad-cli is unavailable ({reason}).{advice}"
    return f"{what}: call export_netlist to {action}."


def missing_note(error: "ApiError", prefix: str) -> str:
    """Why a download found nothing: replaced by a newer run, or the server's own reason."""
    if error.message.startswith(prefix):
        return REPLACED
    return f"No data file was written: {error.message}"


def probe_pairs(probes: dict[str, Any]) -> list[tuple[str, str]]:
    """(name, kind) for each probe of a response's ``probes``: voltages first, then currents."""
    return [(name, kind) for kind in ("voltage", "current") for name in probes.get(kind) or {}]


def signal(name: str, kind: str, stats: dict[str, Any] | None = None, magnitude: bool = False) -> dict[str, Any]:
    """One signal's description: its label, kind, unit and, for a waveform, its minimum and maximum."""
    out: dict[str, Any] = {"name": label(name) if kind == "current" else name, "kind": kind, "unit": UNITS[kind]}
    if kind == "current":
        out["entry"] = name
    if magnitude:
        out["quantity"] = "magnitude"
    if stats is not None:
        out["min"], out["max"] = stats["min"], stats["max"]
    return out


def study_info(response: dict[str, Any], study_type: str | None) -> dict[str, Any]:
    return {"id": response.get("id"), "name": response.get("name"), "type": study_type}


def x_axis(response: dict[str, Any], study_type: str) -> dict[str, Any]:
    if study_type == "ac":
        axis = {"quantity": "frequency", "unit": "Hz", "start": response["f0"], "stop": response["f1"], "points": response["points"]}
        axis["variation"] = response.get("variation")
        return axis
    return {"quantity": "time", "unit": "s", "start": response["t0"], "stop": response["t1"], "points": response["points"]}


def summarize_single(response: dict[str, Any], study_type: str | None) -> dict[str, Any]:
    """The summary of one run's response (no data file yet)."""
    summary: dict[str, Any] = {"study": study_info(response, study_type), "status": response.get("status", "ok")}
    if response.get("warning"):
        summary["warning"] = response["warning"]
    if summary["status"] != "ok":
        summary["error"] = response.get("error", "The run failed.")
        return summary
    probes = response.get("probes") or {}
    if study_type == "op":
        values = []
        for name, kind in probe_pairs(probes):
            item = signal(name, kind)
            item["value"] = probes[kind][name]
            values.append(item)
        summary["values"] = values
        return summary
    summary["x"] = x_axis(response, study_type or "tran")
    summary["signals"] = [signal(name, kind, probes[kind][name], study_type == "ac") for name, kind in probe_pairs(probes)]
    return summary


def summarize_sweep(
    head: dict[str, Any], progress: dict[str, Any], study_type: str | None
) -> tuple[dict[str, Any], dict[int, str]]:
    """The summary of an ended sweep, and the server run id of each ok point of a tran/ac sweep."""
    results = progress["results"]
    ok = [entry for entry in results if entry["status"] == "ok"]
    failed = [entry for entry in results if entry["status"] != "ok"]
    columns: dict[str, list[Any]] = {}
    for entry in results:
        for column, value in entry["values"].items():
            seen = columns.setdefault(column, [])
            if value not in seen:
                seen.append(value)
    sweep: dict[str, Any] = {
        "total": progress["total"],
        "done": len(ok),
        "failed": len(failed),
        "columns": columns,
        "failed_points": [
            {"point": entry["point"], "values": entry["values"], "error": entry.get("error")} for entry in failed[:MAX_FAILED_POINTS]
        ],
    }
    if len(failed) > MAX_FAILED_POINTS:
        sweep["failed_points_listed"] = MAX_FAILED_POINTS
    summary: dict[str, Any] = {"study": study_info(head, study_type), "status": progress.get("status", "ok"), "sweep": sweep}
    if head.get("warning"):
        summary["warning"] = head["warning"]
    if progress.get("error"):
        summary["error"] = progress["error"]
    point_runs = {entry["point"]: entry["run_id"] for entry in ok if "run_id" in entry}
    # Signal ranges over the points that succeeded.
    ranges: dict[tuple[str, str], list[float]] = {}
    order: list[tuple[str, str]] = []
    for entry in ok:
        probes = entry.get("probes") or {}
        for name, kind in probe_pairs(probes):
            stats = probes[kind][name]
            low, high = (stats, stats) if study_type == "op" else (stats["min"], stats["max"])
            if (name, kind) not in ranges:
                ranges[(name, kind)] = [low, high]
                order.append((name, kind))
            else:
                current = ranges[(name, kind)]
                current[0], current[1] = min(current[0], low), max(current[1], high)
    summary["signals"] = [
        signal(name, kind, {"min": ranges[(name, kind)][0], "max": ranges[(name, kind)][1]}, study_type == "ac") for name, kind in order
    ]
    if study_type in ("tran", "ac") and ok:
        axes = [x_axis(entry, study_type) for entry in ok]
        axis = dict(axes[0])
        axis["start"], axis["stop"] = min(a["start"] for a in axes), max(a["stop"] for a in axes)
        axis["points"] = max(a["points"] for a in axes)
        summary["x"] = axis
    return summary, point_runs


# --- data files -----------------------------------------------------------------------------------


def data_dir(root: Path, project: str) -> Path:
    """``<project folder>/_spice/data`` (canonical, inside ``root``), where ``spiceanalyst run`` writes by default."""
    from spiceanalyst.mcp_server import ApiError

    folder = (root / project).resolve().parent
    if not folder.is_relative_to(root.resolve()):
        raise ApiError(400, f"The project path {project!r} is outside the root.")
    data = folder / "_spice" / "data"
    if not data.resolve().is_relative_to(root.resolve()):  # a linked _spice or data folder
        raise ApiError(400, f"{data.relative_to(root.resolve()).as_posix()} resolves outside the project root.")
    return data


def csv_columns(path: Path) -> list[str]:
    with open(path, encoding="utf-8", newline="") as handle:
        return next(csv.reader(handle), [])


def write_run_csv(link: "ServerLink", root: Path, project: str, run_id: str, study: dict[str, Any], probes: dict[str, Any]) -> dict[str, Any]:
    """Save one tran/ac run's samples as ``<stem>_<id>.csv`` (every probe); the summary fields to add."""
    from spiceanalyst.mcp_server import ApiError

    pairs = probe_pairs(probes)
    if not pairs:
        return {}
    query = [("probe", name) for name, _ in pairs] + [("kind", kind) for _, kind in pairs]
    stem = study_file_stem({"id": study["id"], "name": study["name"] or study["id"], "type": study["type"]})
    name = f"{stem}_{sanitize_probe_name(study['id'])}.csv"  # the id keeps two studies of one name apart
    try:
        path = link.download(f"/runs/{run_id}/csv", query, data_dir(root, project), name)
    except ApiError as error:
        if error.status == 404:
            return {"data_file": None, "data_note": missing_note(error, RUN_NOT_FOUND)}
        raise
    return {"data_file": {"path": str(path), "format": "csv", "columns": csv_columns(path)}}


def write_sweep_files(link: "ServerLink", root: Path, project: str, sweep_id: str, study_type: str | None) -> dict[str, Any]:
    """Save an ended sweep's Parquet and sidecar (and CSV for an ``op`` sweep) under the server's names."""
    from spiceanalyst.mcp_server import ApiError

    kinds = [("parquet", "parquet"), ("sidecar", "json")] + ([("csv", "csv")] if study_type == "op" else [])
    files = []
    note = None
    for kind, fmt in kinds:
        try:
            path = link.download(f"/sweeps/{sweep_id}/files/{kind}", None, data_dir(root, project))
        except ApiError as error:
            if error.status == 404:
                note = note or missing_note(error, SWEEP_NOT_FOUND)
                continue
            raise
        files.append({"path": str(path), "format": fmt})
    out: dict[str, Any] = {"data_files": files}
    if note and not files:
        out["data_note"] = note
    return out
