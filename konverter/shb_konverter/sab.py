"""Leser für ACIS-Binärdateien (SAB), wie sie cadwork V33 als CONTENT_3D.SAB speichert.

Die Datei enthält einen Block pro Körper (Bauteil). Ein Block ist eine Liste von
Datensätzen ``(typname, felder)``. Typnamen sind im SAB über eine Namenstabelle
komprimiert (``name%<index>``), ``_namen`` löst sie wieder auf.
"""

from __future__ import annotations

import struct
from collections.abc import Iterator

Token = tuple[str, object]
Record = tuple[str, list[Token]]
Block = list[Record]

END = b"End-of-ACIS-data"


def tokenize(data: bytes, pos: int = 0) -> tuple[list[Token], int]:
    """Liest Tokens ab ``pos`` bis ``End-of-ACIS-data``. Gibt Tokens und Endposition zurück."""
    toks: list[Token] = []
    n = len(data)
    unpack = struct.unpack_from
    while pos < n:
        t = data[pos]
        pos += 1
        if t == 0x02:
            toks.append(("c", unpack("<b", data, pos)[0])); pos += 1
        elif t == 0x03:
            toks.append(("s", unpack("<h", data, pos)[0])); pos += 2
        elif t == 0x04:
            toks.append(("i", unpack("<i", data, pos)[0])); pos += 4
        elif t == 0x05:
            toks.append(("f", unpack("<f", data, pos)[0])); pos += 4
        elif t == 0x06:
            toks.append(("d", unpack("<d", data, pos)[0])); pos += 8
        elif t in (0x07, 0x0D, 0x0E, 0x12):
            ln = data[pos]; pos += 1
            kind = {0x0D: "id", 0x0E: "sub"}.get(t, "str")
            toks.append((kind, data[pos:pos + ln])); pos += ln
        elif t == 0x08:
            ln = unpack("<H", data, pos)[0]; pos += 2
            toks.append(("str", data[pos:pos + ln])); pos += ln
        elif t == 0x09:
            ln = unpack("<I", data, pos)[0]; pos += 4
            toks.append(("str", data[pos:pos + ln])); pos += ln
        elif t == 0x0A:
            toks.append(("b", True))
        elif t == 0x0B:
            toks.append(("b", False))
        elif t == 0x0C:
            toks.append(("p", unpack("<i", data, pos)[0])); pos += 4
        elif t == 0x0F:
            toks.append(("{", None))
        elif t == 0x10:
            toks.append(("}", None))
        elif t == 0x11:
            toks.append(("#", None))
        elif t == 0x13:
            toks.append(("pos", unpack("<3d", data, pos))); pos += 24
        elif t == 0x14:
            toks.append(("vec", unpack("<3d", data, pos))); pos += 24
        elif t == 0x15:
            toks.append(("e", unpack("<i", data, pos)[0])); pos += 4
        elif t == 0x16:
            toks.append(("v2", unpack("<2d", data, pos))); pos += 16
        elif t in (0x17, 0x18):
            toks.append(("q", unpack("<q", data, pos)[0])); pos += 8
        else:
            raise ValueError(f"Unbekanntes SAB-Tag 0x{t:x} an Position {pos - 1}")
        kind, val = toks[-1]
        if kind in ("str", "id") and val == END:
            return toks, pos
    return toks, pos


def _namen():
    names: dict[int, str] = {}

    def nm(raw: bytes) -> str:
        s, _, rest = raw.partition(b"%")
        if rest:
            idx = int.from_bytes(rest[:4], "little")
            if s:
                names[idx] = s.decode("latin-1")
            return names.get(idx, "?")
        return raw.decode("latin-1")

    return nm


def blocks(toks: list[Token]) -> list[Block]:
    """Zerlegt den Tokenstrom in Körperblöcke. Zeiger (``p``) sind Indizes innerhalb des Blocks."""
    nm = _namen()
    i = 0
    while i < len(toks) and toks[i][0] not in ("id", "sub"):
        i += 1
    blks: list[Block] = [[]]
    typ: list[str] = []
    cur: list[Token] | None = None
    pre: list[Token] = []
    for t in toks[i:]:
        if cur is None:
            if t[0] in ("id", "sub"):
                if pre:
                    blks.append([])
                    pre = []
                typ.append(nm(t[1]))  # type: ignore[arg-type]
                if t[0] == "id":
                    cur = []
            else:
                pre.append(t)
            continue
        if t[0] == "#":
            blks[-1].append(("-".join(typ), cur))
            cur = None
            typ = []
            continue
        cur.append(t)
    return [b for b in blks if b]


MAGIC = b"ACIS BinaryFile"


def read_blocks(data: bytes) -> Iterator[Block]:
    """SAB-Datei lesen. Kopf: Kennung + 4 Ganzzahlen (Version, Anzahl Datensätze, Körper, Flags)."""
    pos = len(MAGIC) + 16 if data.startswith(MAGIC) else 0
    toks, _ = tokenize(data, pos)
    yield from blocks(toks)
