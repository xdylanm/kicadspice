"""Output folders and files that cannot be created or written give one line naming the path and cause (#146)."""

import json
import sys
from pathlib import Path

import pytest

from kicadspice import ngspice, oserrors
from kicadspice.cli import main
from kicadspice.ngspice import run_ngspice
from kicadspice.oserrors import describe_output_error
from tests.support import needs_sim

DIVIDER_SCHEMATIC = Path(__file__).parent / "assets" / "basic_R_divider" / "basic_R_divider.kicad_sch"
PARAM_DIVIDER = Path(__file__).parent / "assets" / "param_divider" / "param_divider.kicad_sch"


class Locked(PermissionError):
    winerror = 32  # ERROR_SHARING_VIOLATION, as pyarrow reports a file Excel has open


# --- the description ---


def test_missing_drive_names_the_folder_and_the_missing_part():
    error = FileNotFoundError(2, "The system cannot find the path specified", "Q:\\")
    assert describe_output_error(error, "Q:\\x", folder=True) == (
        "Cannot create the output folder Q:\\x: Q:\\ does not exist."
    )


def test_missing_parent_without_a_name():
    error = FileNotFoundError(2, "No such file or directory")
    assert describe_output_error(error, "out/x.csv").endswith(": its drive or parent folder does not exist.")


def test_quote_in_a_windows_name_explains_the_trailing_backslash(monkeypatch):
    monkeypatch.setattr(oserrors, "WINDOWS", True)
    error = OSError(22, "The filename, directory name, or volume label syntax is incorrect", 'C:\\out dir"')
    message = describe_output_error(error, 'C:\\out dir"', folder=True)
    assert message.startswith('Cannot create the output folder C:\\out dir": the name is not a valid Windows path;')
    assert "leave off the trailing backslash" in message and "\n" not in message


def test_file_in_the_way_of_a_folder(tmp_path):
    blocker = tmp_path / "file"
    error = FileExistsError(17, "File exists", str(blocker))
    assert describe_output_error(error, blocker / "out", folder=True) == (
        f"Cannot create the output folder {blocker / 'out'}: {blocker} is a file, not a folder."
    )


def test_sharing_violation_says_open_in_another_program(tmp_path):
    message = describe_output_error(Locked(13, "Permission denied"), tmp_path / "a.parquet")
    assert message == f"Cannot write {tmp_path / 'a.parquet'}: it is open in another program (such as Excel); close it there and run again."


def test_permission_denied_on_a_writable_file_is_probably_a_lock_on_windows(monkeypatch, tmp_path):
    target = tmp_path / "a.csv"
    target.write_text("x")
    error = PermissionError(13, "Permission denied", str(target))
    monkeypatch.setattr(oserrors, "WINDOWS", True)
    assert "probably open in another program (such as Excel); close it there" in describe_output_error(error, target)
    monkeypatch.setattr(oserrors, "WINDOWS", False)
    assert describe_output_error(error, target) == f"Cannot write {target}: permission denied."


def test_read_only_file(monkeypatch, tmp_path):
    target = tmp_path / "a.csv"
    target.write_text("x")
    target.chmod(0o444)
    try:
        monkeypatch.setattr(oserrors, "WINDOWS", True)
        message = describe_output_error(PermissionError(13, "Permission denied", str(target)), target)
    finally:
        target.chmod(0o644)
    assert message == f"Cannot write {target}: the file is read-only."


def test_replace_onto_a_target_names_the_target(monkeypatch, tmp_path):
    target = tmp_path / "a.csv"
    target.write_text("x")
    monkeypatch.setattr(oserrors, "WINDOWS", True)
    error = PermissionError(13, "Access is denied", str(tmp_path / ".download-x"), None, str(target))
    assert "probably open in another program" in describe_output_error(error, target)


def test_other_errors_fall_back_to_the_system_message(tmp_path):
    message = describe_output_error(OSError(28, "No space left on device"), tmp_path / "a.csv")
    assert message == f"Cannot write {tmp_path / 'a.csv'}: No space left on device."


# --- kicadspice run ---


def _config(tmp_path, studies, project=DIVIDER_SCHEMATIC):
    path = tmp_path / "study.json"
    path.write_text(json.dumps({"project": str(project), "studies": studies}))
    return path


OP = {"id": "dc", "name": "DC", "type": "op", "probes": ["/Vout"]}
TRAN = {"id": "tran", "name": "Step", "type": "tran", "probes": ["/Vout"], "analysis": {"tstep": 1e-8, "tstop": 5e-7}}


def test_output_dir_below_a_file_is_one_line_and_runs_nothing(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    out = blocker / "out"
    assert main(["run", "--output-dir", str(out), str(_config(tmp_path, [OP]))]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(f"Cannot create the output folder {out}: ")
    assert captured.err.count("\n") == 1 and "Traceback" not in captured.err


@needs_sim
def test_unwritable_csv_fails_only_its_study(tmp_path, capsys):
    out = tmp_path / "out"
    (out / "step_tran__Vout.csv").mkdir(parents=True)  # a folder where the CSV goes cannot be opened for writing
    assert main(["run", "--output-dir", str(out), str(_config(tmp_path, [TRAN, OP]))]) == 1
    text = capsys.readouterr().out
    assert f"ERROR: Cannot write {out / 'step_tran__Vout.csv'}: " in text
    assert "/Vout: 2.5 V" in text  # the op study after it still ran


@needs_sim
@pytest.mark.skipif(sys.platform != "win32", reason="Windows file locking")
def test_csv_locked_by_another_program(tmp_path, capsys):
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    out = tmp_path / "out"
    out.mkdir()
    csv_path = out / "step_tran__Vout.csv"
    csv_path.write_text("old\n")
    # Open it the way Excel does: no sharing, so no other process can open it for writing.
    handle = kernel32.CreateFileW(str(csv_path), 0x80000000, 0, None, 3, 0, None)
    assert handle != wintypes.HANDLE(-1).value
    try:
        code = main(["run", "--output-dir", str(out), str(_config(tmp_path, [TRAN, OP]))])
    finally:
        kernel32.CloseHandle(handle)
    text = capsys.readouterr().out
    assert code == 1
    assert (
        f"ERROR: Cannot write {csv_path}: it is probably open in another program (such as Excel); "
        "close it there and run again." in text
    )
    assert "/Vout: 2.5 V" in text


@needs_sim
def test_sweep_data_file_that_cannot_be_written_is_a_study_error(tmp_path, capsys):
    study = {"id": "op", "name": "Div", "type": "op", "probes": ["/Vout"],
             "sweep": [{"targets": [{"param": "n"}], "values": ["2", "6"]}]}
    out = tmp_path / "out"
    (out / "div_op.parquet").mkdir(parents=True)
    code = main(["run", "--sweep", "--json", "--output-dir", str(out), str(_config(tmp_path, [study], PARAM_DIVIDER))])
    (result,) = json.loads(capsys.readouterr().out)["studies"]
    assert code == 1
    assert result["status"] == "error" and result["error"].startswith(f"Cannot write {out / 'div_op.parquet'}: ")


# --- ngspice's working folder ---


def _failing_start(monkeypatch, tmp_path):
    monkeypatch.setenv("NGSPICE_EXE", "ngspice")

    def refuse(*args, **kwargs):
        raise NotADirectoryError(20, "The directory name is invalid")

    monkeypatch.setattr(ngspice.subprocess, "run", refuse)
    netlist = tmp_path / "n.cir"
    netlist.write_text(".end\n")
    return netlist


def test_long_working_folder_on_windows_says_to_move_the_project(monkeypatch, tmp_path):
    netlist = _failing_start(monkeypatch, tmp_path)
    monkeypatch.setattr(ngspice, "WINDOWS", True)
    folder = tmp_path / ("d" * 300) / "_spice"
    with pytest.raises(RuntimeError) as info:
        run_ngspice(netlist, "op", search_dir=folder)
    message = str(info.value)
    length = len(str(folder))
    assert message == (
        "ngspice could not be started: the project path is too long for ngspice on Windows. Its working "
        f"folder {folder} is {length} characters long, and Windows allows at most 258; "
        f"move the project to a path at least {length - 258} characters shorter."
    )


def test_short_working_folder_keeps_the_system_message(monkeypatch, tmp_path):
    netlist = _failing_start(monkeypatch, tmp_path)
    monkeypatch.setattr(ngspice, "WINDOWS", True)
    with pytest.raises(RuntimeError, match=r"^ngspice could not be started: \[Errno 20\] The directory name is invalid$"):
        run_ngspice(netlist, "op", search_dir=tmp_path)
