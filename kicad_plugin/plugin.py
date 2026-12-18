"""KiCad PCB editor plugin: open the kicadspice web UI on the open board's project.

KiCad runs this with its own Python environment (KiCad's bundled Python on Windows), so it does
not import kicadspice. It asks KiCad for the project through the IPC API and runs the user's
installed `kicadspice ui <project>`, which starts or reuses a server and opens the browser.
Failures are shown in a dialog (the Windows message box, else wxPython or zenity), or as a page
in the browser where no dialog can be shown.
"""

from __future__ import annotations  # KiCad's Python may be older than kicadspice's

import html
import os
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

ENV_VAR = "KICADSPICE_EXE"
LAUNCH_TIMEOUT = 90  # seconds; the launcher returns once the browser is open
# Variables that belong to this plugin's Python or to KiCad's API session, not to kicadspice's.
DROPPED_VARIABLES = ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "KICAD_API_SOCKET", "KICAD_API_TOKEN")

INSTALL_HELP = (
    "Install kicadspice so that the `kicadspice` command works (for example with `uv tool install` or `pipx install`), "
    f"or set the {ENV_VAR} environment variable to the full path of the kicadspice executable, "
    "then restart KiCad."
)
API_HELP = (
    "Enable the KiCad API server under Preferences > Preferences > Plugins "
    "(\"Enable KiCad API\"), then run the plugin again."
)


class PluginError(Exception):
    """A failure to show the user: a short title and an explanation."""

    def __init__(self, title: str, body: str) -> None:
        super().__init__(f"{title}: {body}")
        self.title = title
        self.body = body


def usual_locations(environ: Mapping[str, str], home: Path, platform: str) -> list[Path]:
    """Where user-level Python tool installs (uv tool, pipx, pip --user) put the kicadspice executable."""
    if platform == "win32":
        places = [home / ".local" / "bin"]
        if environ.get("APPDATA"):
            places.append(Path(environ["APPDATA"]) / "Python" / "Python313" / "Scripts")
        if environ.get("LOCALAPPDATA"):
            places.append(Path(environ["LOCALAPPDATA"]) / "Programs" / "Python" / "Python313" / "Scripts")
        return [place / "kicadspice.exe" for place in places]
    return [home / ".local" / "bin" / "kicadspice"]


def find_kicadspice(
    environ: Mapping[str, str],
    which: Callable[[str], str | None],
    home: Path,
    platform: str,
    is_file: Callable[[Path], bool] = Path.is_file,
) -> str:
    """The kicadspice executable: KICADSPICE_EXE, then PATH, then the usual install locations."""
    configured = environ.get(ENV_VAR, "").strip()
    if configured:
        if is_file(Path(configured)):
            return configured
        raise PluginError("kicadspice not found", f"{ENV_VAR} is set to {configured}, which is not a file. {INSTALL_HELP}")
    found = which("kicadspice")
    if found:
        return found
    for candidate in usual_locations(environ, home, platform):
        if is_file(candidate):
            return str(candidate)
    raise PluginError("kicadspice not found", f"kicadspice is not on PATH or in the usual install folders. {INSTALL_HELP}")


def project_file(project: Any) -> Path:
    """`<project folder>/<project name>.kicad_pro` from the API's project specifier."""
    folder = getattr(project, "path", "") or ""
    name = getattr(project, "name", "") or ""
    if not folder or not name:
        raise PluginError(
            "No project folder",
            "KiCad did not report the board's project folder. Save the board inside a KiCad project, "
            "or run `kicadspice ui <path to the .kicad_pro>` from a terminal.",
        )
    return Path(folder) / f"{name}.kicad_pro"


def launcher_environment(environ: Mapping[str, str]) -> dict[str, str]:
    """The environment for kicadspice, without this plugin's Python and API variables."""
    return {key: value for key, value in environ.items() if key not in DROPPED_VARIABLES}


def run_launcher(
    executable: str,
    project: Path,
    environ: Mapping[str, str],
    platform: str,
    run: Callable[..., Any] = subprocess.run,
) -> None:
    """Run `kicadspice ui <project>`; a nonzero exit or a timeout is a PluginError with its output."""
    options: dict[str, Any] = {}
    if platform == "win32":
        options["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = run(
            [executable, "ui", str(project)],
            capture_output=True,
            text=True,
            timeout=LAUNCH_TIMEOUT,
            env=launcher_environment(environ),
            stdin=subprocess.DEVNULL,
            **options,
        )
    except subprocess.TimeoutExpired:
        raise PluginError("kicadspice did not start", f"`kicadspice ui` did not finish within {LAUNCH_TIMEOUT} s.") from None
    except OSError as error:
        raise PluginError("kicadspice could not be run", f"Running {executable} failed: {error}. {INSTALL_HELP}") from None
    if result.returncode != 0:
        output = (result.stderr or result.stdout or "").strip() or f"exit status {result.returncode}"
        raise PluginError("kicadspice could not open the project", output)


def download_dir(home: Path) -> Path | None:
    """The XDG Downloads folder (from ~/.config/user-dirs.dirs, else ~/Downloads), if it exists."""
    try:
        for line in (home / ".config" / "user-dirs.dirs").read_text(encoding="utf-8").splitlines():
            if line.startswith("XDG_DOWNLOAD_DIR="):
                folder = Path(line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(home)))
                if folder.is_dir():
                    return folder
    except OSError:
        pass
    folder = home / "Downloads"
    return folder if folder.is_dir() else None


def page_dir(home: Path, platform: str) -> Path:
    """Where to write an error page the browser can open.

    On Linux a snap or Flatpak browser has its own private /tmp and cannot read hidden folders,
    so the page goes to the Downloads folder (else the home folder) rather than the temp folder.
    """
    if platform.startswith("linux"):
        return download_dir(home) or home
    return Path(tempfile.gettempdir())


def error_page(title: str, body: str, directory: Path | None = None) -> Path:
    """Write a small HTML page explaining a failure; returns its path."""
    directory = page_dir(Path.home(), sys.platform) if directory is None else directory
    page = directory / "kicadspice-plugin-error.html"
    page.write_text(
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>kicadspice: "
        f"{html.escape(title)}</title></head><body style=\"font-family: sans-serif; max-width: 48em; margin: 2em auto\">"
        f"<h1>kicadspice: {html.escape(title)}</h1><pre style=\"white-space: pre-wrap\">{html.escape(body)}</pre>"
        "<p>See the kicadspice usage guide, section &ldquo;KiCad PCB editor plugin&rdquo;, for help.</p></body></html>",
        encoding="utf-8",
    )
    return page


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


def report(error: PluginError, platform: str | None = None, attempts: list[Callable[[str, str], bool]] | None = None) -> None:
    """Tell the user: standard error, then a dialog, or a browser page where no dialog can be shown."""
    platform = sys.platform if platform is None else platform
    print(f"kicadspice: {error.title}: {error.body}", file=sys.stderr)
    if show_dialog(f"kicadspice: {error.title}", error.body, platform, attempts):
        return
    try:
        webbrowser.open(error_page(error.title, error.body).as_uri())
    except OSError:
        pass  # the message is on standard error


def board_project() -> Any:
    """The open board's project, from the running KiCad."""
    try:
        from kipy import KiCad

        kicad = KiCad()
        kicad.ping()
    except Exception as error:  # kipy raises connection errors of several kinds
        raise PluginError("KiCad API not reachable", f"{error}\n\n{API_HELP}") from None
    try:
        return kicad.get_board().get_project()
    except Exception as error:
        raise PluginError("No board open", f"Open a board in the PCB editor, then run the plugin again.\n\n({error})") from None


def main() -> int:
    try:
        project = project_file(board_project())
        executable = find_kicadspice(os.environ, shutil.which, Path.home(), sys.platform)
        run_launcher(executable, project, os.environ, sys.platform)
    except PluginError as error:
        report(error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
