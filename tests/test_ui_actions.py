"""The UI action catalogue and its validation."""

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from spiceanalyst import ui_actions
from spiceanalyst.web.server import create_app

NAMES = ["select_study", "add_tile", "close_tile", "add_trace", "remove_trace", "show_trace", "hide_trace",
         "show_ac_parts", "set_ac_units", "set_x_scale", "fit", "run", "run_sweep", "cancel"]


def test_catalogue_names_and_shape():
    actions = ui_actions.load()["actions"]
    assert [a["name"] for a in actions] == NAMES
    assert len(set(NAMES)) == len(NAMES)
    for a in actions:
        assert a["target"] in ui_actions.TARGETS
        assert a["delivery"] in ui_actions.DELIVERIES
        assert a.get("tile_kind", "waveform") in ui_actions.TILE_KINDS
        assert set(a.get("study_types", [])) <= set(ui_actions.STUDY_TYPES)
        assert a["description"] and "\n" not in a["description"]
        Draft202012Validator.check_schema(a["params"])
        assert a["params"]["type"] == "object" and a["params"]["additionalProperties"] is False
    delivery = {a["name"]: a["delivery"] for a in actions}
    assert {n for n, d in delivery.items() if d == "one"} == {"run", "run_sweep", "cancel"}


def test_catalogue_served_to_the_page(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        body = client.get("/actions.json").json()
    assert [a["name"] for a in body["actions"]] == NAMES


def test_unknown_action_lists_names():
    message = ui_actions.validate("zoom_in")
    assert message and all(n in message for n in NAMES)


def test_bad_parameter_names_it_and_its_values():
    message = ui_actions.validate("set_ac_units", tile="t1", params={"magnitude": "dbu"})
    assert "magnitude" in message and "'db'" in message and "'abs'" in message


def test_missing_and_unused_targets():
    assert "tile id" in ui_actions.validate("fit")
    assert "study id" in ui_actions.validate("run")
    assert "does not take a tile" in ui_actions.validate("run", study="s", tile="t")
    assert ui_actions.validate("fit", tile="t1") is None


@pytest.mark.parametrize("action,kwargs", [
    ("set_ac_units", {"tile": "t", "params": {}}),
    ("set_ac_units", {"tile": "t", "params": {"reference_ohms": 0}}),
    ("add_trace", {"tile": "t", "params": {}}),
    ("fit", {"tile": "t", "params": {"x": 1}}),
    ("set_x_scale", {"tile": "t", "params": {"scale": "dB"}}),
    ("show_ac_parts", {"tile": "t", "params": {"probe": "/out"}}),
])
def test_invalid_params(action, kwargs):
    assert ui_actions.validate(action, **kwargs)


def test_valid_params():
    assert ui_actions.validate("add_tile", study="s", params={"traces": [{"probe": "/out"}]}) is None
    assert ui_actions.validate("set_ac_units", tile="t", params={"magnitude": "dbm", "reference_ohms": 50}) is None
    assert ui_actions.validate("run_sweep", study="s", params={"force": True}) is None


def test_describe_lists_every_action():
    text = ui_actions.describe()
    assert all(f"- {n} (" in text for n in NAMES)
