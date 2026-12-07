# Betrieb

## Aufbau ohne App-Server

```text
Cadwork + Fabrication-Plugin ──► Laufwerk \3D-Viewer\<projekt>\<baugruppe>\  ◄── Konverter (optional, .3d)
                                         │
                       Webserver (nur lesen, HTTPS, Firmennetz)
                                         │
                                  iPads an der Linie (Safari)
```

Der Webserver liefert zwei Dinge aus, beides nur lesend:

| Adresse | Ordner |
|---|---|
| `https://<server>/3d-viewer/` | Inhalt von `app/` aus diesem Repository |
| `https://<server>/3d-viewer/daten/` | Ablage auf dem Laufwerk (Pakete + `projekte.json`) |

Liegt die Ablage woanders, in `app/config.json` den Pfad setzen, z.B. `{"daten": "/produktion-3d/"}`.

### IIS (Windows-Fileserver)

1. Website oder Anwendung `3d-viewer` auf den Ordner `app\` zeigen lassen.
2. Virtuelles Verzeichnis `daten` auf `\\<server>\Produktion\3D-Viewer` (Lesezugriff für den App-Pool).
3. MIME-Typen ergänzen: `.glb` → `model/gltf-binary`, `.webmanifest` → `application/manifest+json`
   (`.json` ist meist schon da).
4. HTTPS-Bindung mit internem Zertifikat (sonst kein Offline-Cache auf dem iPad).

### NAS (z.B. Web Station)

Virtual Host auf `app/`, Ordner `daten` als Verknüpfung oder freigegebener Ordner, HTTPS aktivieren.

## App installieren (iPad)

Adresse in Safari öffnen → Teilen → „Zum Home-Bildschirm“. Danach startet die App ohne Adressleiste.
QR-Codes auf Plänen: `https://<server>/3d-viewer/#/p/<projekt>/<baugruppe>`.

## Konverter

Nur nötig für .3d-Dateien ohne Plugin-Export (ältere Projekte, Partnerdateien, ganzes Gebäude für die Montage).

```bash
# Linux / WSL
sudo apt install firebird3.0-utils firebird3.0-server-core
pip install ./konverter
shb-konverter konvertieren Projekt.3d -o /mnt/produktion/3D-Viewer
shb-konverter beobachten /mnt/produktion/3D-Eingang -o /mnt/produktion/3D-Viewer   # Ordner beobachten
shb-konverter index /mnt/produktion/3D-Viewer                                        # nur Indexdateien

# Docker
docker build -t shb-konverter konverter
docker run --rm -v /mnt/produktion:/data shb-konverter beobachten /data/3D-Eingang -o /data/3D-Viewer
```

`beobachten` prüft den Eingangsordner alle 30 s (auch auf Netzlaufwerken) und konvertiert neue oder
geänderte `.3d`-Dateien. Ein Paket wird bei erneuter Konvertierung überschrieben.

## Entwicklung

```bash
cd konverter && pip install -e ".[test]" && pytest -q && ruff check .
python -m shb_konverter.demo ../app/daten        # Demo-Pakete neu erzeugen
python -m http.server -d ../app 8000             # App lokal: http://localhost:8000
SHB_TEST_3D=/pfad/datei.3d pytest tests/test_integration.py   # mit echter .3d
```

Keine echten Projektdaten ins Repository legen: es ist öffentlich. `.gitignore` sperrt `.3d`,
`app/daten/` enthält nur das Demo-Projekt `00.0000`.
