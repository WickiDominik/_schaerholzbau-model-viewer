"""Demo-Projekt ohne Kundendaten: zwei Rahmenwände und eine Decke als Exportpakete.

    python -m shb_konverter.demo app/daten

Dient als Beispiel für das Paketformat, für die App ohne Laufwerk und für Tests.
"""

from __future__ import annotations

import datetime as dt
import sys
import uuid
from pathlib import Path

import numpy as np

from . import index, paket, schichten
from .datenbank import Bemassung, Datenbank, Element
from .mesh import Netz

WICHTE_HOLZ = 5.0     # kN/m³
WICHTE_PLATTE = 6.0


def _quader(lo, hi) -> Netz:
    lo, hi = np.array(lo, float) / 1000, np.array(hi, float) / 1000
    v = np.array([[x, y, z] for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])])
    f = [[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4],
         [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]]
    return Netz(v, np.array(f, dtype=np.uint32))


class _Bau:
    def __init__(self, projekt_seed: str):
        self.elemente: list[Element] = []
        self.netze: dict[int, Netz] = {}
        self.dims: list[Bemassung] = []
        self._id = 1000
        self._seed = projekt_seed

    def _guid(self, k: int) -> str:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{self._seed}/{k}"))

    def teil(self, name, gruppe, untergruppe, lo, hi, material="C24", wichte=WICHTE_HOLZ, farbe=10,
             lokal=None) -> Element:
        self._id += 1
        d = sorted(abs(h - l) for l, h in zip(lo, hi))
        vol = float(np.prod([abs(h - l) for l, h in zip(lo, hi)]))
        lx, ly, lz = lokal or (None, None, None)
        e = Element(id=self._id, guid=self._guid(self._id), internal_type=0, element_type=1, name=name,
                    gruppe=gruppe, untergruppe=untergruppe, kommentar=None, material=material, wichte=wichte,
                    breite=d[0], hoehe=d[1], laenge=d[2], volumen_mm3=vol, farbe=farbe, edv_code=None,
                    benutzer=[None] * 10, lokal_x=lx, lokal_y=ly, lokal_z=lz)
        self.elemente.append(e)
        self.netze[e.id] = _quader(lo, hi)
        return e

    def mass(self, gruppe, schritt, punkte, x, normal, abstand):
        self._id += 1
        self.dims.append(Bemassung(id=self._id, guid=self._guid(self._id), name="SHB_3D_MASS", gruppe=gruppe,
                                   untergruppe=str(schritt), x_richtung=x, y_richtung=(0, 0, 1), normal=normal,
                                   abstand=abstand, dezimalen=0, punkte=punkte, texte=[None] * len(punkte)))


def wand(b: _Bau, gruppe: str, geschoss: str, x0: float, laenge: float, hoehe: float = 2600, y0: float = 0,
         z0: float = 0):
    """Rahmenwand in der XZ-Ebene. Referenzseite = Seite -Y (Beplankung + Montagebrett)."""
    t = 160.0
    sys_ = ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))
    b.teil("Wandhülle", gruppe, geschoss, (x0, y0 - 15 - 27, z0), (x0 + laenge, y0 + t, z0 + hoehe),
           material=None, wichte=None, farbe=1, lokal=sys_)
    b.teil("SCHWELLE", gruppe, geschoss, (x0, y0, z0), (x0 + laenge, y0 + t, z0 + 60))
    b.teil("RÄHM", gruppe, geschoss, (x0, y0, z0 + hoehe - 60), (x0 + laenge, y0 + t, z0 + hoehe))
    xs = [x0] + [x0 + k * 625 - 30 for k in range(1, int(laenge // 625) + 1) if x0 + k * 625 + 30 < x0 + laenge - 60]
    xs.append(x0 + laenge - 60)
    for x in xs:
        b.teil("STÄNDER", gruppe, geschoss, (x, y0, z0 + 60), (x + 60, y0 + t, z0 + hoehe - 60))
    for a, c in zip(xs, xs[1:]):
        b.teil("DÄMMUNG", gruppe, geschoss, (a + 60, y0, z0 + 60), (c, y0 + t, z0 + hoehe - 60),
               material="Mineralwolle", wichte=0.3, farbe=3)
    # Beplankung (Schicht 1) in Platten zu 1250 mm
    x = x0
    platten = []
    while x < x0 + laenge - 1:
        x2 = min(x + 1250, x0 + laenge)
        b.teil("BEPLANKUNG", gruppe, geschoss, (x, y0 - 15, z0), (x2, y0, z0 + hoehe), material="OSB 15",
               wichte=WICHTE_PLATTE, farbe=9)
        platten.append((x, x2))
        x = x2
    # Montagebrett (Schicht 2), waagrecht
    for z in (z0 + 400, z0 + hoehe / 2, z0 + hoehe - 400):
        b.teil("MONTAGEBRETT", gruppe, geschoss, (x0, y0 - 15 - 27, z - 60), (x0 + laenge, y0 - 15, z + 60),
               material="Latte 27/120", farbe=6)
    # Bemassungen je Bauschritt (Punkte auf der Referenzseite, Masslinie oberhalb der Wand)
    off = (0.0, 0.0, 300.0)
    b.mass(gruppe, 0, [(x, y0, z0 + hoehe) for x in xs] + [(x0 + laenge, y0, z0 + hoehe)], (1, 0, 0), (0, -1, 0), off)
    b.mass(gruppe, 1, [(x0, y0 - 15, z0 + hoehe)] + [(p[1], y0 - 15, z0 + hoehe) for p in platten], (1, 0, 0),
           (0, -1, 0), (0.0, 0.0, 450.0))
    b.mass(gruppe, 2, [(x0, y0 - 42, z0 + z) for z in (0, 400, hoehe / 2, hoehe - 400, hoehe)], (0, 0, 1),
           (0, -1, 0), (-300.0, 0.0, 0.0))


def decke(b: _Bau, gruppe: str, geschoss: str, x0, y0, z0, lx, ly):
    sys_ = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    b.teil("Deckenhülle", gruppe, geschoss, (x0, y0, z0), (x0 + lx, y0 + ly, z0 + 240 + 22), material=None,
           wichte=None, farbe=1, lokal=sys_)
    y = y0
    while y + 100 <= y0 + ly:
        b.teil("BALKEN", gruppe, geschoss, (x0, y, z0), (x0 + lx, y + 100, z0 + 240))
        y += 625
    b.teil("BEPLANKUNG", gruppe, geschoss, (x0, y0, z0 + 240), (x0 + lx, y0 + ly, z0 + 262), material="OSB 22",
           wichte=WICHTE_PLATTE, farbe=9)


def bauen() -> tuple[list[paket.Paket], paket.Projekt]:
    b = _Bau("shb-demo")
    wand(b, "AW_EG_01", "EG", 0, 4500)
    wand(b, "AW_EG_02", "EG", 4600, 3100)
    decke(b, "DE_EG_03", "EG", 0, -160, 2600, 7700, 3000)
    wand(b, "AW_OG_04", "OG", 0, 4500, z0=2862)
    db = Datenbank(b.elemente, {}, {}, b.dims)
    projekt = paket.Projekt(nummer="00.0000", name="Demo Rahmenbau", datei="demo", cadwork=None)
    zeit = dt.datetime(2026, 12, 7, 10, 0, tzinfo=dt.timezone(dt.timedelta(hours=1)))
    return paket.bauen(db, b.netze, projekt, schichten.laden(), zeit=zeit), projekt


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    ablage = Path(argv[0] if argv else "app/daten")
    pakete, projekt = bauen()
    for p in pakete:
        p.manifest["quelle"] = {"art": "demo", "datei": None, "cadwork": None}
    paket.schreiben(pakete, ablage, projekt)
    index.ablage_index(ablage)
    print(f"Demo-Projekt nach {ablage} geschrieben ({len(pakete)} Baugruppen)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
