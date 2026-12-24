"""The KiCad plugin in kicad_plugin/: its metadata and its logic, without KiCad."""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

PLUGIN_DIR = Path(__file__).parent.parent / "kicad_plugin"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def plugin():
    spec = importlib.util.spec_from_file_location("spiceanalyst_plugin", PLUGIN_DIR / "plugin.py")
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


def test_docs_give_the_kicad_11_edit_as_it_appears_in_plugin_json():
    # The optional KiCad 11 step tells users to edit this exact text, so it must match the manifest.
    manifest = (PLUGIN_DIR / "plugin.json").read_text(encoding="utf-8")
    edit = '`"scopes": ["pcb"]` to `"scopes": ["pcb", "schematic"]`'
    assert '"scopes": ["pcb"]' in manifest
    for doc in (PLUGIN_DIR / "README.md", PLUGIN_DIR.parent / "docs" / "usage.md"):
        assert edit in " ".join(doc.read_text(encoding="utf-8").split())


def test_requirements_list_only_kicad_python():
    lines = [line.strip() for line in (PLUGIN_DIR / "requirements.txt").read_text().splitlines()]
    requirements = [line for line in lines if line and not line.startswith("#")]
    assert len(requirements) == 1
    assert requirements[0].startswith("kicad-python")


def test_plugin_does_not_import_spiceanalyst():
    source = (PLUGIN_DIR / "plugin.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+spiceanalyst\b", source, re.MULTILINE)


def _files(*paths):
    present = {Path(p) for p in paths}
    return lambda path: Path(path) in present


def test_environment_variable_wins_over_path(plugin, tmp_path):
    exe = tmp_path / "custom" / "spiceanalyst"
    found = plugin.find_spiceanalyst(
        {"SPICEANALYST_EXE": str(exe)}, lambda _: "/usr/bin/spiceanalyst", tmp_path, "linux", _files(exe)
    )
    assert found == str(exe)


def test_environment_variable_naming_a_missing_file(plugin, tmp_path):
    with pytest.raises(plugin.PluginError) as error:
        plugin.find_spiceanalyst({"SPICEANALYST_EXE": "/nope/spiceanalyst"}, lambda _: "/usr/bin/spiceanalyst", tmp_path, "linux", _files())
    assert "SPICEANALYST_EXE" in error.value.body


def test_found_on_path(plugin, tmp_path):
    assert plugin.find_spiceanalyst({}, lambda _: "/opt/bin/spiceanalyst", tmp_path, "linux", _files()) == "/opt/bin/spiceanalyst"


def test_usual_location_on_linux(plugin, tmp_path):
    exe = tmp_path / ".local" / "bin" / "spiceanalyst"
    assert plugin.find_spiceanalyst({}, lambda _: None, tmp_path, "linux", _files(exe)) == str(exe)


def test_usual_locations_on_windows(plugin, tmp_path):
    environ = {"APPDATA": str(tmp_path / "Roaming"), "LOCALAPPDATA": str(tmp_path / "Local")}
    exe = tmp_path / "Local" / "Programs" / "Python" / "Python313" / "Scripts" / "spiceanalyst.exe"
    assert plugin.find_spiceanalyst(environ, lambda _: None, tmp_path, "win32", _files(exe)) == str(exe)
    uv = tmp_path / ".local" / "bin" / "spiceanalyst.exe"
    assert plugin.find_spiceanalyst(environ, lambda _: None, tmp_path, "win32", _files(uv, exe)) == str(uv)


def test_not_found_gives_install_advice(plugin, tmp_path):
    with pytest.raises(plugin.PluginError) as error:
        plugin.find_spiceanalyst({}, lambda _: None, tmp_path, "linux", _files())
    assert "Install spiceanalyst" in error.value.body
    assert "SPICEANALYST_EXE" in error.value.body


def test_project_file_from_the_api(plugin):
    project = SimpleNamespace(name="amp", path="/work/boards/amp")
    assert plugin.project_file(project) == Path("/work/boards/amp/amp.kicad_pro")


@pytest.mark.parametrize("project", [SimpleNamespace(name="amp", path=""), SimpleNamespace(name="", path="/work/amp")])
def test_project_without_a_folder(plugin, project):
    with pytest.raises(plugin.PluginError) as error:
        plugin.project_file(project)
    assert "spiceanalyst ui" in error.value.body


class FakeKiCad:
    """A kipy KiCad with a board and/or schematics; `schematics` None means the query raises."""

    def __init__(self, board=None, schematics=(), major=11):
        self.board, self.schematics, self.major, self.types = board, schematics, major, []

    def get_version(self):
        if self.major is None:
            raise RuntimeError("no version")
        return SimpleNamespace(major=self.major, minor=0, patch=2)

    def get_board(self):
        if self.board is None:
            raise RuntimeError("no board")
        return SimpleNamespace(get_project=lambda: self.board)

    def get_open_documents(self, doc_type):
        self.types.append(doc_type)
        if self.schematics is None:
            raise RuntimeError("no handler available")
        return self.schematics

    def get_project(self, document):
        return document.project


BOARD = SimpleNamespace(name="amp", path="/work/amp")
EMPTY = SimpleNamespace(name="", path="")
SHEET = SimpleNamespace(project=SimpleNamespace(name="amp", path="/work/amp"))


def test_project_from_the_board(plugin):
    kicad = FakeKiCad(board=BOARD, schematics=None, major=9)
    details = {}
    assert plugin.open_project(kicad, 1, details) is BOARD
    assert kicad.types == []  # the schematic is not asked when a board is open
    assert details == {"version": "9.0.2", "source": "board"}


def test_project_from_the_schematic(plugin):
    kicad = FakeKiCad(schematics=[SHEET])
    details = {}
    assert plugin.open_project(kicad, 1, details) is SHEET.project
    assert kicad.types == [1]
    assert details["source"] == "schematic"


def test_board_with_an_empty_project_counts_as_none(plugin):
    assert plugin.open_project(FakeKiCad(board=EMPTY, schematics=[SHEET]), 1) is SHEET.project
    with pytest.raises(plugin.PluginError) as error:
        plugin.open_project(FakeKiCad(board=EMPTY, schematics=None, major=9), 1)
    assert error.value.title == "No board or schematic open"
    assert "PCB editor" in error.value.body and "board" in error.value.body


@pytest.mark.parametrize("major", [9, 10, None])
def test_nothing_open_on_an_older_or_unknown_kicad_names_the_board(plugin, major):
    with pytest.raises(plugin.PluginError) as error:
        plugin.open_project(FakeKiCad(schematics=None, major=major), 1)
    assert error.value.title == "No board or schematic open"
    assert "open the project's board in the pcb editor" in error.value.body.lower()


def test_nothing_open_on_kicad_11_is_generic(plugin):
    with pytest.raises(plugin.PluginError) as error:
        plugin.open_project(FakeKiCad(), 1)
    assert "schematic editor" in error.value.body
    assert "KiCad 9" not in error.value.body


def test_launcher_without_a_browser_is_an_error(plugin):
    def run(command, **options):
        return SimpleNamespace(
            returncode=0, stdout="http://127.0.0.1:8000/\n", stderr="Could not open a browser; open http://127.0.0.1:8000/ yourself.\n"
        )

    with pytest.raises(plugin.PluginError) as error:
        plugin.run_launcher("/bin/spiceanalyst", Path("/work/amp/amp.kicad_pro"), {}, "linux", run)
    assert "127.0.0.1:8000" in error.value.body


def test_launcher_output_is_returned(plugin):
    def run(command, **options):
        return SimpleNamespace(returncode=0, stdout="http://127.0.0.1:8000/\n", stderr="")

    assert plugin.run_launcher("/bin/spiceanalyst", Path("/work/amp/amp.kicad_pro"), {}, "linux", run) == "http://127.0.0.1:8000/"


def _run_main(plugin, monkeypatch, tmp_path, kicad, run_result=None, executable="/bin/spiceanalyst"):
    log = tmp_path / "plugin.log"
    shown = []
    monkeypatch.setattr(plugin, "log_path", lambda: log)
    monkeypatch.setattr(plugin, "show_dialog", lambda title, body, platform, attempts=None: shown.append((title, body)) or True)
    if isinstance(kicad, Exception):
        def connect():
            raise kicad
    else:
        def connect():
            return kicad, 1
    monkeypatch.setattr(plugin, "connect", connect)
    monkeypatch.setattr(plugin, "find_spiceanalyst", lambda *args: executable)
    result = run_result or SimpleNamespace(returncode=0, stdout="http://127.0.0.1:8000/\n", stderr="")
    launcher = plugin.run_launcher
    monkeypatch.setattr(plugin, "run_launcher", lambda exe, project, environ, platform: launcher(exe, project, environ, platform, lambda command, **options: result))
    return plugin.main(), log, shown


def test_successful_run_is_logged_without_a_dialog(plugin, monkeypatch, tmp_path):
    status, log, shown = _run_main(plugin, monkeypatch, tmp_path, FakeKiCad(board=BOARD, major=9))
    assert status == 0 and shown == []
    text = log.read_text(encoding="utf-8")
    assert "KiCad: 9.0.2" in text and "Project from: board" in text
    assert str(Path("/work/amp/amp.kicad_pro")) in text
    assert "Result: ok" in text and "127.0.0.1:8000" in text


def test_failed_run_is_logged_and_shown(plugin, monkeypatch, tmp_path):
    status, log, shown = _run_main(plugin, monkeypatch, tmp_path, FakeKiCad(schematics=None, major=9))
    assert status == 1
    [(title, body)] = shown
    assert "No board or schematic open" in title and str(log) in body
    assert "Result: failed: No board or schematic open" in log.read_text(encoding="utf-8")


def test_unreachable_api_is_logged(plugin, monkeypatch, tmp_path):
    error = plugin.PluginError("KiCad API not reachable", "refused")
    status, log, shown = _run_main(plugin, monkeypatch, tmp_path, error)
    assert status == 1 and len(shown) == 1
    assert "KiCad API not reachable" in log.read_text(encoding="utf-8")


def test_no_browser_run_shows_a_dialog(plugin, monkeypatch, tmp_path):
    result = SimpleNamespace(returncode=0, stdout="http://127.0.0.1:8000/\n", stderr="Could not open a browser; open http://127.0.0.1:8000/ yourself.\n")
    status, log, shown = _run_main(plugin, monkeypatch, tmp_path, FakeKiCad(board=BOARD), result)
    assert status == 1 and "could not open a browser" in shown[0][0]
    assert "Result: failed" in log.read_text(encoding="utf-8")


def test_log_keeps_entries_and_drops_the_oldest_past_the_limit(plugin, tmp_path):
    log = tmp_path / "plugin.log"
    for n in range(10):
        plugin.append_log(plugin.log_entry({}, "ok", f"run {n}\n" + "x" * 100), log, limit=600)
    text = log.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) <= 600
    assert "run 9" in text and "run 0\n" not in text
    assert text.startswith("== ")


def test_launcher_runs_ui_without_the_plugins_python(plugin):
    calls = []

    def run(command, **options):
        calls.append((command, options))
        return SimpleNamespace(returncode=0, stdout="http://127.0.0.1:8000/\n", stderr="")

    environ = {"PATH": "/usr/bin", "PYTHONHOME": "/kicad/python", "KICAD_API_TOKEN": "secret", "HOME": "/home/me"}
    plugin.run_launcher("/bin/spiceanalyst", Path("/work/amp/amp.kicad_pro"), environ, "linux", run)
    [(command, options)] = calls
    assert command == ["/bin/spiceanalyst", "ui", str(Path("/work/amp/amp.kicad_pro"))]
    assert options["env"] == {"PATH": "/usr/bin", "HOME": "/home/me"}
    assert "creationflags" not in options
    assert (options["encoding"], options["errors"]) == ("utf-8", "replace")


def test_launcher_error_with_a_mu_is_decoded(plugin):
    """spiceanalyst writes UTF-8 to the pipe; the plugin decodes it as UTF-8, whatever the locale."""
    script = "import sys; sys.stderr.buffer.write('No project in 10\\u03bc.\\n'.encode('utf-8')); sys.exit(1)"

    def run(command, **options):
        return subprocess.run([sys.executable, "-c", script], **{k: v for k, v in options.items() if k != "env"})

    with pytest.raises(plugin.PluginError) as error:
        plugin.run_launcher("/bin/spiceanalyst", Path("/work/amp/amp.kicad_pro"), {}, sys.platform, run)
    assert error.value.body == "No project in 10\u03bc."


def test_launcher_failure_carries_its_output(plugin):
    def run(command, **options):
        return SimpleNamespace(returncode=1, stdout="", stderr="The schematic /work/amp/amp.kicad_sch does not exist.\n")

    with pytest.raises(plugin.PluginError) as error:
        plugin.run_launcher("/bin/spiceanalyst", Path("/work/amp/amp.kicad_pro"), {}, "linux", run)
    assert "amp.kicad_sch does not exist" in error.value.body


def test_launcher_timeout(plugin):
    def run(command, **options):
        raise subprocess.TimeoutExpired(command, options["timeout"])

    with pytest.raises(plugin.PluginError):
        plugin.run_launcher("/bin/spiceanalyst", Path("/work/amp/amp.kicad_pro"), {}, "linux", run)


def test_report_shows_a_dialog_and_writes_the_log(plugin, tmp_path, monkeypatch, capsys):
    log = tmp_path / "spiceanalyst-plugin.log"
    monkeypatch.setattr(plugin, "log_path", lambda: log)
    shown = []

    def missing(title, body):
        raise ImportError("no wx")

    plugin.report(plugin.PluginError("spiceanalyst not found", "Install it."), "linux", [missing, lambda t, b: shown.append((t, b)) or True])
    [(title, text)] = shown
    assert title == "spiceanalyst: spiceanalyst not found"
    assert text.startswith("Install it.")
    assert "usage guide" in text
    assert str(log) in text
    assert "Install it." in log.read_text(encoding="utf-8")
    assert "spiceanalyst not found: Install it." in capsys.readouterr().err


def test_report_without_any_dialog_still_logs(plugin, tmp_path, monkeypatch, capsys):
    log = tmp_path / "spiceanalyst-plugin.log"
    monkeypatch.setattr(plugin, "log_path", lambda: log)
    plugin.report(plugin.PluginError("No board or schematic open", "Open a board."), "linux", [lambda t, b: False])
    assert "Open a board." in log.read_text(encoding="utf-8")
    assert "No board or schematic open" in capsys.readouterr().err


def test_long_output_is_cut_in_the_dialog_only(plugin, tmp_path):
    body = "\n".join(f"line {n}" for n in range(100))
    text = plugin.dialog_text(body, tmp_path / "x.log")
    assert "line 99" in text and "line 0\n" not in text
    assert text.splitlines()[0] == "..."


def test_no_html_page_is_written(plugin):
    source = (PLUGIN_DIR / "plugin.py").read_text(encoding="utf-8")
    assert "webbrowser" not in source
    assert ".html" not in source


def test_dialog_order(plugin):
    assert plugin.dialogs("win32") == [plugin.windows_dialog]
    assert plugin.dialogs("linux") == [plugin.wx_dialog, plugin.zenity_dialog]


# --- passing KiCad's own kicad-cli to spiceanalyst ---


class KiCadWithCli(FakeKiCad):
    def __init__(self, cli, **kwargs):
        super().__init__(**kwargs)
        self.cli, self.asked = cli, []

    def get_kicad_binary_path(self, name):
        self.asked.append(name)
        if isinstance(self.cli, Exception):
            raise self.cli
        return self.cli


def test_kicad_cli_path_from_kicad(plugin):
    kicad = KiCadWithCli(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")
    assert plugin.kicad_cli_path(kicad) == r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
    assert kicad.asked == ["kicad-cli"]


@pytest.mark.parametrize("cli", [RuntimeError("no handler"), "", None])
def test_kicad_cli_path_unknown(plugin, cli):
    assert plugin.kicad_cli_path(KiCadWithCli(cli)) is None
    assert plugin.kicad_cli_path(FakeKiCad()) is None  # a kipy without the call


def test_with_kicad_cli_sets_the_preference_not_the_override(plugin):
    environ = {"PATH": "/usr/bin", "KICAD_CLI": "/opt/k9/kicad-cli", plugin.KICAD_CLI_VAR: "/old"}
    result = plugin.with_kicad_cli(environ, "/opt/k10/kicad-cli")
    assert result == {"PATH": "/usr/bin", "KICAD_CLI": "/opt/k9/kicad-cli", "SPICEANALYST_KICAD_CLI": "/opt/k10/kicad-cli"}
    assert plugin.with_kicad_cli(environ, None) == environ


def _main_environment(plugin, monkeypatch, tmp_path, kicad):
    seen = []
    log = tmp_path / "plugin.log"
    monkeypatch.setattr(plugin, "log_path", lambda: log)
    monkeypatch.setattr(plugin, "show_dialog", lambda *a, **k: True)
    monkeypatch.setattr(plugin, "connect", lambda: (kicad, 1))
    monkeypatch.setattr(plugin, "find_spiceanalyst", lambda *args: "/bin/spiceanalyst")
    monkeypatch.delenv(plugin.KICAD_CLI_VAR, raising=False)
    monkeypatch.setattr(plugin, "run_launcher", lambda exe, project, environ, platform: seen.append(dict(environ)) or "ok")
    assert plugin.main() == 0
    [environ] = seen
    return environ, log.read_text(encoding="utf-8")


def test_main_passes_kicads_kicad_cli_and_logs_it(plugin, monkeypatch, tmp_path):
    kicad = KiCadWithCli("/opt/kicad-10/bin/kicad-cli", board=BOARD, major=10)
    environ, log = _main_environment(plugin, monkeypatch, tmp_path, kicad)
    assert environ["SPICEANALYST_KICAD_CLI"] == "/opt/kicad-10/bin/kicad-cli"
    assert "kicad-cli: /opt/kicad-10/bin/kicad-cli" in log


def test_main_runs_when_kicad_cant_report_its_kicad_cli(plugin, monkeypatch, tmp_path):
    kicad = KiCadWithCli(RuntimeError("unsupported"), board=BOARD, major=9)
    environ, log = _main_environment(plugin, monkeypatch, tmp_path, kicad)
    assert "SPICEANALYST_KICAD_CLI" not in environ
    assert "kicad-cli: unknown" in log and "Result: ok" in log
