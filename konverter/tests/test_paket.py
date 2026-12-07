import json

from shb_konverter import demo, glb, index, paket


def _pakete():
    pakete, projekt = demo.bauen()
    return {p.baugruppe: p for p in pakete}, projekt


def test_manifest_grundfelder():
    pk, _ = _pakete()
    assert set(pk) == {"AW_EG_01", "AW_EG_02", "DE_EG_03", "AW_OG_04"}
    m = pk["AW_EG_01"].manifest
    assert m["schema"] == "shb-fabrication/1"
    assert m["projekt"] == "00.0000"
    assert m["bauuntergruppe"] == m["geschoss"] == "EG"
    assert m["reihenfolge"] == 1
    assert m["huelle"] == "wall"
    assert pk["DE_EG_03"].manifest["huelle"] == "floor"
    assert m["lokales_system"]["zl"] == [0.0, 1.0, 0.0]
    assert [s["name"] for s in m["bauschritte"]] == ["Rahmen", "Beplankung", "Montagebrett"]
    json.dumps(m)  # serialisierbar


def test_schichten_und_nicht_zugeordnet():
    pk, _ = _pakete()
    m = pk["AW_EG_01"].manifest
    by_name = {}
    for e in m["elemente"]:
        by_name.setdefault(e["name"], set()).add((e["art"], e["schicht"]))
    assert by_name["STÄNDER"] == {("bauteil", 0)}
    assert by_name["BEPLANKUNG"] == {("bauteil", 1)}
    assert by_name["MONTAGEBRETT"] == {("bauteil", 2)}
    assert by_name["Wandhülle"] == {("huelle", None)}
    daemmung = [e["guid"] for e in m["elemente"] if e["name"] == "DÄMMUNG"]
    assert daemmung and set(daemmung) <= set(m["nicht_zugeordnet"])


def test_bemassungen_je_bauschritt():
    pk, _ = _pakete()
    dims = pk["AW_EG_01"].manifest["bemassungen"]
    assert sorted(d["bauschritt"] for d in dims) == [0, 1, 2]
    d0 = next(d for d in dims if d["bauschritt"] == 0)
    assert d0["herkunft"] == "auto"
    assert abs(sum(d0["segmente_mm"]) - 4500) < 1e-6
    assert len(d0["segmente_mm"]) == len(d0["punkte_mm"]) - 1


def test_glb_knoten_passen_zum_manifest():
    pk, _ = _pakete()
    p = pk["AW_EG_02"]
    js, _ = glb.lesen(p.glb)
    assert [n["name"] for n in js["nodes"]] == [e["knoten"] for e in p.manifest["elemente"]]


def test_gemeinsamer_ursprung():
    pk, _ = _pakete()
    assert len({tuple(p.manifest["ursprung_mm"]) for p in pk.values()}) == 1


def test_reihenfolge_und_ordnername():
    assert paket.reihenfolge("AW_2.OG_03") == 3
    assert paket.reihenfolge("Carport_04_06") == 6
    assert paket.reihenfolge("Wand") is None
    assert paket.ordnername("(ohne Gruppe)") == "ohne_Gruppe"
    assert paket.ordnername("AW 2.OG/03") == "AW_2.OG_03"


def test_schreiben_und_index(tmp_path):
    pakete, projekt = demo.bauen()
    paket.schreiben(pakete, tmp_path, projekt)
    out = index.ablage_index(tmp_path)
    assert out["projekte"][0]["projekt"] == "00.0000"
    pj = json.loads((tmp_path / "00.0000" / "projekt.json").read_text(encoding="utf-8"))
    assert [b["baugruppe"] for b in pj["baugruppen"]] == ["AW_EG_01", "AW_EG_02", "DE_EG_03", "AW_OG_04"]
    assert all((tmp_path / "00.0000" / b["pfad"] / "model.glb").exists() for b in pj["baugruppen"])
