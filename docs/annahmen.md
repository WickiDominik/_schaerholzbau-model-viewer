# Annahmen und offene Punkte

Stand 07.12.2026. Grundlage: Umsetzungsplan Tablet-App (Entscheide vom 01.12.2026) und die
Fabrication-Konfiguration (`layers.json`, `building_steps.json`). Wo der Plan offen war, gilt die
Annahme unten, bis sie bestätigt oder geändert wird.

## Entschieden (aus dem Plan übernommen)

| Thema | Umsetzung |
|---|---|
| Kein App-Server | Statische Dateien: App + Pakete auf dem Laufwerk, ein vorhandener Webserver gibt sie lesend frei |
| 8 iPads, keine Anmeldung | Für Safari auf iPad gebaut (Touch, 44-px-Ziele, Hoch- und Querformat), kein Login |
| Masse = echte Cadwork-3D-Bemassungen | App zeichnet Masslinien und Zahlen selbst (Schrift dreht sich zum Betrachter, konstante Grösse) |
| Montage = zweites Profil derselben App | `profile/produktion.json`, `profile/montage.json` |
| Geschoss = Bauuntergruppe, Reihenfolge aus Baugruppen | so umgesetzt, siehe unten zur Zahl im Namen |
| BIMteam bleibt parallel | nichts in dieser App hängt davon ab |

## Annahmen (bitte bestätigen)

1. **Adressen mit `#`**: `…/index.html#/p/<projekt>/<baugruppe>` statt `/p/<projekt>/<baugruppe>`.
   Grund: so reicht jeder Webserver ohne Umschreiberegeln (IIS ohne URL-Rewrite, NAS Web Station).
   QR-Codes auf dem Plan zeigen auf diese Adresse. Parameter wie im Plan: `?schritt=1`, `?bauteil=<guid>`.
2. **Montagereihenfolge** = letzte Zahl im Baugruppennamen (`AW_2.OG_03` → 3), bei gleicher Zahl
   alphabetisch. Offen im Plan war „Nummer im Namen oder eigenes Attribut“. Das Plugin kann
   `reihenfolge` jederzeit selbst schreiben; die App nimmt den Wert aus dem Manifest.
3. **Status „montiert“** wird nur lokal auf dem Tablet gespeichert (Etappe M4 „gemeinsamer Stand“
   braucht einen Ort zum Schreiben und ist bewusst nicht gebaut, weil es keinen App-Server gibt).
4. **Bauteil-Schlüssel im Konverter** = `CW_MODELS.IFC_GUID` als UUID. Die Spalte `CW_MODELS.GUID`
   ist in den Testdateien leer. Ob `IFC_GUID` gleich `get_element_cadwork_guid` im Plugin ist, ist
   ungeprüft (Etappe P0). Die App behandelt die GUID nur als Text und mischt Plugin- und
   Konverterpakete nicht innerhalb einer Baugruppe.
5. **Schichten im Konverter**: Die .3d-Datei liefert keinen lesbaren Elementbau-Layer, darum nur der
   Rückfall über den Namen. Die Namensliste aus Fabrication wurde für den Konverter um `STÄNDER` und
   `WECHSEL` ergänzt (in der Testwand wären sonst die Ständer „nicht zugeordnet“). Für Fabrication
   prüfen, ob die Liste dort auch ergänzt werden soll.
6. **Hülle** = Element mit „hülle“ im Namen (`Wandhülle`, `Deckenhülle`, `Dachhülle`). Sie liefert das
   lokale System und wird in der App standardmässig ausgeblendet (Filter „Hülle“). Referenzseite =
   Blick in Richtung `zl`.
7. **Nicht zugeordnete Teile** (z.B. Dämmung, Anschlagpunkte) werden in allen Bauschritten grau
   gezeigt und lassen sich mit einem Filter ausblenden.
8. **Bemassungen je Bauschritt**: der Bauschritt kommt aus der Untergruppe der Bemassung (Zahl).
   Ohne Zahl erscheint die Bemassung in allen Schritten. Die Montage zeigt vorerst keine Masse
   (Plan: „Kennung Montage, später“); das Profil hat dafür schon `masse_kennung`.
9. **Gewicht** = Volumen × Wichte aus dem cadwork-Material / 9.81. Für den Kran in der Montage wird
   die Summe pro Baugruppe gezeigt (ohne Hülle).
10. **Verbindungsmittel** in der Montage: als Stückliste aller Bauteilnamen der Baugruppe mit
    Anzahl. Eine eigene Kategorie Verbindungsmittel braucht ein Attribut aus dem Plugin.
11. **Offline**: Die App selbst ist nach dem ersten Öffnen offline verfügbar (Service Worker). Pakete
    werden beim Öffnen zwischengespeichert; ohne Netz öffnen sich die zuletzt geöffneten.
    Ein Service Worker braucht HTTPS (oder `localhost`); über reines HTTP läuft die App, aber ohne
    Offline-Cache.
12. **Paket aus Datei**: Fällt die Freigabe aus, lassen sich `manifest.json` + `model.glb` direkt
    über die Dateien-App des iPads öffnen (Startseite).

## Grenzen des Konverters

- ACIS-Leser: Ebenen, Zylinder/Kegel, Geraden, Ellipsen. Andere Flächen (Splines) fehlen. Körper
  mit fehlenden Flächen sind im Manifest `geometrie: "teilweise"`, Körper ganz ohne lesbare Fläche
  werden als Quader gezeigt (`"ersatz"`). Bei beiden Testdateien: 0 nicht lesbare Flächen.
- `.cwlm`-Listendateien (nur Firebird 2.5, keine Geometrie) werden nicht gelesen.
- Getestet unter Linux mit Firebird 3.0.11. Unter Windows braucht es eine Firebird-3-Installation
  (`gbak.exe`, `fbclient.dll`) – ungetestet.
- Laufzeit: Testwand (1 MB SAB) 2.4 s, Logistikmodell (12 MB SAB, 305 Körper) 6 s.

## Nächste Schritte

- **P0 in Cadwork**: GLB-Knotennamen von `export_glb_file` prüfen, `get_element_cadwork_guid` mit
  `IFC_GUID` vergleichen, eine Cadwork-Bemassung über `dimension_controller` lesen und mit der
  Darstellung in der App vergleichen.
- **Fabrication**: `export/package.py` (Manifest, mit dem Demo-Paket hier als Testfall) und
  `automation/exporter.py` (GLB + Manifest aufs Laufwerk, danach `projekt.json`/`projekte.json`).
- **Betrieb**: Webserver für die Lese-Freigabe bestimmen (siehe `docs/betrieb.md`), WLAN an der
  Linie prüfen.
