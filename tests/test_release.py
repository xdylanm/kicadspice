"""The release helper (scripts/release.py) and check_dist.py --dist."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("release", ROOT / "scripts" / "release.py")
release = importlib.util.module_from_spec(_spec)
sys.modules["release"] = release
_spec.loader.exec_module(release)

INIT = '"""SPICE studies for KiCad schematics."""\n\n__version__ = "0.1.0"\n'
CHANGELOG = """# Changelog

## [0.2.0] - 2027-03-01

Newer.

### Added
- Something new.

## [0.1.0] - 2027-01-15

The first release.

### Fixed
- Something old.

## [0.0.9] - Unreleased

[0.2.0]: https://example.invalid/0.2.0
"""


def test_matching_tag_and_dated_entry_pass():
    assert release.check_release("v0.1.0", INIT, CHANGELOG) == "0.1.0"


def test_tag_and_version_disagree():
    with pytest.raises(release.ReleaseError, match=r"tag's version 0\.1\.1 differs from the package version 0\.1\.0"):
        release.check_release("v0.1.1", INIT, CHANGELOG)


@pytest.mark.parametrize("tag", ["0.1.0", "v0.1", "v0.1.0rc1", "v01.1.0", "v0.1.0-beta", "refs/tags/v0.1.0"])
def test_malformed_tag(tag):
    with pytest.raises(release.ReleaseError, match="not of the form vX.Y.Z"):
        release.check_release(tag, INIT, CHANGELOG)


def test_undated_entry():
    text = CHANGELOG.replace("## [0.1.0] - 2027-01-15", "## [0.1.0] - Unreleased")
    with pytest.raises(release.ReleaseError, match=r"0\.1\.0 changelog entry needs a release date"):
        release.check_release("v0.1.0", INIT, text)


def test_missing_entry():
    with pytest.raises(release.ReleaseError, match=r"no entry for 0\.3\.0"):
        release.check_release("v0.3.0", INIT.replace("0.1.0", "0.3.0"), CHANGELOG)


def test_invalid_date():
    text = CHANGELOG.replace("2027-01-15", "2027-13-45")
    with pytest.raises(release.ReleaseError, match="invalid release date"):
        release.check_release("v0.1.0", INIT, text)


def test_notes_middle_section():
    notes = release.release_notes(CHANGELOG, "0.1.0")
    assert notes.startswith("The first release.")
    assert "Something old." in notes
    assert "## [" not in notes and "Newer" not in notes and "Unreleased" not in notes


def test_notes_last_section_stops_at_link_reference():
    text = CHANGELOG.replace("## [0.0.9] - Unreleased\n\n", "")
    text = text.replace("[0.2.0]:", "- Last item.\n\n[0.2.0]:")
    assert release.release_notes(text, "0.1.0").endswith("Something old.\n\n- Last item.")
    final = "## [0.1.0] - 2027-01-15\n\nBody.\n\n[0.1.0]: https://example.invalid\n"
    assert release.release_notes(final, "0.1.0") == "Body."


def test_notes_newest_section():
    assert release.release_notes(CHANGELOG, "0.2.0") == "Newer.\n\n### Added\n- Something new."


def test_notes_missing_version():
    with pytest.raises(release.ReleaseError, match="no entry for 9.9.9"):
        release.release_notes(CHANGELOG, "9.9.9")


def test_dev_version_rewrites_only_the_version(tmp_path, monkeypatch, capsys):
    init = tmp_path / "__init__.py"
    init.write_text(INIT, encoding="utf-8")
    monkeypatch.setattr(release, "INIT", init)
    assert release.main(["dev-version", "42"]) == 0
    assert capsys.readouterr().out.strip() == "0.1.0.dev42"
    assert init.read_text(encoding="utf-8") == INIT.replace('"0.1.0"', '"0.1.0.dev42"')


def test_dev_version_refuses_a_dev_version():
    with pytest.raises(release.ReleaseError, match="not of the form X.Y.Z"):
        release.dev_version(INIT.replace("0.1.0", "0.1.0.dev1"), 2)


def test_failure_is_one_line_with_exit_1(monkeypatch, capsys):
    monkeypatch.setattr(release, "CHANGELOG", ROOT / "CHANGELOG.md")
    assert release.main(["check", "--tag", "v9.9.9"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("FAIL ") and len(err.strip().splitlines()) == 1


def test_real_changelog_has_notes_for_the_current_version():
    version = release.package_version((ROOT / "src/spiceanalyst/__init__.py").read_text(encoding="utf-8"))
    assert release.release_notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version)


@pytest.mark.parametrize("wheels", [2, 0])
def test_check_dist_needs_one_sdist_and_one_wheel(tmp_path, wheels):
    for i in range(wheels):
        (tmp_path / f"spiceanalyst-0.1.{i}-py3-none-any.whl").write_bytes(b"")
    (tmp_path / "spiceanalyst-0.1.0.tar.gz").write_bytes(b"")
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_dist.py"), "--dist", str(tmp_path)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 1
    assert f"found 1 sdist(s) and {wheels} wheel(s)" in result.stdout
    assert "need exactly one of each" in result.stdout
    assert "twine check" not in result.stdout and "build" not in result.stdout.replace("built", "")


def test_check_dist_resolves_a_relative_dist(tmp_path):
    # The release workflow passes `--dist dist`; the install check runs in another folder, so the
    # path must be made absolute first (the first v0.1.0 run failed on exactly this).
    folder = tmp_path / "dist"
    folder.mkdir()
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "check_dist.py"), "--dist", "dist"],
        capture_output=True, text=True, timeout=60, cwd=tmp_path,
    )
    assert result.returncode == 1
    assert f"in {folder.resolve()}," in result.stdout
