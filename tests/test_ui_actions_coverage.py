"""Every control marked `data-action` names a catalogue action and calls it; every action has a control.

The templates are read as text (no browser): each element with a `data-action` attribute is found,
and one of its event handler attributes (`@click`, `@change`, `@input`, `@select`, `v-on:`) must call `act(` with each of the names it is marked with. A catalogue action
with no marked element needs an `agent_only` reason.
"""

import re
from pathlib import Path

from spiceanalyst import ui_actions

STATIC = Path(__file__).resolve().parents[1] / "src" / "spiceanalyst" / "web" / "static"
TEMPLATE = re.compile(r"\btemplate:\s*`")
HANDLER = re.compile(r'(?:@[\w.:-]+|v-on:[\w.:-]+)="([^"]*)"')
MARK = re.compile(r'\bdata-action="([^"]*)"')


def _templates(static):
    for path in sorted(static.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for match in TEMPLATE.finditer(text):
            end = match.end()
            while end < len(text) and text[end] != "`":
                end += 2 if text[end] == "\\" else 1
            yield path.name, text[match.end():end]


def _opening_tag(template, at):
    """The element's opening tag around offset ``at``: back to its ``<``, forward to its ``>`` outside quotes."""
    start = template.rfind("<", 0, at)
    quote, i = None, start
    while i < len(template):
        c = template[i]
        if quote:
            quote = None if c == quote else quote
        elif c in "\"'":
            quote = c
        elif c == ">" and template[i - 1] != "=":
            return template[start:i + 1]
        i += 1
    return template[start:]


def controls(static=STATIC):
    """[(file, names, tag)] for every marked control."""
    found = []
    for name, template in _templates(static):
        for mark in MARK.finditer(template):
            found.append((name, mark.group(1).split(), _opening_tag(template, mark.start())))
    return found


def problems(static=STATIC, catalogue=None):
    catalogue = catalogue or ui_actions.load()["actions"]
    known = {a["name"] for a in catalogue}
    out, marked = [], set()
    for file, names, tag in controls(static):
        for name in names:
            marked.add(name)
            if name not in known:
                out.append(f"{file}: a control is marked with the unknown action {name!r}")
            elif not any(re.search(r"\bact\(", h) and f"'{name}'" in h for h in HANDLER.findall(tag)):
                out.append(f"{file}: the control marked {name!r} does not call act('{name}', ...)")
    for action in catalogue:
        if action["name"] not in marked and not action.get("agent_only"):
            out.append(f"the action {action['name']!r} has no marked control and no agent_only reason")
    return out


def test_every_control_and_action_is_covered():
    assert problems() == []


def test_known_controls_floor():
    found = controls()
    assert {n for _, names, _ in found for n in names} >= {"select_study", "run", "fit", "add_tile", "close_tile", "show_trace"}
    assert len(found) >= 18
    assert {f for f, _, _ in found} >= {"app.js", "workspace.js"}


def test_unknown_name_and_missing_control_are_caught(tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "x.js").write_text("""const X = { template: `<button data-action="zoom_in" @click="act('zoom_in', 1)">z</button>
      <button data-action="fit" @click="go()">f</button>
      <button data-action="run" :title="'run'" :aria-label="act('run')" @click="go('run')">r</button>` };""")
    found = problems(static, catalogue=[{"name": "fit"}, {"name": "run"}])
    assert any("x.js" in p and "'zoom_in'" in p and "unknown" in p for p in found)
    assert any("x.js" in p and "'fit'" in p and "does not call" in p for p in found)
    assert any("'run'" in p and "does not call" in p for p in found)  # a title or label does not count
    assert not any("no marked control" in p for p in found)
