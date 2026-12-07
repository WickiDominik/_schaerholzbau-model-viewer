import struct

import numpy as np

from shb_konverter import glb


def test_schreiben_und_lesen():
    v = np.array([[0, 0, 0], [1, 0, 0], [0, 2, 0], [0, 0, 3]], dtype=float)
    i = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.uint32)
    data = glb.schreiben([glb.Knoten("abc", v, i, {"guid": "abc", "id": 7})])
    assert data[:4] == b"glTF"
    assert struct.unpack_from("<I", data, 8)[0] == len(data)
    js, binteil = glb.lesen(data)
    assert js["nodes"][0]["name"] == "abc"
    assert js["nodes"][0]["extras"] == {"guid": "abc", "id": 7}
    acc = js["accessors"][0]
    assert acc["count"] == 4
    pos = np.frombuffer(binteil, dtype=np.float32, count=12).reshape(-1, 3)
    # cadwork Z oben -> glTF Y oben: (x, y, z) -> (x, z, -y)
    assert pos[2].tolist() == [0, 0, -2]
    assert pos[3].tolist() == [0, 3, 0]
    assert len(data) % 4 == 0


def test_leeres_glb():
    js, _ = glb.lesen(glb.schreiben([]))
    assert js["nodes"] == []
