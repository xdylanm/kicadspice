"""Stimulus preview: one harness source run alone through ngspice, framed by its own timing.

Values stay SPICE text throughout. The window and time step are ngspice ``.param`` expressions
over the stimulus's parameters, so nothing here converts ``5u`` to a number.
"""

import shutil
import tempfile
from pathlib import Path
from typing import Any

from kicadspice.harness import STIMULUS_FUNCTIONS, SourceError, render_function, validate_sources
from kicadspice.ngspice import run_ngspice
from kicadspice.rawfile import RawReadError, read_raw
from kicadspice.waveform import window

PREVIEW_TIMEOUT = 10.0
FALLBACK_WINDOW = "1m"  # a PWL whose sequence ends at time zero


class PreviewError(Exception):
    """The stimulus is invalid, or ngspice could not simulate it."""


def preview_netlist(stimulus: dict[str, Any], dc: Any = 0) -> str:
    """The preview netlist for a validated stimulus.

    Empty parameters whose default depends on the analysis are written out as if TSTOP were 1 ms
    and TSTEP 1 µs; the ``p_`` parameters feed the window (``kw``) and step (``ks``) expressions.
    """
    function = STIMULUS_FUNCTIONS[stimulus["type"]]
    params = stimulus.get("params", {})
    lines = [".title kicadspice stimulus preview"]
    for param in function.params:
        if param.name in params:
            value = params[param.name]
        elif param.assumed is not None:
            value = param.assumed
        else:
            value = param.fill if param.fill is not None else "0"
        lines.append(f".param p_{param.name}={value}")
    if function.points:
        lines.append(f".param p_tlast={stimulus['points'][-1][0]}")
    lines += [
        f".param p_w={{{function.window(set(params))}}}",
        f".param kw={{p_w > 0 ? p_w : {FALLBACK_WINDOW}}}",
        f".param ks={{{function.step(set(params))}}}",
        f"Vpreview n 0 DC {dc} {render_function(stimulus, assume=True)}",
        "Rpreview n 0 1",
        ".tran {ks} {kw} 0 {ks}",
        ".end",
    ]
    return "\n".join(lines) + "\n"


def _first_error(log: Path, lines: int = 6) -> str:
    """The start of the first error in an ngspice log; later errors usually follow from it."""
    try:
        text = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    start = next((i for i, line in enumerate(text) if "error" in line.lower()), None)
    if start is None:
        return ""
    picked = [line.rstrip() for line in text[start:] if line.strip()][:lines]
    return "ngspice could not simulate the stimulus preview:\n" + "\n".join(picked)


def preview_stimulus(scratch: Path, stimulus: Any, dc: Any = None, width: int = 200) -> dict[str, Any]:
    """Validate the stimulus as a harness source, simulate it, and return its decimated waveform.

    Working files go in a fresh directory under ``scratch``, removed before returning.
    """
    source: dict[str, Any] = {"name": "preview", "type": "V", "nets": ["n", "0"], "stimulus": stimulus}
    if dc is not None:
        source["DC"] = dc
    try:
        validate_sources("preview", [source])
    except SourceError as error:
        # The messages name a study and source; the preview has neither, so drop that prefix.
        raise PreviewError(str(error).removeprefix("Study 'preview' source 'preview' ").removeprefix("Study 'preview' ")) from None
    directory = Path(tempfile.mkdtemp(prefix="preview-", dir=scratch))
    try:
        netlist = directory / "preview.cir"
        netlist.write_text(preview_netlist(stimulus, source.get("DC", 0)), encoding="utf-8", newline="\n")
        try:
            raw = read_raw(run_ngspice(netlist, "stimulus preview", timeout=PREVIEW_TIMEOUT))
            times, values = raw.get_wave("time"), raw.get_wave("v(n)")
        except RuntimeError as error:
            raise PreviewError(_first_error(netlist.with_suffix(".log")) or str(error)) from None
        except (RawReadError, KeyError) as error:
            raise PreviewError(str(error)) from None
    finally:
        shutil.rmtree(directory, ignore_errors=True)
    if len(times) < 2:
        raise PreviewError("ngspice returned no preview samples.")
    shown = window(times, values, times[0], times[-1], width)
    return {
        "t0": times[0],
        "t1": times[-1],
        "points": shown.points,
        "decimated": shown.decimated,
        "time": shown.time,
        "values": shown.values,
        "random": STIMULUS_FUNCTIONS[stimulus["type"]].random,
    }
