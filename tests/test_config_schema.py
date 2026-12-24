"""The config format: its version, unknown-key rejection, the published JSON Schema and the server's stamping."""

import copy
import json
import shutil
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from spiceanalyst import config_format as fmt
from spiceanalyst import harness, simulator
from spiceanalyst.cli import PROBE_KINDS, ConfigError, load_config, main, validate_config
from spiceanalyst.web import projects

ASSETS = Path(__file__).parent / "assets"
SCHEMA_PATH = Path(fmt.__file__).parent / "schemas" / fmt.SCHEMA_FILE
DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def base_config() -> dict:
    return {
        "project": "demo",
        "studies": [{"id": "op", "name": "Bias", "type": "op", "probes": {"voltage": ["/Vout"], "current": []}}],
    }


def tran_study() -> dict:
    return {
        "id": "step", "name": "Step", "type": "tran", "probes": ["/Vout"], "analysis": {"tstep": "1u", "tstop": "1m"},
    }


def ac_study() -> dict:
    return {
        "id": "bode", "name": "Bode", "type": "ac", "probes": ["/Vout"],
        "analysis": {"variation": "dec", "points": 10, "fstart": "10", "fstop": "100k"},
    }


def repository_configs() -> list[Path]:
    return sorted(ASSETS.rglob("*.json"))


def accepted(config: dict) -> bool:
    try:
        validate_config(config)
    except ConfigError:
        return False
    return True


# --- format version ---------------------------------------------------------------------------------


@pytest.mark.parametrize("version", [None, 1])
def test_current_or_missing_format_version_is_accepted(version):
    config = base_config()
    if version is not None:
        config["format_version"] = version
    validate_config(config)


def test_newer_format_names_both_and_says_to_update():
    config = {**base_config(), "format_version": 2}
    with pytest.raises(ConfigError, match=r"format 2.*up to format 1.*update spiceanalyst"):
        validate_config(config)


def test_newer_format_wins_over_unknown_keys():
    config = {**base_config(), "format_version": 2, "future_thing": True}
    config["studies"][0]["sparkle"] = 1
    with pytest.raises(ConfigError, match="update spiceanalyst"):
        validate_config(config)


@pytest.mark.parametrize("value, shown", [("1", '"1"'), (0, "0"), (-1, "-1"), (True, "true"), (1.5, "1.5"), (None, "null")])
def test_invalid_format_version_names_the_field_and_value(value, shown):
    with pytest.raises(ConfigError) as caught:
        validate_config({**base_config(), "format_version": value})
    assert "format_version" in str(caught.value) and shown in str(caught.value)


def test_run_refuses_newer_format_before_running(tmp_path, capsys):
    config = tmp_path / "c.json"
    config.write_text(json.dumps({**base_config(), "format_version": 2}), encoding="utf-8")
    assert main(["run", str(config)]) == 1
    assert "update spiceanalyst" in capsys.readouterr().err


def test_load_config_refuses_newer_format(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({**base_config(), "format_version": 2}), encoding="utf-8")
    with pytest.raises(ConfigError, match="format 2"):
        load_config(path)


def test_schema_reference_must_be_a_string():
    validate_config({**base_config(), "$schema": fmt.schema_url(1)})
    with pytest.raises(ConfigError, match=r"\$schema"):
        validate_config({**base_config(), "$schema": 1})


def test_own_schema_url_detection():
    assert fmt.is_own_schema_url(fmt.schema_url(1)) and fmt.is_own_schema_url(fmt.schema_url(7))
    assert not fmt.is_own_schema_url("https://example.com/config-v1.schema.json")
    assert not fmt.is_own_schema_url(None)
    assert SCHEMA["$id"] == fmt.schema_url(fmt.CONFIG_FORMAT)


# --- unknown keys -----------------------------------------------------------------------------------


def test_misspelled_study_key_suggests_the_right_one():
    study = tran_study()
    study["analysys"] = study.pop("analysis")
    with pytest.raises(ConfigError) as caught:
        validate_config({"project": "p", "studies": [study]})
    assert all(text in str(caught.value) for text in ("'Step'", "'analysys'", "did you mean 'analysis'?"))


def test_misspelled_top_level_key():
    config = base_config()
    config["study"] = config.pop("studies")
    with pytest.raises(ConfigError, match="'study'.*did you mean 'studies'"):
        validate_config(config)


def test_no_close_match_lists_the_accepted_keys():
    config = base_config()
    config["studies"][0]["plots"] = []
    with pytest.raises(ConfigError) as caught:
        validate_config(config)
    assert "'plots'" in str(caught.value) and "did you mean" not in str(caught.value)
    assert all(repr(key) in str(caught.value) for key in fmt.STUDY_KEYS)


def test_unknown_analysis_key_names_study_and_place():
    study = ac_study()
    study["analysis"]["fstep"] = 1
    with pytest.raises(ConfigError, match=r"'Bode'.*'fstep' in 'analysis'"):
        validate_config({"project": "p", "studies": [study]})


def test_analysis_on_op_study_is_refused():
    config = base_config()
    config["studies"][0]["analysis"] = {"tstep": "1u", "tstop": "1m"}
    with pytest.raises(ConfigError, match="'Bias'.*op.*no 'analysis'"):
        validate_config(config)


@pytest.mark.parametrize("entry, text", [
    ({"ref": "R1", "vlaue": "1k"}, "did you mean 'value'"),
    ({"ref": "R1", "DC": "1", "extra": 1}, "'extra' in 'parameters[0]'"),
    ({"model": "Q", "params": {"bf": "100"}, "ref2": 1}, "'ref2'"),
    ({"param": "n", "value": "2", "note": "x"}, "'note'"),
])
def test_unknown_parameter_entry_keys(entry, text):
    config = base_config()
    config["studies"][0]["parameters"] = [entry]
    with pytest.raises(ConfigError, match="unknown key") as caught:
        validate_config(config)
    assert text in str(caught.value)


def test_part_entry_accepts_dc_and_ac_in_any_case():
    config = base_config()
    config["studies"][0]["parameters"] = [{"ref": "V1", "Dc": "5", "aC": {"mag": "1", "phase": "90"}}]
    validate_config(config)


def test_unknown_source_stimulus_and_sweep_keys():
    study = tran_study()
    study["sources"] = [{"name": "in", "type": "V", "nets": ["a", "b"], "DCC": 1}]
    with pytest.raises(ConfigError, match="source 'in'.*unknown key 'DCC'"):
        validate_config({"project": "p", "studies": [study]})
    study["sources"] = [{"name": "in", "type": "V", "nets": ["a", "b"], "stimulus": {"type": "SIN", "parms": {}}}]
    with pytest.raises(ConfigError, match="'parms' in 'stimulus'"):
        validate_config({"project": "p", "studies": [study]})
    del study["sources"]
    study["sweep"] = [{"targets": [{"param": "n"}], "start": 1, "stop": 3, "step": 1, "stpe": 1}]
    with pytest.raises(ConfigError, match="'stpe' in 'sweep\\[0\\]'"):
        validate_config({"project": "p", "studies": [study]})


def test_descriptions_are_accepted_whatever_their_value():
    config = {**base_config(), "description": ["any", {"thing": 1}]}
    config["studies"][0]["description"] = 5
    validate_config(config)


def test_every_repository_config_is_accepted():
    configs = repository_configs()
    assert configs
    for path in configs:
        validate_config(load_config(path))


# --- the schema -------------------------------------------------------------------------------------


def test_schema_is_a_valid_draft_2020_12_schema():
    Draft202012Validator.check_schema(SCHEMA)
    assert SCHEMA["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def _props(definition: dict) -> set[str]:
    names = set(definition.get("properties", {}))
    case_blind = {"^[dD][cC]$": "dc", "^[aA][cC]$": "ac"}
    return names | {case_blind[pattern] for pattern in definition.get("patternProperties", {})}


def test_schema_keys_equal_the_known_keys():
    defs = SCHEMA["$defs"]
    assert _props(SCHEMA) == set(fmt.TOP_LEVEL_KEYS)
    assert _props(defs["study"]) == set(fmt.STUDY_KEYS)
    assert _props(defs["tranAnalysis"]) == set(fmt.TRAN_ANALYSIS_KEYS)
    assert _props(defs["acAnalysis"]) == set(fmt.AC_ANALYSIS_KEYS)
    assert _props(defs["partEntry"]) == set(fmt.PART_ENTRY_KEYS)
    assert _props(defs["modelEntry"]) == set(fmt.MODEL_ENTRY_KEYS)
    assert _props(defs["paramEntry"]) == set(fmt.PARAM_ENTRY_KEYS)
    assert _props(defs["source"]) == set(fmt.SOURCE_KEYS)
    assert _props(defs["stimulus"]) == set(fmt.STIMULUS_KEYS)
    assert _props(defs["axis"]) == set(fmt.SWEEP_AXIS_KEYS)
    assert _props(defs["target"]) == set(fmt.SWEEP_TARGET_KEYS)
    assert set(SCHEMA["properties"]["simulator"]["properties"]) == set(simulator.SIMULATOR_KEYS)
    assert set(defs["probes"]["oneOf"][1]["properties"]) == set(PROBE_KINDS)


def test_schema_values_equal_the_known_values():
    assert set(SCHEMA["properties"]["simulator"]["properties"]["compatibility"]["enum"]) == set(simulator.COMPATIBILITY_VALUES)
    assert set(SCHEMA["$defs"]["stimulus"]["properties"]["type"]["enum"]) == set(harness.STIMULUS_FUNCTIONS)
    assert SCHEMA["properties"]["format_version"]["maximum"] == fmt.CONFIG_FORMAT


def test_schema_accepts_every_repository_config():
    validator = Draft202012Validator(SCHEMA)
    for path in repository_configs():
        assert not list(validator.iter_errors(json.loads(path.read_text(encoding="utf-8")))), path.name


def test_schema_accepts_the_configs_the_server_creates_and_writes(tmp_path):
    root = tmp_path / "root"
    shutil.copytree(ASSETS / "basic_R_divider", root / "basic_R_divider")
    (root / "basic_R_divider" / "basic_R_divider.json").unlink()
    created = projects.create_config(root, DIVIDER)
    assert not list(Draft202012Validator(SCHEMA).iter_errors(created["config"]))


def _mutated(mutate) -> dict:
    config = {"project": "p", "studies": [tran_study(), ac_study(), {**base_config()["studies"][0], "id": "op"}]}
    mutate(config)
    return config


STRUCTURAL_ERRORS = {
    "missing project": lambda c: c.pop("project"),
    "missing studies": lambda c: c.pop("studies"),
    "empty studies": lambda c: c.update(studies=[]),
    "study without id": lambda c: c["studies"][0].pop("id"),
    "study without probes": lambda c: c["studies"][0].pop("probes"),
    "unknown study type": lambda c: c["studies"][0].update(type="noise"),
    "unknown top-level key": lambda c: c.update(studie=[]),
    "unknown study key": lambda c: c["studies"][0].update(plots=1),
    "tran without tstop": lambda c: c["studies"][0]["analysis"].pop("tstop"),
    "tran without analysis": lambda c: c["studies"][0].pop("analysis"),
    "unknown tran analysis key": lambda c: c["studies"][0]["analysis"].update(fstep=1),
    "ac variation log": lambda c: c["studies"][1]["analysis"].update(variation="log"),
    "ac points zero": lambda c: c["studies"][1]["analysis"].update(points=0),
    "ac without fstop": lambda c: c["studies"][1]["analysis"].pop("fstop"),
    "op with analysis": lambda c: c["studies"][2].update(analysis={"tstep": 1, "tstop": 2}),
    "format 2": lambda c: c.update(format_version=2),
    "format 0": lambda c: c.update(format_version=0),
    "format string": lambda c: c.update(format_version="1"),
    "schema not a string": lambda c: c.update({"$schema": 1}),
    "probes of a wrong kind": lambda c: c["studies"][0].update(probes={"power": []}),
    "source with one net": lambda c: c["studies"][0].update(sources=[{"name": "a", "type": "V", "nets": ["x"]}]),
    "unknown simulator key": lambda c: c.update(simulator={"speed": 1}),
    "unknown simulator mode": lambda c: c.update(simulator={"compatibility": "xx"}),
}


@pytest.mark.parametrize("name", list(STRUCTURAL_ERRORS))
def test_structural_errors_are_rejected_by_both(name):
    config = _mutated(STRUCTURAL_ERRORS[name])
    assert not accepted(config), name
    assert list(Draft202012Validator(SCHEMA).iter_errors(config)), name


def test_the_unmutated_table_config_is_accepted_by_both():
    config = _mutated(lambda c: None)
    assert accepted(config)
    assert not list(Draft202012Validator(SCHEMA).iter_errors(config))


def test_spiceanalyst_schema_prints_the_file(capsys):
    assert main(["schema"]) == 0
    printed = capsys.readouterr().out
    assert printed == SCHEMA_PATH.read_text(encoding="utf-8")
    assert json.loads(printed)["$id"] == fmt.schema_url(1)


# --- the server writes the format -------------------------------------------------------------------


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    shutil.copytree(ASSETS / "basic_R_divider", base / "basic_R_divider")
    return base


def config_file(root: Path) -> Path:
    return root / DIVIDER.replace(".kicad_sch", ".json")


def written(root: Path) -> dict:
    return json.loads(config_file(root).read_text(encoding="utf-8"))


def test_create_writes_schema_and_format_first(root):
    config_file(root).unlink()
    created = projects.create_config(root, DIVIDER)
    on_disk = written(root)
    assert list(on_disk)[:3] == ["$schema", "format_version", "project"]
    assert on_disk["$schema"] == fmt.schema_url(1) and on_disk["format_version"] == 1
    assert created["config"] == on_disk
    validate_config(on_disk)


def _save(root: Path, edit) -> None:
    loaded = projects.load_project_config(root, DIVIDER)
    config = copy.deepcopy(loaded["config"])
    edit(config)
    projects.save_project_config(root, DIVIDER, config, loaded["version"])


def test_save_stamps_the_format_without_adding_a_schema(root):
    assert "format_version" not in written(root) and "$schema" not in written(root)
    _save(root, lambda config: None)
    on_disk = written(root)
    assert on_disk["format_version"] == 1 and "$schema" not in on_disk
    assert list(on_disk)[0] == "format_version"


def test_save_keeps_a_foreign_schema(root):
    _save(root, lambda config: config.update({"$schema": "https://example.com/mine.json"}))
    assert written(root)["$schema"] == "https://example.com/mine.json"
    assert list(written(root))[:2] == ["$schema", "format_version"]


def test_save_updates_spiceanalysts_own_schema_for_another_format(root):
    _save(root, lambda config: config.update({"$schema": fmt.schema_url(0)}))
    assert written(root)["$schema"] == fmt.schema_url(fmt.CONFIG_FORMAT)


def test_save_cannot_write_a_newer_format(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_bytes()
    with pytest.raises(projects.InvalidConfig, match="update spiceanalyst"):
        projects.save_project_config(root, DIVIDER, {**loaded["config"], "format_version": 2}, loaded["version"])
    assert config_file(root).read_bytes() == before


def test_load_of_a_newer_format_fails_and_leaves_the_file(root):
    config_file(root).write_text(json.dumps({**written(root), "format_version": 2}), encoding="utf-8")
    before = config_file(root).read_bytes()
    with pytest.raises(projects.InvalidConfig, match="format 2.*update spiceanalyst"):
        projects.load_project_config(root, DIVIDER)
    assert config_file(root).read_bytes() == before


def test_saved_version_matches_the_stamped_bytes(root):
    """The page compares versions, not content, so its own stamped save is not an outside change."""
    loaded = projects.load_project_config(root, DIVIDER)
    saved = projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert saved["version"] == projects.version_of(config_file(root))
    projects.save_project_config(root, DIVIDER, loaded["config"], saved["version"])


def test_a_stamped_save_is_not_seen_as_an_outside_change(root, tmp_path):
    """The page holds the config it sent (no format_version) and the saved version; the watcher's event for the
    stamped file carries that same version, so the page's change detection ignores it."""
    from fastapi.testclient import TestClient

    from spiceanalyst.web.server import create_app
    from tests.test_web_sync import _config_action

    client = TestClient(create_app(root))
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert "format_version" not in loaded["config"]
    saved = client.put(
        "/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": loaded["version"]},
        headers={"X-Spiceanalyst-Page": "mypage0000000001"},
    ).json()
    assert written(root)["format_version"] == 1
    after = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert after["version"] == saved["version"]
    held = {"pageId": "mypage0000000001", "project": DIVIDER, "version": saved["version"], "unsaved": False}
    event = {"project": DIVIDER, "version": after["version"], "origin": None}
    assert _config_action(tmp_path, watcher={"event": event, **held}) == {"watcher": "ignore"}
