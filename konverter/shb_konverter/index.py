"""Inhaltsverzeichnisse für die Ablage schreiben.

Ein reiner Webserver (IIS, NAS) liefert keine Ordnerliste, die die App lesen kann.
Darum liegen neben den Paketen zwei kleine Indexdateien:

- ``<ablage>/projekte.json``: alle Projekte
- ``<ablage>/<projekt>/projekt.json``: alle Baugruppen eines Projekts (für die Montage)

Sie werden aus den vorhandenen ``manifest.json`` erzeugt, egal ob vom Plugin oder vom
Konverter geschrieben.
"""

from __future__ import annotations

import json
from pathlib import Path


def _lesen(p: Path) -> dict | None:
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return m if isinstance(m, dict) and str(m.get("schema", "")).startswith("shb-fabrication/") else None


def _sortkey(b: dict):
    return (b.get("reihenfolge") is None, b.get("reihenfolge") or 0, b.get("baugruppe") or "")


def projekt_index(ordner: Path) -> dict | None:
    baugruppen = []
    name = None
    nummer = ordner.name
    for mf in sorted(ordner.glob("*/manifest.json")):
        m = _lesen(mf)
        if not m:
            continue
        nummer = m.get("projekt") or nummer
        name = name or m.get("projekt_name")
        teile = [e for e in m.get("elemente", []) if e.get("art", "bauteil") == "bauteil"]
        baugruppen.append({
            "baugruppe": m.get("baugruppe") or mf.parent.name,
            "pfad": mf.parent.name,
            "geschoss": m.get("geschoss") or m.get("bauuntergruppe"),
            "reihenfolge": m.get("reihenfolge"),
            "huelle": m.get("huelle"),
            "bauteile": len(teile),
            "bemassungen": len(m.get("bemassungen") or []),
            "gewicht_kg": m.get("gewicht_kg"),
            "exportiert": m.get("exportiert"),
        })
    if not baugruppen:
        return None
    baugruppen.sort(key=_sortkey)
    idx = {"schema": "shb-projekt/1", "projekt": nummer, "projekt_name": name, "baugruppen": baugruppen}
    (ordner / "projekt.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    return idx


def ablage_index(ablage: Path) -> dict:
    ablage = Path(ablage)
    projekte = []
    for ordner in sorted(p for p in ablage.iterdir() if p.is_dir()):
        idx = projekt_index(ordner)
        if not idx:
            continue
        zeiten = [b["exportiert"] for b in idx["baugruppen"] if b.get("exportiert")]
        projekte.append({"projekt": idx["projekt"], "projekt_name": idx["projekt_name"], "pfad": ordner.name,
                         "baugruppen": len(idx["baugruppen"]), "aktualisiert": max(zeiten) if zeiten else None})
    out = {"schema": "shb-ablage/1", "projekte": projekte}
    (ablage / "projekte.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
