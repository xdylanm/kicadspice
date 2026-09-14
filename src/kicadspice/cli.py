"""Command-line interface for kicadspice."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from kicadspice import __version__
from spicelib import SimRunner, SpiceEditor
from spicelib.editor.editor_errors import ComponentNotFoundError
from spicelib.raw.raw_classes import SpiceReadException
from spicelib.raw.raw_read import RawRead
from spicelib.simulators.ngspice_simulator import NGspiceSimulator


class ConfigError(Exception):
    """A problem with the study configuration itself, found before any study runs."""


def run_operating_point(
    netlist_path: Path, node_names: list[str], parameters: list[dict[str, str]] | None = None
) -> dict[str, float]:
    """Run an operating-point analysis and return the voltage at each of node_names."""
    netlist = netlist_path.read_text()

    with TemporaryDirectory() as output_directory:
        temporary_netlist = Path(output_directory) / netlist_path.name
        temporary_netlist.write_text(netlist)
        editor = SpiceEditor(temporary_netlist)
        for parameter in parameters or []:
            editor.set_component_value(parameter["ref"], parameter["value"])
        editor.add_instruction(".op")
        runner = SimRunner(
            simulator=NGspiceSimulator,
            output_folder=output_directory,
            verbose=False,
        )
        task = runner.run(editor, exe_log=True)
        runner.wait_completion()

        if task is None:
            raise RuntimeError("ngspice did not start the operating-point analysis.")
        if task.retcode != 0:
            message = "ngspice could not complete the operating-point analysis."
            if task.exception_text:
                message += f"\n{task.exception_text}"
            elif task.log_file is not None and Path(task.log_file).is_file():
                log_text = Path(task.log_file).read_text(errors="ignore").strip()
                if log_text:
                    message += f"\nSimulator output:\n{log_text}"
            raise RuntimeError(message)
        if task.raw_file is None:
            raise RuntimeError("ngspice did not produce an operating-point raw file.")

        raw = RawRead(task.raw_file, traces_to_read="*", dialect="ngspice", verbose=False)
        voltages: dict[str, float] = {}
        for node_name in node_names:
            trace_name = f"V({node_name})"
            try:
                voltages[node_name] = float(raw.get_wave(trace_name)[0])
            except (IndexError, KeyError):
                raise LookupError(f"Node {node_name!r} is not present in the operating-point results.") from None
        return voltages


def run_transient(
    netlist_path: Path,
    node_names: list[str],
    analysis: dict[str, Any],
    parameters: list[dict[str, str]] | None = None,
) -> dict[str, list[tuple[float, float]]]:
    """Run a transient analysis and return each node's full time/voltage waveform."""
    netlist = netlist_path.read_text()

    with TemporaryDirectory() as output_directory:
        temporary_netlist = Path(output_directory) / netlist_path.name
        temporary_netlist.write_text(netlist)
        editor = SpiceEditor(temporary_netlist)
        for parameter in parameters or []:
            editor.set_component_value(parameter["ref"], parameter["value"])
        instruction = f".tran {analysis['tstep']} {analysis['tstop']}"
        if analysis.get("tstart") is not None:
            instruction += f" {analysis['tstart']}"
        if analysis.get("uic"):
            instruction += " uic"
        editor.add_instruction(instruction)
        runner = SimRunner(
            simulator=NGspiceSimulator,
            output_folder=output_directory,
            verbose=False,
        )
        task = runner.run(editor, exe_log=True)
        runner.wait_completion()

        if task is None:
            raise RuntimeError("ngspice did not start the transient analysis.")
        if task.retcode != 0:
            message = "ngspice could not complete the transient analysis."
            if task.exception_text:
                message += f"\n{task.exception_text}"
            elif task.log_file is not None and Path(task.log_file).is_file():
                log_text = Path(task.log_file).read_text(errors="ignore").strip()
                if log_text:
                    message += f"\nSimulator output:\n{log_text}"
            raise RuntimeError(message)
        if task.raw_file is None:
            raise RuntimeError("ngspice did not produce a transient raw file.")

        raw = RawRead(task.raw_file, traces_to_read="*", dialect="ngspice", verbose=False)
        times = [float(t) for t in raw.get_wave("time")]
        waveforms: dict[str, list[tuple[float, float]]] = {}
        for node_name in node_names:
            trace_name = f"V({node_name})"
            try:
                values = raw.get_wave(trace_name)
            except (IndexError, KeyError):
                raise LookupError(f"Node {node_name!r} is not present in the transient results.") from None
            waveforms[node_name] = list(zip(times, (float(v) for v in values)))
        return waveforms


_UNSAFE_PROBE_CHARS = re.compile(r"[^A-Za-z0-9._-]")


def sanitize_probe_name(name: str) -> str:
    """Replace every character outside [A-Za-z0-9._-] with '_' for use in a filename."""
    return _UNSAFE_PROBE_CHARS.sub("_", name)


def load_config(config_path: Path) -> dict[str, Any]:
    """Read and parse a study configuration file, raising ConfigError on failure."""
    try:
        text = config_path.read_text()
    except OSError as error:
        raise ConfigError(f"Cannot read config file {config_path}: {error}") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise ConfigError(f"Cannot parse config file {config_path} as JSON: {error}") from error
    if not isinstance(data, dict):
        raise ConfigError(f"Config file {config_path} must contain a JSON object.")
    return data


REQUIRED_STUDY_FIELDS = ("id", "name", "type", "probes")
SUPPORTED_STUDY_TYPES = {"op", "tran"}
REQUIRED_TRAN_ANALYSIS_FIELDS = ("tstep", "tstop")


def validate_config(data: dict[str, Any]) -> None:
    """Validate the structure of a parsed study configuration, raising ConfigError on failure."""
    if "project" not in data:
        raise ConfigError("Config is missing the required 'project' field.")
    studies = data.get("studies")
    if not isinstance(studies, list) or not studies:
        raise ConfigError("Config is missing a non-empty 'studies' list.")

    seen_ids: set[str] = set()
    for index, study in enumerate(studies):
        if not isinstance(study, dict):
            raise ConfigError(f"Study at index {index} must be a JSON object.")
        for field in REQUIRED_STUDY_FIELDS:
            if field not in study:
                raise ConfigError(f"Study at index {index} is missing the required '{field}' field.")
        study_id = study["id"]
        if study_id in seen_ids:
            raise ConfigError(f"Duplicate study id {study_id!r}.")
        seen_ids.add(study_id)
        if study["type"] not in SUPPORTED_STUDY_TYPES:
            raise ConfigError(
                f"Study {study_id!r} has unsupported type {study['type']!r}; only 'op' and 'tran' are supported."
            )
        if study["type"] == "tran":
            analysis = study.get("analysis")
            if not isinstance(analysis, dict):
                raise ConfigError(f"Study {study_id!r} is missing the required 'analysis' object for a 'tran' study.")
            for analysis_field in REQUIRED_TRAN_ANALYSIS_FIELDS:
                if analysis_field not in analysis:
                    raise ConfigError(
                        f"Study {study_id!r} is missing the required 'analysis.{analysis_field}' field."
                    )
        if "parameters" in study:
            parameters = study["parameters"]
            if not isinstance(parameters, list):
                raise ConfigError(f"Study {study_id!r} has a 'parameters' field that must be a list.")
            for param_index, parameter in enumerate(parameters):
                if not isinstance(parameter, dict):
                    raise ConfigError(
                        f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                        "must be an object."
                    )
                if not parameter.get("ref"):
                    raise ConfigError(
                        f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                        "missing a non-empty 'ref'."
                    )
                if not parameter.get("value"):
                    raise ConfigError(
                        f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                        "missing a non-empty 'value'."
                    )


def resolve_netlist(config_path: Path, project: str) -> Path:
    """Resolve a config's 'project' schematic path to its sibling .cir netlist."""
    project_path = Path(project)
    if not project_path.is_absolute():
        project_path = config_path.parent / project_path
    netlist_path = project_path.with_suffix(".cir")
    if not netlist_path.is_file():
        raise ConfigError(f"Cannot resolve netlist for project {project!r}: {netlist_path} does not exist.")
    return netlist_path


def select_studies(studies: list[dict[str, Any]], study_id: str | None) -> list[dict[str, Any]]:
    """Select the studies to run: all of them, or the one matching study_id."""
    if study_id is None:
        return studies
    for study in studies:
        if study["id"] == study_id:
            return [study]
    raise ConfigError(f"No study with id {study_id!r} in config.")


def _write_tran_csv(output_dir: Path, study_id: str, probe: str, points: list[tuple[float, float]]) -> str:
    """Write one probe's waveform to a CSV file and return the written path as a string."""
    csv_path = output_dir / f"{study_id}.{sanitize_probe_name(probe)}.csv"
    with csv_path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time", probe])
        writer.writerows(points)
    return str(csv_path)


def run_study(netlist_path: Path, study: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    """Run one study and return its result, isolating simulation/lookup failures to this study."""
    parameters = study.get("parameters", [])
    try:
        if study["type"] == "tran":
            waveforms = run_transient(netlist_path, study["probes"], study["analysis"], parameters)
            probes: dict[str, Any] = {
                probe: _write_tran_csv(output_dir, study["id"], probe, points)
                for probe, points in waveforms.items()
            }
        else:
            probes = run_operating_point(netlist_path, study["probes"], parameters)
    except (RuntimeError, LookupError, SpiceReadException, ComponentNotFoundError, ValueError) as error:
        return {"id": study["id"], "name": study["name"], "status": "error", "error": str(error)}
    return {"id": study["id"], "name": study["name"], "status": "ok", "probes": probes}


def render_text(results: list[dict[str, Any]]) -> str:
    lines = []
    for result in results:
        lines.append(f"== {result['name']} ({result['id']}) ==")
        if result["status"] == "ok":
            for node, value in result["probes"].items():
                lines.append(f"{node}: {value:g} V" if isinstance(value, float) else f"{node}: {value}")
        else:
            lines.append(f"ERROR: {result['error']}")
    return "\n".join(lines)


def render_json(results: list[dict[str, Any]]) -> str:
    return json.dumps({"studies": results}, indent=2)


def report_run(config: str, study_id: str | None, as_json: bool, output_dir: str | None = None) -> int:
    config_path = Path(config)

    try:
        data = load_config(config_path)
        validate_config(data)
        netlist_path = resolve_netlist(config_path, data["project"])
        studies = select_studies(data["studies"], study_id)
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 1

    effective_output_dir = Path(output_dir) if output_dir else config_path.parent
    effective_output_dir.mkdir(parents=True, exist_ok=True)

    results = [run_study(netlist_path, study, effective_output_dir) for study in studies]

    print(render_json(results) if as_json else render_text(results))

    return 1 if any(result["status"] == "error" for result in results) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="kicadspice",
        description="KiCad SPICE utilities",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command")
    run_parser = subparsers.add_parser(
        "run",
        help="run simulation studies from a structured study configuration",
    )
    run_parser.add_argument("config", help="path to a JSON study configuration file")
    run_parser.add_argument("--study", help="run only the study with this id")
    run_parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="write results as a single JSON document instead of grouped text",
    )
    run_parser.add_argument(
        "--output-dir",
        dest="output_dir",
        help="directory to write study output artifacts to; defaults to the config file's directory",
    )
    args = parser.parse_args(argv)
    if args.command == "run":
        return report_run(args.config, args.study, args.as_json, args.output_dir)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
