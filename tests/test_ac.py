"""AC analysis: config validation, harness AC sources, part AC phase, and `.ac` runs with CSV output."""

import cmath
import copy
import csv
import json
import math
from pathlib import Path

import pytest

from spiceanalyst import cli
from spiceanalyst.cli import main, spice_number
from spiceanalyst.harness import SourceError, render_source, validate_sources
from spiceanalyst.web import projects
from spiceanalyst.web.runs import RunStore
from tests.support import needs_sim

RC_DIR = Path(__file__).parent / "assets" / "rc_lowpass"
RC_SCHEMATIC = RC_DIR / "rc_lowpass.kicad_sch"
RC_NETLIST = RC_DIR / "_spice" / "rc_lowpass.cir"
DIVIDER_SCHEMATIC = Path(__file__).parent / "assets" / "basic_R_divider" / "basic_R_divider.kicad_sch"

SOURCE_IN = {"name": "in", "type": "V", "nets": ["/in", "GND"], "DC": 0, "AC": 1}
SWEEP = {"variation": "dec", "points": 20, "fstart": "10", "fstop": "1Meg"}


def ac_study(study_id="bode", name="Bode", probes=None, analysis=None, sources=None, parameters=None):
    study = {
        "id": study_id,
        "name": name,
        "type": "ac",
        "probes": probes if probes is not None else {"voltage": ["/out"]},
        "analysis": dict(SWEEP if analysis is None else analysis),
        "sources": copy.deepcopy([SOURCE_IN] if sources is None else sources),
    }
    if parameters is not None:
        study["parameters"] = parameters
    return study


def write_config(tmp_path, studies, project=RC_SCHEMATIC):
    path = tmp_path / "study.json"
    path.write_text(json.dumps({"project": str(project), "studies": studies}))
    return path


def rows(path):
    with Path(path).open(newline="") as handle:
        return list(csv.reader(handle))


def response_at(path, frequency):
    """The (re, im) row whose frequency is nearest ``frequency``."""
    data = [(float(f), complex(float(re), float(im))) for f, re, im in rows(path)[1:]]
    return min(data, key=lambda row: abs(math.log10(row[0] / frequency)))[1]


# --- spice_number ---

@pytest.mark.parametrize(
    "text, number",
    [("10", 10), ("1Meg", 1e6), ("1MEG", 1e6), ("1m", 1e-3), ("100k", 1e5), ("1.5u", 1.5e-6), ("10Hz", 10),
     ("2e3", 2e3), ("1mil", 25.4e-6), (5, 5.0), (0.5, 0.5)],
)
def test_spice_number(text, number):
    assert spice_number(text) == pytest.approx(number)


@pytest.mark.parametrize("value", ["{f}", "abc", True, None])
def test_spice_number_not_a_plain_number(value):
    assert spice_number(value) is None


# --- config validation ---

def test_ac_study_accepted():
    cli.validate_config({"project": "x.kicad_sch", "studies": [ac_study()]})


@pytest.mark.parametrize("field", ["variation", "points", "fstart", "fstop"])
def test_ac_study_missing_analysis_field(tmp_path, capsys, field):
    study = ac_study()
    del study["analysis"][field]
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    err = capsys.readouterr().err
    assert "'Bode'" in err and f"analysis.{field}" in err


def test_ac_study_missing_analysis(tmp_path, capsys):
    study = ac_study()
    del study["analysis"]
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    assert "'analysis'" in capsys.readouterr().err


@pytest.mark.parametrize(
    "overrides, field",
    [
        ({"variation": "log"}, "variation"),
        ({"points": 0}, "points"),
        ({"points": 2.5}, "points"),
        ({"points": "20"}, "points"),
        ({"points": True}, "points"),
        ({"fstart": 0}, "fstart"),
        ({"fstart": "1Meg", "fstop": "1k"}, "fstop"),
        ({"fstop": "10"}, "fstop"),
        ({"fstop": "1k\nR9 a 0 1"}, "fstop"),
        ({"fstart": "1 k"}, "fstart"),
    ],
)
def test_invalid_ac_analysis(tmp_path, capsys, overrides, field):
    study = ac_study(analysis={**SWEEP, **overrides})
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    err = capsys.readouterr().err
    assert "'Bode'" in err and f"analysis.{field}" in err


def test_diagnostic_names_study_not_id(tmp_path, capsys):
    study = ac_study(study_id="og9dlm7g", analysis={**SWEEP, "points": 201.5})
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    err = capsys.readouterr().err
    assert "Study 'Bode'" in err and "og9dlm7g" not in err


def test_octave_sweep_from_zero_rejected(tmp_path, capsys):
    study = ac_study(analysis={**SWEEP, "variation": "oct", "fstart": "0"})
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    assert "analysis.fstart" in capsys.readouterr().err


def test_linear_sweep_from_zero_accepted():
    study = ac_study(analysis={"variation": "lin", "points": 5, "fstart": 0, "fstop": "10k"})
    cli.validate_config({"project": "x.kicad_sch", "studies": [study]})


def test_unsupported_type_message_names_ac(tmp_path, capsys):
    study = ac_study()
    study["type"] = "noise"
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    assert "'ac'" in capsys.readouterr().err


def test_part_ac_object_accepted():
    study = ac_study(parameters=[{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}])
    cli.validate_config({"project": "x.kicad_sch", "studies": [study]})


@pytest.mark.parametrize("ac", [{"phase": "90"}, {"mag": 1}, {"mag": "1", "deg": "90"}, {"mag": "1", "phase": ""}])
def test_part_ac_object_malformed(tmp_path, capsys, ac):
    study = ac_study(parameters=[{"ref": "V1", "ac": ac}])
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    assert "malformed 'parameters' entry" in capsys.readouterr().err


# --- harness AC ---

def test_render_ac_magnitude_only():
    assert render_source({"name": "in", "type": "V", "nets": ["/in", "GND"], "DC": 0, "AC": 1}) == "Vin /in GND DC 0 AC 1"


def test_render_ac_magnitude_and_phase():
    line = render_source({"name": "in", "type": "V", "nets": ["/in", "GND"], "AC": {"mag": "500m", "phase": -90}})
    assert line == "Vin /in GND DC 0 AC 500m -90"


def test_render_ac_with_stimulus():
    line = render_source(
        {"name": "in", "type": "V", "nets": ["/in", "GND"], "DC": 0, "AC": 1,
         "stimulus": {"type": "SIN", "params": {"vo": 0, "va": 1}}}
    )
    assert line == "Vin /in GND DC 0 AC 1 SIN(0 1)"


def test_render_without_ac_unchanged():
    assert render_source({"name": "in", "type": "V", "nets": ["/in", "GND"], "DC": 12}) == "Vin /in GND DC 12"


@pytest.mark.parametrize("ac, field", [("1 90", "AC"), ({"phase": 90}, "mag"), ({"mag": 1, "deg": 90}, "deg"),
                                       (True, "AC"), ({"mag": "1 2"}, "AC.mag")])
def test_invalid_ac_rejected(ac, field):
    with pytest.raises(SourceError) as raised:
        validate_sources("s", [{"name": "in", "type": "V", "nets": ["a", "0"], "AC": ac}])
    assert "'in'" in str(raised.value) and field in str(raised.value)


def test_malformed_ac_fails_the_config(tmp_path, capsys):
    study = ac_study(sources=[{**SOURCE_IN, "AC": {"mag": "1 2"}}])
    assert main(["run", str(write_config(tmp_path, [study]))]) == 1
    err = capsys.readouterr().err
    assert "'Bode'" in err and "'in'" in err and "AC.mag" in err


# --- runs ---

@needs_sim
def test_ac_study_writes_complex_csv(tmp_path, capsys):
    study = ac_study(analysis={"variation": "dec", "points": 10, "fstart": "10", "fstop": "100k"})
    assert main(["run", str(write_config(tmp_path, [study])), "--output-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    csv_path = tmp_path / "bode_ac__out.csv"
    assert "== Bode (ac) ==" in out and str(csv_path) in out
    table = rows(csv_path)
    assert table[0] == ["frequency", "/out_re", "/out_im"]
    assert len(table) == 42
    assert float(table[1][0]) == pytest.approx(10) and float(table[-1][0]) == pytest.approx(1e5)


@needs_sim
def test_ac_values_are_the_raw_complex_response(tmp_path):
    assert main(["run", str(write_config(tmp_path, [ac_study()])), "--output-dir", str(tmp_path)]) == 0
    corner = 1 / (2 * math.pi * 1e3 * 159e-9)
    value = response_at(tmp_path / "bode_ac__out.csv", corner)
    assert value.real == pytest.approx(0.5, rel=0.02)
    assert value.imag == pytest.approx(-0.5, rel=0.02)
    assert abs(value) == pytest.approx(1 / math.sqrt(2), rel=0.01)
    assert math.degrees(cmath.phase(value)) == pytest.approx(-45, abs=1)


@needs_sim
def test_linear_sweep_rows(tmp_path):
    study = ac_study(analysis={"variation": "lin", "points": 5, "fstart": "1k", "fstop": "5k"})
    assert main(["run", str(write_config(tmp_path, [study])), "--output-dir", str(tmp_path)]) == 0
    frequencies = [float(row[0]) for row in rows(tmp_path / "bode_ac__out.csv")[1:]]
    assert frequencies == pytest.approx([1e3, 2e3, 3e3, 4e3, 5e3])


@needs_sim
def test_ac_branch_current_probe(tmp_path):
    """A harness source's current is a branch current: its AC response is written."""
    study = ac_study(probes={"current": ["Vin"]})
    assert main(["run", str(write_config(tmp_path, [study])), "--output-dir", str(tmp_path)]) == 0
    csv_path = tmp_path / "bode_ac_I_Vin_.csv"
    assert rows(csv_path)[0] == ["frequency", "I(Vin)_re", "I(Vin)_im"]
    # The source feeds both filters: about 2 mA flows out of it once both capacitors short (1 MHz).
    assert abs(response_at(csv_path, 1e6)) == pytest.approx(2e-3, rel=0.02)


@needs_sim
@pytest.mark.parametrize("probe", ["R1", "C1"])
def test_ac_device_current_probe_fails_the_study(tmp_path, capsys, probe):
    bad = ac_study("bad", "Bad", probes={"current": [probe]})
    good = ac_study("good", "Good")
    assert main(["run", str(write_config(tmp_path, [bad, good])), "--output-dir", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert f"I({probe})" in out and "cannot be probed in an AC study" in out and "0 V voltage source" in out
    assert not list(tmp_path.glob("bad_ac_*.csv"))
    assert (tmp_path / "good_ac__out.csv").is_file()


@needs_sim
def test_ac_transistor_current_fails_the_study(tmp_path, capsys):
    bjt = Path(__file__).parent / "assets" / "bjt_inverter" / "bjt_inverter.kicad_sch"
    study = ac_study(probes={"current": ["Q1:c", "V1"]}, sources=[], parameters=[{"ref": "V1", "ac": "1"}])
    assert main(["run", str(write_config(tmp_path, [study], project=bjt)), "--output-dir", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "I(Q1:c)" in out and "I(V1)" not in out.split("cannot")[0]


@needs_sim
def test_ac_json_output(tmp_path, capsys):
    assert main(["run", "--json", str(write_config(tmp_path, [ac_study()])), "--output-dir", str(tmp_path)]) == 0
    entry = json.loads(capsys.readouterr().out)["studies"][0]
    assert entry["status"] == "ok"
    assert entry["probes"]["voltage"]["/out"] == str(tmp_path / "bode_ac__out.csv")


@needs_sim
def test_ac_missing_probe_isolated(tmp_path, capsys):
    bad = ac_study("bad", "Bad", probes={"voltage": ["/nope"]})
    good = ac_study("good", "Good")
    assert main(["run", str(write_config(tmp_path, [bad, good])), "--output-dir", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "/nope" in out and (tmp_path / "good_ac__out.csv").is_file()
    assert not (tmp_path / "bad_ac__nope.csv").exists()


@needs_sim
def test_ac_failure_isolated_from_op(tmp_path, capsys, monkeypatch):
    real = cli.run_ngspice

    def fail_ac(netlist, description, *args, **kwargs):
        if description == "AC analysis":
            raise RuntimeError("ngspice could not complete the AC analysis.\nsimulated failure output")
        return real(netlist, description, *args, **kwargs)

    monkeypatch.setattr(cli, "run_ngspice", fail_ac)
    op = {"id": "op", "name": "Bias", "type": "op", "probes": {"voltage": ["/out"]}, "sources": [SOURCE_IN]}
    assert main(["run", str(write_config(tmp_path, [ac_study(), op])), "--output-dir", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "simulated failure output" in out and "/out: 0" in out


def test_ac_shares_the_clash_rule():
    studies = [ac_study("a1"), ac_study("b2")]
    names = cli.plan_csv_names(studies)
    assert names[("a1", "voltage", "/out")] == "bode_ac__out_a1.csv"
    assert names[("b2", "voltage", "/out")] == "bode_ac__out_b2.csv"


@needs_sim
def test_ac_accepted_in_a_tran_study(tmp_path):
    source = {**SOURCE_IN, "stimulus": {"type": "PULSE", "params": {"v1": 0, "v2": 1, "pw": "1m"}}}
    without = {k: v for k, v in source.items() if k != "AC"}
    tran = {"type": "tran", "probes": {"voltage": ["/out"]}, "analysis": {"tstep": "10u", "tstop": "2m"}}
    with_ac = cli.run_transient(RC_NETLIST, tran["probes"], tran["analysis"], [], [source])
    without_ac = cli.run_transient(RC_NETLIST, tran["probes"], tran["analysis"], [], [without])
    assert with_ac == without_ac


@needs_sim
def test_part_ac_phase_applied(tmp_path):
    """A V source in the netlist copy gets `AC 1 90`; the response turns by 90 degrees."""
    netlist = tmp_path / "rc_with_source.cir"
    netlist.write_text(RC_NETLIST.read_text().replace(".end", "V1 /in GND DC 0 AC 1\n.end"))
    analysis = {"variation": "lin", "points": 1, "fstart": "1k", "fstop": "1k"}
    plain = cli.run_ac(netlist, {"voltage": ["/out"]}, analysis)["voltage"]["/out"][0][1]
    turned = cli.run_ac(
        netlist, {"voltage": ["/out"]}, analysis, [{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}]
    )["voltage"]["/out"][0][1]
    assert turned == pytest.approx(plain * 1j, abs=1e-9)
    work = tmp_path / "work"
    work.mkdir()
    prepared = cli._prepare_netlist(
        netlist, cli.ac_directive(analysis), [{"ref": "V1", "ac": {"mag": "1", "phase": "90"}}], str(work)
    )
    assert any(line.startswith("V1 ") and "AC 1 90" in line for line in prepared.read_text().splitlines())


# --- sallen_key: a second-order active filter with an external op-amp model ---

SK_R, SK_C1, SK_C2 = 10e3, 22e-9, 47e-9
SK_F0 = 1 / (2 * math.pi * SK_R * math.sqrt(SK_C1 * SK_C2))  # about 495 Hz
SK_Q = math.sqrt(SK_R * SK_R * SK_C1 * SK_C2) / (SK_C1 * 2 * SK_R)  # about 0.73


def sallen_ideal(frequency):
    """The ideal unity-gain Sallen-Key low-pass at ``frequency``."""
    s = 2j * math.pi * frequency
    w = 2 * math.pi * SK_F0
    return w * w / (s * s + s * w / SK_Q + w * w)


def sallen_run(sallen_project, tmp_path):
    """Run the asset's own Bode study; return [(frequency, complex response)] of /OUT."""
    config = sallen_project.with_suffix(".json")
    out = tmp_path / "out"
    assert main(["run", "--study-id", "bode", "--output-dir", str(out), str(config)]) == 0
    return [(float(f), complex(float(re), float(im))) for f, re, im in rows(out / "bode_ac__OUT.csv")[1:]]


@needs_sim
def test_sallen_key_matches_the_ideal_response(sallen_project, tmp_path, capsys):
    """Up to 10 kHz the op-amp is near ideal: magnitude within 0.1 dB and phase within 1.5 degrees."""
    response = sallen_run(sallen_project, tmp_path)
    checked = [(f, v) for f, v in response if 9.99 <= f <= 1.001e4]
    assert len(checked) == 151  # 50 points per decade from 10 Hz to 10 kHz
    for frequency, value in checked:
        ideal = sallen_ideal(frequency)
        assert 20 * math.log10(abs(value)) == pytest.approx(20 * math.log10(abs(ideal)), abs=0.1), frequency
        phase_error = math.degrees(cmath.phase(value / ideal))
        assert abs(phase_error) < 1.5, frequency


@needs_sim
def test_sallen_key_corner_and_slope(sallen_project, tmp_path):
    """Near f0 the gain is Q (about -2.7 dB) and the phase -90 degrees; the skirt falls 40 dB per decade."""
    response = sallen_run(sallen_project, tmp_path)
    at = lambda f: min(response, key=lambda row: abs(math.log10(row[0] / f)))[1]  # noqa: E731
    corner = at(SK_F0)
    assert 20 * math.log10(abs(corner)) == pytest.approx(20 * math.log10(abs(sallen_ideal(SK_F0))), abs=0.15)
    assert math.degrees(cmath.phase(corner)) == pytest.approx(-90, abs=2)
    skirt = 20 * math.log10(abs(at(1e4)) / abs(at(1e3)))  # one decade above the corner
    assert skirt == pytest.approx(-40, abs=1)


@needs_sim
def test_sallen_key_phase_unwraps_through_the_stopband(sallen_project):
    """Above about 20 kHz the response leaks through C2 and the op-amp; the kept phase falls past -180
    degrees without a 360-degree jump, and the bias point is near 0 V."""
    root = sallen_project.parent.parent
    relative = sallen_project.relative_to(root).as_posix()
    scratch = root / "scratch"
    scratch.mkdir()
    store = RunStore(scratch)
    result = projects.run_project_study(root, relative, "bode", store)
    assert result["status"] == "ok", result
    run = store.get(result["run_id"])
    phase = list(run.probe("/OUT").phase)
    assert -180 < phase[0] <= 180
    assert min(phase) < -270
    assert all(abs(b - a) < 180 for a, b in zip(phase, phase[1:]))
    bias = projects.run_project_study(root, relative, "bias", store)
    assert abs(bias["probes"]["voltage"]["/OUT"]) < 1e-3
