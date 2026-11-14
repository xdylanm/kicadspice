"""Command-line interface for kicadspice."""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from netlistmod import Dialect, Netlist, SpiceNetlistError

from kicadspice import __version__
from kicadspice.harness import SourceError, is_bare_value, missing_nets, render_harness, validate_sources
from kicadspice.kicad import KicadCliError, NetlistExportError, export_netlist
from kicadspice.ngspice import run_ngspice
from kicadspice.rawfile import RawReadError, read_raw
from kicadspice.simulator import SimulatorError, options_line, simulator_init, validate_simulator


def _is_text(item: Any) -> bool:
    return isinstance(item, str) and bool(item)


class ConfigError(Exception):
    """A problem with the study configuration itself, found before any study runs."""


_SOURCE_SETTINGS = ("dc", "ac")


def _source_settings(parameter: dict[str, Any]) -> dict[str, Any]:
    """The entry's `dc`/`ac` settings, keys matched case-insensitively; the last spelling wins."""
    found: dict[str, Any] = {}
    for key, setting in parameter.items():
        if key.lower() in _SOURCE_SETTINGS:
            found[key.lower()] = setting
    return found


def _apply_parameter(netlist: Netlist, parameter: dict[str, Any]) -> Netlist:
    """Apply one `parameters` entry: its value, then dc, then ac, then each param in order.

    Whether the element supports the setting is netlistmod's call; its error is re-raised
    naming the ref and parameter so the study's error explains what failed.
    """
    ref = parameter["ref"]
    if "value" in parameter:
        try:
            netlist = netlist.set_value(ref, parameter["value"])
        except SpiceNetlistError as error:
            raise type(error)(f"Cannot set value {parameter['value']!r} on {ref!r}: {error}") from error
    settings = _source_settings(parameter)
    for name in _SOURCE_SETTINGS:
        if name in settings:
            try:
                setter = netlist.set_dc if name == "dc" else netlist.set_ac
                netlist = setter(ref, settings[name])
            except SpiceNetlistError as error:
                raise type(error)(f"Cannot set {name} {settings[name]!r} on {ref!r}: {error}") from error
    # Subcircuit calls take per-instance overrides; every other line takes set_param.
    is_subcircuit_call = ref[:1].upper() == "X"
    for name, setting in parameter.get("params", {}).items():
        try:
            if is_subcircuit_call:
                netlist = netlist.set_instance_param(ref, name, setting)
            else:
                netlist = netlist.set_param(ref, name, setting)
        except SpiceNetlistError as error:
            raise type(error)(f"Cannot set parameter {name!r}={setting!r} on {ref!r}: {error}") from error
    return netlist


def _prepare_netlist(
    netlist_path: Path,
    directive: str,
    parameters: list[dict[str, Any]] | None,
    output_directory: str,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
) -> Path:
    """Write a private edited copy of the netlist and return the netlist to simulate.

    Without sources the analysis directive is added to the copy and the copy is returned.
    With sources the copy is left as the bare circuit, and a generated harness netlist
    (including the copy, declaring the sources, running the analysis) is returned instead.
    The settings' ``.options`` line, if any, goes into the copy either way.
    """
    netlist = Netlist.load(netlist_path, dialect=Dialect.NGSPICE)
    for parameter in parameters or []:
        netlist = _apply_parameter(netlist, parameter)
    options = options_line(simulator)
    if options:
        netlist = netlist.directives.add(options)
    temporary_netlist = Path(output_directory) / netlist_path.name
    if not sources:
        netlist.directives.add(directive).save(temporary_netlist)
        return temporary_netlist
    known: set[str] = set()
    for net in netlist.nets():
        known.add(net.name)
        known.update(net.spellings)
    absent = missing_nets(sources, known)
    if absent:
        raise LookupError(f"Source net(s) not present in the netlist: {', '.join(repr(n) for n in absent)}.")
    netlist.save(temporary_netlist)
    harness_path = Path(output_directory) / f"{netlist_path.stem}.harness.cir"
    harness_path.write_text(render_harness(temporary_netlist, sources, directive))
    return harness_path


def run_operating_point(
    netlist_path: Path,
    node_names: list[str],
    parameters: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
) -> dict[str, float]:
    """Run an operating-point analysis and return the voltage at each of node_names."""
    with TemporaryDirectory() as output_directory:
        temporary_netlist = _prepare_netlist(netlist_path, ".op", parameters, output_directory, sources, simulator)
        raw = read_raw(run_ngspice(temporary_netlist, "operating-point analysis", init=simulator_init(simulator)))
        voltages: dict[str, float] = {}
        for node_name in node_names:
            try:
                voltages[node_name] = float(raw.get_wave(f"V({node_name})")[0])
            except (IndexError, KeyError):
                raise LookupError(f"Node {node_name!r} is not present in the operating-point results.") from None
        return voltages


def tran_directive(analysis: dict[str, Any]) -> str:
    """The `.tran` line for a validated analysis object."""
    directive = f".tran {analysis['tstep']} {analysis['tstop']}"
    if analysis.get("tstart") is not None:
        directive += f" {analysis['tstart']}"
    if analysis.get("uic"):
        directive += " uic"
    return directive


def simulate_transient(
    netlist_path: Path,
    node_names: list[str],
    analysis: dict[str, Any],
    parameters: list[dict[str, Any]] | None,
    sources: list[dict[str, Any]] | None,
    work_dir: Path,
    simulator: dict[str, Any] | None = None,
) -> tuple[list[float], dict[str, list[float]]]:
    """Run a transient analysis with its working files in ``work_dir``.

    Returns the time axis and each node's voltages, read once from the raw file.
    """
    temporary_netlist = _prepare_netlist(netlist_path, tran_directive(analysis), parameters, str(work_dir), sources, simulator)
    raw = read_raw(run_ngspice(temporary_netlist, "transient analysis", init=simulator_init(simulator)))
    try:
        times = [float(t) for t in raw.get_wave("time")]
    except KeyError:
        raise LookupError("The transient results contain no time axis.") from None
    voltages: dict[str, list[float]] = {}
    for node_name in node_names:
        try:
            voltages[node_name] = [float(v) for v in raw.get_wave(f"V({node_name})")]
        except KeyError:
            raise LookupError(f"Node {node_name!r} is not present in the transient results.") from None
    return times, voltages


def run_transient(
    netlist_path: Path,
    node_names: list[str],
    analysis: dict[str, Any],
    parameters: list[dict[str, Any]] | None = None,
    sources: list[dict[str, Any]] | None = None,
    simulator: dict[str, Any] | None = None,
) -> dict[str, list[tuple[float, float]]]:
    """Run a transient analysis and return each node's full time/voltage waveform."""
    with TemporaryDirectory() as output_directory:
        times, voltages = simulate_transient(
            netlist_path, node_names, analysis, parameters, sources, Path(output_directory), simulator
        )
    return {node: list(zip(times, values)) for node, values in voltages.items()}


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


TRAN_TIME_FIELDS = ("tstep", "tstop", "tstart")


def _validate_tran_analysis(study_id: str, analysis: dict[str, Any]) -> None:
    """Time values go into the `.tran` line as written, so each must be one SPICE value (netlistmod decides)."""
    for field in TRAN_TIME_FIELDS:
        if field not in analysis:
            continue
        value = analysis[field]
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ConfigError(
                f"Study {study_id!r} has an invalid 'analysis.{field}' value {value!r}: expected a number or a SPICE value."
            )
        if isinstance(value, str) and not is_bare_value(value):
            raise ConfigError(
                f"Study {study_id!r} has an invalid 'analysis.{field}' value {value!r}: not a single SPICE value."
            )
    if "uic" in analysis and not isinstance(analysis["uic"], bool):
        raise ConfigError(
            f"Study {study_id!r} has an invalid 'analysis.uic' value {analysis['uic']!r}: expected true or false."
        )


def validate_config(data: dict[str, Any]) -> None:
    """Validate the structure of a parsed study configuration, raising ConfigError on failure."""
    if "project" not in data:
        raise ConfigError("Config is missing the required 'project' field.")
    try:
        validate_simulator(data.get("simulator"))
    except SimulatorError as error:
        raise ConfigError(str(error)) from error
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
            _validate_tran_analysis(study_id, analysis)
        if "sources" in study:
            try:
                validate_sources(study_id, study["sources"])
            except SourceError as error:
                raise ConfigError(str(error)) from error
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
                if "value" not in parameter and "params" not in parameter and not _source_settings(parameter):
                    raise ConfigError(
                        f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                        "needs a 'value', 'params', 'dc' or 'ac'."
                    )
                if "value" in parameter and not _is_text(parameter["value"]):
                    raise ConfigError(
                        f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                        "'value' must be a non-empty string."
                    )
                for key, setting in parameter.items():
                    if key.lower() in _SOURCE_SETTINGS and not _is_text(setting):
                        raise ConfigError(
                            f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                            f"{key!r} must be a non-empty string."
                        )
                if "params" in parameter:
                    settings = parameter["params"]
                    if not isinstance(settings, dict) or not settings or not all(
                        _is_text(k) and _is_text(v) for k, v in settings.items()
                    ):
                        raise ConfigError(
                            f"Study {study_id!r} has a malformed 'parameters' entry at index {param_index}: "
                            "'params' must be a non-empty object of non-empty string names to non-empty string settings."
                        )


def resolve_schematic(config_path: Path, project: str) -> Path:
    """A config's 'project' schematic path, relative to the config's directory unless absolute."""
    project_path = Path(project)
    return project_path if project_path.is_absolute() else config_path.parent / project_path


def resolve_netlist(config_path: Path, project: str, must_exist: bool = True) -> Path:
    """Resolve a config's 'project' schematic path to its sibling .cir netlist."""
    netlist_path = resolve_schematic(config_path, project).with_suffix(".cir")
    if must_exist and not netlist_path.is_file():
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


# Failures that belong to one study's run (not to the config); reported as that study's error.
STUDY_ERRORS = (SpiceNetlistError, RawReadError, RuntimeError, LookupError)


def run_study(
    netlist_path: Path, study: dict[str, Any], output_dir: Path, simulator: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Run one study with the config's simulator settings, isolating simulation/lookup failures to this study."""
    parameters = study.get("parameters", [])
    sources = study.get("sources") or None
    try:
        if study["type"] == "tran":
            waveforms = run_transient(netlist_path, study["probes"], study["analysis"], parameters, sources, simulator)
            probes: dict[str, Any] = {
                probe: _write_tran_csv(output_dir, study["id"], probe, points)
                for probe, points in waveforms.items()
            }
        else:
            probes = run_operating_point(netlist_path, study["probes"], parameters, sources, simulator)
    except STUDY_ERRORS as error:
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


EXPORT_ERRORS = (KicadCliError, NetlistExportError, OSError)


def report_export(schematic: str) -> int:
    """`kicadspice export-netlist`: export the schematic's SPICE netlist beside it."""
    try:
        written = export_netlist(Path(schematic))
    except EXPORT_ERRORS as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Exported {written}")
    return 0


def report_run(
    config: str, study_id: str | None, as_json: bool, output_dir: str | None = None, export: bool = False
) -> int:
    config_path = Path(config)

    try:
        data = load_config(config_path)
        validate_config(data)
        studies = select_studies(data["studies"], study_id)
        if export:
            schematic = resolve_schematic(config_path, data["project"])
            target = resolve_netlist(config_path, data["project"], must_exist=False)
            try:
                export_netlist(schematic, target)
            except EXPORT_ERRORS as error:
                raise ConfigError(f"Netlist export failed, so no study was run: {error}") from error
            print(f"Exported {target}", file=sys.stderr)
        netlist_path = resolve_netlist(config_path, data["project"])
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 1

    effective_output_dir = Path(output_dir) if output_dir else config_path.parent
    effective_output_dir.mkdir(parents=True, exist_ok=True)

    simulator = data.get("simulator")
    results = [run_study(netlist_path, study, effective_output_dir, simulator) for study in studies]

    print(render_json(results) if as_json else render_text(results))

    return 1 if any(result["status"] == "error" for result in results) else 0


DEFAULT_PORT = 8000
LOOPBACK = "127.0.0.1"


def serve(root: str, port: int) -> int:
    """Start the web UI on the loopback interface, serving projects under root."""
    root_path = Path(root)
    if not root_path.is_dir():
        print(f"Project root {root} is not an existing directory.", file=sys.stderr)
        return 1
    # Imported here so `kicadspice run` does not need the web dependencies.
    import uvicorn

    from kicadspice.web.server import create_app

    try:
        app = create_app(root_path)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    print(f"kicadspice UI: http://{LOOPBACK}:{port}/  (root: {root_path.resolve()})")
    uvicorn.run(app, host=LOOPBACK, port=port, log_level="warning")
    return 0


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
    run_parser.add_argument(
        "--export-netlist",
        dest="export_netlist",
        action="store_true",
        help="export the project's SPICE netlist with kicad-cli before running",
    )
    export_parser = subparsers.add_parser(
        "export-netlist",
        help="export a schematic's SPICE netlist (<name>.cir beside it) with kicad-cli",
    )
    export_parser.add_argument("schematic", help="path to a .kicad_sch file")
    serve_parser = subparsers.add_parser(
        "serve",
        help="serve the browser UI for creating, editing and running studies (127.0.0.1 only)",
    )
    serve_parser.add_argument("--root", required=True, help="directory containing the KiCad projects to work on")
    serve_parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port to listen on (default {DEFAULT_PORT})")
    args = parser.parse_args(argv)
    if args.command == "run":
        return report_run(args.config, args.study, args.as_json, args.output_dir, args.export_netlist)
    if args.command == "export-netlist":
        return report_export(args.schematic)
    if args.command == "serve":
        return serve(args.root, args.port)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
