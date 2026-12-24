"""Web UI tests: project operations and the HTTP API."""

import json
import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spiceanalyst import cli
from spiceanalyst.web import projects
from spiceanalyst.web.server import create_app
from tests.support import needs_sim, run_node, symlink_or_skip

ASSETS = Path(__file__).parent / "assets"
needs_ngspice = pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice is not installed")

DIVIDER = "basic_R_divider/basic_R_divider.kicad_sch"


@pytest.fixture
def root(tmp_path):
    """A scratch project root holding copies of two assets."""
    base = tmp_path / "root"
    for name in ("basic_R_divider", "bjt_inverter"):
        shutil.copytree(ASSETS / name, base / name)
    return base


@pytest.fixture
def client(root):
    return TestClient(create_app(root))


def config_file(root: Path) -> Path:
    return root / DIVIDER.replace(".kicad_sch", ".json")


# --- root confinement -------------------------------------------------------------------


def test_resolve_inside_rejects_dotdot(root):
    with pytest.raises(projects.PathError):
        projects.resolve_inside(root, "../outside.kicad_sch")


def test_resolve_inside_rejects_symlink_escape(root, tmp_path):
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    symlink_or_skip(root / "link", outside, target_is_directory=True)
    with pytest.raises(projects.PathError):
        projects.resolve_inside(root, "link/x.kicad_sch")


def test_api_rejects_escaping_path(client, tmp_path):
    (tmp_path / "x.kicad_sch").write_text("")
    response = client.get("/api/projects/config", params={"path": "../x.kicad_sch"})
    assert response.status_code == 400
    assert "outside" in response.json()["error"]


# --- listing ----------------------------------------------------------------------------


def test_list_projects_flags(root):
    (root / "bjt_inverter" / "bjt_inverter.json").unlink()
    (root / "bjt_inverter" / "_spice" / "bjt_inverter.cir").unlink()
    listing = {p["path"]: p for p in projects.list_projects(root)}
    assert listing[DIVIDER] == {"path": DIVIDER, "has_config": True, "has_netlist": True}
    bjt = listing["bjt_inverter/bjt_inverter.kicad_sch"]
    assert bjt["has_config"] is False and bjt["has_netlist"] is False


def test_list_projects_skips_symlinked_schematics_outside_root(root, tmp_path):
    outside = tmp_path / "outside.kicad_sch"
    outside.write_text("")
    symlink_or_skip(root / "evil.kicad_sch", outside)
    (root / "evil.kicad_pro").write_text("{}")
    assert "evil.kicad_sch" not in [p["path"] for p in projects.list_projects(root)]


# --- create -----------------------------------------------------------------------------


def test_create_config_is_valid_and_runnable_by_cli(root):
    config_file(root).unlink()
    created = projects.create_config(root, DIVIDER)
    written = json.loads(config_file(root).read_text())
    assert written == created["config"]
    assert written["project"] == "basic_R_divider"
    assert [s["type"] for s in written["studies"]] == ["op"]
    cli.validate_config(written)


def test_create_config_never_overwrites(root):
    before = config_file(root).read_text()
    with pytest.raises(projects.Conflict):
        projects.create_config(root, DIVIDER)
    assert config_file(root).read_text() == before


def test_create_config_requires_schematic(root):
    with pytest.raises(projects.NotFound):
        projects.create_config(root, "nope/nope.kicad_sch")


# --- load/save --------------------------------------------------------------------------

RICH = {
    "project": "basic_R_divider.kicad_sch",
    "description": "keep me",
    "studies": [
        {"id": "op", "name": "DC", "type": "op", "probes": ["/Vout"]},
        {
            "id": "tran",
            "name": "T",
            "type": "tran",
            "probes": ["/Vout"],
            "analysis": {"tstep": 1e-6, "tstop": 1e-3},
            "sources": [{"name": "s", "type": "V", "nets": ["/Vout", "GND"]}],
        },
    ],
}


def test_round_trip_preserves_unedited_content(root):
    config_file(root).write_text(json.dumps(RICH))
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["studies"][0]["name"] = "Renamed"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    written = json.loads(config_file(root).read_text())
    expected = json.loads(json.dumps(RICH))
    expected["studies"][0]["name"] = "Renamed"
    for study in expected["studies"]:  # list-form probes are written back in the object form
        study["probes"] = {"voltage": study["probes"], "current": []}
    expected["format_version"] = 1  # a save writes the format
    assert written == expected


def test_save_invalid_config_is_not_written(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_text()
    bad = {"project": "x.kicad_sch", "studies": [loaded["config"]["studies"][0]] * 2}
    with pytest.raises(projects.InvalidConfig, match="Duplicate study id"):
        projects.save_project_config(root, DIVIDER, bad, loaded["version"])
    assert config_file(root).read_text() == before


def _with_tran_study(config: dict, analysis: dict) -> dict:
    tran = {"id": "tran", "name": "Transient", "type": "tran", "probes": ["/Vout"], "analysis": analysis}
    return {**config, "studies": [*config["studies"], tran]}


def test_save_tran_study_with_string_analysis_round_trips(root):
    loaded = projects.load_project_config(root, DIVIDER)
    config = _with_tran_study(loaded["config"], {"tstep": "1u", "tstop": "1m", "uic": True, "tstart": 0})
    projects.save_project_config(root, DIVIDER, config, loaded["version"])
    assert json.loads(config_file(root).read_text()) == {**config, "format_version": 1}


def test_save_round_trips_study_description(root):
    loaded = projects.load_project_config(root, DIVIDER)
    config = loaded["config"]
    config["studies"][0]["description"] = "Line one\nline two"
    projects.save_project_config(root, DIVIDER, config, loaded["version"])
    saved = json.loads(config_file(root).read_text())
    assert saved == {**config, "format_version": 1}
    assert saved["studies"][0]["description"] == "Line one\nline two"
    reloaded = projects.load_project_config(root, DIVIDER)
    del config["studies"][0]["description"]
    projects.save_project_config(root, DIVIDER, config, reloaded["version"])
    assert "description" not in json.loads(config_file(root).read_text())["studies"][0]


def test_save_rejects_tran_study_with_split_tstep(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_text()
    config = _with_tran_study(loaded["config"], {"tstep": "1 u", "tstop": "1m"})
    with pytest.raises(projects.InvalidConfig, match=r"'analysis\.tstep' value '1 u': not a single SPICE value"):
        projects.save_project_config(root, DIVIDER, config, loaded["version"])
    assert config_file(root).read_text() == before


def test_save_conflict_and_explicit_overwrite(root):
    loaded = projects.load_project_config(root, DIVIDER)
    external = json.loads(config_file(root).read_text())
    external["description"] = "external edit"
    config_file(root).write_text(json.dumps(external))
    with pytest.raises(projects.Conflict):
        projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert json.loads(config_file(root).read_text())["description"] == "external edit"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"], overwrite=True)
    assert json.loads(config_file(root).read_text()) == {**loaded["config"], "format_version": 1}


def test_save_returns_new_version_usable_for_next_save(root):
    loaded = projects.load_project_config(root, DIVIDER)
    saved = projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    projects.save_project_config(root, DIVIDER, loaded["config"], saved["version"])


def _restore_mtime(path: Path, stat: os.stat_result) -> None:
    """Give ``path`` the times in ``stat``, as when two writes land within one step of the file clock."""
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))


def _renamed(config: dict, name: str) -> dict:
    changed = json.loads(json.dumps(config))
    changed["studies"][0]["name"] = name
    return changed


def test_stale_save_within_one_file_time_step_is_refused(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).stat()
    external = json.loads(config_file(root).read_text())
    external["description"] = "external edit"
    config_file(root).write_text(json.dumps(external))
    _restore_mtime(config_file(root), before)
    assert config_file(root).stat().st_mtime_ns == before.st_mtime_ns
    assert projects.version_of(config_file(root)) != loaded["version"]
    with pytest.raises(projects.Conflict):
        projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert json.loads(config_file(root).read_text())["description"] == "external edit"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"], overwrite=True)
    assert json.loads(config_file(root).read_text()) == {**loaded["config"], "format_version": 1}


def test_two_saves_within_one_file_time_step_get_different_versions(root):
    loaded = projects.load_project_config(root, DIVIDER)
    first = projects.save_project_config(root, DIVIDER, _renamed(loaded["config"], "first"), loaded["version"])
    stamp = config_file(root).stat()
    second = projects.save_project_config(root, DIVIDER, _renamed(loaded["config"], "second"), first["version"])
    _restore_mtime(config_file(root), stamp)
    assert second["version"] != first["version"]
    assert projects.version_of(config_file(root)) == second["version"]
    with pytest.raises(projects.Conflict):
        projects.save_project_config(root, DIVIDER, loaded["config"], first["version"])
    projects.save_project_config(root, DIVIDER, _renamed(loaded["config"], "third"), second["version"])


def test_same_bytes_keep_the_version(root):
    loaded = projects.load_project_config(root, DIVIDER)
    saved = projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    again = projects.save_project_config(root, DIVIDER, loaded["config"], saved["version"])
    assert again["version"] == saved["version"]
    stamp = config_file(root).stat()
    os.utime(config_file(root), ns=(stamp.st_atime_ns, stamp.st_mtime_ns + 5_000_000_000))  # a touch
    assert projects.version_of(config_file(root)) == saved["version"]
    assert projects.load_project_config(root, DIVIDER)["version"] == saved["version"]


def test_save_writes_four_space_indent(root):
    loaded = projects.load_project_config(root, DIVIDER)
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert '\n    "project"' in config_file(root).read_text()


# --- netlist ----------------------------------------------------------------------------


def test_netlist_info_lists_nets_and_components(root):
    info = projects.netlist_info(root, DIVIDER)
    assert info["available"] is True
    assert "/Vout" in info["nets"]
    assert {"R1", "R2", "V1"} <= set(info["components"])


def test_netlist_info_lists_each_net_once_as_written(root):
    nets = projects.netlist_info(root, DIVIDER)["nets"]
    assert nets == ["VCC", "/Vout", "0"]
    assert len({n.lower() for n in nets}) == len(nets)


def test_netlist_info_missing_netlist(root):
    (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").unlink()
    info = projects.netlist_info(root, DIVIDER)
    assert info["available"] is False
    assert info["reason"]


def test_netlist_info_lists_models_and_their_params(tmp_path):
    shutil.copytree(ASSETS / "attenuverters", tmp_path / "attenuverters")
    info = projects.netlist_info(tmp_path, "attenuverters/attenuverters.kicad_sch")
    assert info["models"] == {name: ["r", "position"] for name in ("__RV1", "__RV2", "__RV3")}


def test_netlist_info_lists_component_values_as_written(tmp_path):
    shutil.copytree(ASSETS / "param_divider", tmp_path / "param_divider")
    info = projects.netlist_info(tmp_path, "param_divider/param_divider.kicad_sch")
    assert info["values"] == {"R1": "{n*R_base}", "R2": "{m*R_base}"}  # V1 has no value on its line


def test_netlist_info_component_values_for_divider(root):
    assert projects.netlist_info(root, DIVIDER)["values"] == {"R1": "10k", "R2": "10k"}


def test_netlist_info_branch_currents(root):
    assert projects.netlist_info(root, DIVIDER)["branch_currents"] == ["V1"]
    info = projects.netlist_info(root, INVERTER)
    assert {"Q1:c", "R1"} <= set(info["currents"])
    assert not {"Q1:c", "R1"} & set(info["branch_currents"])
    assert set(info["branch_currents"]) <= set(info["currents"])


def test_netlist_info_unavailable_has_no_branch_currents(root):
    (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").unlink()
    assert "branch_currents" not in projects.netlist_info(root, DIVIDER)


def test_netlist_info_without_models(root):
    assert projects.netlist_info(root, DIVIDER)["models"] == {}


def test_netlist_info_unavailable_has_no_models(root):
    (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").unlink()
    assert "models" not in projects.netlist_info(root, DIVIDER)


CLK_PULSE = "clk_pulse/clk_pulse.kicad_sch"


def _brace_project(tmp_path: Path) -> str:
    folder = tmp_path / "brace"
    folder.mkdir()
    (folder / "brace.kicad_sch").write_text("")
    (folder / "_spice").mkdir()
    (folder / "_spice" / "brace.cir").write_text("t\nV1 a 0 1\n.param rr=1\nXRV1 a b c POT R={2*rr} POS=0.5u\nR1 a b 1k\n.subckt POT a b c R=1 POS=0.5\nR1 a b {R}\n.ends\n.end\n")
    return "brace/brace.kicad_sch"


def test_netlist_info_component_param_values_as_written(tmp_path):
    shutil.copytree(ASSETS / "clk_pulse", tmp_path / "clk_pulse")
    params = projects.netlist_info(tmp_path, CLK_PULSE)["params"]["components"]
    assert list(params["XRV1"].items()) == [("R", "100k"), ("POS", "0.2")]
    assert "R1" not in params


def test_netlist_info_model_param_values_as_written(tmp_path):
    shutil.copytree(ASSETS / "attenuverters", tmp_path / "attenuverters")
    params = projects.netlist_info(tmp_path, "attenuverters/attenuverters.kicad_sch")["params"]["models"]
    assert list(params["__RV1"].items()) == [("r", "100k"), ("position", "0.5")]


def test_netlist_info_brace_settings_keep_braces(tmp_path):
    info = projects.netlist_info(tmp_path, _brace_project(tmp_path))
    assert list(info["params"]["components"]["XRV1"].items()) == [("R", "{2*rr}"), ("POS", "0.5u")]


def test_netlist_info_duplicate_params_first_wins(tmp_path):
    relative = _brace_project(tmp_path)
    (tmp_path / "brace" / "_spice" / "brace.cir").write_text("t\nXRV1 a b c POT R=1k r=2k POS=3\n.model M d( Is=1 is=2 )\n.end\n")
    params = projects.netlist_info(tmp_path, relative)["params"]
    assert params["components"]["XRV1"] == {"R": "1k", "POS": "3"}
    assert params["models"]["M"] == {"Is": "1"}


def test_netlist_info_unavailable_has_no_params(root):
    (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").unlink()
    assert "params" not in projects.netlist_info(root, DIVIDER)


def test_autopopulated_brace_setting_round_trips_through_parameter_path(tmp_path):
    from netlistmod import Dialect, Netlist

    relative = _brace_project(tmp_path)
    settings = projects.netlist_info(tmp_path, relative)["params"]["components"]["XRV1"]
    other = tmp_path / "other.cir"
    other.write_text("t\n.param rr=1\nXRV1 a b c POT R=5 POS=7\n.subckt POT a b c R=1 POS=0.5\nR1 a b {R}\n.ends\n.end\n")
    edited = cli._apply_parameter(Netlist.load(other, dialect=Dialect.NGSPICE), {"ref": "XRV1", "params": settings})
    assert "R={2*rr}" in edited.text and "POS=0.5u" in edited.text


def test_model_entry_round_trips_through_the_api(client):
    entry = {"model": "__RV1", "params": {"position": "0.2"}}
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    config = loaded["config"]
    config["studies"][0]["parameters"] = [entry]
    saved = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": config, "version": loaded["version"]})
    assert saved.status_code == 200
    reloaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert reloaded["config"]["studies"][0]["parameters"] == [entry]


# --- .param entries -----------------------------------------------------------------------

PARAM_DIVIDER = "param_divider/param_divider.kicad_sch"
PARAM_STARTER = [{"param": "n", "value": "2"}, {"param": "m", "value": "2"}, {"param": "R_base", "value": "10k"}]


def test_netlist_info_lists_param_defs_in_order(tmp_path):
    shutil.copytree(ASSETS / "param_divider", tmp_path / "param_divider")
    defs = projects.netlist_info(tmp_path, PARAM_DIVIDER)["param_defs"]
    assert list(defs.items()) == [("n", "2"), ("m", "2"), ("R_base", "10k")]


def test_netlist_info_param_defs_keep_braces(tmp_path):
    shutil.copytree(ASSETS / "sallen_key_param", tmp_path / "sallen_key_param")
    defs = projects.netlist_info(tmp_path, "sallen_key_param/sallen_key_param.kicad_sch")["param_defs"]
    assert defs["n"] == "{sqrt(2)}" and list(defs) == ["R", "C", "m", "n"]


def test_netlist_info_without_param_defs(root):
    assert projects.netlist_info(root, DIVIDER)["param_defs"] == {}


def test_netlist_info_param_defined_twice(tmp_path):
    relative = _brace_project(tmp_path)
    (tmp_path / "brace" / "_spice" / "brace.cir").write_text("t\n.param n=2\nR1 a 0 1k\n.param N={2*m}\n.end\n")
    assert projects.netlist_info(tmp_path, relative)["param_defs"] == {"n": "{2*m}"}


def test_create_config_starts_with_the_netlists_params(tmp_path):
    shutil.copytree(ASSETS / "param_divider", tmp_path / "param_divider")
    config_path = tmp_path / "param_divider" / "param_divider.json"
    config_path.unlink()
    created = projects.create_config(tmp_path, PARAM_DIVIDER)
    assert created["config"]["studies"][0]["parameters"] == PARAM_STARTER
    cli.validate_config(json.loads(config_path.read_text()))


def test_create_config_without_params_or_netlist_has_no_parameters(root):
    config_file(root).unlink()
    assert "parameters" not in projects.create_config(root, DIVIDER)["config"]["studies"][0]
    (root / "bjt_inverter" / "bjt_inverter.json").unlink()
    (root / "bjt_inverter" / "_spice" / "bjt_inverter.cir").unlink()
    created = projects.create_config(root, "bjt_inverter/bjt_inverter.kicad_sch")
    assert "parameters" not in created["config"]["studies"][0]


def test_param_entry_round_trips_through_the_api(client):
    entry = {"param": "n", "value": "3"}
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    config = loaded["config"]
    config["studies"][0]["parameters"] = [entry]
    saved = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": config, "version": loaded["version"]})
    assert saved.status_code == 200
    reloaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert reloaded["config"]["studies"][0]["parameters"] == [entry]
    cli.validate_config(reloaded["config"])


def test_editors_define_param_entry_helpers():
    src = _static("editors.js")
    assert 'const isParamEntry = (p) => "param" in p;' in src
    assert 'isComponentEntry(p)).map((p) => p.ref' in src  # ref suggestions ignore .param and model entries
    assert "function paramDefOptions(index)" in src and "i !== index && isParamEntry(p)" in src
    assert "function fillParamValue(parameter, text, was)" in src
    fill = src[src.index("function fillParamValue"):src.index("function fillParamValue") + 400]
    assert "sameName(was.trim(), text.trim())" in fill and '(parameter.value ?? "") !== ""' in fill
    for name in ("isParamEntry", "paramDefOptions", "fillParamValue"):
        assert name in src[src.index("return {", src.index("function useStudyEditors") if "function useStudyEditors" in src else 0):]


def test_combo_list_is_not_a_tab_stop():
    # Issue #18: a suggestion list long enough to scroll is keyboard-focusable, so Tab landed on it
    # and focus fell to the page when the input's blur removed it.
    import re
    src = _static("editors.js")
    combo = src[src.index("export const Combo"):src.index("</span>`", src.index("export const Combo"))]
    ul = re.search(r'<ul v-if="shown"[^>]*>', combo).group(0)
    assert 'tabindex="-1"' in ul and "@mousedown.prevent" in ul


def _combo_src():
    src = _static("editors.js")
    start = src.index("export const Combo")
    # the list behaviour Combo shares with ExprInput lives in listBehaviour, just above it
    return src[src.index("const listBehaviour"):src.index("export const Combo")] + src[start:src.index("</span>`", start)]


def test_combo_keyboard_highlight_scrolls_into_view():
    combo = _combo_src()
    assert 'this.activeBy = "key";' in combo[combo.index('event.key === "ArrowDown"'):]
    assert 'if (this.activeBy === "key") this.scrollToItem(item);' in combo
    assert "list.scrollTop = item.offsetTop;" in combo
    assert "list.scrollTop = item.offsetTop + item.offsetHeight - list.clientHeight;" in combo
    assert '@mousemove="hover(i)"' in combo and 'this.activeBy = "mouse"' in combo  # hovering never scrolls


def test_combo_list_elides_long_names_with_a_dwell_tip():
    import re
    combo = _combo_src()
    assert "item.scrollWidth > item.clientWidth" in combo  # tip only for elided items
    assert 'this.activeBy === "key" ? 2000 : 500' in combo
    assert '<Teleport to="body">' in combo and 'class="combo-tip"' in combo
    assert '@scroll="hideTip"' in combo and '@mouseleave="hideTip"' in combo
    css = re.sub(r"/\*.*?\*/", "", _static("app.css"), flags=re.S)
    rules = dict((s.strip(), b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css))
    assert "overflow-x: hidden" in rules[".combo-list"]
    assert "text-overflow: ellipsis" in rules[".combo-list li"] and "overflow: hidden" in rules[".combo-list li"]
    assert "position: fixed" in rules[".combo-tip"] and "pointer-events: none" in rules[".combo-tip"]


def test_combo_list_fits_inside_its_clipping_panel():
    combo = _combo_src()
    assert "if (now) this.$nextTick(this.fitBox);" in combo
    assert "this.up = tall > below && above > below;" in combo
    assert ":class=\"{ up }\"" in combo and "maxWidth: maxWidth + 'px', maxHeight: maxHeight + 'px'" in combo
    assert ".combo-list.up { top: auto; bottom: 100%;" in _static("app.css")


def test_param_entry_reset_is_an_undo_step_on_value():
    src = _static("editors.js")
    assert "paramDefValue(parameter.param) !== null" in src  # canReset
    assert "parameter.value === paramDefValue(parameter.param)" in src  # resetIsNoop
    assert "undoable(`reset ${targetOf(parameter)}`, () => { parameter.value = value; });" in src
    for old in ("resetHistory", "undoReset", "clearResetHistory"):
        assert old not in src


def _parameter_grid_template():
    src = _static("editors.js")
    start = src.index("export const ParameterGrid")
    return src[start:src.index("</div>`,", start)]


def test_parameter_grid_replaces_the_add_buttons():
    app = _static("app.js")
    assert '<ParameterGrid :entries="study.parameters || []" :editors="parameterEditors" @edit="editParameters" />' in app
    for gone in ("+ Add parameter", "+ Add model parameter", "+ Add .param", "+ param<", 'class="param"', "addParamEntry"):
        assert gone not in app, gone
    grid = _parameter_grid_template()
    assert 'placeholder="+ new"' in grid and ':notes="editors.addRowOptions.value.notes"' in grid
    assert 'placeholder="+ param"' in grid
    assert '<Combo v-if="!line.fixed" :model-value="line.label || line.name"' in grid  # a .param's name cell is blank


def test_parameter_grid_entry_controls():
    grid = _parameter_grid_template()
    assert 'class="kind-badge"' in grid and ':disabled="blocked(entry, k)"' in grid
    assert ":aria-label=\"'Kind of' + (label(entry) || ' entry')\"" in grid
    assert ":aria-label=\"'Move entry' + label(entry)\"" in grid and '@keydown="handleKey(i, $event)"' in grid
    assert ":aria-label=\"'Remove entry' + label(entry)\"" in grid
    assert ":aria-label=\"'Remove setting ' + (line.label || line.name)\"" in grid
    assert 'aria-label="AC phase" title="AC phase in degrees"' in grid and "&ang;" in grid


def test_add_study_starts_with_the_netlists_params_only():
    src = _static("app.js")
    body = src[src.index("function addStudy(type"):src.index("function addStudyFrom")]
    assert "netlist.value.param_defs" in body and "{ param, value }" in body
    assert "netlist.value.available" in body
    assert "param_defs" not in src.replace(body, "")  # nothing is added on load or when netlist info arrives


# --- run --------------------------------------------------------------------------------


@needs_ngspice
def test_run_op_study_returns_voltage(root):
    result = projects.run_project_study(root, DIVIDER, "op")
    assert result["status"] == "ok"
    assert result["probes"]["voltage"]["/Vout"] == pytest.approx(2.5)


def test_run_rejects_unsupported_study_type(root):
    rich = json.loads(json.dumps(RICH))
    rich["studies"][1]["type"] = "noise"
    config_file(root).write_text(json.dumps(rich))
    with pytest.raises(projects.InvalidConfig, match="'noise'"):
        projects.run_project_study(root, DIVIDER, "tran")


def test_run_tran_needs_a_run_store(root):
    config_file(root).write_text(json.dumps(RICH))
    with pytest.raises(projects.BadRequest):
        projects.run_project_study(root, DIVIDER, "tran")


def test_run_unknown_study(root):
    with pytest.raises(projects.NotFound):
        projects.run_project_study(root, DIVIDER, "nope")


def test_run_reports_error_for_absent_probe(root, monkeypatch):
    def failing(*_args, **_kwargs):
        raise LookupError("Node '/X' is not present in the operating-point results.")

    monkeypatch.setattr(cli, "run_operating_point", failing)
    result = projects.run_project_study(root, DIVIDER, "op")
    assert result["status"] == "error"
    assert "/X" in result["error"]


# --- HTTP -------------------------------------------------------------------------------


def test_api_projects_and_config(client):
    listing = client.get("/api/projects").json()
    assert DIVIDER in [p["path"] for p in listing]
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    assert loaded["config"]["studies"][0]["id"] == "op"
    saved = client.put(
        "/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": loaded["version"]}
    )
    assert saved.status_code == 200 and saved.json()["version"]


def test_api_status_codes(client, root):
    assert client.post("/api/projects", json={"path": DIVIDER}).status_code == 409
    assert client.post("/api/projects", json={"path": "nope.kicad_sch"}).status_code == 404
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    stale = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": "0"})
    assert stale.status_code == 409
    invalid = client.put(
        "/api/projects/config", params={"path": DIVIDER}, json={"config": {"studies": []}, "version": loaded["version"]}
    )
    assert invalid.status_code == 422
    assert "project" in invalid.json()["error"]


def test_api_create_201(client, root):
    config_file(root).unlink()
    response = client.post("/api/projects", json={"path": DIVIDER})
    assert response.status_code == 201
    assert response.json()["config"]["studies"][0]["id"] == "op"


def test_api_netlist_and_run_errors(client, root):
    assert client.get("/api/projects/netlist", params={"path": DIVIDER}).json()["available"] is True
    response = client.post("/api/projects/run", json={"path": DIVIDER, "study_id": "nope"})
    assert response.status_code == 404
    assert "nope" in response.json()["error"]


def test_api_info_reports_resolved_root(client, root):
    response = client.get("/api/info")
    assert response.status_code == 200
    assert response.json() == {"root": str(root.resolve())}


def test_index_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "<title>" in response.text


@pytest.mark.parametrize("path", ["/", "/editors.js", "/app.css"])
def test_static_files_are_revalidated(client, path):
    # Without a Cache-Control header browsers cache the UI heuristically and run stale code.
    response = client.get(path)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-cache"
    again = client.get(path, headers={"If-None-Match": response.headers["etag"]})
    assert again.status_code == 304 and again.headers["cache-control"] == "no-cache"


# --- serve command ----------------------------------------------------------------------


def test_serve_missing_root_fails(tmp_path, capsys):
    assert cli.main(["serve", "--root", str(tmp_path / "missing")]) == 1
    assert "missing" in capsys.readouterr().err


def test_serve_binds_loopback_only(root, monkeypatch, capsys):
    import uvicorn

    configs = []
    monkeypatch.setattr(uvicorn.Server, "run", lambda self: configs.append(self.config))
    assert cli.main(["serve", "--root", str(root), "--port", "8123"]) == 0
    assert configs[0].host == "127.0.0.1" and configs[0].port == 8123
    assert "http://127.0.0.1:8123/" in capsys.readouterr().out


def test_serve_ends_quietly_on_ctrl_c(root, monkeypatch, capsys):
    import uvicorn

    from spiceanalyst import launcher

    def interrupted(self):
        raise KeyboardInterrupt

    monkeypatch.setattr(uvicorn.Server, "run", interrupted)
    assert cli.main(["serve", "--root", str(root), "--port", "8124"]) == 0
    assert launcher.read_registry()["servers"] == {}


def test_serve_has_no_host_option(root):
    with pytest.raises(SystemExit):
        cli.main(["serve", "--root", str(root), "--host", "0.0.0.0"])


def test_run_does_not_import_web_dependencies():
    import subprocess
    import sys

    code = "import sys, spiceanalyst.cli; sys.exit(1 if 'uvicorn' in sys.modules or 'fastapi' in sys.modules else 0)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_round_trip_preserves_source_dc_ac_keys(root):
    config = json.loads(config_file(root).read_text())
    config["studies"][0]["parameters"] = [{"ref": "V1", "DC": "5", "ac": "1"}, {"ref": "R1", "Dc": "2"}]
    config_file(root).write_text(json.dumps(config))
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["description"] = "edited"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    written = json.loads(config_file(root).read_text())
    assert written["studies"][0]["parameters"] == config["studies"][0]["parameters"]


def test_round_trip_preserves_op_sources_and_rejects_bad_dc(root):
    config = json.loads(config_file(root).read_text())
    config["studies"][0]["sources"] = [
        {"name": "p5", "type": "V", "nets": ["VCC", "GND"], "DC": 5},
        {"name": "p3", "type": "V", "nets": ["/Vout", "GND"], "DC": "450m"},
        {"name": "s", "type": "V", "nets": ["/Vout", "GND"], "stimulus": {"type": "SIN", "params": {"vo": 0, "va": 1, "f": 8}}},
    ]
    config_file(root).write_text(json.dumps(config))
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["description"] = "edited"
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert json.loads(config_file(root).read_text())["studies"][0]["sources"] == config["studies"][0]["sources"]

    before = config_file(root).read_text()
    loaded = projects.load_project_config(root, DIVIDER)
    loaded["config"]["studies"][0]["sources"][1]["DC"] = "abc!"
    with pytest.raises(projects.InvalidConfig, match="'p3'.*'DC'"):
        projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert config_file(root).read_text() == before


# --- tran runs, run store and waveform data -----------------------------------------------

INVERTER = "bjt_inverter/bjt_inverter.kicad_sch"  # its config has tran study "tran" probing /Vin and /Vout, tstop 2u


def snapshot(base: Path) -> dict[str, int]:
    return {str(p.relative_to(base)): p.stat().st_mtime_ns for p in base.rglob("*") if p.is_file()}


def run_tran(client) -> dict:
    response = client.post("/api/projects/run", json={"path": INVERTER, "study_id": "tran"})
    assert response.status_code == 200
    return response.json()


def waveform(client, run_id: str, **params):
    return client.get(f"/api/runs/{run_id}/waveform", params={"probe": "/Vout", "width": 500, **params})


def test_scratch_is_outside_root_and_removed_on_shutdown(root):
    with TestClient(create_app(root)) as client:
        scratch = client.app.state.runs.scratch
        assert scratch.is_dir()
        assert not scratch.is_relative_to(root.resolve())
    assert not scratch.exists()


@needs_ngspice
def test_tran_run_returns_summary_and_writes_nothing_under_root(root):
    before = snapshot(root)
    with TestClient(create_app(root)) as client:
        result = run_tran(client)
        assert list(client.app.state.runs.scratch.iterdir()) == []  # work files deleted once read
    assert result["status"] == "ok" and result["type"] == "tran"
    assert result["run_id"]
    assert result["t1"] == pytest.approx(2e-6)
    assert result["points"] > 0
    assert set(result["probes"]["voltage"]) == {"/Vin", "/Vout"} and result["probes"]["current"] == {}
    vout = result["probes"]["voltage"]["/Vout"]
    assert vout["min"] <= vout["max"]
    assert snapshot(root) == before


@needs_ngspice
def test_waveform_full_resolution_and_decimated(root):
    with TestClient(create_app(root)) as client:
        summary = run_tran(client)
        full = waveform(client, summary["run_id"], width=10000).json()
        assert full["decimated"] is False
        assert full["points"] == summary["points"] == len(full["time"])
        assert full["t0"] == summary["t0"] and full["t1"] == summary["t1"]
        assert min(full["values"]) == summary["probes"]["voltage"]["/Vout"]["min"]
        small = waveform(client, summary["run_id"], width=5).json()
        assert small["decimated"] is True and len(small["time"]) <= 12
        assert max(small["values"]) == summary["probes"]["voltage"]["/Vout"]["max"]
        assert waveform(client, summary["run_id"], probe="/vout").json()["probe"] == "/Vout"


@needs_ngspice
def test_waveform_errors(root):
    with TestClient(create_app(root)) as client:
        run_id = run_tran(client)["run_id"]
        missing = waveform(client, run_id, probe="/nope")
        assert missing.status_code == 404 and "/nope" in missing.json()["error"]
        assert waveform(client, "deadbeef").status_code == 404
        assert waveform(client, run_id, t0=1e-6, t1=1e-6).status_code == 400
        assert waveform(client, run_id, width=0).status_code == 422
        assert waveform(client, run_id, width=10001).status_code == 422


@needs_ngspice
def test_rerun_discards_previous_run(root):
    with TestClient(create_app(root)) as client:
        first = run_tran(client)["run_id"]
        second = run_tran(client)["run_id"]
        assert first != second
        assert waveform(client, second).status_code == 200
        assert waveform(client, first).status_code == 404


@needs_ngspice
def test_failed_rerun_discards_previous_run(root):
    with TestClient(create_app(root)) as client:
        first = run_tran(client)["run_id"]
        path = root / INVERTER.replace(".kicad_sch", ".json")
        config = json.loads(path.read_text())
        next(s for s in config["studies"] if s["id"] == "tran")["probes"] = ["/nope"]
        path.write_text(json.dumps(config))
        failed = run_tran(client)
        assert failed["status"] == "error" and "/nope" in failed["error"]
        assert waveform(client, first).status_code == 404


def test_serve_refuses_scratch_inside_root(root, monkeypatch, capsys):
    import tempfile

    monkeypatch.setattr(tempfile, "tempdir", str(root))
    assert cli.main(["serve", "--root", str(root)]) == 1
    assert "inside the project root" in capsys.readouterr().err
    assert not list(root.glob("spiceanalyst-*"))


# --- measurements and CSV export -----------------------------------------------------------


def measure(client, run_id: str, **body):
    return client.post(f"/api/runs/{run_id}/measure", json={"probe": "/Vout", **body})


def stored(client, run_id: str, probe: str = "/Vout"):
    run = client.app.state.runs.get(run_id)
    return run.times, run.probe(probe)[1]


@needs_ngspice
def test_measure_values_and_gate(root):
    from spiceanalyst.measure import gate_stats, value_at

    before = snapshot(root)
    with TestClient(create_app(root)) as client:
        summary = run_tran(client)
        run_id = summary["run_id"]
        times, values = stored(client, run_id)
        body = measure(client, run_id, times=[1e-6, 5.0], gate={"t0": 0.5e-6, "t1": 1.5e-6}).json()
        assert body["run_id"] == run_id and body["probe"] == "/Vout"
        assert body["values"] == [{"t": 1e-6, "value": value_at(times, values, 1e-6)}, {"t": 5.0, "value": None}]
        assert body["gate"] == gate_stats(times, values, 0.5e-6, 1.5e-6)._asdict()
        assert body["gate"]["pp"] == body["gate"]["max"] - body["gate"]["min"]
        assert body["markers"] == []
        whole = measure(client, run_id, gate={"t0": -1.0, "t1": 1.0}).json()["gate"]
        assert (whole["t0"], whole["t1"]) == (summary["t0"], summary["t1"])
        assert (whole["min"], whole["max"]) == (summary["probes"]["voltage"]["/Vout"]["min"], summary["probes"]["voltage"]["/Vout"]["max"])
        outside = measure(client, run_id, gate={"t0": 1.0, "t1": 2.0}).json()["gate"]
        assert outside["mean"] is None and outside["min"] is None
        assert measure(client, run_id).json()["gate"] is None
    assert snapshot(root) == before


@needs_ngspice
def test_measure_errors(root):
    with TestClient(create_app(root)) as client:
        run_id = run_tran(client)["run_id"]
        bad_gate = measure(client, run_id, gate={"t0": 1e-6, "t1": 1e-6})
        assert bad_gate.status_code == 400 and "t0" in bad_gate.json()["error"]
        bad_option = measure(client, run_id, options={"edges": True})
        assert bad_option.status_code == 400 and "edges" in bad_option.json()["error"]
        assert measure(client, run_id, times=[0.0] * 17).status_code == 400
        missing = measure(client, run_id, probe="/nope")
        assert missing.status_code == 404 and "/nope" in missing.json()["error"]
        assert measure(client, "deadbeef").status_code == 404
        newer = run_tran(client)["run_id"]
        assert measure(client, run_id).status_code == 404
        assert measure(client, newer).status_code == 200


@needs_ngspice
def test_csv_download_name_uses_the_study_name(root):
    path = root / INVERTER.replace(".kicad_sch", ".json")
    config = json.loads(path.read_text())
    next(s for s in config["studies"] if s["id"] == "tran")["name"] = "Step response"
    path.write_text(json.dumps(config))
    with TestClient(create_app(root)) as client:
        run_id = run_tran(client)["run_id"]
        response = client.get(f"/api/runs/{run_id}/csv", params={"probe": "/vout"})
        assert response.headers["content-disposition"] == 'attachment; filename="step-response_tran__Vout.csv"'


def csv_lines(response) -> list[str]:
    return response.text.splitlines()


@needs_ngspice
def test_csv_export(root):
    before = snapshot(root)
    with TestClient(create_app(root)) as client:
        summary = run_tran(client)
        run_id = summary["run_id"]
        times, values = stored(client, run_id)
        whole = client.get(f"/api/runs/{run_id}/csv", params={"probe": "/vout"})
        assert whole.status_code == 200
        assert whole.headers["content-type"].startswith("text/csv")
        assert whole.headers["content-disposition"] == 'attachment; filename="transient-analysis_tran__Vout.csv"'
        lines = csv_lines(whole)
        assert lines[0] == "time,/Vout"
        assert len(lines) - 1 == summary["points"]
        assert [tuple(map(float, line.split(","))) for line in lines[1:]] == list(zip(times, values))
        t0, t1 = times[10], times[20]
        window = csv_lines(client.get(f"/api/runs/{run_id}/csv", params={"probe": "/Vout", "t0": t0, "t1": t1}))
        assert [float(line.split(",")[0]) for line in window[1:]] == [t for t in times if t0 <= t <= t1]
        gap = (times[1] - times[0]) / 4
        empty = client.get(f"/api/runs/{run_id}/csv", params={"probe": "/Vout", "t0": times[0] + gap, "t1": times[0] + 2 * gap})
        assert csv_lines(empty) == ["time,/Vout"]
        assert client.get(f"/api/runs/{run_id}/csv", params={"probe": "/Vout", "t0": t0, "t1": t0}).status_code == 400
        assert client.get(f"/api/runs/{run_id}/csv", params={"probe": "/nope"}).status_code == 404
        assert client.get("/api/runs/deadbeef/csv", params={"probe": "/Vout"}).status_code == 404
    assert snapshot(root) == before


def synthetic_run(client, n: int = 1000, stem: str = "step-response_tran"):
    """Keep a run with ``n`` samples of /in (ramp), /out (constant) and current L1, without ngspice."""
    times = [i * 1e-9 for i in range(n)]
    found = {
        "voltage": {"/in": [float(i) for i in range(n)], "/out": [1.0] * n},
        "current": {"L1": [i * 1e-6 for i in range(n)]},
    }
    store = client.app.state.runs
    run_id = store.new_run_id()
    return store.add(("p", "tr"), run_id, times, found, stem=stem)


def waveforms(client, run_id: str, **body):
    return client.post(f"/api/runs/{run_id}/waveforms", json={"width": 500, **body})


def test_waveforms_share_one_time_array(client):
    run = synthetic_run(client)
    t0, t1 = run.times[100], run.times[399]  # 300 samples
    body = waveforms(client, run.run_id, traces=[{"probe": "/in"}, {"probe": "l1", "kind": "current"}], t0=t0, t1=t1).json()
    assert body["run_id"] == run.run_id and (body["t0"], body["t1"]) == (t0, t1)
    assert body["decimated"] is False and body["points"] == 300
    assert body["time"] == list(run.times[99:401])
    assert [(t["probe"], t["kind"]) for t in body["traces"]] == [("/in", "voltage"), ("L1", "current")]
    assert body["traces"][0]["values"] == list(run.probe("/in")[1][99:401])
    assert body["traces"][1]["values"] == list(run.probe("L1", "current")[1][99:401])


def test_waveforms_keep_extremes_of_every_trace(client):
    run = synthetic_run(client, n=100_000)
    run.probe("/in")[1][12_345] = 1e9  # spike well above the ramp
    run.probe("/out")[1][87_654] = -5.0  # one-sample dip
    body = waveforms(client, run.run_id, traces=[{"probe": "/in"}, {"probe": "/out"}]).json()
    assert body["decimated"] is True and body["points"] == 100_000
    assert len(body["time"]) <= 2002
    spike, dip = run.times[12_345], run.times[87_654]
    assert body["traces"][0]["values"][body["time"].index(spike)] == 1e9
    assert body["traces"][1]["values"][body["time"].index(dip)] == -5.0


def test_waveforms_errors(client):
    run = synthetic_run(client)
    missing = waveforms(client, run.run_id, traces=[{"probe": "/in"}, {"probe": "/nope"}])
    assert missing.status_code == 404 and "/nope" in missing.json()["error"]
    assert waveforms(client, run.run_id, traces=[{"probe": "/in", "kind": "current"}]).status_code == 404
    assert waveforms(client, "deadbeef", traces=[{"probe": "/in"}]).status_code == 404
    assert waveforms(client, run.run_id, traces=[]).status_code == 422
    assert waveforms(client, run.run_id, traces=[{"probe": "/in"}] * 17).status_code == 422
    assert waveforms(client, run.run_id, traces=[{"probe": "/in"}] * 16).status_code == 200
    bad_kind = waveforms(client, run.run_id, traces=[{"probe": "/in", "kind": "power"}])
    assert bad_kind.status_code == 400 and "power" in bad_kind.json()["error"]
    assert waveforms(client, run.run_id, traces=[{"probe": "/in"}], t0=1e-7, t1=1e-7).status_code == 400
    no_width = client.post(f"/api/runs/{run.run_id}/waveforms", json={"traces": [{"probe": "/in"}]})
    assert no_width.status_code == 422
    assert waveforms(client, run.run_id, traces=[{"probe": "/in"}], width=0).status_code == 422
    assert waveforms(client, run.run_id, traces=[{"probe": "/in"}], width=10001).status_code == 422


def test_csv_of_several_probes(client):
    run = synthetic_run(client)
    url = f"/api/runs/{run.run_id}/csv"
    both = client.get(url, params=[("probe", "/in"), ("probe", "L1"), ("kind", "voltage"), ("kind", "current")])
    assert both.status_code == 200
    assert both.headers["content-disposition"] == 'attachment; filename="step-response_tran__in_I_L1_.csv"'
    lines = csv_lines(both)
    assert lines[0] == "time,/in,I(L1)"
    vin, il1 = run.probe("/in")[1], run.probe("L1", "current")[1]
    assert [tuple(map(float, line.split(","))) for line in lines[1:]] == list(zip(run.times, vin, il1))
    one_kind = client.get(url, params=[("probe", "/in"), ("probe", "/out")])
    assert csv_lines(one_kind)[0] == "time,/in,/out"
    assert 'filename="step-response_tran__in__out.csv"' in one_kind.headers["content-disposition"]
    mismatched = client.get(url, params=[("probe", "/in"), ("probe", "/out"), ("probe", "L1"), ("kind", "voltage"), ("kind", "current")])
    assert mismatched.status_code == 400 and "kind" in mismatched.json()["error"]
    single = client.get(url, params={"probe": "/out"})
    assert single.headers["content-disposition"] == 'attachment; filename="step-response_tran__out.csv"'
    assert csv_lines(single)[:2] == ["time,/out", f"{run.times[0]!r},1.0"]
    assert client.get(url, params=[("probe", "/in"), ("probe", "/nope")]).status_code == 404


# --- stimulus functions and preview --------------------------------------------------------


def test_stimulus_functions(client):
    functions = client.get("/api/stimulus/functions").json()
    assert [f["name"] for f in functions] == ["PULSE", "SIN", "EXP", "PWL", "SFFM", "AM", "TRNOISE", "TRRANDOM"]
    sin = functions[1]
    assert sin["params"][2] == {"name": "f", "label": "Frequency", "required": False, "default": "1/TSTOP", "fillable": True, "fill": "0", "named": False}
    assert functions[3]["points"] is True and functions[6]["random"] is True


def test_stimulus_preview_rejects_bad_requests(client):
    bad = client.post("/api/stimulus/preview", json={"stimulus": {"type": "SIN", "params": {"vo": 0, "va": "1 AC 1"}}})
    assert bad.status_code == 422
    assert "'va'" in bad.json()["error"]
    unknown = client.post("/api/stimulus/preview", json={"stimulus": {"type": "EXTERNAL"}})
    assert unknown.status_code == 422 and "supported types" in unknown.json()["error"]
    for width in (0, 2001):
        response = client.post("/api/stimulus/preview", json={"stimulus": {"type": "SIN", "params": {"vo": 0, "va": 1}}, "width": width})
        assert response.status_code == 422


@needs_sim
def test_stimulus_preview(root):
    before = snapshot(root)
    with TestClient(create_app(root)) as client:
        body = {"stimulus": {"type": "PULSE", "params": {"v1": 0, "v2": 5, "td": "1u", "tr": "10n", "tf": "10n", "pw": "2u", "per": "5u"}}, "DC": 0, "width": 96}
        result = client.post("/api/stimulus/preview", json=body)
        assert result.status_code == 200
        data = result.json()
        assert data["t0"] == 0 and data["t1"] == pytest.approx(6e-6)
        assert data["decimated"] and len(data["time"]) <= 2 * 96 + 2
        assert data["random"] is False and max(data["values"]) == pytest.approx(5)
        failed = client.post("/api/stimulus/preview", json={"stimulus": {"type": "SIN", "params": {"vo": 0, "va": 1, "f": "{nope}"}}})
        assert failed.status_code == 422
        assert failed.json()["error"] == "Parameter 'nope' is not defined in this study or its netlist."
        used = {"stimulus": {"type": "SIN", "params": {"vo": "{offset}", "va": 1, "f": "1k"}}, "params": {"offset": "0.5", "gain": "{myfunc(3)}"}}
        ok = client.post("/api/stimulus/preview", json=used)
        assert ok.status_code == 200 and max(ok.json()["values"]) == pytest.approx(1.5, abs=1e-2)
    assert snapshot(root) == before


def test_stimulus_preview_params_must_be_names_to_text(client):
    stimulus = {"type": "SIN", "params": {"vo": 0, "va": 1}}
    for params in ([], "offset", {"offset": {"a": 1}}):
        assert client.post("/api/stimulus/preview", json={"stimulus": stimulus, "params": params}).status_code == 422
    used = {"type": "SIN", "params": {"vo": "{m}", "va": 1}}
    newline = client.post("/api/stimulus/preview", json={"stimulus": used, "params": {"m": "1\n2"}})
    assert newline.status_code == 422 and "'m'" in newline.json()["error"]
    reserved = client.post("/api/stimulus/preview", json={"stimulus": {"type": "SIN", "params": {"vo": "{spiceanalyst_preview_w}", "va": 1}}})
    assert reserved.status_code == 422 and "spiceanalyst_preview_w" in reserved.json()["error"]


@needs_sim
def test_stimulus_preview_ignores_unused_bad_params(client):
    stimulus = {"type": "SIN", "params": {"vo": 0, "va": 1}}
    unused = client.post("/api/stimulus/preview", json={"stimulus": stimulus, "params": {"spiceanalyst_preview_w": "1", "a.b": "x", "m": "1\n2"}})
    assert unused.status_code == 200


# --- simulator settings ----------------------------------------------------------------------


def test_simulator_choices(client):
    choices = client.get("/api/simulator").json()
    dialects = choices["compatibility"]["dialects"]
    assert dialects[0] == {"flag": "ps", "label": "PSpice"}
    assert [d["flag"] for d in dialects] == ["ps", "hs", "lt", "ltps", "spe", "s3", "ki", "eg"]
    assert choices["compatibility"]["whole"] == "a"


def test_save_rejects_invalid_simulator_options(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_text()
    bad = {**loaded["config"], "simulator": {"options": {"reltol": "1e-4 abstol=1"}}}
    with pytest.raises(projects.InvalidConfig, match=r"simulator\.options\.reltol"):
        projects.save_project_config(root, DIVIDER, bad, loaded["version"])
    assert config_file(root).read_text() == before


def test_save_round_trips_simulator_settings(root):
    loaded = projects.load_project_config(root, DIVIDER)
    config = {**loaded["config"], "simulator": {"compatibility": "psa", "options": {"itl1": 500, "klu": True}}}
    projects.save_project_config(root, DIVIDER, config, loaded["version"])
    assert json.loads(config_file(root).read_text())["simulator"] == config["simulator"]


@needs_sim
def test_run_uses_saved_simulator_settings(root, monkeypatch):
    import spiceanalyst.cli as cli_module

    seen = []
    real = cli_module.run_ngspice

    def recording(netlist, description, timeout=300.0, init="", **kwargs):
        seen.append(init)
        return real(netlist, description, timeout, init)

    monkeypatch.setattr(cli_module, "run_ngspice", recording)
    loaded = projects.load_project_config(root, DIVIDER)
    config = {**loaded["config"], "simulator": {"compatibility": "psa"}}
    projects.save_project_config(root, DIVIDER, config, loaded["version"])
    study_id = config["studies"][0]["id"]
    assert projects.run_project_study(root, DIVIDER, study_id)["status"] == "ok"
    assert seen == ["set ngbehavior=psa\n"]


# --- netlist export ----------------------------------------------------------------------------


def _age(path: Path, seconds: int) -> None:
    stamp = path.stat().st_mtime - seconds
    os.utime(path, (stamp, stamp))


def test_netlist_status_states(root, client):
    schematic = root / DIVIDER
    netlist = schematic.parent / "_spice" / "basic_R_divider.cir"
    stamp = netlist.stat().st_mtime - 100
    os.utime(schematic, (stamp, stamp))
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()
    assert status["status"] == "current" and status["netlist"] == "basic_R_divider/_spice/basic_R_divider.cir"
    assert set(status["kicad_cli"]) >= {"available"}
    _age(netlist, 200)
    assert client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()["status"] == "stale"
    netlist.unlink()
    assert client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()["status"] == "missing"


def test_netlist_export_through_fake_cli(root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    client = TestClient(create_app(root))
    schematic = root / DIVIDER
    schematic.with_name("basic_R_divider.src.cir").write_text(".title new\nR1 VCC /Vout 1k\nR2 /Vout 0 1k\nV1 VCC 0 DC 5\n.end\n")
    _age(schematic.parent / "_spice" / "basic_R_divider.cir", 100)
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 200
    assert response.json()["status"] == "current"
    assert response.json()["kicad_cli"] == {"available": True, "version": "9.9.9"}
    assert "R1 VCC /Vout 1k" in (schematic.parent / "_spice" / "basic_R_divider.cir").read_text()


def test_netlist_status_with_only_an_old_netlist(root, client):
    folder = root / "basic_R_divider"
    (folder / "_spice" / "basic_R_divider.cir").rename(folder / "basic_R_divider.cir")
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()
    assert status["status"] == "missing" and status["netlist"] == "basic_R_divider/_spice/basic_R_divider.cir"
    assert status["legacy"] == "basic_R_divider/basic_R_divider.cir"
    projects_listing = {p["path"]: p for p in client.get("/api/projects").json()}
    assert projects_listing[DIVIDER]["has_netlist"] is False
    info = client.get("/api/projects/netlist", params={"path": DIVIDER}).json()
    assert info["available"] is False and "basic_R_divider.cir" in info["reason"] and "_spice" in info["reason"]
    assert str(folder / "basic_R_divider.cir") in info["reason"]


def test_netlist_status_without_any_netlist_has_no_legacy(root, client):
    (root / "basic_R_divider" / "_spice" / "basic_R_divider.cir").unlink()
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()
    assert status["status"] == "missing" and "legacy" not in status
    info = client.get("/api/projects/netlist", params={"path": DIVIDER}).json()
    assert info["available"] is False and "beside the schematic" not in info["reason"]


def test_netlist_export_creates_the_spice_folder(root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    client = TestClient(create_app(root))
    folder = root / "basic_R_divider"
    shutil.rmtree(folder / "_spice")
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 200
    assert response.json()["status"] == "current" and "legacy" not in response.json()
    assert [p.name for p in (folder / "_spice").iterdir()] == ["basic_R_divider.cir"]


def test_netlist_export_failure_keeps_netlist(root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, 'echo "Failed to load schematic"; exit 3\n')))
    client = TestClient(create_app(root))
    netlist = (root / DIVIDER).parent / "_spice" / "basic_R_divider.cir"
    before = netlist.read_bytes()
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 422 and "Failed to load schematic" in response.json()["error"]
    assert netlist.read_bytes() == before


def test_netlist_export_without_kicad_cli(root, tmp_path, monkeypatch):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    client = TestClient(create_app(root))
    status = client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()
    assert status["kicad_cli"]["available"] is False and "KICAD_CLI" in status["kicad_cli"]["reason"]
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 503 and "KICAD_CLI" in response.json()["error"]


def _slow_cli_client(root, tmp_path, monkeypatch, delay, calls=None):
    """A server whose kicad-cli takes ``delay`` s to answer ``version``; status requests wait at most 0.1 s."""
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls, version_delay=delay)))
    monkeypatch.setattr("spiceanalyst.web.server.KICAD_CLI_GRACE", 0.1)
    return TestClient(create_app(root))


def _cli_status(client):
    return client.get("/api/projects/netlist/status", params={"path": DIVIDER}).json()["kicad_cli"]


def _until(predicate, seconds=10.0):
    import time

    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("condition not met in time")


def test_slow_kicad_cli_reports_checking_then_available(root, tmp_path, monkeypatch):
    calls = tmp_path / "calls.txt"
    client = _slow_cli_client(root, tmp_path, monkeypatch, 3, calls)
    first = _cli_status(client)
    assert first["available"] is False and first["checking"] is True and "slow to respond" in first["reason"]
    polled = [_cli_status(client) for _ in range(5)]  # never "unavailable"; one check (calls.txt, below)
    assert all(info.get("checking") or info.get("available") for info in polled)
    assert _until(lambda: _cli_status(client).get("available")) is True
    assert _cli_status(client) == {"available": True, "version": "9.9.9"}
    assert calls.read_text().splitlines() == ["version"]


def test_kicad_cli_version_timeout_is_checked_again(root, tmp_path, monkeypatch):
    calls = tmp_path / "calls.txt"
    monkeypatch.setattr("spiceanalyst.kicad.VERSION_TIMEOUT", 0.3)
    client = _slow_cli_client(root, tmp_path, monkeypatch, 2, calls)
    assert _cli_status(client)["checking"] is True
    # Each request after a timed-out check starts a new one; the answer stays "checking", never unavailable.
    _until(lambda: _cli_status(client)["checking"] and calls.exists() and len(calls.read_text().splitlines()) >= 2)
    status = _cli_status(client)
    assert status["available"] is False and status["checking"] is True


def test_netlist_export_while_kicad_cli_is_checking(root, tmp_path, monkeypatch):
    client = _slow_cli_client(root, tmp_path, monkeypatch, 3)
    assert _cli_status(client)["checking"] is True
    _age(root / "basic_R_divider" / "_spice" / "basic_R_divider.cir", 100)
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 200 and response.json()["status"] == "current"
    assert response.json()["kicad_cli"]["available"] is True
    assert _cli_status(client)["available"] is True


def test_page_shows_checking_kicad_cli_and_keeps_export_enabled():
    app = _static("app.js")
    assert '<span v-if="cliChecking">Checking kicad-cli&hellip;</span>' in app
    assert '<span v-else-if="!cliAvailable">Export it from KiCad' in app
    # Export stays enabled while checking: only a kicad-cli known to be missing disables it.
    assert "netlistStatus.value.kicad_cli.available || cliChecking.value" in app
    assert ':disabled="!cliAvailable || exporting"' in app
    assert "if (status.kicad_cli.checking) return `${status.kicad_cli.reason} Export" in app


def test_kicad_cli_checked_at_server_start(root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    with TestClient(create_app(root)):
        _until(lambda: calls.exists() and calls.read_text().splitlines() == ["version"])


def test_netlist_export_refuses_project_outside_root(root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    (outside / "x.kicad_sch").write_text("(kicad_sch)")
    config = config_file(root)
    data = json.loads(config.read_text())
    data["project"] = str(outside / "x.kicad_sch")
    config.write_text(json.dumps(data))
    client = TestClient(create_app(root))
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 400 and "outside the project root" in response.json()["error"]
    assert not (outside / "x.cir").exists() and "sch export" not in (calls.read_text() if calls.exists() else "")


def test_css_src_inputs_reset_to_field_typography():
    import re
    from importlib import resources

    css = (resources.files("spiceanalyst.web") / "static" / "app.css").read_text()
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    reset = [body for sel, body in rules if ".analysis .src input:not([type=\"checkbox\"])" in sel and "font-size" in body]
    assert reset, "missing .src text-input reset rule"
    assert "font-size: 14px" in reset[0] and "color: var(--text)" in reset[0]
    # source table cells: 12px, normal text colour, warning colours kept
    cells = [body for sel, body in rules if ".sfields input" in sel and "font-size" in body]
    assert cells and "font-size: 12px" in cells[0] and "color: var(--text)" in cells[0]
    warn = [body for sel, body in rules if ".sfields input.warn" in sel]
    assert warn and "color: var(--warn-text)" in warn[0]
    assert not re.search(r"(^|[\s,}])\.param\b", css), "the old .param box styles are gone"


# --- Material Symbols icons ------------------------------------------------

SPEC_ICONS = [
    "left_panel_open", "left_panel_close", "settings", "bottom_panel_open", "bottom_panel_close",
    "expand_content", "collapse_content", "delete", "remove", "play_circle", "close", "arrow_upward",
    "arrow_downward", "progress_activity", "check_circle", "error", "restore_page", "fit_screen", "width", "height", "download", "more_horiz",
    "drag_indicator", "vital_signs", "visibility", "visibility_off", "trip_origin", "splitscreen_right", "tune",
    "content_copy", "expand_circle_down", "expand_circle_up", "add_circle", "stop_circle", "playlist_play",
    "check_box", "check_box_outline_blank", "info",
]


def _static(name):
    from importlib import resources
    return (resources.files("spiceanalyst.web") / "static" / name).read_text()


def _icon_paths():
    import re
    return dict(re.findall(r'^  (\w+): "([^"]+)",$', _static("icons.js"), re.M))


def test_icons_module_defines_every_spec_icon():
    paths = _icon_paths()
    for name in SPEC_ICONS:
        assert paths.get(name), name
    assert set(paths) == set(SPEC_ICONS)


def test_icon_names_used_in_templates_exist():
    import re
    paths = _icon_paths()
    used = set()
    for f in ("app.js", "workspace.js", "editors.js"):
        src = _static(f)
        used |= set(re.findall(r'<Icon name="(\w+)"', src))
        used |= set(re.findall(r"'(\w+)'", " ".join(re.findall(r'<Icon :name="([^"]*)"', src))))
    used |= set(re.findall(r'(?:running|ok|error): "(\w+)"', _static("workspace.js")))
    assert used and used <= set(paths), used - set(paths)


def test_old_glyphs_and_inline_svg_are_gone():
    for f in ("app.js", "workspace.js"):
        src = _static(f)
        for glyph in ("&times;", "&#171;", "&#187;", "&#9654;", "&#9650;", "&#9660;", "&#9881;", "✓", "✗", "<svg"):
            assert glyph not in src, (f, glyph)
        assert ">Remove</button>" not in src


def test_version_txt_credits_every_icon():
    from importlib import resources
    text = (resources.files("spiceanalyst.web") / "static" / "vendor" / "VERSION.txt").read_text()
    listed = text.split("paths in icons.js:")[1].splitlines()[0]
    assert {n.strip() for n in listed.split(",")} == set(SPEC_ICONS) == set(_icon_paths())


def test_icons_module_is_served(client):
    response = client.get("/icons.js")
    assert response.status_code == 200 and "export const ICONS" in response.text


def _probe_table_template():
    src = _static("editors.js")
    start = src.index("export const ProbeTable")
    return src[start:src.index("</div>`,", start)]


def test_probe_rows_use_close_and_bubble_uses_add_circle():
    import re
    table = _probe_table_template()
    m = re.search(r'class="probe-remove"[^>]*><Icon name="(\w+)"', table, re.S)
    assert m and m.group(1) == "close"
    assert ":aria-label=\"'Remove ' + kind + ' probe ' + probe\"" in table
    bubble = re.search(r'<button type="button" class="insert-bubble"[^>]*>', table, re.S).group(0)
    assert 'tabindex="-1"' in bubble and ":aria-label=" in bubble and ":title=" in bubble
    assert '<Icon name="add_circle"/>' in table


def test_probe_tables_replace_chips_in_the_panel():
    app = _static("app.js")
    assert 'class="chips"' not in app and "addProbe" not in app and "newProbe" not in app
    v = app.index('<ProbeTable kind="voltage" title="Voltage"')
    c = app.index('<ProbeTable kind="current" title="Current"')
    assert app.index('<div class="probe-tables">') < v < c
    assert 'placeholder="+ net"' in app and 'placeholder="+ element"' in app
    assert "@edit=\"editProbes('voltage', $event)\"" in app and "@edit=\"editProbes('current', $event)\"" in app


def test_probe_table_structure():
    table = _probe_table_template()
    blank = table[table.index('class="probe-row probe-blank"'):]
    assert "insert-zone" not in blank  # no insertion bar above the appending row
    assert table.count("commit-on-blur") == 3 and table.count("revert-on-escape") == 3
    assert table.count("commit-empty") == 2  # rows and the inserted row; the blank row ignores blanks
    assert 'role="status"' in table and "I(${probe})" in table


def test_combo_blank_commit_and_escape_revert_are_opt_in():
    src = _static("editors.js")
    assert "commitEmpty: Boolean, revertOnEscape: Boolean" in src
    assert "if (this.commitOnBlur && (text || this.commitEmpty)) this.commit(text);" in src
    assert "if (this.revertOnEscape) {" in src


def test_param_grid_icons_remove_setting_delete_entry_and_drag():
    import re
    grid = _parameter_grid_template()
    icon_after = lambda marker: re.search(re.escape(marker) + r'[^<]*?><Icon name="(\w+)"/>', grid, re.S).group(1)
    assert icon_after(":aria-label=\"'Remove setting ' + (line.label || line.name)\"") == "remove"
    assert icon_after(":aria-label=\"'Remove entry' + label(entry)\"") == "delete"
    assert icon_after('@keydown="handleKey(i, $event)"') == "drag_indicator"


def _css_rules(css):
    import re
    return re.findall(r"([^{}]+)\{([^{}]*)\}", css)


def test_reset_button_precedes_remove_entry_button():
    grid = _parameter_grid_template()
    actions = grid[grid.index('<span class="entry-actions">'):]
    assert actions.index('class="reset-params"') < actions.index('class="remove-entry"')
    assert ':title="resetTitle(entry)" :aria-label="resetTitle(entry)"><Icon name="restore_page"/>' in actions


def test_running_status_icon_spins_only_without_reduced_motion():
    import re
    css = _static("app.css")
    assert "@keyframes spin" in css
    m = re.search(r"@media \(prefers-reduced-motion: no-preference\)\s*\{(.*?\})\s*\}", css, re.S)
    assert m
    body = m.group(1)
    assert ".status.running .icon" in body and "animation: spin" in body and "transform-origin: center" in body
    assert ".status.running .icon" not in css.replace(m.group(0), "")


def test_collapse_buttons_are_borderless_and_transparent():
    rules = {sel.strip(): body for sel, body in _css_rules(_static("app.css"))}
    body = rules[".panel-head .collapse"]
    assert "border: 0" in body and "background: transparent" in body and "color: var(--muted)" in body
    assert "color: var(--text)" in next(b for s, b in rules.items() if s.startswith(".panel-head .collapse:hover"))


def test_blank_params_are_highlighted_and_left_out_of_saves():
    # Issue #15: a half-filled param row highlights its blank half; save sends the config without
    # rows that are wholly blank.
    app = _static("app.js")
    assert "config: withoutBlankParameters(config.value)" in app
    src = _static("editors.js")
    assert 'if (line.slot === "param" && missingName(line.name, text)) return NAME_HINT;' in src
    assert ':class="{ warn: !!lineWarning(entry, line) }" :title="lineWarning(entry, line)"' in src
    assert ".pcell .combo.warn input" in _static("app.css")


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_without_blank_parameters_drops_only_ignorable_rows(tmp_path):
    editors = Path(projects.__file__).parent / "static" / "editors.js"
    script = tmp_path / "t.mjs"
    script.write_text(
        "const m = await import(process.argv[2]);\n"
        "const cfg = " + json.dumps({"studies": [
            {"id": "a", "parameters": [
                {"ref": "XRV1", "params": {"": ""}},
                {"ref": "R1", "params": {"": "", "w": "2"}},
                {"ref": "R2", "params": {"": "10k"}},
                {"param": "", "value": ""},
                {"param": "R_base", "value": ""},
                {"model": ""},
                {"ref": "V1", "dc": "1"},
            ]},
            {"id": "b", "parameters": [{"ref": ""}]},
        ]}) + ";\n"
        "const before = JSON.stringify(cfg);\n"
        "const out = m.withoutBlankParameters(cfg);\n"
        "console.log(JSON.stringify({ out, unchanged: JSON.stringify(cfg) === before }));\n"
    )
    result = run_node(script, editors.as_uri())
    data = json.loads(result.stdout)
    assert data["unchanged"]
    assert data["out"]["studies"] == [
        {"id": "a", "parameters": [
            {"ref": "R1", "params": {"w": "2"}},
            {"ref": "R2", "params": {"": "10k"}},
            {"param": "R_base", "value": ""},
            {"ref": "V1", "dc": "1"},
        ]},
        {"id": "b"},
    ]


def _run_editors(tmp_path, body):
    """Run `body` (JS, with `m` = editors.js) under Node and return what it prints as JSON."""
    editors = Path(projects.__file__).parent / "static" / "editors.js"
    script = tmp_path / "t.mjs"
    script.write_text("const m = await import(process.argv[2]);\n" + body)
    result = run_node(script, editors.as_uri())
    return json.loads(result.stdout)


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


@needs_node
def test_merge_probes_appends_missing_probes_per_kind(tmp_path):
    out = _run_editors(tmp_path, """
const a = { probes: { voltage: ["/out", "R1"], current: [] } };
m.mergeProbes(a, { probes: { voltage: ["/IN", "/OUT"], current: ["R1"] } });
const b = {};
m.mergeProbes(b, { probes: ["/X"] });
console.log(JSON.stringify([a.probes, b.probes]));
""")
    assert out == [
        {"voltage": ["/out", "R1", "/IN"], "current": ["R1"]},
        {"voltage": ["/X"], "current": []},
    ]


@needs_node
def test_merge_parameters_skips_or_overwrites_clashes_by_target(tmp_path):
    out = _run_editors(tmp_path, """
const incoming = () => [{ ref: "r1", value: "47k", params: { tc1: "0.01" } }, { ref: "C1", value: "1n" },
  { model: "__rv1", params: { position: "0.2" } }, { param: "R2", value: "3" }];
const have = () => [{ ref: "R2", value: "1" }, { ref: "R1", value: "1k" }, { model: "__RV1", params: { position: "0.5" } }];
const skip = have(); m.mergeParameters(skip, incoming(), "skip");
const over = have(); m.mergeParameters(over, incoming(), "overwrite");
console.log(JSON.stringify({
  clashes: m.parameterClashes(have(), incoming()), skip, over,
  keys: [m.parameterKey({ ref: "" }), m.parameterKey({ model: " " }), m.parameterKey({ param: "K" })],
  copyable: m.copyableParameters({ parameters: [{ ref: "R1", value: "1" }, { ref: "" }, { param: "", value: "" }] }).length,
}));
""")
    assert out["clashes"] == ["R1", "model __RV1"]
    assert out["skip"] == [
        {"ref": "R2", "value": "1"}, {"ref": "R1", "value": "1k"}, {"model": "__RV1", "params": {"position": "0.5"}},
        {"ref": "C1", "value": "1n"}, {"param": "R2", "value": "3"},
    ]
    assert out["over"] == [
        {"ref": "R2", "value": "1"}, {"ref": "r1", "value": "47k", "params": {"tc1": "0.01"}},
        {"model": "__rv1", "params": {"position": "0.2"}}, {"ref": "C1", "value": "1n"}, {"param": "R2", "value": "3"},
    ]
    assert out["keys"] == [None, None, "param:k"]
    assert out["copyable"] == 1


@needs_node
def test_merge_sources_keep_both_uses_lowest_free_copy_suffix(tmp_path):
    out = _run_editors(tmp_path, """
const list = [{ name: "p12", dc: "12" }];
m.mergeSources(list, [{ name: "p12", dc: "5" }], "both");
m.mergeSources(list, [{ name: "p12", dc: "6" }, { name: "p5", dc: "5" }], "both");
const over = [{ name: "a" }, { name: "p12", dc: "12" }];
m.mergeSources(over, [{ name: "p12", dc: "9" }], "overwrite");
console.log(JSON.stringify({ names: list.map((s) => s.name), clashes: m.sourceClashes(list, [{ name: "p5" }, { name: "zz" }]), over }));
""")
    assert out["names"] == ["p12", "p12_copy1", "p12_copy2", "p5"]
    assert out["clashes"] == ["p5"]
    assert out["over"] == [{"name": "a"}, {"name": "p12", "dc": "9"}]


def test_copy_controls_are_shared_by_probes_parameters_and_sources():
    app = _static("app.js")
    for section, label, handler in [("probes", "Copy probes from", "copyProbes"), ("parameters", "Copy parameters from", "copyParameters"),
                                    ("sources", "Copy sources from", "copySources")]:
        assert f'<CopyFrom label="{label}"' in app and f"@pick=\"copyInto('{section}', {handler}, $event)\"" in app
    # One prompt, shown in the section being copied into.
    for section in ["sources", "parameters"]:
        assert f"<CopyPrompt v-if=\"copyPrompt && copyPrompt.section === '{section}'\"" in app
    assert "finishCopy" not in app
    editors = _static("editors.js")
    start = editors[editors.index("function startCopy("):]
    assert start.index("copyPrompt.value = null") < start.index("if (clashes.length)")
    assert 'modes: ["skip", "overwrite"]' not in editors  # modes are passed by each section
    assert '["skip", "overwrite"], (mode)' in editors and '["skip", "overwrite", "both"], (mode)' in editors


# --- config panel sections (section-chrome) --------------------------------

@needs_node
def test_section_summaries(tmp_path):
    out = _run_editors(tmp_path, """
const tran = { type: "tran", analysis: { tstep: "1u", tstop: "5m" }, probes: { voltage: ["/IN", "/OUT"], current: ["R1"] },
  parameters: [{ ref: "R1", value: "1k" }, { ref: "" }] };
const full = { type: "tran", analysis: { tstep: 1e-6, tstart: "1m", uic: true } };
const ac = { type: "ac", analysis: { variation: "dec", points: 20, fstart: "10", fstop: "1Meg" }, probes: ["/x"], sources: [{ name: "a" }, { name: "b" }] };
console.log(JSON.stringify([
  m.analysisSummary(tran), m.analysisSummary(full), m.analysisSummary(ac), m.analysisSummary({ type: "ac" }),
  m.probesSummary(tran), m.probesSummary(ac), m.probesSummary({}),
  m.parametersSummary(tran), m.parametersSummary({ parameters: [{ ref: "A" }, { model: "M" }] }), m.parametersSummary({}),
  m.sourcesSummary(ac), m.sourcesSummary({ sources: [{ name: "a" }] }), m.sourcesSummary(tran),
]));
""")
    assert out == [
        ".tran 1u 5m", ".tran 0.000001 ? 1m uic",
        ".ac dec 20 10 1Meg", ".ac ? ? ? ?",
        "(2V, 1I)", "(1V, 0I)", "(0V, 0I)",
        "(1)", "(2)", "(0)",
        "(2)", "(1)", "(0)",
    ]


def test_config_sections_order_and_title_bars():
    import re
    app = _static("app.js")
    sections = re.findall(r'<ConfigSection[^>]*\bid="(\w+)"', app)
    assert sections == ["analysis", "probes", "parameters", "sweep", "sources"]
    assert "<h3>" not in app[app.index('<div class="config-body">'):app.index("</aside>", app.index('<div class="config-body">'))].split("v-else-if=\"study.sources")[0]
    editors = _static("editors.js")
    section = editors[editors.index("export const ConfigSection"):]
    section = section[:section.index("};")]
    bar = section[section.index('<h3 class="section-bar">'):section.index("</h3>")]
    # toggle, title, summary, actions, in that order; the toggle reports its state
    order = [bar.index(k) for k in ('class="section-toggle"', 'class="section-title"', 'class="section-summary"', 'name="actions"')]
    assert order == sorted(order)
    assert ':aria-expanded="!collapsed"' in bar and ":aria-controls=" in bar and "expand_circle_up" in bar and "expand_circle_down" in bar
    assert 'v-show="!collapsed"' in section


def test_collapsed_sections_are_remembered_per_browser():
    app = _static("app.js")
    assert 'const SECTIONS_KEY = "spiceanalyst:sections";' in app
    assert "saveJSON(SECTIONS_KEY" in app and "filter((id) => SECTION_IDS.includes(id))" in app
    # copying expands the section it copies into
    assert "function copyInto(id, copy, studyId) { collapsedSections.delete(id); focusedSource.value = null; copy(studyId); }" in app


def test_copy_from_is_an_icon_menu():
    editors = _static("editors.js")
    # the menu itself is MenuButton, which CopyFrom (and the parameter grid's axis cell) use
    copy = editors[editors.index("export const MenuButton"):editors.index("export const ConfigSection")]
    assert '<Icon name="content_copy"/>' in copy and 'aria-haspopup="menu"' in copy and 'role="menu"' in copy and 'role="menuitem"' in copy
    assert '<span v-if="candidates.length"' in copy and "<select" not in copy
    for key in ["ArrowDown", "ArrowUp", "Home", "End", "Enter", "Escape", "Tab"]:
        assert key in copy
    assert 'document.addEventListener("mousedown", this.onOutside, true)' in copy


def test_analysis_inputs_are_captioned_stacks():
    import re
    css = _static("app.css")
    rule = re.search(r"\.analysis \.src \{([^}]*)\}", css).group(1)
    assert "flex-direction: column" in rule


@needs_node
def test_rename_probe_outcomes(tmp_path):
    out = _run_editors(tmp_path, """
const r = [];
let l = ["/in", "/out"]; r.push(m.renameProbe(l, 0, " /src "), [...l]);
l = ["/in", "/out"]; r.push(m.renameProbe(l, 0, "/in"), [...l]);
l = ["/in", "/out"]; r.push(m.renameProbe(l, 0, "/OUT"), [...l]);
l = ["/in", "/out"]; r.push(m.renameProbe(l, 0, "/IN"), [...l]);
l = ["/in", "/out"]; r.push(m.renameProbe(l, 0, "  "), [...l]);
console.log(JSON.stringify(r));
""")
    assert out == ["changed", ["/src", "/out"], "same", ["/in", "/out"], "duplicate", ["/in", "/out"],
                   "changed", ["/IN", "/out"], "removed", ["/out"]]


@needs_node
def test_insert_probe_outcomes(tmp_path):
    out = _run_editors(tmp_path, """
const r = [];
let l = ["/in", "/out"]; r.push(m.insertProbe(l, l.length, "/mid"), [...l]);
l = ["/in", "/out"]; r.push(m.insertProbe(l, 0, "/top"), [...l]);
l = ["/in", "/out"]; r.push(m.insertProbe(l, 1, "/mid"), [...l]);
l = ["R1"]; r.push(m.insertProbe(l, 1, "r1"), [...l]);
l = ["R1"]; r.push(m.insertProbe(l, 0, ""), [...l]);
r.push(m.duplicateProbeMessage("/OUT ", "voltage"), m.duplicateProbeMessage("r1", "current"));
console.log(JSON.stringify(r));
""")
    assert out == ["changed", ["/in", "/out", "/mid"], "changed", ["/top", "/in", "/out"],
                   "changed", ["/in", "/mid", "/out"], "duplicate", ["R1"], "empty", ["R1"],
                   "/OUT is already a voltage probe", "r1 is already a current probe"]


def test_combo_notes_are_opt_in_labels():
    combo = _combo_src()
    assert "notes: { type: Object, default: null }" in combo
    assert '{{ option }}<span v-if="notes && notes[option]" class="note">{{ notes[option] }}</span>' in combo


@needs_node
def test_entry_settings_lines_in_applied_order(tmp_path):
    out = _run_editors(tmp_path, """
const show = (e) => m.entrySettings(e).map((l) => [m.kindLetter(e), l.name, l.slot, !!l.fixed, !!l.ambiguous, m.settingText(e, l) ?? null]);
console.log(JSON.stringify([
  show({ ref: "XRV1", params: { pos: "0" } }),
  show({ ref: "V1", dc: "5", ac: { mag: "1", phase: "90" } }),
  show({ model: "__RV1", params: { position: "0.2" } }),
  show({ param: "R_base", value: "10k" }),
  show({ ref: "R1", params: { tc1: "1m" }, value: "47k" }),
  show({ ref: "V1", Dc: "5", params: { ac: "1" } }),
  show({ model: "M", params: { dc: "1" } }),
]));
""")
    assert out == [
        [["E", "pos", "param", False, False, "0"]],
        [["E", "dc", "dc", False, False, "5"], ["E", "ac", "ac", False, False, {"mag": "1", "phase": "90"}]],
        [["M", "position", "param", False, False, "0.2"]],
        [["P", "value", "value", True, False, "10k"]],
        [["E", "value", "value", False, False, "47k"], ["E", "tc1", "param", False, False, "1m"]],
        [["E", "dc", "dc", False, False, "5"], ["E", "ac", "param", False, True, "1"]],
        [["M", "dc", "param", False, False, "1"]],
    ]


@needs_node
def test_rename_add_remove_settings(tmp_path):
    out = _run_editors(tmp_path, """
const line = (e, name) => m.entrySettings(e).find((l) => l.name === name);
const r = [];
let e = { ref: "XRV1", params: { R: "100k", POS: "0.2" } };
r.push(m.renameSetting(e, line(e, "R"), "pos"), JSON.stringify(e));
r.push(m.renameSetting(e, line(e, "R"), "Rx"), JSON.stringify(e));          // renamed in place, order kept
e = { ref: "V1", params: { DC2: "5" } };
r.push(m.renameSetting(e, line(e, "DC2"), "dc"), JSON.stringify(e));       // into the key
e = { ref: "R1", value: "47k", params: { a: "1" } };
r.push(m.renameSetting(e, line(e, "value"), "w"), JSON.stringify(e));      // out to params, at the end
r.push(m.renameSetting(e, line(e, "a"), ""), JSON.stringify(e));           // blank param name allowed
e = { ref: "V1", Dc: "5" };
r.push(m.renameSetting(e, line(e, "dc"), " "), JSON.stringify(e));         // refused
r.push(m.renameSetting({ param: "n", value: "2" }, { key: "slot:value", slot: "value", name: "value", fixed: true }, "x"));
e = { ref: "V1" };
r.push(m.addSetting(e, "ac"), m.addSetting(e, "tc1"), m.addSetting(e, "AC"), m.addSetting(e, " "), JSON.stringify(e));
e = { model: "M" };
r.push(m.addSetting(e, "dc"), JSON.stringify(e));                          // a param on a model
e = { ref: "X", params: { a: "1" }, Dc: "5" };
m.removeSetting(e, line(e, "a")); m.removeSetting(e, line(e, "dc"));
r.push(JSON.stringify(e));
e = { ref: "V1", Dc: "5" };
m.setSettingText(e, line(e, "dc"), ""); r.push(JSON.stringify(e));        // kept as "", key spelling kept
e = { ref: "V1" };
m.setSettingAc(e, "phase", "90"); m.setSettingAc(e, "mag", "1"); m.setSettingAc(e, "phase", "90"); r.push(JSON.stringify(e));
m.setSettingAc(e, "mag", ""); r.push(JSON.stringify(e));
console.log(JSON.stringify(r));
""")
    assert out == [
        "duplicate", '{"ref":"XRV1","params":{"R":"100k","POS":"0.2"}}',
        "changed", '{"ref":"XRV1","params":{"Rx":"100k","POS":"0.2"}}',
        "changed", '{"ref":"V1","dc":"5"}',
        "changed", '{"ref":"R1","params":{"a":"1","w":"47k"}}',
        "changed", '{"ref":"R1","params":{"":"1","w":"47k"}}',
        "refused", '{"ref":"V1","Dc":"5"}',
        "refused",
        "changed", "changed", "duplicate", "empty", '{"ref":"V1","ac":"","params":{"tc1":""}}',
        "changed", '{"model":"M","params":{"dc":""}}',
        '{"ref":"X"}',
        '{"ref":"V1","Dc":""}',
        '{"ref":"V1","ac":{"mag":"1","phase":"90"}}',
        '{"ref":"V1","ac":""}',
    ]


@needs_node
def test_entry_kinds_resolve_block_and_convert(tmp_path):
    out = _run_editors(tmp_path, """
const net = { available: true, components: ["R1", "XRV1"], models: { __RV1: [] }, param_defs: { R_base: "10k", r1: "1" } };
const r = [];
r.push(m.resolveKinds("r1", net), m.resolveKinds("__rv1", net), m.resolveKinds("gain", net), m.resolveKinds("R1", { available: false }));
r.push(m.kindForNewTarget("r1", undefined, net), m.kindForNewTarget("__RV1", undefined, net), m.kindForNewTarget("gain", undefined, net),
       m.kindForNewTarget("R_base", "E", net), m.kindForNewTarget("R1", undefined, null));
r.push(m.kindBlockers({ ref: "XRV1", params: { R: "1" } }, "M"), m.kindBlockers({ ref: "XRV1", params: { R: "1" } }, "P"));
r.push(m.kindBlockers({ ref: "V1", value: "1", dc: "2", ac: "" }, "M"), m.kindBlockers({ ref: "V1", value: "1", dc: "2" }, "P"));
r.push(m.kindBlockers({ model: "M", params: { a: "1" } }, "P"), m.kindBlockers({ param: "k", value: "3" }, "M"), m.kindBlockers({ param: "k", value: "" }, "M"));
const conv = (e, k) => { m.convertEntry(e, k); return JSON.stringify(e); };
r.push(conv({ param: "R1", value: "" }, "E"), conv({ param: "R1", value: "5" }, "E"), conv({ ref: "R1", value: "47k" }, "P"),
       conv({ ref: "R1" }, "P"), conv({ ref: "X", params: { a: "1" } }, "M"), conv({ model: "M", params: { a: "1" } }, "E"),
       conv({ param: "k", value: "" }, "M"), conv({ ref: "V1", dc: "" }, "M"));
console.log(JSON.stringify(r));
""")
    assert out == [
        ["E", "P"], ["M"], [], [],
        "E", "M", "P", "E", "P",
        [], ["R"],
        ["value", "dc"], ["dc"],
        ["a"], ["value"], [],
        '{"ref":"R1"}', '{"ref":"R1","value":"5"}', '{"param":"R1","value":"47k"}',
        '{"param":"R1","value":""}', '{"model":"X","params":{"a":"1"}}', '{"ref":"M","params":{"a":"1"}}',
        '{"model":"k"}', '{"model":"V1"}',
    ]


@needs_node
def test_move_entry_between_boundaries(tmp_path):
    out = _run_editors(tmp_path, """
const run = (from, to) => { const l = ["a", "b", "c", "d"]; const moved = m.moveEntry(l, from, to); return [moved, l.join("")]; };
console.log(JSON.stringify([run(2, 0), run(0, 4), run(1, 3), run(3, 1), run(1, 1), run(1, 2), run(0, 5)]));
""")
    assert out == [[True, "cabd"], [True, "bcda"], [True, "acbd"], [True, "adbc"], [False, "abcd"], [False, "abcd"], [False, "abcd"]]


@needs_node
def test_without_blank_parameters_drops_blank_part_keys(tmp_path):
    out = _run_editors(tmp_path, """
const cfg = { studies: [{ id: "a", parameters: [
  { ref: "V1", Dc: "", ac: "", value: " " },
  { ref: "V2", dc: "5", ac: "" },
  { param: "k", value: "" },
  { model: "M", params: { value: "" , x: "1"} },
] }] };
console.log(JSON.stringify(m.withoutBlankParameters(cfg).studies[0].parameters));
""")
    assert out == [{"ref": "V2", "dc": "5"}, {"param": "k", "value": ""}, {"model": "M", "params": {"value": "", "x": "1"}}]


@needs_node
def test_part_value_is_labelled_and_round_trips(tmp_path):
    out = _run_editors(tmp_path, """
const line = (e, name) => m.entrySettings(e).find((l) => l.name === name);
const r = [];
let e = { ref: "R1", value: "47k", params: { value: "1" } };
r.push(m.entrySettings(e).map((l) => l.label || l.name));
r.push(m.renameSetting(e, line(e, "value"), "[value]"));      // unchanged label: no-op
e = { ref: "R1" };
r.push(m.addSetting(e, "[Value]"), JSON.stringify(e));          // the brackets mean the part's value
r.push(m.addSetting(e, "value"));
console.log(JSON.stringify(r));
""")
    assert out == [["[value]", "value"], "same", "changed", '{"ref":"R1","value":""}', "duplicate"]


def test_add_row_fills_a_new_parts_netlist_value():
    grid = _parameter_grid_template()
    src = _static("editors.js")
    assert 'const value = kind === "E" && !this.editors.isSource(name) ? this.editors.partValue(name) : null;' in grid
    assert "if (value !== null) created.value = value;" in grid
    assert grid.index("created.value = value") < grid.index("this.editors.autopopulateEntry(created, name)")
    assert "netlist.value.values" in src and "partValue," in src


@needs_node
def test_append_source_from_the_add_row(tmp_path):
    out = _run_editors(tmp_path, """
const empty = {};
const a = m.appendSource(empty, "  in ");
const some = {sources: [{name: "p12", type: "V", nets: ["/P", "GND"], DC: 12}]};
const b = m.appendSource(some, "clk");
const blank = {};
const c = m.appendSource(blank, "   ");
console.log(JSON.stringify({a, empty, b, some, c, blank}));
""")
    assert out["a"] == 0 and out["empty"] == {"sources": [{"name": "in", "type": "V", "nets": ["", "GND"]}]}
    assert out["b"] == 1 and out["some"]["sources"][1] == {"name": "clk", "type": "V", "nets": ["", "GND"]}
    assert out["some"]["sources"][0]["DC"] == 12
    assert out["c"] == -1 and out["blank"] == {}


def test_sources_are_one_table():
    app = _static("app.js")
    sources = app[app.index('<ConfigSection id="sources"'):app.index("</ConfigSection>", app.index('<ConfigSection id="sources"'))]
    assert '<div class="stable" ref="sourceTable">' in sources and 'class="shead"' in sources
    for head in ("<span>name</span>", "<span>+ net</span>", "<span>&minus; net</span>", "<span>DC</span>", "<span>AC</span>", "&ang;</span>"):
        assert head in sources
    assert ':data-source="i"' in sources and 'placeholder="+ source"' in sources
    assert "+ Add source" not in app and 'class="param source"' not in app
    # the stimulus line shows for a stimulus, or while the source holds focus
    assert 'v-if="s.stimulus || focusedSource === i" class="sstim"' in sources
    assert "'DC of ' + (s.name || 'source')" in sources and "'AC phase of ' + (s.name || 'source')" in sources
    assert 'class="badge warn ac-span"' in sources
    assert ".sfields .ac-span { grid-column: span 2;" in _static("app.css")
    assert "editors.addSource(newSourceName.value)" in app and '.net-pos input' in app


@needs_node
def test_row_drag_keys_move_one_place(tmp_path):
    out = _run_editors(tmp_path, """
const list = ["p12", "n12", "in"];
const host = {drag: null};
const drag = m.createRowDrag(host, {container: () => null, rows: () => [], count: () => list.length,
  move: (from, to) => m.moveEntry(list, from, to)});
const ev = (key) => ({key, preventDefault() {}});
const up = drag.key(2, ev("ArrowUp"));
const after = [...list];
const top = drag.key(0, ev("ArrowUp"));
const down = drag.key(1, ev("ArrowDown"));
const other = drag.key(0, ev("Enter"));
console.log(JSON.stringify({up, after, top, down, list, other}));
""")
    assert out["up"] is True and out["after"] == ["p12", "in", "n12"]
    assert out["top"] is False and out["other"] is False
    assert out["down"] is True and out["list"] == ["p12", "n12", "in"]


def test_sources_reorder_like_parameters():
    app = _static("app.js")
    sources = app[app.index('<ConfigSection id="sources"'):app.index("</ConfigSection>", app.index('<ConfigSection id="sources"'))]
    assert '<div class="shead"><span></span><span>name</span>' in sources
    assert 'class="shandle" title="Drag to reorder"' in sources
    assert '@pointerdown="sourceRowDrag.start(i, $event)" @keydown="moveSourceByKey(i, $event)"><Icon name="drag_indicator"/>' in sources
    assert 'class="drop-bar"' in sources and "dragged: sourceDrag.drag" in sources
    assert "createRowDrag(sourceDrag," in app and "moveEntry(study.value.sources, from, to)" in app
    grid = _static("editors.js")
    assert "this.rowDrag = createRowDrag(this," in grid
    assert "--src-cols: 14px " in _static("app.css")


def test_dense_tables_mark_focus_inside_the_cell():
    import re
    css = _static("app.css")
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    focus = [(sel, body) for sel, body in rules if ".sfields input:focus:not(:disabled)" in sel]
    assert focus, "missing dense-table focus rule"
    sel, body = focus[0]
    for cell in (".probe-row .combo input:focus", ".pcell input:not([type=\"checkbox\"]):focus:not(:disabled)", ".sstim select:focus", ".sadd input:focus"):
        assert cell in sel
    assert "outline: none" in body and "border-color: var(--accent)" in body and "inset 0 0 0 1px var(--accent)" in body
    warn = [body for sel, body in rules if ".sfields .warnwrap input:focus" in sel]
    assert warn and "var(--warn-bg)" in warn[0]
    # the standard ring stays for other fields
    assert "input:focus-visible, button:focus-visible, select:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }" in css


# --- sheets of a hierarchy ---

HIER = "hier/hier.kicad_sch"


@pytest.fixture
def hier_root(root):
    shutil.copytree(ASSETS / "hier", root / "hier", ignore=shutil.ignore_patterns("*-backups", "*.kicad_prl"))
    return root


HIER_SUBSHEETS = ("hier/amp.kicad_sch", "hier/bias.kicad_sch", "hier/channel.kicad_sch")


def listed(root):
    return {p["path"]: p for p in projects.list_projects(root)}


def test_listing_shows_the_root_not_sub_sheets(hier_root):
    listing = listed(hier_root)
    assert listing[HIER] == {"path": HIER, "has_config": False, "has_netlist": True}
    assert not set(HIER_SUBSHEETS) & set(listing)


def test_sub_sheet_with_a_config_is_listed(hier_root):
    projects.create_config(hier_root, "hier/amp.kicad_sch")
    listing = listed(hier_root)
    assert listing["hier/amp.kicad_sch"]["has_config"] is True
    assert "hier/bias.kicad_sch" not in listing


def test_autosave_copy_not_listed(hier_root):
    shutil.copy(hier_root / HIER, hier_root / "hier" / "_autosave-hier.kicad_sch")
    assert "hier/_autosave-hier.kicad_sch" not in listed(hier_root)


def test_project_file_without_schematic_not_listed(root):
    (root / "lone").mkdir()
    (root / "lone" / "x.kicad_pro").write_text("{}")
    assert not [p for p in listed(root) if p.startswith("lone/")]


def test_config_without_project_file_is_listed(root):
    shutil.copytree(ASSETS / "rc_lowpass", root / "rc_lowpass")
    assert not (root / "rc_lowpass" / "rc_lowpass.kicad_pro").exists()
    assert listed(root)["rc_lowpass/rc_lowpass.kicad_sch"]["has_config"] is True


def test_project_file_symlinked_from_outside_does_not_qualify(root, tmp_path):
    (root / "stray").mkdir()
    (root / "stray" / "s.kicad_sch").write_text("(kicad_sch)")
    outside = tmp_path / "s.kicad_pro"
    outside.write_text("{}")
    symlink_or_skip(root / "stray" / "s.kicad_pro", outside)
    assert "stray/s.kicad_sch" not in listed(root)


def test_temporary_copy_with_project_file_not_listed(hier_root):
    copy = hier_root / "hier" / ".hier.abc-0.spiceanalyst-tmp.kicad_sch"
    shutil.copy(hier_root / HIER, copy)
    shutil.copy(hier_root / "hier" / "hier.kicad_pro", copy.with_suffix(".kicad_pro"))
    assert not [p for p in listed(hier_root) if "spiceanalyst-tmp" in p]


def test_unlisted_sub_sheet_still_opens(hier_root, client):
    amp = "hier/amp.kicad_sch"
    assert amp not in listed(hier_root)
    assert client.get("/api/projects/config", params={"path": amp}).status_code == 404
    assert client.post("/api/projects", json={"path": amp}).status_code == 201
    assert client.get("/api/projects/config", params={"path": amp}).json()["config"]["project"] == "amp"
    assert client.get("/api/projects/netlist", params={"path": amp}).status_code == 200
    status = client.get("/api/projects/netlist/status", params={"path": amp})
    assert status.status_code == 200 and status.json()["status"] == "missing"


def test_sheet_listing(hier_root, client):
    listing = client.get("/api/projects/sheets", params={"path": HIER}).json()
    assert [e["path"] for e in listing] == ["/", "/amp/", "/amp/bias/", "/ch1/", "/ch2/"]
    assert listing[1]["file"] == "amp.kicad_sch"


def test_flat_project_sheet_listing(root, client):
    assert client.get("/api/projects/sheets", params={"path": DIVIDER}).json() == [
        {"path": "/", "file": "basic_R_divider.kicad_sch"}
    ]


def test_sheet_listing_confined_to_root(root, client):
    assert client.get("/api/projects/sheets", params={"path": "../x.kicad_sch"}).status_code == 400


AMP_NETLIST = ".title amp\nR7 GND /OUT 1k\nR1 /IN n1 10k\nV9 n1 0 DC 1\n.end\n"


def test_pickers_follow_the_sheet(hier_root, client):
    (hier_root / "hier" / "_spice" / "hier.amp.cir").write_text(AMP_NETLIST)
    amp = client.get("/api/projects/netlist", params={"path": HIER, "sheet": "/amp/"}).json()
    assert amp["available"] and "/OUT" in amp["nets"] and "/amp/OUT" not in amp["nets"]
    whole = client.get("/api/projects/netlist", params={"path": HIER}).json()
    assert "/amp/OUT" in whole["nets"]


def test_missing_sheet_netlist_unavailable(hier_root, client):
    info = client.get("/api/projects/netlist", params={"path": HIER, "sheet": "/amp/"}).json()
    assert info["available"] is False and "hier.amp.cir" in info["reason"] and "beside the schematic" not in info["reason"]


def test_old_sheet_netlist_named_in_the_unavailable_reason(hier_root, client):
    (hier_root / "hier" / "hier.amp.cir").write_text(AMP_NETLIST)
    info = client.get("/api/projects/netlist", params={"path": HIER, "sheet": "/amp/"}).json()
    assert info["available"] is False and "_spice" in info["reason"] and "hier.amp.cir" in info["reason"]
    status = client.get("/api/projects/netlist/status", params={"path": HIER, "sheet": "/amp/"}).json()
    assert status["status"] == "missing" and status["legacy"] == "hier/hier.amp.cir"


def test_sheet_status_and_problem(hier_root, client):
    status = client.get("/api/projects/netlist/status", params={"path": HIER, "sheet": "/amp/"}).json()
    assert status["status"] == "missing" and status["netlist"] == "hier/_spice/hier.amp.cir" and "problem" not in status
    bad = client.get("/api/projects/netlist/status", params={"path": HIER, "sheet": "/nope/"}).json()
    assert bad["status"] == "missing" and "nope" in bad["problem"]


def test_export_the_selected_sheet(hier_root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    client = TestClient(create_app(hier_root))
    whole = hier_root / "hier" / "_spice" / "hier.cir"
    before = whole.read_bytes()
    response = client.post("/api/projects/netlist/export", json={"path": HIER, "sheet": "/amp/"})
    assert response.status_code == 200
    assert response.json()["netlist"] == "hier/_spice/hier.amp.cir" and response.json()["status"] == "current"
    assert (hier_root / "hier" / "_spice" / "hier.amp.cir").is_file()
    assert whole.read_bytes() == before


def test_export_of_unknown_sheet_fails(hier_root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    client = TestClient(create_app(hier_root))
    response = client.post("/api/projects/netlist/export", json={"path": HIER, "sheet": "/nope/"})
    assert response.status_code == 422 and "nope" in response.json()["error"]


def test_temporary_copies_not_listed(hier_root, client):
    (hier_root / "hier" / ".amp.abcd-0.spiceanalyst-tmp.kicad_sch").write_text("(kicad_sch)")
    paths = [p["path"] for p in client.get("/api/projects").json()]
    assert HIER in paths and not any("spiceanalyst-tmp" in p for p in paths)


def test_run_uses_the_study_sheet(hier_root, client, monkeypatch):
    from spiceanalyst.web import projects

    seen = []
    monkeypatch.setattr(
        projects, "run_study", lambda netlist, study, *a, **k: seen.append(Path(netlist).name) or {"status": "ok"}
    )
    (hier_root / "hier" / "_spice" / "hier.amp.cir").write_text(AMP_NETLIST)
    config = {
        "project": "hier.kicad_sch",
        "studies": [{"id": "a", "name": "a", "type": "op", "probes": ["/OUT"], "sheet": "/amp/"}],
    }
    (hier_root / "hier" / "hier.json").write_text(json.dumps(config))
    response = client.post("/api/projects/run", json={"path": HIER, "study_id": "a"})
    assert response.status_code == 200, response.text
    assert seen == ["hier.amp.cir"]


# --- sweeps: kept on save, run at the nominal configuration -------------------------------

SWEEP_AXIS = [{"targets": [{"ref": "R1", "field": "value"}], "values": ["1k", "2k", "4k"]}]


def _with_sweep(root: Path) -> dict:
    loaded = projects.load_project_config(root, DIVIDER)
    config = loaded["config"]
    config["studies"][0]["sweep"] = json.loads(json.dumps(SWEEP_AXIS))
    projects.save_project_config(root, DIVIDER, config, loaded["version"])
    return projects.load_project_config(root, DIVIDER)


def test_save_keeps_sweep_after_parameter_edit(root):
    loaded = _with_sweep(root)
    loaded["config"]["studies"][0]["parameters"] = [{"ref": "R2", "value": "2k"}]
    projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    written = json.loads(config_file(root).read_text())
    assert written["studies"][0]["sweep"] == SWEEP_AXIS
    assert written["studies"][0]["parameters"] == [{"ref": "R2", "value": "2k"}]


def test_save_rejects_invalid_sweep_and_leaves_file(root):
    loaded = projects.load_project_config(root, DIVIDER)
    before = config_file(root).read_text()
    loaded["config"]["studies"][0]["sweep"] = [{"targets": [{"param": "a"}], "start": 0, "stop": 1, "step": 0}]
    with pytest.raises(projects.InvalidConfig, match="'step' of zero"):
        projects.save_project_config(root, DIVIDER, loaded["config"], loaded["version"])
    assert config_file(root).read_text() == before


@needs_ngspice
def test_run_study_without_sweep_has_no_notice(root):
    assert "notice" not in projects.run_project_study(root, DIVIDER, "op")


@needs_node
def test_sweep_edited_in_ui_round_trips(client, root, tmp_path):
    """A sweep built with the editor's own edits saves through the API, and spiceanalyst run accepts it."""
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    study = loaded["config"]["studies"][0]
    study["parameters"] = [{"ref": "R1", "value": "1k"}, {"ref": "R2", "value": "1k"}, {"param": "gain", "value": "2"}]
    script = tmp_path / "edit.mjs"
    script.write_text(
        "const m = await import(process.argv[2]);\n"
        f"const s = {json.dumps(study)};\n"
        "m.assignLine(s, { ref: 'R1', field: 'value' }, 'new', '1k');\n"
        "m.setMode(s.sweep[0], 'log'); m.setRangeField(s.sweep[0], 'start', '1k');\n"
        "m.setRangeField(s.sweep[0], 'stop', '100k'); m.setRangeField(s.sweep[0], 'num', '3');\n"
        "m.assignLine(s, { ref: 'R2', field: 'value' }, 0, '1k');\n"          # zipped: the range becomes a list
        "m.setItem(s.sweep[0], 2, 1, '47k');\n"
        "m.setTargetName(s.sweep[0].targets[1], 'Rlow');\n"
        "m.assignLine(s, { param: 'gain' }, 'new', '2'); m.addRow(s.sweep[1], ['{2*gain}']);\n"
        "m.setEnabled(s.sweep[1], false);\n"
        "console.log(JSON.stringify(s));\n"
    )
    sweep_js = Path(projects.__file__).parent / "static" / "sweep.js"
    edited = json.loads(run_node(script, sweep_js.as_uri()).stdout)
    loaded["config"]["studies"][0] = edited
    saved = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": loaded["version"]})
    assert saved.status_code == 200, saved.text
    written = json.loads(config_file(root).read_text())["studies"][0]["sweep"]
    assert written == [
        {"targets": [{"ref": "R1", "field": "value"}, {"ref": "R2", "field": "value", "name": "Rlow"}],
         "values": [[1000, "1k"], [10000, "1k"], [100000, "47k"]]},
        {"targets": [{"param": "gain"}], "values": [2, "{2*gain}"], "enabled": False},
    ]
    reloaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()["config"]
    cli.validate_config(reloaded)
    from spiceanalyst import sweep

    assert sweep.point_count(written) == 3
    assert sweep.sweep_targets(written) == written[0]["targets"]


def test_sweep_range_error_comes_back_from_save(client, root):
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    loaded["config"]["studies"][0]["sweep"] = [{"targets": [{"param": "a"}], "start": 1, "stop": 0, "step": 0.5}]
    response = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": loaded["config"], "version": loaded["version"]})
    assert response.status_code == 422
    assert "points away from 'stop'" in response.json()["error"]


# --- plot colour tokens: CSS and the PNG-export copy in plot.js ---

STATIC = Path(__file__).parent.parent / "src" / "spiceanalyst" / "web" / "static"


def _light_css_tokens():
    import re

    css = (STATIC / "app.css").read_text()
    m = re.search(r":root\s*\{(.*?)\n\}", css, re.S)
    assert m, "light :root block not found in app.css"
    tokens = dict(re.findall(r"--(plot-[\w-]+):\s*(#[0-9a-fA-F]{6})", m.group(1)))
    assert "plot-grid" in tokens, "--plot-grid not found in the light :root block"
    return tokens


def _light_js_tokens():
    import re

    js = (STATIC / "plot.js").read_text()
    m = re.search(r"LIGHT_TOKENS\s*=\s*\{(.*?)\n\};", js, re.S)
    assert m, "LIGHT_TOKENS literal not found in plot.js"
    body = m.group(1)
    tm = re.search(r"traces:\s*\[(.*?)\]", body, re.S)
    assert tm, "LIGHT_TOKENS.traces not found in plot.js"
    traces = re.findall(r"#[0-9a-fA-F]{6}", tm.group(1))
    scalars = dict(re.findall(r"(\w+):\s*\"(#[0-9a-fA-F]{6})\"", body.replace(tm.group(0), "")))
    return scalars, traces


def test_light_tokens_match_css():
    css = _light_css_tokens()
    scalars, traces = _light_js_tokens()
    names = ["bg", "grid", "axis", "text", "trace", "cursor", "ycursor", "crosshair"]
    for name in names:
        assert name in scalars, f"LIGHT_TOKENS.{name} missing"
        assert scalars[name].lower() == css[f"plot-{name}"].lower(), name
    assert len(traces) == 8
    for i, colour in enumerate(traces):
        assert colour.lower() == css[f"plot-trace-{i}"].lower(), f"traces[{i}]"


def _luminance(hex_colour):
    def channel(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(int(hex_colour[i:i + 2], 16)) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_light_grid_contrast():
    css = _light_css_tokens()
    grid_contrast = _contrast(css["plot-grid"], css["plot-bg"])
    assert grid_contrast >= 1.4
    assert grid_contrast < _contrast(css["plot-axis"], css["plot-bg"])


def test_expr_list_shifts_left_to_stay_inside_its_clipping_panel():
    src = _static("editors.js")
    fit = src[src.index("    fitBox() {"):src.index("    showTip(item)")]
    assert "if (this.shiftable)" in fit and "left - box.left" in fit and "box.right - 4" in fit
    expr = src[src.index("export const ExprInput"):src.index("// Autopopulation helpers")]
    assert "shiftable: true" in expr and "left: shiftX + 'px'" in expr
    assert "shiftable" not in _combo_src().replace("if (this.shiftable)", "")  # Combo is unchanged


def _set_project(root, value):
    path = config_file(root)
    data = json.loads(path.read_text())
    data["project"] = value
    path.write_text(json.dumps(data))
    return path


def test_kicad_pro_project_is_read_and_exported_as_the_schematic(root, tmp_path, monkeypatch):
    from tests.support import fake_kicad_cli

    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    _set_project(root, "basic_R_divider.kicad_pro")
    client = TestClient(create_app(root))
    schematic = root / DIVIDER
    schematic.with_name("basic_R_divider.src.cir").write_text(".title new\nR1 VCC /Vout 1k\nR2 /Vout 0 1k\nV1 VCC 0 DC 5\n.end\n")
    assert client.get("/api/projects/netlist/status", params={"path": DIVIDER}).status_code == 200
    assert client.get("/api/projects/netlist", params={"path": DIVIDER}).json()["available"] is True
    assert client.post("/api/projects/netlist/export", json={"path": DIVIDER}).status_code == 200
    assert calls.read_text().split()[-1].endswith("basic_R_divider.kicad_sch")


def test_missing_project_schematic_is_an_invalid_config(root, client):
    _set_project(root, "nope")
    for response in (
        client.get("/api/projects/netlist/status", params={"path": DIVIDER}),
        client.post("/api/projects/netlist/export", json={"path": DIVIDER}),
    ):
        assert response.status_code == 422
        assert "nope.kicad_sch" in response.json()["error"]


def test_legacy_kicad_sch_project_is_kept_on_load_and_save(root, client):
    path = _set_project(root, "basic_R_divider.kicad_sch")
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    config = loaded["config"]
    assert config["project"] == "basic_R_divider.kicad_sch"
    assert client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": config, "version": loaded["version"]}).status_code == 200
    assert json.loads(path.read_text())["project"] == "basic_R_divider.kicad_sch"


def test_saving_an_empty_project_is_refused(root, client):
    loaded = client.get("/api/projects/config", params={"path": DIVIDER}).json()
    config = {**loaded["config"], "project": ""}
    response = client.put("/api/projects/config", params={"path": DIVIDER}, json={"config": config, "version": loaded["version"]})
    assert response.status_code == 422 and "non-empty project name" in response.json()["error"]
    assert json.loads(config_file(root).read_text())["project"] != ""


def test_page_reports_and_answers_only_after_its_project_loads():
    """A page reports no project while loading one, and answers an agent's request after the load (#118 follow-up)."""
    app = _static("app.js")
    assert "loading: !!projectLoad.value" in app
    assert "unsavedNow(), !!projectLoad.value]" in app  # a load starting or ending is reported
    for handler in ("async function onAction(event) {", "async function onState(event) {"):
        body = app[app.index(handler):]
        assert body.index("await loadEnded();") < body.index("reply(")
    open_project = app[app.index("async function openProject() {"):app.index("async function loadProject() {")]
    assert "projectLoad.value = load" in open_project and "projectLoad.value === load" in open_project


def test_netlist_export_that_cannot_replace_names_the_netlist(root, tmp_path, monkeypatch):
    """A netlist held open elsewhere gives the one-line description, which MCP's export_netlist relays (#154)."""
    import os

    from spiceanalyst import oserrors
    from tests.support import fake_kicad_cli

    class Denied(PermissionError):
        winerror = 5

    def refuse(source, target):
        raise Denied(13, "Access is denied", str(source), None, str(target))

    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path)))
    monkeypatch.setattr(os, "replace", refuse)
    monkeypatch.setattr(oserrors, "WINDOWS", True)
    monkeypatch.setattr(oserrors, "_probe_write", lambda path: 32)
    client = TestClient(create_app(root))
    netlist = (root / DIVIDER).parent / "_spice" / "basic_R_divider.cir"
    before = netlist.read_bytes()
    response = client.post("/api/projects/netlist/export", json={"path": DIVIDER})
    assert response.status_code == 422
    assert response.json()["error"] == (
        f"Cannot write {netlist.resolve()}: it is open in another program; close it there and run again."
    )
    assert netlist.read_bytes() == before
    assert not any(".spiceanalyst-tmp" in p.name for p in netlist.parent.iterdir())
