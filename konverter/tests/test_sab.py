import struct

from shb_konverter import sab


def _id(name: bytes) -> bytes:
    return b"\x0d" + bytes([len(name)]) + name


def test_tokenize_grundtypen():
    data = (b"\x04" + struct.pack("<i", 42) + b"\x06" + struct.pack("<d", 1.5) + b"\x0a\x0b"
            + b"\x0c" + struct.pack("<i", -1) + b"\x13" + struct.pack("<3d", 1, 2, 3)
            + b"\x07\x03abc" + b"\x11" + _id(b"End-of-ACIS-data"))
    toks, pos = sab.tokenize(data)
    assert toks[0] == ("i", 42)
    assert toks[1] == ("d", 1.5)
    assert toks[2:4] == [("b", True), ("b", False)]
    assert toks[4] == ("p", -1)
    assert toks[5] == ("pos", (1.0, 2.0, 3.0))
    assert toks[6] == ("str", b"abc")
    assert pos == len(data)


def test_bloecke_und_namenstabelle():
    # zwei Datensätze in einem Block; zweiter Typname über Namenstabelle (name%<index>)
    data = (_id(b"body%\x01\x00\x00\x00") + b"\x04" + struct.pack("<i", 1) + b"\x11"
            + _id(b"%\x01\x00\x00\x00") + b"\x04" + struct.pack("<i", 2) + b"\x11"
            + _id(b"End-of-ACIS-data"))
    toks, _ = sab.tokenize(data)
    blks = sab.blocks(toks)
    assert len(blks) == 1
    assert [t for t, _ in blks[0]] == ["body", "body"]


def test_kopf_wird_uebersprungen():
    data = sab.MAGIC + struct.pack("<4i", 1, 2, 3, 4) + _id(b"body") + b"\x11" + _id(b"End-of-ACIS-data")
    blks = list(sab.read_blocks(data))
    assert blks and blks[0][0][0] == "body"
