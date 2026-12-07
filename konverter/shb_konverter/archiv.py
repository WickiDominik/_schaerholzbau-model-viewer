"""Eine cadwork-.3d-Datei (ZIP) entpacken und die Projektdaten lesen."""

from __future__ import annotations

import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from .paket import Projekt

BENOETIGT = ("CONTENT_3D.BBK", "CONTENT_3D.SAB")


def entpacken(datei: Path, ziel: Path) -> Path:
    """Nur die benötigten Einträge entpacken (keine Pfade aus dem Archiv übernehmen)."""
    ziel.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(datei) as z:
        namen = {Path(n).name.upper(): n for n in z.namelist() if not n.endswith("/")}
        fehlt = [n for n in BENOETIGT if n not in namen]
        if fehlt:
            raise ValueError(f"{datei.name}: keine vollständige cadwork-3D-Datei, es fehlt {', '.join(fehlt)}")
        for n in (*BENOETIGT, "PROJEKT.XML", "PROJECT.XML"):
            if n in namen:
                (ziel / n).write_bytes(z.read(namen[n]))
    return ziel


def projekt(ordner: Path, datei: Path) -> Projekt:
    """Projektnummer und -name aus Projekt.xml, cadwork-Version aus Project.xml."""
    nummer = name = teil = version = None
    p = ordner / "PROJEKT.XML"
    if p.exists():
        r = ET.parse(p).getroot()
        nummer = (r.findtext("NUMBER") or "").strip() or None
        name = (r.findtext("NAME") or "").strip() or None
        teil = (r.findtext("PART") or "").strip() or None
    p = ordner / "PROJECT.XML"
    if p.exists():
        r = ET.parse(p).getroot()
        version = r.get("version-string") or r.get("version")
        nummer = nummer or (r.findtext("Number") or "").strip() or None
        name = name or (r.findtext("Name") or "").strip() or None
    return Projekt(nummer=nummer or datei.stem, name=name, teil=teil, datei=datei.name, cadwork=version)
