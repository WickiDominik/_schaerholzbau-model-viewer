# schaerholzbau 3D-Viewer

Tablet-App für Produktion und Montage: zeigt cadwork-Modelle Bauteil für Bauteil, mit Bauschritten,
Schichten und den Cadwork-3D-Bemassungen. Dazu ein Konverter, der .3d-Dateien ohne Cadwork in
dasselbe Paketformat umwandelt.

```text
app/         Web-App (PWA, three.js), läuft im Safari auf dem iPad, ohne Server-Logik
  daten/     Demo-Projekt 00.0000 (künstlich, keine Kundendaten)
  profile/   produktion.json, montage.json  (Ansichten, Farben, Attribute)
konverter/   Python: .3d (ZIP: Firebird-DB + ACIS-SAB) -> manifest.json + model.glb
docs/        Paketformat, Annahmen/offene Punkte, Betrieb
```

## Funktionen

**Produktion** (`#/p/<projekt>/<baugruppe>`)
- Bauschritt-Leiste (Rahmen → Beplankung → Montagebrett, aus dem Manifest), kumulativ; die neue Schicht kräftig, frühere heller
- Cadwork-Bemassungen des aktiven Bauschritts als Masslinien mit lesbarer Zahl, die sich zum Betrachter dreht
- Ansichten: Referenzseite, Gegenseite (aus dem lokalen System der Hülle), 3D, Massansicht, Röntgen
- Bauteil antippen → Masse, Volumen, Gewicht, Anzahl gleicher Teile, Attribute
- Liste nach Schichten mit Suche, Ein-/Ausblenden, Filter Schicht / nicht zugeordnet / Hülle
- `?schritt=1` springt zu einem Bauschritt, `?bauteil=<guid>` hebt ein Bauteil hervor (für QR-Codes)

**Montage** (`#/m/<projekt>`)
- ganzes Projekt, Baugruppen als Ganzes; montiert grau, nächstes Element grün, offene transparent
- Reihenfolge durchblättern, Geschossfilter (Bauuntergruppe), Gewicht für den Kran, Stückliste
- „montiert“ abhaken (lokal auf dem Tablet)

**Allgemein**: Projektliste mit Suche, zuletzt geöffnet, Paket direkt aus Dateien öffnen, offline
nach dem ersten Öffnen, installierbar auf dem Home-Bildschirm.

## Schnellstart

```bash
python -m http.server -d app 8000      # dann http://localhost:8000 -> Projekt 00.0000
```

.3d-Datei umwandeln (Linux mit Firebird 3, Details in [docs/betrieb.md](docs/betrieb.md)):

```bash
pip install ./konverter
shb-konverter konvertieren Projekt.3d -o app/daten
```

## Dokumentation

- [Paketformat `shb-fabrication/1`](docs/paketformat.md) – Schnittstelle zum Fabrication-Plugin
- [Annahmen und offene Punkte](docs/annahmen.md)
- [Betrieb](docs/betrieb.md) – Webserver, iPad, Konverter

Plan: [Umsetzungsplan Tablet-App](https://claude.ai/artifact/W39mc16kFWG5QBGegY43HQ) ·
Plugin: [_schaerholzbau-fabrication](https://github.com/WickiDominik/_schaerholzbau-fabrication)
