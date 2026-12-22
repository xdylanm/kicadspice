"""Choosing kicad-cli for a schematic: KICAD_CLI, the plugin's kicad-cli, PATH and KiCad's standard installs."""

import os
import shutil
from pathlib import Path

import pytest

from kicadspice import kicad
from kicadspice.kicad import (
    NOT_FOUND,
    PLUGIN_KICAD_CLI,
    KicadCliError,
    NetlistExportError,
    cached_major_minor,
    export_netlist,
    find_kicad_cli,
    installed_kicad_clis,
    kicad_cli_info,
    sheet_netlist_path,
)
from tests.support import kicad_cli_variable, shell_exe

ASSETS = Path(__file__).parent / "assets"


def _exe(path: Path) -> str:
    """An (unrunnable) executable file at ``path``; selection tests stub its version."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("")
    path.chmod(0o755)
    return str(path)


def _saved_by(path: Path, version: str | None) -> Path:
    field = f'\t(generator_version "{version}")\n' if version else ""
    path.write_text(f'(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n{field}\t(uuid "u")\n)\n')
    return path


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Stub candidates: ``world(hint=, path=, standard=, versions=)``; records each version lookup."""
    monkeypatch.delenv("KICAD_CLI", raising=False)
    looked_up: list[str] = []

    def setup(hint=None, path=None, standard=(), versions=None):
        versions = versions or {}
        if hint:
            monkeypatch.setenv(PLUGIN_KICAD_CLI, hint)
        else:
            monkeypatch.delenv(PLUGIN_KICAD_CLI, raising=False)
        monkeypatch.setattr(kicad.shutil, "which", lambda name, *a, **k: path if name == "kicad-cli" else None)
        monkeypatch.setattr(kicad, "_standard_kicad_clis", lambda: list(standard))

        def lookup(executable):
            looked_up.append(executable)
            return versions.get(executable)

        monkeypatch.setattr(kicad, "cached_major_minor", lookup)
        return looked_up

    return setup


@pytest.fixture
def clis(tmp_path):
    """Executable files named after a version: ``clis["10.0"]``."""
    return {v: _exe(tmp_path / "clis" / v / "kicad-cli") for v in ("9.0", "10.0", "11.0", "12.0", "hint", "path")}


def _v(text):
    return tuple(int(n) for n in text.split("."))


# --- standard install folders ---


def test_windows_install_folders(tmp_path):
    program_files, local = tmp_path / "pf", tmp_path / "local"
    a = _exe(program_files / "KiCad" / "10.0" / "bin" / "kicad-cli.exe")
    b = _exe(local / "Programs" / "KiCad" / "9.0" / "bin" / "kicad-cli.exe")
    c = _exe(local / "Programs" / "KiCad" / "11.0" / "bin" / "kicad-cli.exe")
    d = _exe(local / "Programs" / "KiCad" / "10.0" / "bin" / "kicad-cli.exe")
    (local / "Programs" / "KiCad" / "8.0").mkdir()  # no bin: not an install
    environ = {"ProgramFiles": str(program_files), "LOCALAPPDATA": str(local)}
    assert installed_kicad_clis(environ, "win32") == [b, a, d, c]
    assert installed_kicad_clis({}, "win32") == []


def test_macos_install_folders(tmp_path):
    main = _exe(tmp_path / "KiCad" / "KiCad.app" / "Contents" / "MacOS" / "kicad-cli")
    nine = _exe(tmp_path / "KiCad 9" / "KiCad.app" / "Contents" / "MacOS" / "kicad-cli")
    (tmp_path / "KiCadOther").mkdir()
    assert installed_kicad_clis({}, "darwin", tmp_path) == [main, nine]


def test_linux_has_no_install_folders(tmp_path):
    assert installed_kicad_clis({"LOCALAPPDATA": str(tmp_path)}, "linux", tmp_path) == []


@pytest.mark.skipif(os.name != "nt", reason="the Windows install folders")
def test_standard_installs_follow_the_environment(tmp_path, monkeypatch, standard_kicad_installs):
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "pf"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    cli = _exe(tmp_path / "local" / "Programs" / "KiCad" / "10.0" / "bin" / "kicad-cli.exe")
    assert kicad._standard_kicad_clis() == [cli]


# --- choosing ---


def test_kicad_cli_wins_without_a_version_check(tmp_path, monkeypatch, world, clis):
    looked_up = world(hint=clis["hint"], path=clis["path"], standard=[clis["10.0"]], versions={clis["10.0"]: (10, 0)})
    monkeypatch.setenv("KICAD_CLI", clis["9.0"])
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["9.0"]
    assert looked_up == []


def test_kicad_cli_not_executable_is_still_an_error(tmp_path, monkeypatch, world, clis):
    world(path=clis["path"])
    monkeypatch.setenv("KICAD_CLI", str(tmp_path / "nope"))
    with pytest.raises(KicadCliError, match="KICAD_CLI is set to"):
        find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0"))


def test_plugin_kicad_cli_preferred_over_path(tmp_path, world, clis):
    world(hint=clis["hint"], path=clis["path"], versions={clis["hint"]: (10, 0), clis["path"]: (11, 0)})
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["hint"]


def test_path_used_when_plugin_kicad_cli_too_old(tmp_path, world, clis):
    world(hint=clis["hint"], path=clis["path"], versions={clis["hint"]: (9, 0), clis["path"]: (10, 0)})
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["path"]


def test_matching_standard_install_chosen_over_older_path(tmp_path, world, clis):
    standard = [clis["9.0"], clis["10.0"], clis["11.0"]]
    versions = {clis["path"]: (9, 0), **{clis[v]: _v(v) for v in ("9.0", "10.0", "11.0")}}
    world(path=clis["path"], standard=standard, versions=versions)
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["10.0"]


def test_oldest_new_enough_install_when_none_matches(tmp_path, world, clis):
    standard = [clis["9.0"], clis["11.0"], clis["12.0"]]
    looked_up = world(path=clis["path"], standard=standard, versions={clis["path"]: (9, 0), **{clis[v]: _v(v) for v in ("9.0", "11.0", "12.0")}})
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["11.0"]
    assert looked_up == [clis["path"], clis["9.0"], clis["11.0"]]  # 12.0 is not run


def test_newer_installs_are_not_run_once_one_matches(tmp_path, world, clis):
    standard = [clis["9.0"], clis["10.0"], clis["11.0"]]
    looked_up = world(standard=standard, versions={clis[v]: _v(v) for v in ("9.0", "10.0", "11.0")})
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["10.0"]
    assert clis["11.0"] not in looked_up


def test_plugin_kicad_cli_too_old_for_another_project(tmp_path, world, clis):
    world(hint=clis["hint"], standard=[clis["11.0"]], versions={clis["hint"]: (10, 0), clis["11.0"]: (11, 0)})
    assert find_kicad_cli(_saved_by(tmp_path / "a.kicad_sch", "10.0")) == clis["hint"]
    assert find_kicad_cli(_saved_by(tmp_path / "b.kicad_sch", "11.0")) == clis["11.0"]


def test_nothing_new_enough_falls_back_to_the_first(tmp_path, world, clis):
    world(hint=clis["hint"], path=clis["path"], standard=[clis["9.0"]], versions={clis["9.0"]: (9, 0)})
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0")) == clis["hint"]
    world(standard=[clis["9.0"], clis["10.0"]], versions={clis["9.0"]: (9, 0), clis["10.0"]: (10, 0)})
    assert find_kicad_cli(_saved_by(tmp_path / "q.kicad_sch", "11.0")) == clis["9.0"]


def test_unknown_saved_version_checks_no_version(tmp_path, world, clis):
    schematic = _saved_by(tmp_path / "p.kicad_sch", None)
    looked_up = world(path=clis["path"], standard=[clis["10.0"]])
    assert find_kicad_cli(schematic) == clis["path"]
    assert find_kicad_cli() == clis["path"]
    world(standard=[clis["9.0"], clis["10.0"]])
    assert find_kicad_cli(schematic) == clis["10.0"]  # the newest install
    assert looked_up == []


def test_installed_but_not_on_path(tmp_path, world, clis, monkeypatch):
    world(standard=[clis["9.0"], clis["10.0"]], versions={clis["9.0"]: (9, 0), clis["10.0"]: (10, 0)})
    assert find_kicad_cli() == clis["10.0"]
    assert find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "9.0")) == clis["9.0"]


def test_plugin_kicad_cli_that_is_not_a_file_is_ignored(tmp_path, world, clis):
    world(hint=str(tmp_path / "missing" / "kicad-cli"), path=clis["path"])
    assert find_kicad_cli() == clis["path"]


def test_short_and_long_names_are_one_candidate(tmp_path, world, clis, monkeypatch):
    short = str(tmp_path / "KICAD-~1.EXE")
    real = kicad.os.path.realpath
    monkeypatch.setattr(kicad.os.path, "realpath", lambda p, *a, **k: real(clis["9.0"]) if p == short else real(p, *a, **k))
    looked_up = world(path=short, standard=[clis["9.0"]], versions={short: (9, 0), clis["9.0"]: (9, 0)})
    find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0"))
    assert looked_up == [short]


def test_same_executable_is_one_candidate(tmp_path, world, clis):
    looked_up = world(hint=clis["9.0"], path=clis["9.0"], standard=[clis["9.0"]], versions={clis["9.0"]: (9, 0)})
    find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0"))
    assert looked_up == [clis["9.0"]]


def test_nothing_found(tmp_path, world):
    world()
    with pytest.raises(KicadCliError) as caught:
        find_kicad_cli(_saved_by(tmp_path / "p.kicad_sch", "10.0"))
    assert str(caught.value) == NOT_FOUND and "KICAD_CLI" in NOT_FOUND and "install folders" in NOT_FOUND
    assert kicad_cli_info() == {"available": False, "reason": NOT_FOUND}


# --- the version cache ---


def _counting_cli(directory: Path, version: str, calls: Path, export: str = 'echo "Failed to load schematic"; exit 3\n') -> str:
    directory.mkdir(parents=True, exist_ok=True)
    body = f'echo "$@" >> "{calls.as_posix()}"\nif [ "$1" = version ]; then echo {version}; exit 0; fi\nOUT=$7\n' + export
    return str(shell_exe(directory / "kicad-cli", body))


@pytest.fixture
def nothing_on_path(monkeypatch):
    """No kicad-cli on PATH for kicadspice (the fakes still find Git for Windows' sh)."""
    which = kicad.shutil.which
    monkeypatch.setattr(kicad.shutil, "which", lambda name, *a, **k: None if name == "kicad-cli" else which(name, *a, **k))


def _version_calls(calls: Path) -> int:
    return sum(line.split()[0] == "version" for line in calls.read_text().splitlines()) if calls.exists() else 0


def test_version_is_checked_once_per_executable(tmp_path):
    calls = tmp_path / "calls.txt"
    cli = _counting_cli(tmp_path / "a", "10.0.1", calls)
    assert cached_major_minor(cli) == (10, 0)
    assert cached_major_minor(cli) == (10, 0)
    assert _version_calls(calls) == 1


def test_a_changed_executable_is_checked_again(tmp_path):
    calls = tmp_path / "calls.txt"
    cli = Path(_counting_cli(tmp_path / "a", "10.0.1", calls))
    assert cached_major_minor(str(cli)) == (10, 0)
    script = cli.with_name(cli.stem + ".sh") if cli.suffix == ".cmd" else cli
    script.write_text(script.read_text().replace("10.0.1", "11.0.2"), newline="\n")
    os.utime(cli, ns=(cli.stat().st_atime_ns, cli.stat().st_mtime_ns + 10**9))
    assert cached_major_minor(str(cli)) == (11, 0)


def test_a_timed_out_version_check_is_not_remembered(tmp_path, monkeypatch):
    cli = _exe(tmp_path / "kicad-cli")
    answers = iter([(None, True), ((10, 0), False)])
    calls = []
    monkeypatch.setattr(kicad, "_run_version", lambda exe, timeout: calls.append(exe) or next(answers))
    assert cached_major_minor(cli) is None
    assert cached_major_minor(cli) == (10, 0)
    assert cached_major_minor(cli) == (10, 0)
    assert len(calls) == 2


def test_repeated_exports_check_each_version_once(tmp_path, monkeypatch, nothing_on_path):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    calls = tmp_path / "calls.txt"
    export = 'echo ".title x" > "$OUT"; echo "R1 a 0 1k" >> "$OUT"\n'
    monkeypatch.setenv(PLUGIN_KICAD_CLI, _counting_cli(tmp_path / "hint", "10.0.1", calls, export))
    schematic = _saved_by(tmp_path / "p.kicad_sch", "10.0")
    export_netlist(schematic)
    export_netlist(schematic)
    assert _version_calls(calls) == 1
    assert sheet_netlist_path(schematic).is_file()


# --- the mismatch note ---


def test_failed_export_names_the_installs_checked(tmp_path, monkeypatch, nothing_on_path):
    monkeypatch.delenv("KICAD_CLI", raising=False)
    calls = tmp_path / "calls.txt"
    first = _counting_cli(tmp_path / "first", "9.0.7", calls)
    other = _counting_cli(tmp_path / "other", "9.0.3", calls)
    monkeypatch.setenv(PLUGIN_KICAD_CLI, first)
    monkeypatch.setattr(kicad, "_standard_kicad_clis", lambda: [other])
    schematic = _saved_by(tmp_path / "p.kicad_sch", "10.0")
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(schematic)
    message = str(caught.value)
    assert message.startswith("p.kicad_sch was saved by KiCad 10.0, but kicad-cli is from KiCad 9.0")
    assert f"Also checked: {other} (KiCad 9.0)." in message
    assert "exit status 3" in message
    assert _version_calls(calls) == 2  # one each, the note reuses them


def test_note_names_no_installs_when_kicad_cli_is_set(tmp_path, monkeypatch):
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", _counting_cli(tmp_path / "set", "9.0.7", calls))
    monkeypatch.setattr(kicad, "_standard_kicad_clis", lambda: [_counting_cli(tmp_path / "other", "9.0.3", calls)])
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(_saved_by(tmp_path / "p.kicad_sch", "10.0"))
    assert "saved by KiCad 10.0" in str(caught.value) and "Also checked" not in str(caught.value)


# --- end to end, with the real KiCad 9.0 and 10.0 on Windows ---


@pytest.mark.kicad
@pytest.mark.skipif(os.name != "nt", reason="KiCad's standard install folders are searched on Windows and macOS")
def test_older_kicad_on_path_finds_installed_kicad_10(tmp_path, monkeypatch, standard_kicad_installs):
    nine, ten = (os.environ.get(kicad_cli_variable(v)) for v in ("9.0", "10.0"))
    if not nine or not ten:
        pytest.skip("needs KICAD_CLI_9_0 and KICAD_CLI_10_0")
    ten_path = Path(ten)
    if [p.name.lower() for p in ten_path.parents[:4]] != ["bin", "10.0", "kicad", "programs"]:
        pytest.skip(f"KICAD_CLI_10_0 is not in a %LOCALAPPDATA%\\Programs\\KiCad\\10.0\\bin folder: {ten}")
    monkeypatch.delenv("KICAD_CLI", raising=False)
    monkeypatch.setenv("PATH", str(Path(nine).parent))
    monkeypatch.setenv("LOCALAPPDATA", str(ten_path.parents[4]))
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "no-program-files"))
    assert shutil.which("kicad-cli") is not None and cached_major_minor(shutil.which("kicad-cli")) == (9, 0)
    shutil.copytree(ASSETS / "opa" / "windows" / "10.0" / "opa_ckts", tmp_path / "opa_ckts")
    schematic = tmp_path / "opa_ckts" / "opa_ckts.kicad_sch"
    assert os.path.normcase(find_kicad_cli(schematic)) == os.path.normcase(ten)
    export_netlist(schematic)
    assert sheet_netlist_path(schematic).stat().st_size > 0
