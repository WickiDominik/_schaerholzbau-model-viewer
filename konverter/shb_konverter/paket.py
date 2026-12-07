"""Exportpakete im Format ``shb-fabrication/1`` bauen (reines Python, ohne Firebird).

Ein Paket pro Baugruppe (= cadwork-Gruppe): ``manifest.json`` + ``model.glb``.
Format: siehe ``docs/paketformat.md``.
"""

from __future__ import annotations

import collections
import datetime as dt
import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import __version__, glb
from .datenbank import ELEMENT_BEMASSUNG, INTERNAL_CONTAINER, INTERNAL_SZENE, Bemassung, Datenbank, Element
from .mesh import Netz
from .schichten import SchichtConfig

SCHEMA = "shb-fabrication/1"
OHNE_GRUPPE = "(ohne Gruppe)"
ERDBESCHLEUNIGUNG = 9.81


@dataclass
class Projekt:
    nummer: str
    name: str | None = None
    teil: str | None = None
    datei: str | None = None
    cadwork: str | None = None


@dataclass
class Paket:
    baugruppe: str
    ordner: str
    manifest: dict
    glb: bytes


def ordnername(text: str) -> str:
    """Sicherer Ordnername (Windows-Laufwerk + URL): Buchstaben, Ziffern, . _ - bleiben."""
    s = re.sub(r"[^\w.\-]+", "_", text.strip(), flags=re.UNICODE).strip("._")
    return s or "_"


def reihenfolge(baugruppe: str) -> int | None:
    """Montagereihenfolge aus der letzten Zahl im Baugruppennamen, z.B. ``AW_2.OG_03`` -> 3."""
    m = re.search(r"(\d+)\D*$", baugruppe or "")
    return int(m.group(1)) if m else None


def gewicht_kg(e: Element) -> float | None:
    if not e.volumen_mm3 or not e.wichte:
        return None
    return round(e.volumen_mm3 / 1e9 * e.wichte * 1000 / ERDBESCHLEUNIGUNG, 1)


def ist_huelle(e: Element) -> bool:
    return "hülle" in (e.name or "").casefold() or "huelle" in (e.name or "").casefold()


def _huellen_art(e: Element) -> str:
    """wall | floor | roof aus dem Hüllennamen (Wand-/Decken-/Dachhülle), sonst aus dem Gruppenkürzel."""
    name = (e.name or "").casefold()
    for wort, art in (("dach", "roof"), ("decke", "floor"), ("boden", "floor"), ("wand", "wall")):
        if wort in name:
            return art
    n = (e.gruppe or e.untergruppe or "").upper()
    if n.startswith("DA"):
        return "roof"
    if n.startswith(("DE", "BO")):
        return "floor"
    return "wall"


def _r(x, n=1):
    return None if x is None else round(float(x), n)


def _attribute(e: Element, titel: dict[int, str]) -> dict:
    a: dict[str, object] = {}

    def put(k, v):
        if v not in (None, "", 0):
            a[k] = v

    put("Name", e.name)
    put("Gruppe", e.gruppe)
    put("Untergruppe", e.untergruppe)
    put("Material", e.material)
    put("Kommentar", e.kommentar)
    put("EDV-Code", e.edv_code)
    for k, v in enumerate(e.benutzer, start=1):
        put(titel.get(k, f"Benutzer {k}"), v)
    return a


def _bemassung(d: Bemassung, schritt_ids: set[int]) -> dict:
    X = np.array(d.x_richtung, dtype=float)
    if np.linalg.norm(X) > 0:
        X = X / np.linalg.norm(X)
    pts = sorted((np.array(p) for p in d.punkte), key=lambda p: float(p @ X))
    werte = [float((b - a) @ X) for a, b in zip(pts, pts[1:])]
    normal = np.array(d.normal)
    if np.linalg.norm(normal) < 1e-9:
        normal = np.cross(X, np.array(d.y_richtung))
    schritt = None
    if d.untergruppe and re.fullmatch(r"-?\d+", d.untergruppe.strip()):
        s = int(d.untergruppe.strip())
        schritt = s if not schritt_ids or s in schritt_ids else None
    return {
        "guid": d.guid,
        "id": d.id,
        "bauschritt": schritt,
        "herkunft": "auto" if (d.name or "").upper().startswith("SHB_") else "manuell",
        "punkte_mm": [[round(float(x), 2) for x in p] for p in pts],
        "xl": [round(float(x), 6) for x in X],
        "ebene_normal": [round(float(x), 6) for x in normal],
        "abstand_mm": [round(float(x), 2) for x in d.abstand],
        "segmente_mm": [round(w, d.dezimalen) for w in werte],
        "dezimalen": d.dezimalen,
        "total": False,
        "texte": d.texte if any(d.texte) else None,
    }


def bauen(db: Datenbank, netze: dict[int, Netz], projekt: Projekt, config: SchichtConfig,
          zeit: dt.datetime | None = None) -> list[Paket]:
    """Alle Pakete einer .3d-Datei bauen."""
    zeit = zeit or dt.datetime.now().astimezone()
    nach_id = {e.id: e for e in db.elemente}
    sichtbar = [e for e in db.elemente
                if e.internal_type != INTERNAL_SZENE and e.element_type != ELEMENT_BEMASSUNG and e.id in netze]

    # gemeinsamer Ursprung für alle Pakete einer Datei: Mitte unten der Gesamt-Bounding-Box (mm)
    if sichtbar:
        allv = np.concatenate([netze[e.id].v for e in sichtbar])
        lo, hi = allv.min(0), allv.max(0)
        ursprung = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    else:
        ursprung = np.zeros(3)
    ursprung = np.round(ursprung, 3)
    ursprung_mm = [round(float(x) * 1000, 1) for x in ursprung]

    gruppen: dict[str, list[Element]] = collections.defaultdict(list)
    for e in sichtbar:
        gruppe = e.gruppe
        if gruppe is None and e.id in db.container_von:  # Inhalt eines Containers: Gruppe vom Container
            c = nach_id.get(db.container_von[e.id])
            gruppe = c.gruppe if c else None
        gruppen[gruppe or OHNE_GRUPPE].append(e)

    dims_je_gruppe: dict[str, list[Bemassung]] = collections.defaultdict(list)
    for d in db.bemassungen:
        dims_je_gruppe[d.gruppe or OHNE_GRUPPE].append(d)

    schritt_ids = {s.id for s in config.bauschritte}
    pakete = []
    for name in sorted(gruppen, key=lambda s: (s == OHNE_GRUPPE, s)):
        teile = gruppen[name]
        huelle = next((e for e in teile if ist_huelle(e)), None)
        system = None
        if huelle and huelle.lokal_x and huelle.lokal_z:
            hv = netze[huelle.id].v
            system = {
                "origin": [round(float(x) * 1000, 1) for x in (hv.min(0) + hv.max(0)) / 2],
                "xl": [round(x, 6) for x in huelle.lokal_x],
                "yl": [round(x, 6) for x in (huelle.lokal_y or (0, 0, 1))],
                "zl": [round(x, 6) for x in huelle.lokal_z],
            }
        knoten: list[glb.Knoten] = []
        elemente = []
        nicht_zugeordnet = []
        for e in teile:
            guid = e.guid or f"cw-{e.id}"
            if e.internal_type == INTERNAL_CONTAINER:
                art = "container"
            elif e is huelle or ist_huelle(e):
                art = "huelle"
            else:
                art = "bauteil"
            schicht = config.schicht(e.name) if art == "bauteil" else None
            if art == "bauteil" and schicht is None:
                nicht_zugeordnet.append(guid)
            n = netze[e.id]
            knoten.append(glb.Knoten(guid, n.v - ursprung, n.i, {"guid": guid, "id": e.id}))
            c = db.container_von.get(e.id)
            elemente.append({
                "guid": guid,
                "id": e.id,
                "knoten": guid,
                "art": art,
                "schicht": schicht,
                "name": e.name,
                "material": e.material,
                "masse_mm": [_r(e.breite), _r(e.hoehe), _r(e.laenge)],
                "volumen_m3": _r((e.volumen_mm3 or 0) / 1e9, 4),
                "gewicht_kg": gewicht_kg(e),
                "farbe": e.farbe,
                "container": (nach_id[c].guid or f"cw-{c}") if c in nach_id else None,
                "geometrie": n.geometrie,
                "attribute": _attribute(e, db.benutzer_titel),
            })
        untergruppen = collections.Counter(e.untergruppe for e in teile if e.untergruppe)
        bauuntergruppe = untergruppen.most_common(1)[0][0] if untergruppen else None
        manifest = {
            "schema": SCHEMA,
            "projekt": projekt.nummer,
            "projekt_name": projekt.name,
            "baugruppe": name,
            "bauuntergruppe": bauuntergruppe,
            "geschoss": bauuntergruppe,
            "reihenfolge": reihenfolge(name) if name != OHNE_GRUPPE else None,
            "huelle": _huellen_art(huelle) if huelle else None,
            "lokales_system": system,
            "ursprung_mm": ursprung_mm,
            "bauschritte": [s.als_dict() for s in config.bauschritte],
            "elemente": elemente,
            "bemassungen": [_bemassung(d, schritt_ids) for d in dims_je_gruppe.get(name, [])],
            "nicht_zugeordnet": nicht_zugeordnet,
            "gewicht_kg": round(sum(x["gewicht_kg"] or 0 for x in elemente if x["art"] != "huelle"), 1),
            "exportiert": zeit.isoformat(timespec="seconds"),
            "quelle": {"art": "konverter", "datei": projekt.datei, "cadwork": projekt.cadwork},
            "konverter_version": __version__,
        }
        pakete.append(Paket(name, ordnername(name), manifest,
                            glb.schreiben(knoten, generator=f"shb-konverter {__version__}")))
    return pakete


def schreiben(pakete: list[Paket], ablage: Path, projekt: Projekt) -> list[Path]:
    """Pakete nach ``<ablage>/<projekt>/<baugruppe>/`` schreiben."""
    basis = Path(ablage) / ordnername(projekt.nummer)
    pfade = []
    for p in pakete:
        ziel = basis / p.ordner
        ziel.mkdir(parents=True, exist_ok=True)
        (ziel / "model.glb").write_bytes(p.glb)
        (ziel / "manifest.json").write_text(json.dumps(p.manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        pfade.append(ziel)
    return pfade
