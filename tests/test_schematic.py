"""The .kicad_sch s-expression reader."""

from pathlib import Path

import pytest

from spiceanalyst.schematic import Atom, Schematic, SchematicError, apply_edits, parse, quote

HIER = Path(__file__).parent / "assets" / "hier"

ROOT_UUID = "346b80ec-d343-4992-9a93-2082a72db9aa"
AMP_SHEET = "c8865681-d417-4148-909f-ba40bf061f0a"


# --- parser ---


def test_offsets_span_the_raw_text():
    text = '(a (b "x y") c)'
    top = parse(text)
    assert (top.start, top.end) == (0, len(text))
    b = top.child("b")
    assert text[b.start : b.end] == '(b "x y")'
    atom = b.atom(1)
    assert atom.value == "x y" and atom.quoted
    assert text[atom.start : atom.end] == '"x y"'
    c = top.atom(2)
    assert c == Atom("c", False, 13, 14)


def test_escaped_quotes_and_backslashes():
    text = r'(p "say \"hi\" \\ there\n")'
    atom = parse(text).atom(1)
    assert atom.value == 'say "hi" \\ there\n'
    assert text[atom.start : atom.end] == r'"say \"hi\" \\ there\n"'
    assert parse(f"(p {quote(atom.value)})").atom(1).value == atom.value


def test_nested_lists():
    top = parse("(a (b (c (d 1))) (b 2))")
    assert [n.head for n in top.children()] == ["b", "b"]
    assert top.children("b")[0].child("c").child("d").atom(1).value == "1"
    assert top.children("b")[1].atom(1).value == "2"


@pytest.mark.parametrize("text", ["(a (b)", "(a))", '(a "open)', "", "x (a)", "(a) (b)"])
def test_malformed(text):
    with pytest.raises(SchematicError):
        parse(text)


def test_apply_edits_inserts_and_replaces():
    assert apply_edits("abcdef", [(3, 3, "X"), (0, 1, "Z"), (5, 6, "")]) == "ZbcXde"
    with pytest.raises(ValueError):
        apply_edits("abcdef", [(0, 3, "x"), (2, 4, "y")])


# --- schematic helpers on the hier fixture ---


def test_root_uuid_and_sheets():
    root = Schematic.load(HIER / "hier.kicad_sch")
    assert root.uuid == ROOT_UUID
    sheets = {s.name: s for s in root.sheets()}
    assert set(sheets) == {"amp", "ch1", "ch2"}
    assert sheets["amp"].file == "amp.kicad_sch" and sheets["amp"].uuid == AMP_SHEET
    assert sheets["ch1"].file == sheets["ch2"].file == "channel.kicad_sch"
    atom = sheets["amp"].file_atom
    assert root.text[atom.start : atom.end] == '"amp.kicad_sch"'


def test_instance_paths():
    amp = Schematic.load(HIER / "amp.kicad_sch")
    values = {p.value for p in amp.instance_paths()}
    assert values == {f"/{ROOT_UUID}/{AMP_SHEET}"}
    channel = Schematic.load(HIER / "channel.kicad_sch")
    assert len({p.value for p in channel.instance_paths()}) == 2
    path = amp.instance_paths()[0]
    assert amp.text[path.node.start : path.node.end].startswith(f'(path "/{ROOT_UUID}/{AMP_SHEET}"')


def test_symbols_exclude_library_definitions():
    amp = Schematic.load(HIER / "amp.kicad_sch")
    assert all(s.child("lib_id") for s in amp.symbols())
    assert not amp.is_kicad6_format()


def test_old_sheet_name_keys():
    sch = Schematic('(kicad_sch (sheet (property "Sheet name" "old") (property "Sheet file" "o.kicad_sch") (uuid "u1")))')
    (ref,) = sch.sheets()
    assert (ref.name, ref.file, ref.uuid) == ("old", "o.kicad_sch", "u1")


KICAD6 = """(kicad_sch (version 20211123) (generator eeschema)
  (uuid aaaa)
  (symbol (lib_id "Device:R") (at 0 0 0) (uuid r1)
    (property "Reference" "R1" (id 0) (at 0 0 0)))
  (symbol_instances
    (path "/r1" (reference "R1") (unit 1)))
)
"""


def test_kicad6_format_detected():
    assert Schematic(KICAD6).is_kicad6_format()


def test_not_a_schematic():
    with pytest.raises(SchematicError, match="kicad_sch"):
        Schematic("(something_else)")
