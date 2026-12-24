"""Stimulus preview: one harness source run alone through ngspice, framed by its own timing.

Values stay SPICE text throughout. The window and time step are ngspice ``.param`` expressions
over the stimulus's parameters, so nothing here converts ``5u`` to a number.
"""

import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

from spiceanalyst.harness import STIMULUS_FUNCTIONS, SourceError, render_function, validate_sources
from spiceanalyst.ngspice import decode_output, run_ngspice
from spiceanalyst.rawfile import RawReadError, read_raw
from spiceanalyst.waveform import window

PREVIEW_TIMEOUT = 10.0
FALLBACK_WINDOW = "1m"  # a PWL whose sequence ends at time zero


PREFIX = "spiceanalyst_preview_"  # the preview's own .param names; a user parameter may not use it
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_INTERNAL = re.compile(r"\bp_(\w+)|\bkw\b")
_NAME = re.compile(r"(?<![\w.])[A-Za-z_]\w*")  # a name, not the suffix of a number such as 1k or 1e-3
_UNDEFINED = re.compile(r"Undefined parameter \[([^\]]+)\]", re.IGNORECASE)


class PreviewError(Exception):
    """The stimulus is invalid, or ngspice could not simulate it."""


def _internal(expression: str) -> str:
    """A window or step expression from ``harness`` (over ``p_<name>`` and ``kw``) with the reserved names."""
    return _INTERNAL.sub(lambda m: PREFIX + (m.group(1) or "kw"), expression)


def _rendered(stimulus: dict[str, Any]) -> str:
    """The stimulus as SPICE text with assumed values, which may name ``p_`` parameters, renamed."""
    params = dict(stimulus.get("params", {}))
    for param in STIMULUS_FUNCTIONS[stimulus["type"]].params:
        if param.name not in params and param.assumed is not None:
            params[param.name] = _internal(param.assumed)
    return render_function({**stimulus, "params": params}, assume=True)


def _texts(stimulus: dict[str, Any], dc: Any) -> list[str]:
    """The user's own values in the stimulus (given parameters and PWL points) and DC, as text."""
    values = [str(v) for v in stimulus.get("params", {}).values()]
    values += [str(v) for point in stimulus.get("points", []) for v in point]
    return values + [str(dc)]


def _words(text: str) -> list[str]:
    return _NAME.findall(text)


def used_params(texts: list[str], params: dict[str, str]) -> dict[str, str]:
    """The ``params`` entries the texts use, directly or through other used entries' values.

    Names match without regard to case, as in ngspice; the first spelling of a name is kept. An
    entry whose name is not a plain identifier can't be used and is ignored, like any unused entry.
    A used entry holding a newline, or any text naming the preview's own parameters, is rejected.
    """
    by_name: dict[str, str] = {}
    for name in params:
        if _IDENTIFIER.fullmatch(name):
            by_name.setdefault(name.lower(), name)
    reached: dict[str, str] = {}
    pending = list(texts)
    while pending:
        for word in _words(pending.pop()):
            if word.lower().startswith(PREFIX):
                raise PreviewError(f"'{word}' uses the reserved prefix '{PREFIX}'; choose another name.")
            name = by_name.get(word.lower())
            if name is not None and name not in reached:
                value = params[name]
                if "\n" in value or "\r" in value:
                    raise PreviewError(f"The value of parameter '{name}' must be on one line.")
                reached[name] = value
                pending.append(value)
    return reached


def preview_netlist(stimulus: dict[str, Any], dc: Any = 0, params: dict[str, str] | None = None) -> str:
    """The preview netlist for a validated stimulus.

    Empty parameters whose default depends on the analysis are written out as if TSTOP were 1 ms
    and TSTEP 1 µs. The preview's own parameters (prefixed ``spiceanalyst_preview_``) feed the window
    and step expressions. Of ``params`` (name to value text) only the entries the stimulus or DC
    uses are written, so an unrelated one can't break the preview.
    """
    function = STIMULUS_FUNCTIONS[stimulus["type"]]
    given = stimulus.get("params", {})
    source = _rendered(stimulus)
    lines = [".title spiceanalyst stimulus preview"]
    lines += [f".param {name}={value}" for name, value in used_params(_texts(stimulus, dc), params or {}).items()]
    for param in function.params:
        if param.name in given:
            value = given[param.name]
        elif param.assumed is not None:
            value = _internal(param.assumed)  # may refer to another p_ parameter
        else:
            value = param.fill if param.fill is not None else "0"
        lines.append(f".param {PREFIX}{param.name}={value}")
    if function.points:
        lines.append(f".param {PREFIX}tlast={stimulus['points'][-1][0]}")
    lines += [
        f".param {PREFIX}w={{{_internal(function.window(set(given)))}}}",
        f".param {PREFIX}kw={{{PREFIX}w > 0 ? {PREFIX}w : {FALLBACK_WINDOW}}}",
        f".param {PREFIX}ks={{{_internal(function.step(set(given)))}}}",
        f"Vpreview n 0 DC {dc} {source}",
        "Rpreview n 0 1",
        f".tran {{{PREFIX}ks}} {{{PREFIX}kw}} 0 {{{PREFIX}ks}}",
        ".end",
    ]
    return "\n".join(lines) + "\n"


def _first_error(log: Path, lines: int = 6, texts: list[str] | None = None) -> str:
    """The start of the first error in an ngspice log; later errors usually follow from it.

    A missing user parameter is reported in plain words, spelled as the user wrote it
    (``texts`` are the values the preview uses, which give the spelling and show a function call).
    """
    texts = texts or []
    spellings = {word.lower(): word for text in texts for word in _words(text)}
    called = {m.lower() for text in texts for m in re.findall(r"(?<![\w.])([A-Za-z_]\w*)\s*\(", text)}
    try:
        text = decode_output(log.read_bytes()).splitlines()
    except OSError:
        return ""
    for line in text:
        found = _UNDEFINED.search(line)
        if found and not found.group(1).lower().startswith(PREFIX):
            name = found.group(1)
            if name.lower() in called:
                return f"'{spellings.get(name.lower(), name)}' is a function, which the stimulus preview can't evaluate."
            return f"Parameter '{spellings.get(name.lower(), name)}' is not defined in this study or its netlist."
    start = next((i for i, line in enumerate(text) if "error" in line.lower()), None)
    if start is None:
        return ""
    picked = [line.rstrip() for line in text[start:] if line.strip()][:lines]
    return "ngspice could not simulate the stimulus preview:\n" + "\n".join(picked)


def preview_stimulus(
    scratch: Path, stimulus: Any, dc: Any = None, width: int = 200, params: dict[str, str] | None = None
) -> dict[str, Any]:
    """Validate the stimulus as a harness source, simulate it, and return its decimated waveform.

    ``params`` maps a ``.param`` name in scope to its value text; see ``preview_netlist``.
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
    given = _texts(stimulus, source.get("DC", 0))
    texts = given + list(used_params(given, params or {}).values())  # raises for a reserved name
    directory = Path(tempfile.mkdtemp(prefix="preview-", dir=scratch))
    try:
        netlist = directory / "preview.cir"
        netlist.write_text(preview_netlist(stimulus, source.get("DC", 0), params), encoding="utf-8", newline="\n")
        try:
            raw = read_raw(run_ngspice(netlist, "stimulus preview", timeout=PREVIEW_TIMEOUT))
            times, values = raw.get_wave("time"), raw.get_wave("v(n)")
        except RuntimeError as error:
            raise PreviewError(_first_error(netlist.with_suffix(".log"), texts=texts) or str(error)) from None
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
