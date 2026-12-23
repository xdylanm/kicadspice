"""Stimulus preview: windows framed by the stimulus's own timing, simulated by ngspice."""

import pytest

from kicadspice.harness import STIMULUS_FUNCTIONS, render_source
from kicadspice.preview import PreviewError, preview_netlist, preview_stimulus
from tests.support import needs_sim

PULSE = {"type": "PULSE", "params": {"v1": 0, "v2": 5, "td": "1u", "tr": "10n", "tf": "10n", "pw": "2u", "per": "5u"}}
MINIMAL = {
    "PULSE": {"params": {"v1": 0, "v2": 1}},
    "SIN": {"params": {"vo": 0, "va": 1}},
    "EXP": {"params": {"v1": 0, "v2": 1}},
    "PWL": {"points": [[0, 0]]},
    "SFFM": {"params": {"vo": 0, "va": 1}},
    "AM": {"params": {"vo": 0, "vmo": 1}},
    "TRNOISE": {"params": {"na": "1m", "nt": "1u"}},
    "TRRANDOM": {"params": {"type": 1, "ts": "10u"}},
}


def test_netlist_writes_assumed_defaults_and_window():
    text = preview_netlist({"type": "SIN", "params": {"vo": 0, "va": 1}})
    assert "Vpreview n 0 DC 0 SIN(0 1 1k)" in text
    assert ".param kicadspice_preview_w={kicadspice_preview_td + 1/kicadspice_preview_f}" in text
    assert ".tran {kicadspice_preview_ks} {kicadspice_preview_kw} 0 {kicadspice_preview_ks}" in text


def test_assumed_defaults_stay_out_of_the_harness():
    source = {"name": "s", "type": "V", "nets": ["a", "0"], "stimulus": {"type": "SIN", "params": {"vo": 0, "va": 1}}}
    assert render_source(source).endswith(" SIN(0 1)")


def test_invalid_stimulus_is_a_preview_error(tmp_path):
    with pytest.raises(PreviewError, match="'va'.*'1 AC 1'"):
        preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": 0, "va": "1 AC 1"}})
    with pytest.raises(PreviewError, match="'DC'"):
        preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": 0, "va": 1}}, dc="5 AC 1")


@needs_sim
def test_pulse_window_is_one_period(tmp_path):
    result = preview_stimulus(tmp_path, PULSE, width=2000)
    assert (result["t0"], result["t1"]) == (0, pytest.approx(6e-6))
    assert (min(result["values"]), max(result["values"])) == (0, pytest.approx(5))
    rises = sum(1 for a, b in zip(result["values"], result["values"][1:]) if a < 2.5 <= b)
    assert rises == 1
    assert list(tmp_path.iterdir()) == []


@needs_sim
def test_pwl_window_ends_at_last_point(tmp_path):
    result = preview_stimulus(tmp_path, {"type": "PWL", "points": [[0, 0], ["1u", 5], ["3u", 5], ["4u", 0]]})
    assert result["t1"] == pytest.approx(4e-6)
    repeated = preview_stimulus(tmp_path, {"type": "PWL", "points": [[0, 0], ["1u", 5], ["4u", 0]], "params": {"r": "1u", "td": "2u"}})
    assert repeated["t1"] == pytest.approx(2e-6 + 4e-6 + 3e-6)


@needs_sim
def test_sine_with_assumed_frequency_shows_one_period(tmp_path):
    result = preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": 0, "va": 1}}, width=2000)
    assert result["t1"] == pytest.approx(1e-3)
    values = result["values"]
    inner = values[10:-10]
    assert sum(1 for a, b in zip(inner, inner[1:]) if a < 0 <= b) == 0  # no upward crossing inside
    assert max(values) == pytest.approx(1, abs=1e-3) and min(values) == pytest.approx(-1, abs=1e-3)


@needs_sim
def test_am_carrier_is_sampled_finely(tmp_path):
    result = preview_stimulus(tmp_path, {"type": "AM", "params": {"vo": 0, "vmo": 1}}, width=2000)
    assert result["t1"] == pytest.approx(200e-6)
    assert not result["decimated"]
    assert max(b - a for a, b in zip(result["time"], result["time"][1:])) <= 0.1e-6 * (1 + 1e-6)


@needs_sim
@pytest.mark.parametrize("name", list(STIMULUS_FUNCTIONS))
def test_every_function_previews(tmp_path, name):
    result = preview_stimulus(tmp_path, {"type": name, **MINIMAL[name]}, dc="0")
    assert result["t1"] > result["t0"] == 0
    assert len(result["time"]) >= 2
    assert result["random"] is (name in ("TRNOISE", "TRRANDOM"))


@needs_sim
def test_simulator_error_is_a_preview_error(tmp_path):
    with pytest.raises(PreviewError, match="ngspice"):
        preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": 0, "va": 1, "f": "{1+}"}})


@needs_sim
def test_preview_ignores_home_init_file(tmp_path, monkeypatch):
    import kicadspice.preview as preview_module

    home = tmp_path / "home"
    home.mkdir()
    (home / ".spiceinit").write_text("set ngbehavior=lt\n")
    monkeypatch.setenv("HOME", str(home))
    logs = []
    real = preview_module.run_ngspice

    def recording(netlist, description, timeout=300.0, init="", **kwargs):
        try:
            return real(netlist, description, timeout=timeout, init=init)
        finally:
            logs.append(netlist.with_suffix(".log").read_text(errors="ignore"))

    monkeypatch.setattr(preview_module, "run_ngspice", recording)
    preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": 0, "va": 1}})
    assert "No compatibility mode selected" in logs[0]


# --- .param values in scope ---------------------------------------------------------------

OFFSET_SINE = {"type": "SIN", "params": {"vo": "{offset}", "va": 1, "f": "1k"}}


def _centre(result):
    return (max(result["values"]) + min(result["values"])) / 2


def test_netlist_writes_only_the_params_used():
    params = {"offset": "{base*2}", "base": "0.25", "gain": "{myfunc(3)}"}
    text = preview_netlist(OFFSET_SINE, 0, params)
    assert ".param offset={base*2}" in text and ".param base=0.25" in text
    assert "gain" not in text and "myfunc" not in text


def test_netlist_matches_names_without_regard_to_case():
    text = preview_netlist(OFFSET_SINE, 0, {"OFFSET": "1", "Other": "2"})
    assert ".param OFFSET=1" in text and "Other" not in text


def test_netlist_follows_dc():
    assert ".param bias=2" in preview_netlist({"type": "SIN", "params": {"vo": 0, "va": 1}}, "{bias}", {"bias": "2"})


def test_reserved_prefix_and_bad_values_are_rejected(tmp_path):
    for params in ({"kicadspice_preview_w": "1"}, {"KicadSpice_Preview_x": "1"}, {"offset": "1\n.end"}, {"a b": "1"}):
        with pytest.raises(PreviewError):
            preview_netlist(OFFSET_SINE, 0, params)
    with pytest.raises(PreviewError, match="kicadspice_preview_w"):
        preview_stimulus(tmp_path, OFFSET_SINE, params={"kicadspice_preview_w": "1"})


@needs_sim
def test_stimulus_uses_a_param(tmp_path):
    result = preview_stimulus(tmp_path, OFFSET_SINE, params={"offset": "0.5"})
    assert (min(result["values"]), max(result["values"])) == (pytest.approx(-0.5, abs=1e-2), pytest.approx(1.5, abs=1e-2))
    assert list(tmp_path.iterdir()) == []


@needs_sim
def test_param_chain_and_case(tmp_path):
    result = preview_stimulus(tmp_path, OFFSET_SINE, params={"offset": "{base*2}", "base": "0.25"})
    assert _centre(result) == pytest.approx(0.5, abs=1e-2)
    assert _centre(preview_stimulus(tmp_path, OFFSET_SINE, params={"OFFSET": "0.25"})) == pytest.approx(0.25, abs=1e-2)


@needs_sim
def test_dc_uses_a_param(tmp_path):
    result = preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": 0, "va": 1, "f": "1k"}}, dc="{bias}", params={"bias": "2"})
    assert result["values"][0] == pytest.approx(0, abs=1e-6)  # the transient value is the SIN's; DC only sets the operating point


@needs_sim
def test_unused_unevaluable_param_is_ignored(tmp_path):
    result = preview_stimulus(tmp_path, OFFSET_SINE, params={"offset": "0", "gain": "{myfunc(3)}"})
    assert max(result["values"]) == pytest.approx(1, abs=1e-2)


@needs_sim
def test_user_params_named_like_the_old_internals_do_not_clash(tmp_path):
    result = preview_stimulus(tmp_path, OFFSET_SINE, params={"offset": "{p_vo}", "p_vo": "0.5", "kw": "7", "ks": "9", "p_w": "3"})
    assert _centre(result) == pytest.approx(0.5, abs=1e-2) and result["t1"] == pytest.approx(1e-3)


@needs_sim
def test_undefined_param_is_named(tmp_path):
    with pytest.raises(PreviewError) as error:
        preview_stimulus(tmp_path, {"type": "SIN", "params": {"vo": "{Offset}", "va": 1, "f": "1k"}}, params={"other": "1"})
    assert str(error.value) == "Parameter 'Offset' is not defined in this study or its netlist."
