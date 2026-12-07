"""Schichten und Bauschritte, gleiche Regeln und Konfiguration wie im Fabrication-Plugin.

Die Dateien ``config/layers.json`` und ``config/building_steps.json`` sind Kopien aus
``_schaerholzbau-fabrication/shb_fabrication/config``. In einer .3d-Datei ist der
Elementbau-Layer nicht ausgewertet; der Konverter nutzt deshalb nur den Rückfall über
den Elementnamen (ohne Gross-/Kleinschreibung).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CONFIG = Path(__file__).parent / "config"


@dataclass(frozen=True)
class Bauschritt:
    id: int
    name: str
    schichten: tuple[int, ...]

    def als_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "schichten": list(self.schichten)}


@dataclass
class SchichtConfig:
    namen: dict[int, frozenset[str]]
    bauschritte: tuple[Bauschritt, ...]

    def schicht(self, name: str | None) -> int | None:
        key = (name or "").strip().casefold()
        if not key:
            return None
        for schicht, namen in self.namen.items():
            if key in namen:
                return schicht
        return None


def laden(layers: Path | None = None, steps: Path | None = None) -> SchichtConfig:
    lr = json.loads((layers or CONFIG / "layers.json").read_text(encoding="utf-8"))
    sr = json.loads((steps or CONFIG / "building_steps.json").read_text(encoding="utf-8"))
    namen = {int(k): frozenset(n.strip().casefold() for n in v) for k, v in lr.get("names_by_layer", {}).items()}
    schritte = tuple(Bauschritt(int(s["id"]), s.get("name", ""), tuple(int(x) for x in s["layers"]))
                     for s in sr.get("steps", []))
    return SchichtConfig(namen, schritte)
