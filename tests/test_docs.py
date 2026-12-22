"""Checks on the user documentation: headings, contents and links between the docs."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ["README.md", "docs/usage.md", "docs/api.md", "docs/design.md",
        "docs/developers.md", "kicad_plugin/README.md"]
GITHUB = "https://github.com/xdylanm/kicadspice/blob/main/"
# Files the README links to that another change adds (package-metadata adds the
# changelog). Remove an entry once its file is in the repository.
NOT_YET = {"CHANGELOG.md"}

_FENCE = re.compile(r"^\s*(```|~~~)")
_LINK = re.compile(r"(?<!\!)\[(?:[^\]]|\][^(])*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def prose_lines(text: str):
    """Yield (number, line) for lines outside fenced code blocks."""
    in_fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield n, line


def heading_text(raw: str) -> str:
    """A heading as GitHub renders it: no code ticks, link targets or emphasis marks."""
    raw = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    raw = raw.replace("`", "")
    return re.sub(r"(?<!\w)[*_]+|[*_]+(?!\w)", "", raw)


def github_slug(title: str) -> str:
    title = heading_text(title).strip().lower()
    title = re.sub(r"[^\w\- ]", "", title)
    return title.replace(" ", "-")


def headings(text: str) -> list[tuple[int, str]]:
    """The (level, title) of each heading, in order."""
    return [(len(m.group(1)), heading_text(m.group(2)))
            for _, line in prose_lines(text) if (m := _HEADING.match(line))]


def anchors(text: str) -> set[str]:
    seen: dict[str, int] = {}
    result = set()
    for _, title in headings(text):
        slug = github_slug(title)
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        result.add(slug if count == 0 else f"{slug}-{count}")
    return result


def links(text: str):
    """Yield (line number, target) for each markdown link outside code."""
    for n, line in prose_lines(text):
        line = re.sub(r"``[^`]*``|`[^`]*`", "", line)
        for m in _LINK.finditer(line):
            yield n, m.group(1)


def check_link(source: Path, target: str, root: Path = ROOT) -> str | None:
    """Return a problem description for a link in `source`, or None when it resolves."""
    if target.startswith(GITHUB):
        path, _, anchor = target[len(GITHUB):].partition("#")
        dest = root / path
    elif re.match(r"[a-z][a-z0-9+.-]*:", target):
        return None  # another site
    else:
        path, _, anchor = target.partition("#")
        dest = source if not path else (source.parent / path)
    dest = Path(os.path.normpath(dest))
    if not dest.exists() and dest.is_relative_to(root) and dest.relative_to(root).as_posix() in NOT_YET:
        return None
    if not dest.exists():
        return f"file not found: {dest.relative_to(root) if dest.is_relative_to(root) else dest}"
    if anchor and dest.suffix == ".md":
        if anchor not in anchors(dest.read_text(encoding="utf-8")):
            return f"no heading for #{anchor} in {dest.name}"
    return None


def _all_links():
    found = []
    for rel in DOCS:
        path = ROOT / rel
        if path.exists():
            for n, target in links(path.read_text(encoding="utf-8")):
                found.append(pytest.param(rel, n, target, id=f"{rel}:{n}:{target}"))
    return found


@pytest.mark.parametrize(("rel", "line", "target"), _all_links())
def test_doc_link_resolves(rel, line, target):
    problem = check_link(ROOT / rel, target)
    assert problem is None, f"{rel}:{line}: broken link ({target}): {problem}"


def test_github_slug_rules():
    assert github_slug("Opening the UI for a project (`kicadspice ui`)") == \
        "opening-the-ui-for-a-project-kicadspice-ui"
    assert github_slug("Agentic Interface (MCP)") == "agentic-interface-mcp"
    assert github_slug("`.param` entries") == "param-entries"
    assert github_slug("Study Configuration and Batch Execution") == \
        "study-configuration-and-batch-execution"
    assert anchors("# A\n## B\n## B\n```\n## C\n```\n") == {"a", "b", "b-1"}


def test_broken_links_are_named(tmp_path):
    (tmp_path / "docs").mkdir()
    a = tmp_path / "docs" / "a.md"
    b = tmp_path / "docs" / "b.md"
    b.write_text("# Title\n\n## Real heading\n", encoding="utf-8")
    a.write_text("# A\n", encoding="utf-8")
    assert check_link(a, "b.md#real-heading", tmp_path) is None
    assert check_link(a, GITHUB + "docs/b.md#real-heading", tmp_path) is None
    assert "#missing" in check_link(a, "b.md#missing", tmp_path)
    assert "#nope" in check_link(a, "#nope", tmp_path)
    assert "not found" in check_link(a, "c.md", tmp_path)
    assert "not found" in check_link(a, GITHUB + "docs/c.md", tmp_path)
    assert check_link(a, "https://example.org/x#y", tmp_path) is None


GUIDE_SECTIONS = ["Contents", "Overview", "Installation", "Quick start",
                  "Study Configuration and Batch Execution", "Web UI",
                  "Agentic Interface (MCP)"]


def contents_problem(text: str) -> str | None:
    """Compare the Contents list with the guide's `##` and `###` headings."""
    found = [(level, title) for level, title in headings(text) if level in (2, 3)]
    top = [title for level, title in found if level == 2]
    if top != GUIDE_SECTIONS:
        return f"top-level sections are {top}, expected {GUIDE_SECTIONS}"
    # the anchor each heading has (repeats get -1, -2, ...)
    expected, seen = [], {}
    for level, title in found:
        slug = github_slug(title)
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        expected.append(slug if count == 0 else f"{slug}-{count}")
    section = text.split("\n## Contents\n", 1)[1].split("\n## ", 1)[0]
    listed = [target[1:] for _, target in links(section)]
    expected = expected[1:]  # the Contents section does not list itself
    missing = [a for a in expected if a not in listed]
    extra = [a for a in listed if a not in expected]
    if missing or extra:
        return f"Contents is missing {missing} and lists {extra} that are not headings"
    if listed != expected:
        return "Contents lists the headings in a different order than the guide"
    return None


def test_usage_contents_match_headings():
    text = (ROOT / "docs/usage.md").read_text(encoding="utf-8")
    assert contents_problem(text) is None


def test_contents_problems_are_reported():
    others = GUIDE_SECTIONS[1:]
    body = "".join(f"## {s}\n\n### Sub of {s}\n\n" for s in others)
    listing = "".join(
        f"* [{s}](#{github_slug(s)})\n  * [Sub of {s}](#{github_slug('Sub of ' + s)})\n"
        for s in others)
    good = f"# G\n\n## Contents\n\n{listing}\n{body}"
    assert contents_problem(good) is None
    # a heading is renamed
    assert "missing" in contents_problem(good.replace("### Sub of Overview\n", "### Renamed\n"))
    # a link has no heading
    assert "lists" in contents_problem(good.replace("## Contents\n\n", "## Contents\n\n* [X](#x)\n"))
    # the sections change
    assert "top-level" in contents_problem(good.replace("## Quick start", "## Quickstart"))
