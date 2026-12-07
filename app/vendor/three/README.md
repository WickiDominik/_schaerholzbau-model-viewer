# three.js (gebündelt)

`three.bundle.js` = three.js **0.187.0** mit `OrbitControls` und `GLTFLoader`, als ein ES-Modul,
damit die App ohne Build-Schritt und ohne Internet (Firmennetz) läuft. Lizenz: MIT, siehe `LICENSE`.

Neu erzeugen:

```bash
npm i three@0.187.0 esbuild
npx esbuild entry.js --bundle --minify --format=esm --outfile=three.bundle.js --legal-comments=eof
```
