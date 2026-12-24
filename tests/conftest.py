"""Shared fixtures."""

import shutil
from pathlib import Path

import pytest

from tests.support import KICAD_VERSIONS, kicad_cli_for, library_path, localized_project

ASSETS_DIR = Path(__file__).parent / "assets"


@pytest.fixture(autouse=True)
def _private_cache_dir(tmp_path_factory, monkeypatch):
    """No test reads or writes the user's real spiceanalyst cache (server registry, logs)."""
    monkeypatch.setenv("SPICEANALYST_CACHE_DIR", str(tmp_path_factory.mktemp("spiceanalyst-cache")))


@pytest.fixture(autouse=True)
def _no_standard_kicad_installs(monkeypatch):
    """spiceanalyst sees no KiCad in its standard install folders and no plugin kicad-cli, so a test whose
    PATH has no kicad-cli finds none, and one that sets KICAD_CLI is not affected by this machine's installs.

    Tests of that search use the ``standard_kicad_installs`` fixture. The version cache starts empty.
    """
    from spiceanalyst import kicad

    monkeypatch.setattr(kicad, "_standard_kicad_clis", lambda: [])
    monkeypatch.delenv(kicad.PLUGIN_KICAD_CLI, raising=False)
    kicad.clear_version_cache()
    yield
    kicad.clear_version_cache()


@pytest.fixture
def standard_kicad_installs(monkeypatch):
    """Undo ``_no_standard_kicad_installs``: search the standard install folders named by the environment."""
    from spiceanalyst import kicad

    monkeypatch.setattr(kicad, "_standard_kicad_clis", kicad.installed_kicad_clis)


@pytest.fixture(params=[pytest.param(version, id=f"kicad-{version}", marks=pytest.mark.kicad) for version in KICAD_VERSIONS])
def kicad_cli(request, monkeypatch):
    """Run the test once per KiCad version with that version's real kicad-cli as KICAD_CLI; gives the version.

    See ``kicad_cli_for`` for which kicad-cli is used, and when a version is skipped or fails.
    """
    monkeypatch.setenv("KICAD_CLI", kicad_cli_for(request.param))
    library = library_path()
    if library is not None:
        # Overrides the path variable in each KiCad version's own settings, so results don't depend on them.
        monkeypatch.setenv("OPENJELLYBEAN_DIR", str(library.parent))
    return request.param


@pytest.fixture
def clk_project(tmp_path):
    """Schematic path of a per-test copy of the clk_pulse asset with its model-library include resolved."""
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    return localized_project(ASSETS_DIR / "clk_pulse", tmp_path / "clk_pulse_project", "clk_pulse", library)


@pytest.fixture
def sallen_project(tmp_path):
    """Schematic path of a per-test copy of the sallen_key asset (with its study config), library include resolved."""
    library = library_path()
    if library is None:
        pytest.skip("the openjellybean model library is unavailable")
    schematic = localized_project(ASSETS_DIR / "sallen_key", tmp_path / "sallen_key_project", "sallen_key", library)
    shutil.copy(ASSETS_DIR / "sallen_key" / "sallen_key.json", schematic.with_suffix(".json"))
    return schematic


@pytest.fixture(autouse=True)
def assets_stay_clean():
    """Fail a test that leaves run output (`_spice/data/`) in the checked-in assets; tests use --output-dir or a copy."""
    yield
    stray = sorted(ASSETS_DIR.glob("*/_spice/data"))
    for folder in stray:
        shutil.rmtree(folder)
    assert not stray, f"test wrote run output into the assets: {[str(p.relative_to(ASSETS_DIR)) for p in stray]}"


@pytest.fixture(autouse=True)
def _test_client_host(monkeypatch):
    """Let FastAPI's TestClient through the server's Host check: it sends ``Host: testserver``.

    Production never allows that name; tests of the check itself send explicit Host headers.
    """
    from spiceanalyst.web import server

    monkeypatch.setattr(server, "ALLOWED_HOSTS", server.ALLOWED_HOSTS | {"testserver"})


@pytest.fixture(autouse=True)
def _no_real_browser(monkeypatch):
    """No test may open a real browser: tests that open a page inject their own opener."""
    import webbrowser

    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to open a real browser (webbrowser.open); inject a fake opener")

    for name in ("open", "open_new", "open_new_tab"):
        monkeypatch.setattr(webbrowser, name, refuse)

    from spiceanalyst import launcher

    def refuse_session(*args, **kwargs):
        raise AssertionError("a test tried to run systemctl or xdg-open for a browser; inject a fake run/popen")

    monkeypatch.setattr(launcher, "session_query", refuse_session)
    monkeypatch.setattr(launcher, "opener_popen", refuse_session)
