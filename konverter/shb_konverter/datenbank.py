"""Attribute und 3D-Bemassungen aus der cadwork-Datenbank lesen.

``CONTENT_3D.FDB`` ist eine Firebird-2.5-Datenbank (ODS 11), die Firebird 3 nicht
direkt öffnet. Die Datei ``CONTENT_3D.BBK`` ist ein gbak-Backup derselben Daten und
lässt sich mit Firebird 3 ``gbak -c`` wiederherstellen. Danach wird die Datenbank
eingebettet (ohne Firebird-Server) gelesen.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

INTERNAL_SZENE = 1056
INTERNAL_CONTAINER = 33
ELEMENT_BEMASSUNG = 600


@dataclass
class Element:
    id: int
    guid: str | None
    internal_type: int
    element_type: int
    name: str | None
    gruppe: str | None
    untergruppe: str | None
    kommentar: str | None
    material: str | None
    wichte: float | None          # kN/m³ aus CW_MATERIALS.WEIGHT_VALUE
    breite: float | None          # mm
    hoehe: float | None
    laenge: float | None
    volumen_mm3: float | None
    farbe: int | None
    edv_code: str | None
    benutzer: list[str | None] = field(default_factory=list)
    lokal_x: tuple | None = None
    lokal_y: tuple | None = None
    lokal_z: tuple | None = None


@dataclass
class Bemassung:
    id: int
    guid: str | None
    name: str | None
    gruppe: str | None
    untergruppe: str | None
    x_richtung: tuple
    y_richtung: tuple
    normal: tuple
    abstand: tuple               # mm, Messpunkt -> Masslinie
    dezimalen: int
    punkte: list[tuple]          # mm, global
    texte: list[str | None]


@dataclass
class Datenbank:
    elemente: list[Element]
    benutzer_titel: dict[int, str]       # 1..10 -> Titel
    container_von: dict[int, int]        # Kind-ID -> Container-ID
    bemassungen: list[Bemassung]


def gbak_pfad() -> str:
    for kandidat in (os.environ.get("SHB_GBAK"), shutil.which("gbak"), "/usr/bin/gbak",
                     "/opt/firebird/bin/gbak"):
        if kandidat and Path(kandidat).exists():
            return kandidat
    raise RuntimeError("gbak (Firebird 3) nicht gefunden. Installieren: apt install firebird3.0-utils "
                       "firebird3.0-server-core, oder SHB_GBAK setzen.")


def wiederherstellen(bbk: Path, ziel: Path) -> Path:
    """CONTENT_3D.BBK mit gbak in eine Firebird-3-Datenbank wiederherstellen."""
    # Firebird liest FIREBIRD_LOCK einmal pro Prozess: ein fester Ordner für alle Konvertierungen
    lock = Path(os.environ.setdefault("FIREBIRD_LOCK", str(Path(tempfile.gettempdir()) / "shb-konverter-fb-lock")))
    lock.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    if ziel.exists():
        ziel.unlink()
    r = subprocess.run([gbak_pfad(), "-c", "-user", "SYSDBA", str(bbk), str(ziel)],
                       capture_output=True, text=True, env=env)
    if r.returncode != 0 or not ziel.exists():
        raise RuntimeError(f"gbak-Wiederherstellung fehlgeschlagen: {r.stderr.strip() or r.stdout.strip()}")
    return ziel


def _t(x):
    if x is None:
        return None
    x = str(x).strip()
    return x or None


def _guid(x) -> str | None:
    """IFC_GUID steht als 16 Bytes (CHAR(16) OCTETS) in CW_MODELS. Als UUID mit Bindestrichen ausgeben."""
    if isinstance(x, (bytes, bytearray)):
        x = bytes(x).hex() if any(x) else None
    x = _t(x)
    if not x:
        return None
    x = x.replace("-", "").replace("{", "").replace("}", "").lower()
    if len(x) == 32:
        return f"{x[:8]}-{x[8:12]}-{x[12:16]}-{x[16:20]}-{x[20:]}"
    return x


_USER = ",".join(f"trim(u{k}.name_al)" for k in range(1, 11))
_USER_JOIN = " ".join(f"left join cw_attributes u{k} on u{k}.id=m.usertext_{k}_id" for k in range(1, 11))

SQL_ELEMENTE = f"""
select m.id, m.ifc_guid, m.internal_type, m.element_type,
  trim(n.name_al), trim(g.name_al), trim(s.name_al), trim(co.name_al), trim(mt.name_al), mt.weight_value,
  m.real_width, m.real_height, m.real_length, m.volume, m.color, trim(e.name_al),
  m.local_x_axis_x, m.local_x_axis_y, m.local_x_axis_z,
  m.local_y_axis_x, m.local_y_axis_y, m.local_y_axis_z,
  m.local_z_axis_x, m.local_z_axis_y, m.local_z_axis_z,
  {_USER}
from cw_models m
 left join cw_attributes n on n.id=m.name_id
 left join cw_attributes g on g.id=m.group_id
 left join cw_attributes s on s.id=m.subgroup_id
 left join cw_attributes co on co.id=m.comment_id
 left join cw_attributes e on e.id=m.edvcode_id
 left join cw_materials mt on mt.id=m.material_id
 {_USER_JOIN}
"""


def _vec(a, b, c):
    return None if a is None else (float(a), float(b), float(c))


def lesen(fdb: Path) -> Datenbank:
    from firebird.driver import connect

    con = connect(str(fdb), user="SYSDBA", charset="UTF8")
    try:
        cur = con.cursor()
        cur.execute(SQL_ELEMENTE)
        elemente = []
        for r in cur.fetchall():
            elemente.append(Element(
                id=int(r[0]) & 0xFFFFFFFF, guid=_guid(r[1]), internal_type=r[2] or 0, element_type=r[3] or 0,
                name=_t(r[4]), gruppe=_t(r[5]), untergruppe=_t(r[6]), kommentar=_t(r[7]), material=_t(r[8]),
                wichte=r[9], breite=r[10], hoehe=r[11], laenge=r[12], volumen_mm3=r[13], farbe=r[14],
                edv_code=_t(r[15]), lokal_x=_vec(*r[16:19]), lokal_y=_vec(*r[19:22]), lokal_z=_vec(*r[22:25]),
                benutzer=[_t(x) for x in r[25:35]],
            ))

        cur.execute("""select t.enum_value, trim(a.name_al) from cw_attribute_types t
                       join cw_attributes a on a.id=t.user_title_id where t.enum_value between 10001 and 10010""")
        titel = {int(k) - 10000: v for k, v in cur.fetchall() if v}

        cur.execute("""select cc.child_id, cc.parent_id from cw3d_container_childs cc
                       join cw_models p on p.id=cc.parent_id where p.internal_type=?""", (INTERNAL_CONTAINER,))
        container = {int(c) & 0xFFFFFFFF: int(p) & 0xFFFFFFFF for c, p in cur.fetchall()}

        nach_id = {e.id: e for e in elemente}
        cur.execute("""select model_id, origin_x, origin_y, origin_z, distance_x, distance_y, distance_z,
                       x_direction_x, x_direction_y, x_direction_z, y_direction_x, y_direction_y, y_direction_z,
                       normal_x, normal_y, normal_z, number_of_decimals from cw3d_ele_dimension""")
        dims = []
        for r in cur.fetchall():
            mid = int(r[0]) & 0xFFFFFFFF
            seg = con.cursor()
            seg.execute("""select start_pos_x, start_pos_y, start_pos_z, customized_text, use_customized_text
                           from cw3d_dimension_segment where model_id=? order by id""", (r[0],))
            segs = seg.fetchall()
            if len(segs) < 2:
                continue
            e = nach_id.get(mid)
            dims.append(Bemassung(
                id=mid, guid=e.guid if e else None, name=e.name if e else None, gruppe=e.gruppe if e else None,
                untergruppe=e.untergruppe if e else None,
                x_richtung=tuple(map(float, r[7:10])), y_richtung=tuple(map(float, r[10:13])),
                normal=tuple(float(x or 0) for x in r[13:16]), abstand=tuple(map(float, r[4:7])),
                dezimalen=int(r[16] or 0),
                punkte=[tuple(map(float, s[:3])) for s in segs],
                texte=[_t(s[3]) if s[4] else None for s in segs],
            ))
        return Datenbank(elemente, titel, container, dims)
    finally:
        con.close()
