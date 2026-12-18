"""The KiCad PCB editor plugin in kicad_plugin/: its metadata and its logic, without KiCad."""

import importlib.util
import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

PLUGIN_DIR = Path(__file__).parent.parent / "kicad_plugin"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def plugin():
    spec = importlib.util.spec_from_file_location("kicadspice_plugin", PLUGIN_DIR / "plugin.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_plugin_json_declares_one_pcb_button():
    data = json.loads((PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8"))
    for field in ("identifier", "name", "description"):
        assert data[field]
    assert data["runtime"]["type"] == "python"
    [action] = data["actions"]
    assert action["scopes"] == ["pcb"]
    assert action["show-button"] is True
    assert (PLUGIN_DIR / action["entrypoint"]).is_file()
    # KiCad 9 shows no toolbar button for an action without icons.
    for key in ("icons-light", "icons-dark"):
        assert action[key]
        for icon in action[key]:
            assert (PLUGIN_DIR / icon).read_bytes().startswith(PNG_SIGNATURE)


def test_requirements_list_only_kicad_python():
    lines = [line.strip() for line in (PLUGIN_DIR / "requirements.txt").read_text().splitlines()]
    requirements = [line for line in lines if line and not line.startswith("#")]
    assert len(requirements) == 1
    assert requirements[0].startswith("kicad-python")


def test_plugin_does_not_import_kicadspice():
    source = (PLUGIN_DIR / "plugin.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+kicadspice\b", source, re.MULTILINE)


def _files(*paths):
    present = {Path(p) for p in paths}
    return lambda path: Path(path) in present


def test_environment_variable_wins_over_path(plugin, tmp_path):
    exe = tmp_path / "custom" / "kicadspice"
    found = plugin.find_kicadspice(
        {"KICADSPICE_EXE": str(exe)}, lambda _: "/usr/bin/kicadspice", tmp_path, "linux", _files(exe)
    )
    assert found == str(exe)


def test_environment_variable_naming_a_missing_file(plugin, tmp_path):
    with pytest.raises(plugin.PluginError) as error:
        plugin.find_kicadspice({"KICADSPICE_EXE": "/nope/kicadspice"}, lambda _: "/usr/bin/kicadspice", tmp_path, "linux", _files())
    assert "KICADSPICE_EXE" in error.value.body


def test_found_on_path(plugin, tmp_path):
    assert plugin.find_kicadspice({}, lambda _: "/opt/bin/kicadspice", tmp_path, "linux", _files()) == "/opt/bin/kicadspice"


def test_usual_location_on_linux(plugin, tmp_path):
    exe = tmp_path / ".local" / "bin" / "kicadspice"
    assert plugin.find_kicadspice({}, lambda _: None, tmp_path, "linux", _files(exe)) == str(exe)


def test_usual_locations_on_windows(plugin, tmp_path):
    environ = {"APPDATA": str(tmp_path / "Roaming"), "LOCALAPPDATA": str(tmp_path / "Local")}
    exe = tmp_path / "Local" / "Programs" / "Python" / "Python313" / "Scripts" / "kicadspice.exe"
    assert plugin.find_kicadspice(environ, lambda _: None, tmp_path, "win32", _files(exe)) == str(exe)
    uv = tmp_path / ".local" / "bin" / "kicadspice.exe"
    assert plugin.find_kicadspice(environ, lambda _: None, tmp_path, "win32", _files(uv, exe)) == str(uv)


def test_not_found_gives_install_advice(plugin, tmp_path):
    with pytest.raises(plugin.PluginError) as error:
        plugin.find_kicadspice({}, lambda _: None, tmp_path, "linux", _files())
    assert "Install kicadspice" in error.value.body
    assert "KICADSPICE_EXE" in error.value.body


def test_project_file_from_the_api(plugin):
    project = SimpleNamespace(name="amp", path="/work/boards/amp")
    assert plugin.project_file(project) == Path("/work/boards/amp/amp.kicad_pro")


@pytest.mark.parametrize("project", [SimpleNamespace(name="amp", path=""), SimpleNamespace(name="", path="/work/amp")])
def test_project_without_a_folder(plugin, project):
    with pytest.raises(plugin.PluginError) as error:
        plugin.project_file(project)
    assert "kicadspice ui" in error.value.body


def test_launcher_runs_ui_without_the_plugins_python(plugin):
    calls = []

    def run(command, **options):
        calls.append((command, options))
        return SimpleNamespace(returncode=0, stdout="http://127.0.0.1:8000/\n", stderr="")

    environ = {"PATH": "/usr/bin", "PYTHONHOME": "/kicad/python", "KICAD_API_TOKEN": "secret", "HOME": "/home/me"}
    plugin.run_launcher("/bin/kicadspice", Path("/work/amp/amp.kicad_pro"), environ, "linux", run)
    [(command, options)] = calls
    assert command == ["/bin/kicadspice", "ui", str(Path("/work/amp/amp.kicad_pro"))]
    assert options["env"] == {"PATH": "/usr/bin", "HOME": "/home/me"}
    assert "creationflags" not in options


def test_launcher_failure_carries_its_output(plugin):
    def run(command, **options):
        return SimpleNamespace(returncode=1, stdout="", stderr="The schematic /work/amp/amp.kicad_sch does not exist.\n")

    with pytest.raises(plugin.PluginError) as error:
        plugin.run_launcher("/bin/kicadspice", Path("/work/amp/amp.kicad_pro"), {}, "linux", run)
    assert "amp.kicad_sch does not exist" in error.value.body


def test_launcher_timeout(plugin):
    def run(command, **options):
        raise subprocess.TimeoutExpired(command, options["timeout"])

    with pytest.raises(plugin.PluginError):
        plugin.run_launcher("/bin/kicadspice", Path("/work/amp/amp.kicad_pro"), {}, "linux", run)


def test_error_page_escapes_and_shows_the_message(plugin, tmp_path):
    page = plugin.error_page("kicadspice could not open the project", "bad <path> & more", tmp_path)
    text = page.read_text(encoding="utf-8")
    assert "kicadspice could not open the project" in text
    assert "bad &lt;path&gt; &amp; more" in text


def test_error_pages_avoid_the_temp_folder_on_linux(plugin, tmp_path):
    # A snap or Flatpak browser cannot see the real /tmp, nor hidden folders in the home folder.
    assert plugin.page_dir(tmp_path, "linux") == tmp_path
    (tmp_path / "Downloads").mkdir()
    assert plugin.page_dir(tmp_path, "linux") == tmp_path / "Downloads"
    (tmp_path / "Téléchargements").mkdir()
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Téléchargements"\n', encoding="utf-8")
    assert plugin.page_dir(tmp_path, "linux") == tmp_path / "Téléchargements"


def test_error_pages_use_the_temp_folder_on_windows(plugin, tmp_path):
    import tempfile

    assert plugin.page_dir(tmp_path, "win32") == Path(tempfile.gettempdir())


def test_report_prefers_a_dialog(plugin, tmp_path, monkeypatch, capsys):
    shown, pages = [], []
    monkeypatch.setattr(plugin.webbrowser, "open", lambda url: pages.append(url))

    def missing(title, body):
        raise ImportError("no wx")

    plugin.report(plugin.PluginError("kicadspice not found", "Install it."), "linux", [missing, lambda t, b: shown.append((t, b)) or True])
    assert shown == [("kicadspice: kicadspice not found", "Install it.")]
    assert pages == []
    assert "kicadspice not found: Install it." in capsys.readouterr().err


def test_report_falls_back_to_a_page(plugin, tmp_path, monkeypatch):
    pages = []
    monkeypatch.setattr(plugin.webbrowser, "open", lambda url: pages.append(url))
    monkeypatch.setattr(plugin, "page_dir", lambda home, platform: tmp_path)

    plugin.report(plugin.PluginError("No board open", "Open a board."), "linux", [lambda t, b: False])
    assert pages == [(tmp_path / "kicadspice-plugin-error.html").as_uri()]


def test_dialog_order(plugin):
    assert plugin.dialogs("win32") == [plugin.windows_dialog]
    assert plugin.dialogs("linux") == [plugin.wx_dialog, plugin.zenity_dialog]
