"""Hierarchical paths, sheet netlist names and sheet exports (the hier fixture)."""

import difflib
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest
from netlistmod import Dialect, Netlist

from spiceanalyst import kicad
from spiceanalyst.kicad import (
    SCHEMATIC_TEMP_SUFFIX,
    TEMP_SUFFIX,
    NetlistExportError,
    SheetPathError,
    canonical_sheet_path,
    export_netlist,
    list_sheets,
    netlist_status,
    resolve_sheet,
    schematic_files,
    sheet_netlist_path,
)
from spiceanalyst.schematic import Schematic
from tests.support import FAKE_EXPORT, fake_kicad_cli

ASSETS = Path(__file__).parent / "assets"
HIER = ASSETS / "hier"
ROOT_UUID = "346b80ec-d343-4992-9a93-2082a72db9aa"
AMP_SHEET = "c8865681-d417-4148-909f-ba40bf061f0a"
AMP_FILE_UUID = "1da2ff65-d873-4889-9a98-53323019e9fa"
BIAS_SHEET = "48608459-5c02-403b-946e-584bc6b18da6"
BIAS_FILE_UUID = "91557ffb-f851-470d-a4c2-d66240425370"


@pytest.fixture
def hier(tmp_path):
    """A copy of the hier fixture, without its committed netlist."""
    directory = tmp_path / "hier"
    shutil.copytree(HIER, directory, ignore=shutil.ignore_patterns("*-backups", "*.kicad_prl"))
    return directory / "hier.kicad_sch"


def _digest(directory: Path) -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in directory.iterdir()
        if p.suffix in (".kicad_sch", ".kicad_pro")
    }


def _no_temp(directory: Path) -> bool:
    return not any(p.name.endswith((TEMP_SUFFIX, SCHEMATIC_TEMP_SUFFIX)) or ".spiceanalyst-tmp." in p.name for p in directory.iterdir())


# --- hierarchical paths ---


def test_nested_sheet_resolved(hier):
    resolved = resolve_sheet(hier, "/amp/bias/")
    assert resolved.path == "/amp/bias/"
    assert resolved.file.name == "bias.kicad_sch"
    assert resolved.instance_path == f"/{ROOT_UUID}/{AMP_SHEET}/{BIAS_SHEET}"


@pytest.mark.parametrize("form", ["amp/bias", "/amp/bias", "/amp/bias/", "amp/bias/"])
def test_short_forms_are_the_same_path(hier, form):
    assert resolve_sheet(hier, form).instance_path == f"/{ROOT_UUID}/{AMP_SHEET}/{BIAS_SHEET}"
    assert canonical_sheet_path(form) == "/amp/bias/"


@pytest.mark.parametrize("root", [None, "", "/"])
def test_root(hier, root):
    assert canonical_sheet_path(root) == "/"
    assert resolve_sheet(hier, root).file == hier
    assert sheet_netlist_path(hier, root) == hier.parent / "_spice" / "hier.cir"


def test_unknown_sheet_name(hier):
    with pytest.raises(SheetPathError) as caught:
        resolve_sheet(hier, "/amp/nope/")
    message = str(caught.value)
    assert "/amp/nope/" in message and "'nope'" in message and "bias" in message


def test_sheet_names_are_case_sensitive(hier):
    with pytest.raises(SheetPathError, match="'AMP'"):
        resolve_sheet(hier, "/AMP/")


def test_one_file_placed_twice(hier):
    ch1, ch2 = resolve_sheet(hier, "/ch1/"), resolve_sheet(hier, "/ch2/")
    assert ch1.file == ch2.file
    assert ch1.instance_path != ch2.instance_path


def test_duplicate_sheet_name(tmp_path):
    sch = tmp_path / "d.kicad_sch"
    (tmp_path / "a.kicad_sch").write_text('(kicad_sch (uuid "a"))')
    sheet = '(sheet (property "Sheetname" "x") (property "Sheetfile" "a.kicad_sch") (uuid "{}"))'
    sch.write_text(f'(kicad_sch (uuid "r") {sheet.format("s1")} {sheet.format("s2")})')
    with pytest.raises(SheetPathError, match="not unique"):
        resolve_sheet(sch, "/x/")


# --- names ---


@pytest.mark.parametrize(
    "root, sheet, expected",
    [
        ("slew.kicad_sch", "/dut/", "_spice/slew.dut.cir"),
        ("hier.kicad_sch", "/amp/bias/", "_spice/hier.amp.bias.cir"),
        ("hier.kicad_sch", "/Input stage/", "_spice/hier.Input_stage.cir"),
        ("hier.kicad_sch", None, "_spice/hier.cir"),
    ],
)
def test_sheet_netlist_names(tmp_path, root, sheet, expected):
    assert sheet_netlist_path(tmp_path / root, sheet) == tmp_path / expected


# --- listing ---


def test_hierarchy_listed(hier):
    listing = list_sheets(hier)
    assert [e["path"] for e in listing] == ["/", "/amp/", "/amp/bias/", "/ch1/", "/ch2/"]
    assert [e["file"] for e in listing] == [
        "hier.kicad_sch",
        "amp.kicad_sch",
        "bias.kicad_sch",
        "channel.kicad_sch",
        "channel.kicad_sch",
    ]
    assert not any(e.get("missing") for e in listing)


def test_flat_project_lists_root_only():
    assert list_sheets(ASSETS / "basic_R_divider" / "basic_R_divider.kicad_sch") == [
        {"path": "/", "file": "basic_R_divider.kicad_sch"}
    ]


def test_missing_sheet_file_marked(hier):
    (hier.parent / "bias.kicad_sch").unlink()
    listing = list_sheets(hier)
    assert {"path": "/amp/bias/", "file": "bias.kicad_sch", "missing": True} in listing


# --- schematic_files ---


def test_temporary_copies_are_ignored(hier):
    temp = hier.parent / f".amp.0000-0{SCHEMATIC_TEMP_SUFFIX}"
    temp.write_text("(kicad_sch)")
    assert temp not in schematic_files(temp)
    assert all(not p.name.endswith(SCHEMATIC_TEMP_SUFFIX) for p in schematic_files(hier))


# --- patched copies (fake kicad-cli: these run without KiCad) ---


def _capturing_cli(tmp_path: Path, capture: Path, calls: Path | None = None) -> Path:
    """A fake kicad-cli that copies the patched schematic copies (and project copy) into ``capture``."""
    body = (
        f'mkdir -p "{capture}"\n'
        f'for f in "$(dirname "$IN")"/.*.spiceanalyst-tmp.kicad_*; do cp "$f" "{capture}/"; done\n'
        f'echo "$IN" > "{capture}/input.txt"\n'
        'printf ".title fake\\nR1 a 0 1k\\n.end\\n" > "$OUT"\n'
    )
    return fake_kicad_cli(tmp_path, body, calls=calls)


def _copy_of(capture: Path, stem: str) -> Path:
    (match,) = [p for p in capture.iterdir() if p.name.startswith(f".{stem}.") and p.name.endswith(SCHEMATIC_TEMP_SUFFIX)]
    return match


def _only_insertions_and_sheetfile_changes(original: str, copy: str) -> None:
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=original.splitlines(), b=copy.splitlines(), autojunk=False).get_opcodes():
        assert tag in ("equal", "insert", "replace"), tag
        if tag == "replace":
            assert all("Sheetfile" in line for line in original.splitlines()[i1:i2])


def test_patched_copies_for_amp(tmp_path, monkeypatch, hier):
    capture = tmp_path / "capture"
    monkeypatch.setenv("KICAD_CLI", str(_capturing_cli(tmp_path, capture)))
    before = _digest(hier.parent)
    written = export_netlist(hier, sheet="/amp/")
    assert written == hier.parent / "_spice" / "hier.amp.cir"
    assert _digest(hier.parent) == before
    assert _no_temp(hier.parent)

    amp_copy, bias_copy = _copy_of(capture, "amp"), _copy_of(capture, "bias")
    assert Path((capture / "input.txt").read_text().strip()).name == amp_copy.name
    amp_original = (hier.parent / "amp.kicad_sch").read_text()
    _only_insertions_and_sheetfile_changes(amp_original, amp_copy.read_text())
    _only_insertions_and_sheetfile_changes((hier.parent / "bias.kicad_sch").read_text(), bias_copy.read_text())

    amp = Schematic.load(amp_copy)
    paths = {p.value for p in amp.instance_paths()}
    assert paths == {f"/{ROOT_UUID}/{AMP_SHEET}", f"/{AMP_FILE_UUID}"}
    (bias_ref,) = amp.sheets()
    assert bias_ref.file == bias_copy.name
    bias_paths = {p.value for p in Schematic.load(bias_copy).instance_paths()}
    assert bias_paths == {f"/{ROOT_UUID}/{AMP_SHEET}/{BIAS_SHEET}", f"/{AMP_FILE_UUID}/{BIAS_SHEET}"}
    # The root's project settings come along, named after the copy kicad-cli loads.
    assert (capture / amp_copy.name.replace(".kicad_sch", ".kicad_pro")).read_text() == (hier.parent / "hier.kicad_pro").read_text()


def test_patched_copy_for_deeper_sheet(tmp_path, monkeypatch, hier):
    capture = tmp_path / "capture"
    monkeypatch.setenv("KICAD_CLI", str(_capturing_cli(tmp_path, capture)))
    export_netlist(hier, sheet="/amp/bias/")
    bias_paths = {p.value for p in Schematic.load(_copy_of(capture, "bias")).instance_paths()}
    assert bias_paths == {f"/{ROOT_UUID}/{AMP_SHEET}/{BIAS_SHEET}", f"/{BIAS_FILE_UUID}"}
    assert not any(p.name.startswith(".amp.") for p in capture.iterdir())


def test_each_placement_rewritten_separately(tmp_path, monkeypatch, hier):
    capture = tmp_path / "capture"
    monkeypatch.setenv("KICAD_CLI", str(_capturing_cli(tmp_path, capture)))
    export_netlist(hier, sheet="/ch1/")
    sch = Schematic.load(_copy_of(capture, "channel"))
    channel_uuid = sch.uuid
    ch1 = resolve_sheet(hier, "/ch1/").instance_path
    rewritten = [p for p in sch.instance_paths() if p.value == f"/{channel_uuid}"]
    references = {sch.text[p.node.start : p.node.end].split('(reference "')[1].split('"')[0] for p in rewritten}
    assert {r for r in references if not r.startswith("#")} == {"R11", "R21"}  # ch1's, not ch2's R12/R22
    assert ch1 in {p.value for p in sch.instance_paths()}


def test_failed_sheet_export_leaves_nothing(tmp_path, monkeypatch, hier):
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, 'echo "Failed to load schematic"; exit 3\n')))
    target = hier.parent / "_spice" / "hier.amp.cir"
    target.parent.mkdir(exist_ok=True)
    target.write_text("old\n")
    before = _digest(hier.parent)
    with pytest.raises(NetlistExportError, match="exit status 3"):
        export_netlist(hier, sheet="/amp/")
    assert target.read_text() == "old\n"
    assert _digest(hier.parent) == before
    assert _no_temp(hier.parent)


def test_timed_out_sheet_export_waits_for_its_copies(monkeypatch, hier):
    """Every temporary file is named to ``run_program``, which waits until a stopped kicad-cli has released it."""
    waited_for = []

    def time_out(command, timeout, *, writes):
        waited_for.extend(writes)
        temporary = [p for folder in (hier.parent, hier.parent / "_spice") for p in folder.iterdir() if TEMP_SUFFIX in p.name]
        assert sorted(waited_for) == sorted(temporary) and len(temporary) > 2
        raise subprocess.TimeoutExpired(command, timeout)

    monkeypatch.setattr(kicad, "cached_major_minor", lambda executable: (10, 0))
    monkeypatch.setattr(kicad, "find_kicad_cli", lambda *args: "kicad-cli")
    monkeypatch.setattr(kicad, "run_program", time_out)
    with pytest.raises(NetlistExportError, match="timed out"):
        export_netlist(hier, sheet="/amp/")
    assert waited_for and _no_temp(hier.parent) and _no_temp(hier.parent / "_spice")


@pytest.mark.parametrize("ending", ["", "exit 3\n"], ids=["exported", "failed"])
def test_settings_file_written_by_kicad_is_removed(tmp_path, monkeypatch, hier, ending):
    """KiCad 10 and later save a .kicad_prl beside the schematic copy they load."""
    body = 'echo "{}" > "${IN%.kicad_sch}.kicad_prl"\n' + ending + FAKE_EXPORT
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, body)))
    other = hier.parent / ".amp.0badcafe-0.spiceanalyst-tmp.kicad_prl"  # another export's file, perhaps still running
    other.write_text("{}")
    own = hier.with_suffix(".kicad_prl")
    own.write_text("mine")
    before = _digest(hier.parent)
    if ending:
        with pytest.raises(NetlistExportError):
            export_netlist(hier, sheet="/amp/")
    else:
        export_netlist(hier, sheet="/amp/").unlink()
    assert {p.name for p in hier.parent.glob("*.kicad_prl")} == {own.name, other.name}
    assert own.read_text() == "mine" and _digest(hier.parent) == before


def test_unknown_path_runs_no_export(tmp_path, monkeypatch, hier):
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    with pytest.raises(SheetPathError, match="nope"):
        export_netlist(hier, sheet="/nope/")
    assert not calls.exists()
    assert not (hier.parent / "_spice" / "hier.nope.cir").exists()


def test_sub_sheet_file_placed_once_is_patched(tmp_path, monkeypatch, hier):
    capture = tmp_path / "capture"
    monkeypatch.setenv("KICAD_CLI", str(_capturing_cli(tmp_path, capture)))
    amp = hier.parent / "amp.kicad_sch"
    assert export_netlist(amp) == hier.parent / "_spice" / "amp.cir"
    paths = {p.value for p in Schematic.load(_copy_of(capture, "amp")).instance_paths()}
    assert f"/{AMP_FILE_UUID}" in paths
    assert _no_temp(hier.parent)


def test_sub_sheet_file_placed_twice_fails(tmp_path, monkeypatch, hier):
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    with pytest.raises(SheetPathError, match="placed more than once") as caught:
        export_netlist(hier.parent / "channel.kicad_sch")
    assert "root schematic" in str(caught.value) and "hierarchical path" in str(caught.value)
    assert not calls.exists()
    assert not (hier.parent / "_spice" / "channel.cir").exists()


def test_root_schematic_exported_as_is(tmp_path, monkeypatch, hier):
    capture = tmp_path / "capture"
    monkeypatch.setenv("KICAD_CLI", str(_capturing_cli(tmp_path, capture)))
    export_netlist(hier)
    assert Path((capture / "input.txt").read_text().strip()) == hier


KICAD6_ROOT = """(kicad_sch (version 20211123) (generator eeschema) (uuid "r6")
  (sheet (property "Sheet name" "s") (property "Sheet file" "s6.kicad_sch") (uuid "sh"))
  (symbol_instances (path "/sh/x1" (reference "R1") (unit 1)))
)
"""


def test_kicad6_sheet_refused(tmp_path, monkeypatch):
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    root = tmp_path / "old.kicad_sch"
    root.write_text(KICAD6_ROOT)
    (tmp_path / "s6.kicad_sch").write_text(
        '(kicad_sch (version 20211123) (uuid "f6") (symbol (lib_id "Device:R") (uuid "x1")))'
    )
    with pytest.raises(SheetPathError, match="s6.kicad_sch.*KiCad 9 or later"):
        export_netlist(root, sheet="/s/")
    assert calls.read_text().split() == ["version"]  # no export


# --- status ---


def _age(path: Path, seconds: int) -> None:
    import os

    stamp = path.stat().st_mtime - seconds
    os.utime(path, (stamp, stamp))


def test_sheet_status(hier):
    directory = hier.parent
    netlist = directory / "_spice" / "hier.amp.cir"
    netlist.parent.mkdir(exist_ok=True)
    assert netlist_status(hier, sheet="/amp/") == "missing"
    netlist.write_text("x\n")
    for p in directory.glob("*.kicad_sch"):
        _age(p, 100)
    assert netlist_status(hier, sheet="/amp/") == "current"
    # Saving another sheet, or the root, leaves /amp/'s netlist current.
    import os

    os.utime(directory / "channel.kicad_sch")
    os.utime(hier)
    assert netlist_status(hier, sheet="/amp/") == "current"
    # Saving a sheet inside amp makes it stale.
    os.utime(directory / "bias.kicad_sch")
    assert netlist_status(hier, sheet="/amp/") == "stale"


def test_unresolvable_sheet_status(hier):
    assert netlist_status(hier, sheet="/nope/") == "missing"
    (hier.parent / "_spice" / "hier.nope.cir").write_text("x\n")
    assert netlist_status(hier, sheet="/nope/") == "stale"


# --- the real kicad-cli ---


def _pins(netlist: Path) -> dict[tuple[str, int], str]:
    loaded = Netlist.load(netlist, dialect=Dialect.NGSPICE)
    return {(e.designator, i): node.name for e in loaded.elements() for i, node in enumerate(e.nodes)}


def _groups(pins: dict[tuple[str, int], str], keep: set[str]) -> set[frozenset]:
    by_net: dict[str, set] = {}
    for pin, net in pins.items():
        if pin[0] in keep:
            by_net.setdefault(net, set()).add(pin)
    return {frozenset(g) for g in by_net.values()}


def _assert_matches_full(sheet_netlist: Path, full: dict, components: set[str]) -> dict:
    pins = _pins(sheet_netlist)
    assert {d for d, _ in pins} == components
    assert _groups(pins, components) == _groups(full, components)
    assert "_NO_NET_" not in sheet_netlist.read_text() and "NC-" not in sheet_netlist.read_text()
    return pins


AMP = {"R1", "R2", "R3", "R7", "C1", "C2", "D1", "Q1"}
BIAS = {"R4", "R5", "R6"}


def test_real_sheet_exports(tmp_path, monkeypatch, hier, kicad_cli):
    full = _pins(export_netlist(hier))
    before = _digest(hier.parent)

    amp = _assert_matches_full(export_netlist(hier, sheet="/amp/"), full, AMP | BIAS)
    assert amp[("R7", 1)] == "/OUT" and amp[("R1", 0)] == "/IN"  # renamed relative to the sheet
    assert amp[("R6", 0)] == "/bias/BIAS"
    assert amp[("Q1", 0)] == "V_HALF"  # global labels keep their names

    bias = _assert_matches_full(export_netlist(hier, sheet="/amp/bias/"), full, BIAS)
    assert bias[("R6", 0)] == "/BIAS"

    _assert_matches_full(export_netlist(hier, sheet="/ch1/"), full, {"R11", "R21"})
    _assert_matches_full(export_netlist(hier, sheet="/ch2/"), full, {"R12", "R22"})

    assert _digest(hier.parent) == before
    assert _no_temp(hier.parent)
    assert netlist_status(hier, sheet="/amp/") == "current"


def test_real_sub_sheet_project_export(tmp_path, monkeypatch, hier, kicad_cli):
    full = _pins(export_netlist(hier))
    _assert_matches_full(export_netlist(hier.parent / "amp.kicad_sch"), full, AMP | BIAS)
    assert _no_temp(hier.parent)


@pytest.mark.parametrize(("method", "original"), [("write_text", "amp.kicad_sch"), ("write_bytes", "hier.kicad_pro")])
def test_temporary_copy_that_cannot_be_written(tmp_path, monkeypatch, hier, method, original):
    """A copy that fails part way names the copied file and folder, not the temporary name, and is removed (#154)."""
    calls = tmp_path / "calls.txt"
    monkeypatch.setenv("KICAD_CLI", str(fake_kicad_cli(tmp_path, calls=calls)))
    real = getattr(Path, method)

    def fail_part_way(self, data, *args, **kwargs):
        if TEMP_SUFFIX in self.name:
            real(self, data[:10], *args, **kwargs)
            raise OSError(28, "No space left on device", str(self))
        return real(self, data, *args, **kwargs)

    monkeypatch.setattr(Path, method, fail_part_way)
    before = _digest(hier.parent)
    with pytest.raises(NetlistExportError) as caught:
        export_netlist(hier, sheet="/amp/")
    assert str(caught.value) == f"Cannot write a temporary copy of {original} in {hier.parent}: No space left on device."
    assert calls.read_text().split() == ["version"]  # no export
    assert _digest(hier.parent) == before
    assert _no_temp(hier.parent)
