"""Minimaler glTF-2.0-Binärschreiber (GLB): ein Knoten pro Bauteil.

Koordinaten: glTF ist Y-oben und in Metern. cadwork ist Z-oben. Umrechnung
``(x, y, z)_cadwork -> (x, z, -y)_gltf``. Der Knotenname ist die GUID des Bauteils,
``extras`` enthält GUID und cadwork-ID.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass

import numpy as np


@dataclass
class Knoten:
    name: str
    v: np.ndarray      # (n, 3) Meter, cadwork-Achsen (Z oben)
    i: np.ndarray      # (m, 3) uint32
    extras: dict


def cadwork_zu_gltf(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)


def _pad(b: bytes, fill: bytes) -> bytes:
    return b + fill * ((4 - len(b) % 4) % 4)


def schreiben(knoten: list[Knoten], generator: str = "shb-konverter") -> bytes:
    buf = bytearray()
    views, accessors, meshes, nodes = [], [], [], []
    for k in knoten:
        pos = cadwork_zu_gltf(k.v).astype(np.float32)
        idx = np.asarray(k.i, dtype=np.uint32).reshape(-1)
        # Positionen
        off = len(buf)
        buf += pos.tobytes()
        views.append({"buffer": 0, "byteOffset": off, "byteLength": pos.nbytes, "target": 34962})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5126, "count": int(len(pos)),
                          "type": "VEC3", "min": pos.min(0).tolist(), "max": pos.max(0).tolist()})
        a_pos = len(accessors) - 1
        # Indizes
        off = len(buf)
        buf += idx.tobytes()
        views.append({"buffer": 0, "byteOffset": off, "byteLength": idx.nbytes, "target": 34963})
        accessors.append({"bufferView": len(views) - 1, "componentType": 5125, "count": int(len(idx)),
                          "type": "SCALAR"})
        a_idx = len(accessors) - 1
        meshes.append({"name": k.name, "primitives": [{"attributes": {"POSITION": a_pos}, "indices": a_idx}]})
        nodes.append({"name": k.name, "mesh": len(meshes) - 1, "extras": k.extras})
    gltf = {
        "asset": {"version": "2.0", "generator": generator},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(buf)}],
    }
    if not nodes:
        del gltf["meshes"], gltf["accessors"], gltf["bufferViews"], gltf["buffers"]
    js = _pad(json.dumps(gltf, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), b" ")
    bin_ = _pad(bytes(buf), b"\0")
    chunks = struct.pack("<I4s", len(js), b"JSON") + js
    if nodes:
        chunks += struct.pack("<I4s", len(bin_), b"BIN\0") + bin_
    return struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks


def lesen(data: bytes) -> tuple[dict, bytes]:
    """GLB zerlegen (für Tests): gibt JSON und Binärteil zurück."""
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError("Kein GLB 2.0")
    pos = 12
    js, bin_ = None, b""
    while pos < length:
        ln, typ = struct.unpack_from("<I4s", data, pos)
        pos += 8
        chunk = data[pos:pos + ln]
        pos += ln
        if typ == b"JSON":
            js = json.loads(chunk.decode("utf-8"))
        elif typ == b"BIN\0":
            bin_ = chunk
    return js, bin_
