"""Reading KiCad ``.kicad_sch`` files as s-expressions, keeping each node's character offsets.

This reads schematics only (netlists go through netlistmod). Offsets let callers patch a copy of
a file by inserting or replacing text, so everything they don't touch stays byte-for-byte the same.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


class SchematicError(ValueError):
    """A ``.kicad_sch`` file that is not a well-formed s-expression."""


@dataclass
class Atom:
    """A bare token or a quoted string; ``value`` is unescaped, ``start``/``end`` span the raw text."""

    value: str
    quoted: bool
    start: int
    end: int


@dataclass
class Node:
    """A parenthesized list; ``start`` is its ``(`` and ``end`` is just past its ``)``."""

    start: int
    end: int = -1
    items: list[Atom | Node] = field(default_factory=list)

    @property
    def head(self) -> str | None:
        first = self.items[0] if self.items else None
        return first.value if isinstance(first, Atom) else None

    def children(self, head: str | None = None) -> list[Node]:
        """Direct child lists, optionally only those whose first token is ``head``."""
        return [i for i in self.items if isinstance(i, Node) and (head is None or i.head == head)]

    def child(self, head: str) -> Node | None:
        found = self.children(head)
        return found[0] if found else None

    def atom(self, index: int) -> Atom | None:
        """The item at ``index`` when it is an atom."""
        item = self.items[index] if index < len(self.items) else None
        return item if isinstance(item, Atom) else None


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}


def parse(text: str) -> Node:
    """Parse one top-level s-expression; anything but whitespace after it is an error."""
    stack: list[Node] = []
    top: Node | None = None
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == "(":
            if top is not None and not stack:
                raise SchematicError(f"Unexpected text after the top-level list at offset {i}.")
            node = Node(start=i)
            if stack:
                stack[-1].items.append(node)
            else:
                top = node
            stack.append(node)
            i += 1
        elif c == ")":
            if not stack:
                raise SchematicError(f"Unbalanced ')' at offset {i}.")
            stack.pop().end = i + 1
            i += 1
        elif c == '"':
            start, i, chars = i, i + 1, []
            while True:
                if i >= n:
                    raise SchematicError(f"Unterminated string starting at offset {start}.")
                ch = text[i]
                if ch == "\\" and i + 1 < n:
                    chars.append(_ESCAPES.get(text[i + 1], text[i + 1]))
                    i += 2
                elif ch == '"':
                    i += 1
                    break
                else:
                    chars.append(ch)
                    i += 1
            _add_atom(stack, Atom("".join(chars), True, start, i), start)
        else:
            start = i
            while i < n and text[i] not in ' \t\r\n()"':
                i += 1
            _add_atom(stack, Atom(text[start:i], False, start, i), start)
    if stack:
        raise SchematicError(f"Unclosed '(' at offset {stack[-1].start}.")
    if top is None:
        raise SchematicError("No s-expression found.")
    return top


def _add_atom(stack: list[Node], atom: Atom, offset: int) -> None:
    if not stack:
        raise SchematicError(f"Text outside any list at offset {offset}.")
    stack[-1].items.append(atom)


def quote(value: str) -> str:
    """``value`` as a KiCad quoted string."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def apply_edits(text: str, edits: list[tuple[int, int, str]]) -> str:
    """Replace each ``(start, end)`` span with its text (``start == end`` inserts); spans must not overlap."""
    out, last = [], 0
    for start, end, replacement in sorted(edits, key=lambda e: (e[0], e[1])):
        if start < last:
            raise ValueError("Overlapping schematic edits.")
        out.append(text[last:start])
        out.append(replacement)
        last = end
    out.append(text[last:])
    return "".join(out)


@dataclass
class SheetRef:
    """A sheet placed in a schematic: its name, its sheet-symbol uuid and its file reference."""

    name: str
    uuid: str
    file: str
    node: Node
    file_atom: Atom | None


@dataclass
class InstancePath:
    """One ``(path "…" …)`` entry in a symbol's or sheet's ``instances`` block."""

    value: str
    node: Node
    atom: Atom


SHEET_NAME_KEYS = ("Sheetname", "Sheet name")
SHEET_FILE_KEYS = ("Sheetfile", "Sheet file")


class Schematic:
    """A parsed ``.kicad_sch``: its text, its tree and the parts spiceanalyst needs."""

    def __init__(self, text: str, path: Path | None = None):
        self.text = text
        self.path = path
        self.root = parse(text)
        if self.root.head != "kicad_sch":
            raise SchematicError("Not a KiCad schematic: the top-level list is not 'kicad_sch'.")

    @classmethod
    def load(cls, path: Path) -> Schematic:
        path = Path(path)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            raise SchematicError(f"{path.name} is not UTF-8 text.") from error
        try:
            return cls(text, path)
        except SchematicError as error:
            raise SchematicError(f"{path.name}: {error}") from error

    @property
    def uuid(self) -> str | None:
        node = self.root.child("uuid")
        atom = node.atom(1) if node else None
        return atom.value if atom else None

    def symbols(self) -> list[Node]:
        """Placed symbols (not the library definitions inside ``lib_symbols``)."""
        return self.root.children("symbol")

    def sheets(self) -> list[SheetRef]:
        refs = []
        for node in self.root.children("sheet"):
            props = _properties(node)
            name = next((props[k][0] for k in SHEET_NAME_KEYS if k in props), "")
            file_entry = next((props[k] for k in SHEET_FILE_KEYS if k in props), None)
            uuid_node = node.child("uuid")
            uuid_atom = uuid_node.atom(1) if uuid_node else None
            refs.append(
                SheetRef(
                    name=name,
                    uuid=uuid_atom.value if uuid_atom else "",
                    file=file_entry[0] if file_entry else "",
                    node=node,
                    file_atom=file_entry[1] if file_entry else None,
                )
            )
        return refs

    def instance_paths(self) -> list[InstancePath]:
        """Every instance path of the symbols and sheets placed directly in this file."""
        found = []
        for owner in self.symbols() + self.root.children("sheet"):
            for instances in owner.children("instances"):
                for project in instances.children("project"):
                    for path_node in project.children("path"):
                        atom = path_node.atom(1)
                        if atom is not None:
                            found.append(InstancePath(atom.value, path_node, atom))
        return found

    def is_kicad6_format(self) -> bool:
        """True when instance data is kept in a root-level ``symbol_instances`` list (KiCad 6), not on symbols."""
        if self.root.child("symbol_instances") is not None:
            return True
        symbols = self.symbols()
        return bool(symbols) and not any(s.child("instances") for s in symbols)

    def indentation(self, node: Node) -> str:
        """The whitespace between the start of ``node``'s line and the node."""
        line_start = self.text.rfind("\n", 0, node.start) + 1
        prefix = self.text[line_start : node.start]
        return prefix if prefix.strip() == "" else ""


def _properties(node: Node) -> dict[str, tuple[str, Atom]]:
    props: dict[str, tuple[str, Atom]] = {}
    for prop in node.children("property"):
        key, value = prop.atom(1), prop.atom(2)
        if key is not None and value is not None:
            props.setdefault(key.value, (value.value, value))
    return props
