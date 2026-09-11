"""Command-line interface for kicadspice."""

import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from kicadspice import __version__
from spicelib import SimRunner, SpiceEditor
from spicelib.raw.raw_classes import SpiceReadException
from spicelib.raw.raw_read import RawRead
from spicelib.simulators.ngspice_simulator import NGspiceSimulator


def run_operating_point(netlist_path: Path, node_name: str) -> float:
    """Run an operating-point analysis and return the voltage at node_name."""
    netlist = netlist_path.read_text()

    with TemporaryDirectory() as output_directory:
        temporary_netlist = Path(output_directory) / netlist_path.name
        temporary_netlist.write_text(netlist)
        editor = SpiceEditor(temporary_netlist)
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
        trace_name = f"V({node_name})"
        try:
            return float(raw.get_wave(trace_name)[0])
        except (IndexError, KeyError):
            raise LookupError(f"Node {node_name!r} is not present in the operating-point results.") from None


def report_operating_point(netlist: str, node_name: str) -> int:
    netlist_path = Path(netlist)
    if not netlist_path.is_file():
        print(f"Cannot read netlist: {netlist_path}", file=sys.stderr)
        return 1

    try:
        voltage = run_operating_point(netlist_path, node_name)
    except OSError as error:
        print(f"Cannot read netlist {netlist_path}: {error}", file=sys.stderr)
        return 1
    except RuntimeError as error:
        print(f"Operating-point simulation failed: {error}", file=sys.stderr)
        return 1
    except LookupError as error:
        print(error, file=sys.stderr)
        return 1
    except SpiceReadException as error:
        print(f"Could not read operating-point results: {error}", file=sys.stderr)
        return 1

    print(f"{node_name}: {voltage:g} V")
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
    operating_point_parser = subparsers.add_parser(
        "op",
        help="report a node voltage from an operating-point analysis",
    )
    operating_point_parser.add_argument("netlist", help="path to a .cir netlist")
    operating_point_parser.add_argument("node", help="node name to query")
    args = parser.parse_args(argv)
    if args.command == "op":
        return report_operating_point(args.netlist, args.node)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
