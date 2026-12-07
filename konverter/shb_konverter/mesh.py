"""ACIS-Körper triangulieren.

Unterstützt: Ebenen- und Zylinder-/Kegelflächen, Kanten als Geraden und Ellipsen.
Freiformflächen (Splines) und andere Flächentypen fehlen. Ein Körper, bei dem
Flächen fehlen, wird als ``teilweise`` markiert; ein Körper ganz ohne lesbare
Fläche wird als Quader aus seiner Bounding-Box gezeigt (``ersatz``).

Ausgabe in Metern, globale cadwork-Koordinaten (Z oben).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import mapbox_earcut as earcut
import numpy as np

from .sab import Block

ELLIPSE_SEGMENTE = 24


@dataclass
class Netz:
    v: np.ndarray            # (n, 3) float64, Meter
    i: np.ndarray            # (m, 3) uint32
    geometrie: str = "ok"    # ok | teilweise | ersatz


def _felder(rec):
    return rec[1][4:]  # Kopf (Attribut-Zeiger usw.) überspringen


def _ptr(f, i) -> int:
    return f[i][1]


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-15 else v


def _modell_id(blk: Block) -> int | None:
    for t, f in blk:
        if t == "cwkdbid-cwkbase-attrib":
            ints = [x[1] for x in f if x[0] == "i"]
            if len(ints) >= 2:
                return ints[-2] & 0xFFFFFFFF
    return None


def _quader(pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lo, hi = pts.min(0), pts.max(0)
    v = np.array([[x, y, z] for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])])
    f = [[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4],
         [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]]
    return v, np.array(f, dtype=np.uint32)


def koerper(blk: Block, stats: dict | None = None) -> tuple[int | None, Netz | None]:
    """Trianguliert einen Körperblock. Gibt (CW_MODELS.ID, Netz) zurück."""
    stats = stats if stats is not None else {}
    mid = _modell_id(blk)
    if not blk:
        return mid, None
    bf = _felder(blk[0])
    tr = _ptr(bf, 3) if len(bf) > 3 and bf[3][0] == "p" else -1
    R = np.eye(3); T = np.zeros(3); S = 1.0
    if tr >= 0:
        tf = blk[tr][1]
        vecs = [np.array(x[1]) for x in tf if x[0] == "vec"]
        if len(vecs) >= 4:
            R = np.array(vecs[:3]); T = vecs[3]
        ds = [x[1] for x in tf if x[0] == "d"]
        if ds:
            S = ds[0]

    def vpos(vi):
        vf = _felder(blk[vi])
        pi = _ptr(vf, 1)
        return np.array(blk[pi][1][4][1])

    alle_punkte: list[np.ndarray] = []

    def kanten_punkte(ei, reverse):
        ef = _felder(blk[ei])
        vs, ve = _ptr(ef, 0), _ptr(ef, 2)
        ci = _ptr(ef, 5)
        esense = ef[6][1]
        ps, pe = vpos(vs), vpos(ve)
        alle_punkte.extend((ps, pe))
        ctype = blk[ci][0] if ci >= 0 else ""
        pts = [ps, pe]
        if ctype == "ellipse-curve":
            cf = _felder(blk[ci])
            c = np.array(cf[0][1]); n = _unit(np.array(cf[1][1])); M = np.array(cf[2][1]); ratio = cf[3][1]
            rmaj = np.linalg.norm(M); u = M / rmaj; v = _unit(np.cross(n, u)); rmin = ratio * rmaj

            def ang(p):
                d = p - c
                return math.atan2(np.dot(d, v) / rmin, np.dot(d, u) / rmaj)

            a0, a1 = ang(ps), ang(pe)
            voll = vs == ve or np.linalg.norm(ps - pe) < 1e-9
            if not esense:
                da = (a1 - a0) % (2 * math.pi)
                if voll or da < 1e-12:
                    da = 2 * math.pi
            else:
                da = -((a0 - a1) % (2 * math.pi))
                if voll or abs(da) < 1e-12:
                    da = -2 * math.pi
            nseg = max(2, int(abs(da) / (2 * math.pi) * ELLIPSE_SEGMENTE) + 1)
            pts = [c + u * rmaj * math.cos(a0 + da * k / nseg) + v * rmin * math.sin(a0 + da * k / nseg)
                   for k in range(nseg + 1)]
        if reverse:
            pts = pts[::-1]
        return pts[:-1]

    tris: list[np.ndarray] = []
    verts: list[np.ndarray] = []
    flaechen = fehler = 0
    for t, f in blk:
        if t != "face":
            continue
        flaechen += 1
        try:
            ff = _felder((t, f))
            li = _ptr(ff, 1); si = _ptr(ff, 4); fsense = ff[5][1]
            stype = blk[si][0]; sf = _felder(blk[si])
            loops = []
            while li >= 0:
                lf = _felder(blk[li]); c0 = _ptr(lf, 1); ci = c0; poly = []; guard = 0
                while True:
                    cf = _felder(blk[ci]); ei = _ptr(cf, 3); csense = cf[4][1]
                    poly += kanten_punkte(ei, csense)
                    ci = _ptr(cf, 0); guard += 1
                    if ci == c0 or ci < 0 or guard > 10000:
                        break
                if len(poly) >= 3:
                    loops.append(np.array(poly))
                li = _ptr(lf, 0)
            if not loops:
                continue
            normal = None
            if stype == "plane-surface":
                normal = _unit(np.array(sf[1][1]))
                if fsense:
                    normal = -normal
                a = _unit(np.cross(normal, [1, 0, 0] if abs(normal[0]) < 0.9 else [0, 1, 0]))
                b = np.cross(normal, a)

                def proj(P, a=a, b=b):
                    return np.stack([P @ a, P @ b], 1)
            elif stype == "cone-surface":
                c = np.array(sf[0][1]); ax = _unit(np.array(sf[1][1])); M = np.array(sf[2][1])
                u = _unit(M); v = np.cross(ax, u); rM = np.linalg.norm(M)

                def proj(P, c=c, u=u, v=v, ax=ax, rM=rM):
                    d = P - c
                    th = np.unwrap(np.arctan2(d @ v, d @ u))
                    return np.stack([th * rM, d @ ax], 1)

                # geschlossener Zylindermantel (zwei volle Kreise): direkt als Band
                if len(loops) == 2 and all(
                        abs(np.ptp(np.unwrap(np.arctan2((L - c) @ v, (L - c) @ u)))) > 6.0 for L in loops):
                    ring = []
                    for L in loops:
                        d = L - c; h = np.mean(d @ ax)
                        r = np.mean(np.linalg.norm(d - np.outer(d @ ax, ax), axis=1))
                        ring.append([c + ax * h + r * (math.cos(2 * math.pi * j / ELLIPSE_SEGMENTE) * u
                                                       + math.sin(2 * math.pi * j / ELLIPSE_SEGMENTE) * v)
                                     for j in range(ELLIPSE_SEGMENTE)])
                    n = ELLIPSE_SEGMENTE
                    all3 = np.array(ring[0] + ring[1])
                    idx = []
                    for j in range(n):
                        j2 = (j + 1) % n
                        idx += [[j, j2, n + j], [j2, n + j2, n + j]]
                    base = sum(len(x) for x in verts)
                    verts.append(all3); tris.append(np.array(idx) + base)
                    continue
            else:
                fehler += 1
                continue
            p2 = [proj(L) for L in loops]
            areas = [0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) for q in p2]
            o = int(np.argmax(np.abs(areas)))
            order = [o] + [k for k in range(len(loops)) if k != o]
            allp = np.concatenate([p2[k] for k in order])
            all3 = np.concatenate([loops[k] for k in order])
            rings = np.cumsum([len(p2[k]) for k in order]).astype(np.uint32)
            idx = earcut.triangulate_float64(allp, rings)
            if len(idx) == 0:
                fehler += 1
                continue
            idx = np.asarray(idx).reshape(-1, 3)
            if normal is not None:
                tn = np.cross(all3[idx[:, 1]] - all3[idx[:, 0]], all3[idx[:, 2]] - all3[idx[:, 0]]) @ normal
                flip = tn < 0
                idx[flip] = idx[flip][:, [0, 2, 1]]
            base = sum(len(x) for x in verts)
            verts.append(all3); tris.append(idx + base)
        except (IndexError, TypeError, ValueError, KeyError):
            fehler += 1

    stats["flaechen"] = stats.get("flaechen", 0) + flaechen
    stats["fehler"] = stats.get("fehler", 0) + fehler

    if verts:
        V = np.concatenate(verts)
        idx = np.concatenate(tris).astype(np.uint32)
        geo = "teilweise" if fehler else "ok"
    elif alle_punkte:
        V, idx = _quader(np.array(alle_punkte))
        geo = "ersatz"
    else:
        return mid, None
    V = (V @ R) * S + T
    return mid, Netz(V, idx, geo)


def netze(blks: list[Block]) -> tuple[dict[int, Netz], dict]:
    out: dict[int, Netz] = {}
    stats: dict = {}
    for blk in blks:
        mid, netz = koerper(blk, stats)
        if mid is not None and netz is not None:
            out[mid] = netz
    stats["koerper"] = len(out)
    return out, stats
