"""Kommandozeile: ``shb-konverter konvertieren|index|beobachten``."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

from . import __version__, archiv, datenbank, index, mesh, paket, sab, schichten


def konvertieren(datei: Path, ablage: Path, quiet: bool = False) -> list[Path]:
    log = (lambda *a: None) if quiet else (lambda *a: print(*a, file=sys.stderr))
    t0 = time.time()
    arbeit = Path(tempfile.mkdtemp(prefix="shb-konverter-"))
    try:
        archiv.entpacken(datei, arbeit)
        projekt = archiv.projekt(arbeit, datei)
        log(f"{datei.name}: Projekt {projekt.nummer} {projekt.name or ''}")
        fdb = datenbank.wiederherstellen(arbeit / "CONTENT_3D.BBK", arbeit / "content.fdb")
        db = datenbank.lesen(fdb)
        log(f"  Datenbank: {len(db.elemente)} Einträge, {len(db.bemassungen)} Bemassungen")
        blks = list(sab.read_blocks((arbeit / "CONTENT_3D.SAB").read_bytes()))
        netze, stats = mesh.netze(blks)
        log(f"  Geometrie: {stats['koerper']} Körper, {stats.get('flaechen', 0)} Flächen, "
            f"{stats.get('fehler', 0)} nicht lesbar")
        pakete = paket.bauen(db, netze, projekt, schichten.laden())
        pfade = paket.schreiben(pakete, ablage, projekt)
        index.ablage_index(ablage)
        for p, pk in zip(pfade, pakete):
            m = pk.manifest
            log(f"  -> {p}  ({len(m['elemente'])} Elemente, {len(m['bemassungen'])} Bemassungen)")
        log(f"  fertig in {time.time() - t0:.1f} s")
        return pfade
    finally:
        shutil.rmtree(arbeit, ignore_errors=True)


def beobachten(eingang: Path, ablage: Path, intervall: float) -> None:
    """Neue oder geänderte .3d-Dateien im Eingangsordner konvertieren (Polling, auch für Netzlaufwerke)."""
    gesehen: dict[Path, float] = {}
    print(f"Beobachte {eingang} -> {ablage} (alle {intervall:.0f} s, Abbruch mit Ctrl+C)", file=sys.stderr)
    while True:
        for f in sorted(eingang.glob("*.3d")):
            try:
                mtime = f.stat().st_mtime
            except OSError:
                continue
            if gesehen.get(f) == mtime or time.time() - mtime < 5:  # Datei wird evtl. noch geschrieben
                continue
            gesehen[f] = mtime
            try:
                konvertieren(f, ablage)
            except Exception as exc:  # weiterlaufen, Fehler melden
                print(f"FEHLER {f.name}: {exc}", file=sys.stderr)
        time.sleep(intervall)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="shb-konverter", description="cadwork .3d -> Exportpakete für den Tablet-Viewer")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("konvertieren", help=".3d-Datei(en) in Pakete umwandeln")
    k.add_argument("dateien", nargs="+", type=Path)
    k.add_argument("-o", "--ablage", type=Path, required=True, help="Ablageordner (z.B. Laufwerk\\3D-Viewer)")
    i = sub.add_parser("index", help="projekte.json / projekt.json neu schreiben")
    i.add_argument("ablage", type=Path)
    w = sub.add_parser("beobachten", help="Eingangsordner beobachten und neue .3d konvertieren")
    w.add_argument("eingang", type=Path)
    w.add_argument("-o", "--ablage", type=Path, required=True)
    w.add_argument("--intervall", type=float, default=30)
    a = ap.parse_args(argv)
    if a.cmd == "konvertieren":
        fehler = 0
        for d in a.dateien:
            try:
                konvertieren(d, a.ablage)
            except Exception as exc:
                print(f"FEHLER {d}: {exc}", file=sys.stderr)
                fehler += 1
        return 1 if fehler else 0
    if a.cmd == "index":
        out = index.ablage_index(a.ablage)
        print(f"{len(out['projekte'])} Projekte indexiert", file=sys.stderr)
        return 0
    beobachten(a.eingang, a.ablage, a.intervall)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
