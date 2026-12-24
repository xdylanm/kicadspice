#!/usr/bin/env python
"""Release helpers for spiceanalyst, used by .github/workflows/release.yml.

Subcommands (each failure is one line on stderr and exit status 1)::

    python scripts/release.py check --tag v0.1.0   # tag matches __version__; CHANGELOG has a dated entry
    python scripts/release.py notes 0.1.0          # print that version's CHANGELOG section (no heading)
    python scripts/release.py dev-version 42       # rewrite __version__ to X.Y.Z.dev42 and print it
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INIT = ROOT / "src" / "spiceanalyst" / "__init__.py"
CHANGELOG = ROOT / "CHANGELOG.md"

NUMBER = r"(?:0|[1-9]\d*)"
VERSION_RE = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}")
TAG_RE = re.compile(rf"v({NUMBER}\.{NUMBER}\.{NUMBER})")
VERSION_LINE_RE = re.compile(r'^__version__ = "([^"]+)"', re.M)
LINK_REFERENCE_RE = re.compile(r"^\[[^\]]+\]:\s")


class ReleaseError(Exception):
    """A release check failed; the message is the one line to print."""


def package_version(init_text: str) -> str:
    match = VERSION_LINE_RE.search(init_text)
    if not match:
        raise ReleaseError("no __version__ in src/spiceanalyst/__init__.py")
    return match.group(1)


def tag_version(tag: str) -> str:
    """The version in a tag of the form vX.Y.Z."""
    match = TAG_RE.fullmatch(tag)
    if not match:
        raise ReleaseError(f"the tag {tag!r} is not of the form vX.Y.Z (for example v0.1.0)")
    return match.group(1)


def changelog_heading(changelog: str, version: str) -> re.Match | None:
    return re.search(rf"^## \[{re.escape(version)}\][ \t]*-?[ \t]*(.*?)[ \t]*$", changelog, re.M)


def check_release(tag: str, init_text: str, changelog: str) -> str:
    """Return the version to release, or raise ReleaseError naming the problem."""
    version = tag_version(tag)
    current = package_version(init_text)
    if version != current:
        raise ReleaseError(f"the tag's version {version} differs from the package version {current}")
    heading = changelog_heading(changelog, version)
    if not heading:
        raise ReleaseError(f"CHANGELOG.md has no entry for {version}; add '## [{version}] - YYYY-MM-DD'")
    date = heading.group(1)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ReleaseError(f"the {version} changelog entry needs a release date (YYYY-MM-DD), found {date or 'none'!r}")
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise ReleaseError(f"the {version} changelog entry has an invalid release date {date!r}") from None
    return version


def release_notes(changelog: str, version: str) -> str:
    """The changelog section of a version, without its heading."""
    heading = changelog_heading(changelog, version)
    if not heading:
        raise ReleaseError(f"CHANGELOG.md has no entry for {version}")
    lines = []
    for line in changelog[heading.end():].splitlines():
        if line.startswith("## [") or LINK_REFERENCE_RE.match(line):
            break
        lines.append(line)
    notes = "\n".join(lines).strip()
    if not notes:
        raise ReleaseError(f"the {version} changelog entry is empty")
    return notes


def dev_version(init_text: str, number: int) -> tuple[str, str]:
    """(new __init__.py text, new version) with '.dev<number>' appended to X.Y.Z."""
    current = package_version(init_text)
    if not VERSION_RE.fullmatch(current):
        raise ReleaseError(f"the package version {current!r} is not of the form X.Y.Z")
    new = f"{current}.dev{number}"
    return VERSION_LINE_RE.sub(lambda m: f'__version__ = "{new}"', init_text, count=1), new


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Release checks and notes for spiceanalyst.")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check a tag against the package version and the changelog")
    check.add_argument("--tag", required=True, help="the tag, vX.Y.Z")
    notes = sub.add_parser("notes", help="print a version's changelog section")
    notes.add_argument("version", help="X.Y.Z")
    dev = sub.add_parser("dev-version", help="rewrite __version__ to X.Y.Z.devN in the checkout")
    dev.add_argument("number", type=int, help="N, unique to the run")
    args = parser.parse_args(argv)

    try:
        if args.command == "check":
            version = check_release(args.tag, INIT.read_text(encoding="utf-8"), CHANGELOG.read_text(encoding="utf-8"))
            print(f"ok   {args.tag} matches version {version} and has a dated changelog entry")
        elif args.command == "notes":
            print(release_notes(CHANGELOG.read_text(encoding="utf-8"), args.version))
        else:
            text, version = dev_version(INIT.read_text(encoding="utf-8"), args.number)
            INIT.write_text(text, encoding="utf-8", newline="\n")
            print(version)
    except ReleaseError as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
