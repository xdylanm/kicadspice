"""KiCad plugin: open the spiceanalyst web UI on the project of the open board or schematic.

KiCad runs this with its own Python environment (KiCad's bundled Python on Windows), so it does
not import spiceanalyst. It asks KiCad for the project through the IPC API and runs the user's
installed `spiceanalyst ui <project>`, which starts or reuses a server and opens the browser.
Failures are shown in a dialog (the Windows message box, else wxPython or zenity) and written
to a log in the temp folder that the dialog names.
"""

from __future__ import annotations  # KiCad's Python may be older than spiceanalyst's

import datetime
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

ENV_VAR = "SPICEANALYST_EXE"
# Tells spiceanalyst which kicad-cli belongs to this KiCad: a preference, not KICAD_CLI's override, so spiceanalyst
# can still pick another installed KiCad for a project saved by a newer version.
KICAD_CLI_VAR = "SPICEANALYST_KICAD_CLI"
DIALOG_LINES = 20  # longer launcher output is cut to its last lines in the dialog (the log has it all)
GUIDE_HINT = "See the spiceanalyst usage guide, section \"KiCad plugin\", for help."
LOG_LIMIT = 64 * 1024  # bytes; older log entries are dropped past this
BROWSER_FAILURE = "could not open a browser"  # what `spiceanalyst ui` prints when it has no browser to open
LAUNCH_TIMEOUT = 90  # seconds; the launcher returns once the browser is open
# Variables that belong to this plugin's Python or to KiCad's API session, not to spiceanalyst's.
DROPPED_VARIABLES = ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "KICAD_API_SOCKET", "KICAD_API_TOKEN")

INSTALL_HELP = (
    "Install spiceanalyst so that the `spiceanalyst` command works (for example with `uv tool install` or `pipx install`), "
    f"or set the {ENV_VAR} environment variable to the full path of the spiceanalyst executable, "
    "then restart KiCad."
)
API_HELP = (
    "Turn on \"Enable KiCad API\" under Preferences > Preferences > Plugins in this KiCad "
    "(each KiCad version has its own setting), restart KiCad if it was off, then run the plugin again."
)


class PluginError(Exception):
    """A failure to show the user: a short title and an explanation."""

    def __init__(self, title: str, body: str) -> None:
        super().__init__(f"{title}: {body}")
        self.title = title
        self.body = body


def usual_locations(environ: Mapping[str, str], home: Path, platform: str) -> list[Path]:
    """Where user-level Python tool installs (uv tool, pipx, pip --user) put the spiceanalyst executable."""
    if platform == "win32":
        places = [home / ".local" / "bin"]
        if environ.get("APPDATA"):
            places.append(Path(environ["APPDATA"]) / "Python" / "Python313" / "Scripts")
        if environ.get("LOCALAPPDATA"):
            places.append(Path(environ["LOCALAPPDATA"]) / "Programs" / "Python" / "Python313" / "Scripts")
        return [place / "spiceanalyst.exe" for place in places]
    return [home / ".local" / "bin" / "spiceanalyst"]


def find_spiceanalyst(
    environ: Mapping[str, str],
    which: Callable[[str], str | None],
    home: Path,
    platform: str,
    is_file: Callable[[Path], bool] = Path.is_file,
) -> str:
    """The spiceanalyst executable: SPICEANALYST_EXE, then PATH, then the usual install locations."""
    configured = environ.get(ENV_VAR, "").strip()
    if configured:
        if is_file(Path(configured)):
            return configured
        raise PluginError("spiceanalyst not found", f"{ENV_VAR} is set to {configured}, which is not a file. {INSTALL_HELP}")
    found = which("spiceanalyst")
    if found:
        return found
    for candidate in usual_locations(environ, home, platform):
        if is_file(candidate):
            return str(candidate)
    raise PluginError("spiceanalyst not found", f"spiceanalyst is not on PATH or in the usual install folders. {INSTALL_HELP}")


def project_file(project: Any) -> Path:
    """`<project folder>/<project name>.kicad_pro` from the API's project specifier."""
    folder = getattr(project, "path", "") or ""
    name = getattr(project, "name", "") or ""
    if not folder or not name:
        raise PluginError(
            "No project folder",
            "KiCad did not report the project folder. Save the board or schematic inside a KiCad project, "
            "or run `spiceanalyst ui <path to the .kicad_pro>` from a terminal.",
        )
    return Path(folder) / f"{name}.kicad_pro"


def kicad_cli_path(kicad: Any) -> str | None:
    """The running KiCad's own kicad-cli, from kipy; None when this KiCad or kicad-python can't say."""
    try:
        path = kicad.get_kicad_binary_path("kicad-cli")
    except Exception:  # an older KiCad or kipy without the call, or an API error
        return None
    return str(path) if path else None


def with_kicad_cli(environ: Mapping[str, str], kicad_cli: str | None) -> dict[str, str]:
    """``environ`` with SPICEANALYST_KICAD_CLI naming ``kicad_cli`` when KiCad reported one."""
    result = dict(environ)
    if kicad_cli:
        result[KICAD_CLI_VAR] = kicad_cli
    return result


def launcher_environment(environ: Mapping[str, str]) -> dict[str, str]:
    """The environment for spiceanalyst, without this plugin's Python and API variables."""
    return {key: value for key, value in environ.items() if key not in DROPPED_VARIABLES}


def run_launcher(
    executable: str,
    project: Path,
    environ: Mapping[str, str],
    platform: str,
    run: Callable[..., Any] = subprocess.run,
) -> str:
    """Run `spiceanalyst ui <project>` and return its output.

    A nonzero exit, a timeout, or an exit 0 that says no browser could be opened is a PluginError with the output.
    """
    options: dict[str, Any] = {}
    if platform == "win32":
        options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = run(
            [executable, "ui", str(project)],
            capture_output=True,
            text=True,
            encoding="utf-8",  # spiceanalyst writes UTF-8 to a pipe, not the locale's code page
            errors="replace",
            timeout=LAUNCH_TIMEOUT,
            env=launcher_environment(environ),
            stdin=subprocess.DEVNULL,
            **options,
        )
    except subprocess.TimeoutExpired:
        raise PluginError("spiceanalyst did not start", f"`spiceanalyst ui` did not finish within {LAUNCH_TIMEOUT} s.") from None
    except OSError as error:
        raise PluginError("spiceanalyst could not be run", f"Running {executable} failed: {error}. {INSTALL_HELP}") from None
    if result.returncode != 0:
        output = (result.stderr or result.stdout or "").strip() or f"exit status {result.returncode}"
        raise PluginError("spiceanalyst could not open the project", output)
    output = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part and part.strip())
    if BROWSER_FAILURE in output.lower():
        raise PluginError("spiceanalyst could not open a browser", output)
    return output


def log_path() -> Path:
    """The plugin's log of its runs, in the system temp folder."""
    return Path(tempfile.gettempdir()) / "spiceanalyst-plugin.log"


def log_entry(details: Mapping[str, Any], result: str, body: str = "") -> str:
    """One log entry: the time, what was found about KiCad and the project, and the outcome."""
    lines = [f"== {datetime.datetime.now().isoformat(timespec='seconds')} spiceanalyst plugin ==",
             f"KiCad: {details.get('version') or 'unknown'}",
             f"kicad-cli: {details.get('kicad_cli') or 'unknown'}",
             f"Project from: {details.get('source') or '-'}",
             f"Project: {details.get('project') or '-'}",
             f"Result: {result}"]
    if body.strip():
        lines.append(body.strip())
    return "\n".join(lines) + "\n"


def append_log(entry: str, path: Path | None = None, limit: int = LOG_LIMIT) -> Path | None:
    """Append an entry, dropping the oldest ones past `limit` bytes; None when the log cannot be written."""
    path = log_path() if path is None else path
    try:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        text = text + ("\n" if text and not text.endswith("\n\n") else "") + entry
        while len(text.encode("utf-8")) > limit:
            start = text.find("\n== ", 1)
            if start < 0:
                break  # a single entry: keep it whole
            text = text[start + 1 :]
        path.write_text(text, encoding="utf-8")
    except OSError:
        return None
    return path


def dialog_text(body: str, log: Path | None) -> str:
    """The dialog's message: the explanation (long output cut to its last lines), the guide and the log."""
    lines = body.splitlines()
    if len(lines) > DIALOG_LINES:
        lines = ["...", *lines[-DIALOG_LINES:]]
    text = "\n".join(lines) + f"\n\n{GUIDE_HINT}"
    if log is not None:
        text += f"\nDetails: {log}"
    return text


def windows_dialog(title: str, body: str) -> bool:
    """The standard Windows message box (always available through ctypes)."""
    import ctypes

    MB_ICONERROR, MB_SETFOREGROUND, MB_TOPMOST = 0x10, 0x10000, 0x40000
    ctypes.windll.user32.MessageBoxW(None, body, title, MB_ICONERROR | MB_SETFOREGROUND | MB_TOPMOST)  # type: ignore[attr-defined]
    return True


def wx_dialog(title: str, body: str) -> bool:
    """A wxPython message box: the toolkit KiCad is built on, which its Linux packages install."""
    import wx

    app = wx.App(False)
    wx.MessageBox(body, title, wx.OK | wx.ICON_ERROR | wx.STAY_ON_TOP)
    del app
    return True


def zenity_dialog(title: str, body: str) -> bool:
    """A zenity error dialog, found on most GNOME desktops."""
    zenity = shutil.which("zenity")
    if not zenity:
        return False
    result = subprocess.run([zenity, "--error", "--no-markup", "--width=480", f"--title={title}", f"--text={body}"], check=False)
    return result.returncode in (0, 1)  # OK, or the dialog closed


def dialogs(platform: str) -> list[Callable[[str, str], bool]]:
    """The ways to show a dialog on this platform, best first."""
    if platform == "win32":
        return [windows_dialog]
    return [wx_dialog, zenity_dialog]


def show_dialog(title: str, body: str, platform: str, attempts: list[Callable[[str, str], bool]] | None = None) -> bool:
    """Show an error dialog; false when no way of showing one worked."""
    for attempt in dialogs(platform) if attempts is None else attempts:
        try:
            if attempt(title, body):
                return True
        except Exception:  # a toolkit that is missing or cannot open a window: try the next
            continue
    return False


def report(
    error: PluginError,
    platform: str | None = None,
    attempts: list[Callable[[str, str], bool]] | None = None,
    details: Mapping[str, Any] | None = None,
) -> None:
    """Tell the user in a dialog; the full message also goes to standard error and the log."""
    platform = sys.platform if platform is None else platform
    print(f"spiceanalyst: {error.title}: {error.body}", file=sys.stderr)
    log = append_log(log_entry(details or {}, f"failed: {error.title}", error.body))
    show_dialog(f"spiceanalyst: {error.title}", dialog_text(error.body, log), platform, attempts)


def usable(project: Any) -> bool:
    """Whether the API gave a project with a folder and a name (KiCad 9 gives an empty one when no board is loaded)."""
    return bool(getattr(project, "path", "") and getattr(project, "name", ""))


def kicad_version(kicad: Any) -> tuple[str | None, int | None]:
    """The running KiCad's version as text and major number; None where it can't be read."""
    try:
        version = kicad.get_version()
        major = int(version.major)
        parts = [getattr(version, name, None) for name in ("major", "minor", "patch")]
        return ".".join(str(part) for part in parts if part is not None), major
    except Exception:
        return None, None


def nothing_open_message(major: int | None) -> str:
    """What to do when no project was found; KiCad 9 and 10 (and an unknown version) report it through the board only."""
    if major is not None and major >= 11:
        return "Open a board in the PCB editor or a schematic in the schematic editor, then run the plugin again."
    return (
        "Open the project's board in the PCB editor, then run the plugin again. KiCad 9 and 10 report the project "
        "only through the board."
    )


def open_project(kicad: Any, schematic_type: Any, details: dict[str, Any] | None = None) -> Any:
    """The project of the open board, else of the open schematic, from a kipy `KiCad`.

    `details` receives the KiCad version and the source ("board" or "schematic") for the log. KiCad 9 and 10
    have no schematic API (a failed query counts as no schematic open) and report no project for a missing board.
    """
    details = {} if details is None else details
    version, major = kicad_version(kicad)
    details["version"] = version
    try:
        project = kicad.get_board().get_project()
        if usable(project):
            details["source"] = "board"
            return project
    except Exception:
        pass  # no board open (or none with a readable project): try the schematic
    try:
        schematics = list(kicad.get_open_documents(schematic_type))
        if schematics:
            project = kicad.get_project(schematics[0])
            if usable(project):
                details["source"] = "schematic"
                return project
    except Exception:
        pass
    raise PluginError("No board or schematic open", nothing_open_message(major))


def connect() -> tuple[Any, Any]:
    """The running KiCad (a kipy `KiCad`) and kipy's schematic document type."""
    try:
        from kipy import KiCad
        from kipy.proto.common.types import DocumentType

        kicad = KiCad()
        kicad.ping()
    except Exception as error:  # kipy raises connection errors of several kinds
        raise PluginError("KiCad API not reachable", f"{error}\n\n{API_HELP}") from None
    return kicad, DocumentType.DOCTYPE_SCHEMATIC


def main() -> int:
    details: dict[str, Any] = {}
    try:
        kicad, schematic_type = connect()
        project = project_file(open_project(kicad, schematic_type, details))
        details["project"] = str(project)
        details["kicad_cli"] = kicad_cli_path(kicad)
        executable = find_spiceanalyst(os.environ, shutil.which, Path.home(), sys.platform)
        output = run_launcher(executable, project, with_kicad_cli(os.environ, details["kicad_cli"]), sys.platform)
    except PluginError as error:
        report(error, details=details)
        return 1
    append_log(log_entry(details, "ok", output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
