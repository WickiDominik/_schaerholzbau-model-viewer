# Paketformat `shb-fabrication/1`

Die Schnittstelle zwischen Cadwork (Fabrication-Plugin oder Konverter) und der Tablet-App ist ein
**Exportpaket pro Baugruppe**. Die App braucht keinen Zugriff auf Cadwork.

## Ablage

```text
<ablage>/                         z.B. <Produktionslaufwerk>\3D-Viewer\
  projekte.json                   Index aller Projekte          (schema shb-ablage/1)
  <projekt>/                      Ordnername = Projektnummer, z.B. 24.0219
    projekt.json                  Index der Baugruppen          (schema shb-projekt/1)
    <baugruppe>/                  Ordnername = Baugruppe, unsichere Zeichen -> "_"
      manifest.json               dieses Format
      model.glb                   Geometrie, ein Knoten pro Element
      preview.png                 optional
```

Ein Webserver liefert keine Ordnerlisten, die eine App lesen kann. Darum gibt es die zwei Indexdateien.
Sie werden aus den vorhandenen `manifest.json` erzeugt:

```bash
shb-konverter index <ablage>
```

Der Konverter macht das nach jeder Konvertierung selbst. Das Plugin muss nach dem Export entweder
denselben Befehl aufrufen oder die beiden Dateien selbst nachführen (gleiche Felder, siehe
`konverter/shb_konverter/index.py`).

## model.glb

- glTF 2.0 binär, **Meter, Y oben** (glTF-Standard). Umrechnung aus cadwork: `(x, y, z) -> (x, z, -y) / 1000`.
- Ein Knoten pro Element. Zuordnung in dieser Reihenfolge:
  1. `node.extras.guid` = `elemente[].guid`
  2. Knotenname = `elemente[].knoten`
  3. `node.extras.id` = `elemente[].id`
  4. sonst Reihenfolge der obersten Knoten, wenn ihre Anzahl genau der Anzahl Elemente entspricht
- Koordinaten relativ zu `ursprung_mm` (damit float32 auch bei Landeskoordinaten genau bleibt).
- Materialien im GLB werden ignoriert; die App färbt nach Profil (Schicht, Material, cadwork-Farbe).

## manifest.json

```json
{
  "schema": "shb-fabrication/1",
  "projekt": "24.0219",
  "projekt_name": "Neubau EFH …",
  "baugruppe": "AW_2.OG_03",
  "bauuntergruppe": "AW_2.OG",
  "geschoss": "AW_2.OG",
  "reihenfolge": 3,
  "huelle": "wall",
  "lokales_system": {"origin": [3550, 243, 7267.5], "xl": [0,0,1], "yl": [1,0,0], "zl": [0,1,0]},
  "ursprung_mm": [5900, 2417, -140],
  "bauschritte": [
    {"id": 0, "name": "Rahmen", "schichten": [0]},
    {"id": 1, "name": "Beplankung", "schichten": [0, 1]},
    {"id": 2, "name": "Montagebrett", "schichten": [0, 1, 2]}
  ],
  "elemente": [
    {"guid": "3e417808-c37e-b442-950f-312dfa2ec84a", "id": 3244683993, "knoten": "3e417808-…",
     "art": "bauteil", "schicht": 0, "name": "RÄHM", "material": "LAM",
     "masse_mm": [60, 280, 1401.4], "volumen_m3": 0.0211, "gewicht_kg": 10.8, "farbe": 10,
     "container": null, "geometrie": "ok",
     "attribute": {"Name": "RÄHM", "Gruppe": "AW_2.OG_03", "Untergruppe": "AW_2.OG", "Material": "LAM"}}
  ],
  "bemassungen": [
    {"guid": "…", "id": 3249789725, "bauschritt": 0, "herkunft": "auto",
     "punkte_mm": [[2515, 243, 5064], [2575, 243, 5064], [3036, 243, 5064]],
     "xl": [1, 0, 0], "ebene_normal": [0, -1, 0], "abstand_mm": [0, 0, -300],
     "segmente_mm": [60, 461], "dezimalen": 0, "total": false, "texte": null}
  ],
  "nicht_zugeordnet": ["<guid>", "…"],
  "gewicht_kg": 475.6,
  "exportiert": "2026-12-07T10:00:00+01:00",
  "quelle": {"art": "konverter", "datei": "24.0219_Test_Fabrication.3d", "cadwork": "33.0.405.10955"},
  "konverter_version": "0.1.0"
}
```

| Feld | Bedeutung |
|---|---|
| `projekt` | Projektnummer (cadwork Projektdaten), zugleich Ordnername |
| `baugruppe` | cadwork-**Gruppe** (wie im Fabrication-Plugin) |
| `bauuntergruppe`, `geschoss` | cadwork-**Untergruppe** (häufigster Wert der Baugruppe). Montage: Geschoss = Bauuntergruppe |
| `reihenfolge` | Montagereihenfolge, Zahl am Ende des Baugruppennamens (`AW_2.OG_03` → 3). Plugin darf eigenen Wert schreiben |
| `huelle` | `wall` / `floor` / `roof` / `null` |
| `lokales_system` | Achsen der Hülle in cadwork-Koordinaten (mm). `zl` = Blickrichtung auf die Referenzseite |
| `ursprung_mm` | Verschiebung der GLB-Koordinaten. Alle Pakete eines Projekts teilen denselben Ursprung, sonst rechnet die App den Versatz |
| `bauschritte` | kumulativ, wie `building_steps.json` im Plugin |
| `elemente[].art` | `bauteil`, `huelle` (Wand-/Decken-/Dachhülle) oder `container` |
| `elemente[].schicht` | Elementbau-Schicht (0 = Rahmen, +n Referenzseite, −n Gegenseite) oder `null` |
| `elemente[].masse_mm` | Breite, Höhe, Länge |
| `elemente[].gewicht_kg` | Volumen × Wichte (cadwork-Material, kN/m³) / 9.81 |
| `elemente[].container` | GUID des Containers, wenn das Element Inhalt eines Containers ist |
| `elemente[].geometrie` | `ok`, `teilweise` (Flächen fehlen), `ersatz` (Quader aus Bounding-Box) |
| `elemente[].attribute` | frei, Anzeige im Profil gesteuert |
| `bemassungen[].punkte_mm` | Messpunkte global (mm), entlang `xl` sortiert |
| `bemassungen[].abstand_mm` | Vektor Messpunkt → Masslinie |
| `bemassungen[].bauschritt` | aus der Untergruppe der Bemassung (Zahl), `null` = in allen Schritten zeigen |
| `bemassungen[].herkunft` | `auto` (vom Plugin, Name `SHB_*`) oder `manuell` |
| `bemassungen[].texte` | eigene Masstexte pro Punkt (cadwork „Text überschreiben“), sonst `null` |
| `nicht_zugeordnet` | Bauteile ohne Schicht: werden in der App grau gezeigt und lassen sich ausblenden |

### Was das Plugin schreiben muss (Minimum)

`schema`, `projekt`, `baugruppe`, `elemente[]` mit `guid`/`knoten`, `art`, `schicht`, `name`, `masse_mm`.
Alles andere ist optional; die App blendet fehlende Teile aus (z.B. keine Bauschritt-Leiste ohne `bauschritte`).

### Plugin-Quellen (Vorschlag)

| Feld | Cadwork-API |
|---|---|
| `guid` | `element_controller.get_element_cadwork_guid` |
| `knoten` | Name, den `file_controller.export_glb_file` dem Knoten gibt (P0 prüfen) |
| `schicht` | `layers.assign_layers` (Elementbau-Layer, Rückfall Name) |
| `bemassungen` | `dimension_controller.get_dimension_points`, `get_plane_xl`, `get_plane_normal`, `get_distance`, `get_total_dimension` |
| `lokales_system` | `reader.local_system` der Hülle |
