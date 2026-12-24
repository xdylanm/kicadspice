"""Stimulus functions checked against ngspice: gap fills reproduce defaults, and every function runs."""

import json
from pathlib import Path

import pytest

from spiceanalyst.cli import main
from spiceanalyst.harness import STIMULUS_FUNCTIONS, render_source
from spiceanalyst.ngspice import run_ngspice
from spiceanalyst.rawfile import read_raw
from tests.support import CLK_RAILS, needs_sim

REQUIRED = {
    "PULSE": ["0", "1"],
    "SIN": ["0", "1"],
    "EXP": ["0", "1"],
    "SFFM": ["0", "1"],
    "AM": ["0", "1"],
}
# A set value for every optional parameter, so the one after a gap can be reached.
EXAMPLE = {
    "PULSE": {"td": "10u", "tr": "5u", "tf": "5u", "pw": "300u", "per": "500u", "np": "2"},
    "SIN": {"f": "2k", "td": "10u", "theta": "100", "phase": "30"},
    "EXP": {"td1": "10u", "tau1": "20u", "td2": "300u", "tau2": "50u"},
    "SFFM": {"fc": "100k", "mdi": "5", "fm": "5k", "td": "10u", "phasem": "10", "phasec": "20"},
    "AM": {"vma": "0.5", "fm": "5k", "fc": "100k", "td": "10u", "phasem": "10", "phasec": "20"},
}


def _fill_cases():
    """A gap's fill only appears with a later parameter set, so compare it there against ngspice's
    default written out for `.tran 1u 1m` (the `assumed` value, or the constant default)."""
    for name, required in REQUIRED.items():
        optional = STIMULUS_FUNCTIONS[name].positional[len(required):]
        for i, param in enumerate(optional[:-1]):  # the last parameter is never a gap
            if param.fill is None:
                continue
            earlier = [p.fill if p.fill is not None else EXAMPLE[name][p.name] for p in optional[:i]]
            later = EXAMPLE[name][optional[i + 1].name]
            default = param.assumed or param.default
            yield pytest.param(name, [*required, *earlier], param.fill, default, later, id=f"{name}-{param.name}")


@needs_sim
@pytest.mark.parametrize("name, prefix, fill, default, later", list(_fill_cases()))
def test_gap_fill_reproduces_default(tmp_path: Path, name, prefix, fill, default, later):
    filled = f"{name}({' '.join([*prefix, fill, later])})"
    explicit = f"{name}({' '.join([*prefix, default, later])})"
    netlist = tmp_path / "fill.cir"
    netlist.write_text(
        f".title fill\n.param p_td1=0\nVa a 0 DC 0 {filled}\nRa a 0 1\nVb b 0 DC 0 {explicit}\nRb b 0 1\n"
        ".tran 1u 1m\n.end\n"
    )
    raw = read_raw(run_ngspice(netlist, "fill check"))
    a, b = raw.get_wave("v(a)"), raw.get_wave("v(b)")
    assert len(a) == len(b)
    assert max(abs(x - y) for x, y in zip(a, b)) < 1e-9, f"{filled} differs from {explicit}"


MINIMAL = {
    "PULSE": {"params": {"v1": 0, "v2": 1}},
    "SIN": {"params": {"vo": 0, "va": 1}},
    "EXP": {"params": {"v1": 0, "v2": 1}},
    "PWL": {"points": [[0, 0]]},
    "SFFM": {"params": {"vo": 0, "va": 1}},
    "AM": {"params": {"vo": 0, "vmo": 1}},
    "TRNOISE": {"params": {"na": "1m", "nt": "10u"}},
    "TRRANDOM": {"params": {"type": 1, "ts": "10u"}},
}


@needs_sim
def test_every_function_runs_with_required_parameters(tmp_path, clk_project):
    assert list(MINIMAL) == list(STIMULUS_FUNCTIONS)
    sources = [
        {"name": f"s{i}", "type": "V", "nets": ["/IN", "GND"] if i == 0 else [f"n{i}", "GND"], "stimulus": {"type": t, **body}}
        for i, (t, body) in enumerate(MINIMAL.items())
    ]
    # Only the first drives a DUT net; the others are checked by ngspice parsing and running them.
    study = {"id": "tran", "name": "T", "type": "tran", "probes": ["/SHIFTED"], "analysis": {"tstep": 1e-5, "tstop": 1e-3},
             "sources": [*sources[:1], *CLK_RAILS]}
    config = tmp_path / "study.json"
    config.write_text(json.dumps({"project": str(clk_project), "studies": [study]}))
    assert main(["run", "--output-dir", str(tmp_path / "out"), str(config)]) == 0
    lines = [render_source(s) for s in sources] + [f"R{i} n{i} 0 1" for i in range(1, len(sources))]
    netlist = tmp_path / "all.cir"
    netlist.write_text(".title all\n" + "\n".join(lines).replace("/IN", "n0") + "\nR0 n0 0 1\n.tran 1u 1m\n.end\n")
    raw = read_raw(run_ngspice(netlist, "all functions"))
    assert all(len(raw.get_wave(f"v(n{i})")) > 1 for i in range(len(sources)))
