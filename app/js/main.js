// Einstieg und Navigation. Adressen (Hash, damit jeder statische Webserver reicht):
//   #/                          Startseite: Projekte, zuletzt geöffnet, Paket aus Datei
//   #/projekt/<projekt>         Baugruppen eines Projekts
//   #/p/<projekt>/<baugruppe>   Produktionsansicht   (?schritt=1&bauteil=<guid>)
//   #/m/<projekt>               Montageansicht       (?baugruppe=<pfad>)
//   #/datei                     zuletzt aus Dateien geöffnetes Paket
import { $, esc, fmt, speicher } from './util.js';
import * as paket from './paket.js';

export const VERSION = '0.1.0'; // gleich wie VERSION in sw.js
let aktiv = null; // laufende Ansicht mit dispose()
let dateiPaket = null;

function route() {
  const h = location.hash.replace(/^#/, '') || '/';
  const [pfad, query = ''] = h.split('?');
  const teile = pfad.split('/').filter(Boolean).map(decodeURIComponent);
  return { teile, q: new URLSearchParams(query) };
}

export function gehe(hash) { location.hash = hash; }
export const link = (...teile) => '#/' + teile.map((t) => encodeURIComponent(t)).join('/');

function kopf(titel, sub = '', zurueck = null) {
  $('titel').textContent = titel;
  $('sub').innerHTML = sub;
  document.title = `${titel} · 3D-Viewer`;
  const b = $('zurueck');
  b.hidden = !zurueck;
  b.onclick = () => (zurueck === 'back' ? history.back() : gehe(zurueck));
}

async function zeigen() {
  aktiv?.dispose?.();
  aktiv = null;
  const host = $('inhalt');
  host.innerHTML = '';
  const { teile, q } = route();
  try {
    if (teile[0] === 'p' && teile.length >= 3) {
      const { produktion } = await import('./produktion.js');
      kopf('Produktion', `<b>${esc(teile[1])}</b> · ${esc(teile[2])}`, link('projekt', teile[1]));
      speicher.merken({ hash: link('p', teile[1], teile[2]), titel: teile[2], projekt: teile[1], art: 'Produktion' });
      aktiv = await produktion(host, () => paket.laden(teile[1], teile[2]), q, { projekt: teile[1], baugruppe: teile[2] });
    } else if (teile[0] === 'm' && teile[1]) {
      const { montage } = await import('./montage.js');
      kopf('Montage', `<b>${esc(teile[1])}</b>`, link('projekt', teile[1]));
      speicher.merken({ hash: link('m', teile[1]), titel: teile[1], projekt: teile[1], art: 'Montage' });
      aktiv = await montage(host, teile[1], q);
    } else if (teile[0] === 'projekt' && teile[1]) {
      kopf(teile[1], '', '#/');
      await projektSeite(host, teile[1]);
    } else if (teile[0] === 'datei' && dateiPaket) {
      const { produktion } = await import('./produktion.js');
      kopf('Produktion', `<b>${esc(dateiPaket.manifest.projekt || '')}</b> · ${esc(dateiPaket.manifest.baugruppe || 'Datei')}`, '#/');
      aktiv = await produktion(host, async () => dateiPaket, q, {});
    } else {
      kopf('3D-Viewer', 'Produktion und Montage');
      await startSeite(host);
    }
  } catch (err) {
    console.error(err);
    host.innerHTML = `<div class="start"><div class="wrap"><p class="err">Konnte nicht geladen werden: ${esc(err.message)}</p>
      <p class="msg">Ist das Tablet im Firmennetz? Ohne Netz öffnet die App nur zuvor geöffnete Pakete.</p>
      <p><a class="btn" href="#/">Zur Startseite</a></p></div></div>`;
  }
}

async function startSeite(host) {
  host.innerHTML = `<div class="start"><div class="wrap">
    <input class="search" id="q" type="search" placeholder="Projekt suchen…" autocomplete="off">
    <div id="zuletzt"></div>
    <h2>Projekte</h2><div id="projekte" class="msg">Lade Projekte…</div>
    <h2>Paket aus Datei öffnen</h2>
    <div class="file-drop"><label class="btn" for="dateien">Dateien wählen…</label>
      <input type="file" id="dateien" multiple accept=".json,.glb,application/json,model/gltf-binary" hidden>
      <span class="msg">manifest.json und model.glb zusammen auswählen, z.B. aus der Dateien-App vom Laufwerk.</span></div>
    <p class="note">Version ${VERSION}</p>
  </div></div>`;
  const zl = speicher.zuletzt();
  if (zl.length) {
    $('zuletzt').innerHTML = `<h2>Zuletzt geöffnet</h2><div class="cards">${zl.map((z) =>
      `<a class="card" href="${esc(z.hash)}"><span class="t">${esc(z.titel)}</span><span class="k">${esc(z.art)} · ${esc(z.projekt)}</span></a>`).join('')}</div>`;
  }
  $('dateien').onchange = async (e) => {
    try {
      dateiPaket = await paket.ausDateien(e.target.files);
      gehe('#/datei');
    } catch (err) { alertBox(err.message); }
  };
  let liste = [];
  try {
    liste = (await paket.projekte()).projekte || [];
  } catch (err) {
    $('projekte').innerHTML = `<span class="err">Projektliste nicht erreichbar (${esc(err.message)}).</span>`;
    return;
  }
  const zeichne = () => {
    const f = $('q').value.trim().toLowerCase();
    const l = liste.filter((p) => !f || `${p.projekt} ${p.projekt_name || ''}`.toLowerCase().includes(f));
    $('projekte').className = l.length ? 'cards' : 'msg';
    $('projekte').innerHTML = l.length ? l.map((p) => `<a class="card" href="${link('projekt', p.pfad)}">
      <span class="t">${esc(p.projekt)} ${esc(p.projekt_name || '')}</span>
      <span class="k">${p.baugruppen} Baugruppen${p.aktualisiert ? ' · ' + esc(datum(p.aktualisiert)) : ''}</span></a>`).join('') : 'Keine Projekte gefunden.';
  };
  $('q').oninput = zeichne;
  zeichne();
}

async function projektSeite(host, pfad) {
  host.innerHTML = `<div class="start"><div class="wrap"><div id="pk" class="msg">Lade…</div></div></div>`;
  const p = await paket.projekt(pfad);
  kopf(`${p.projekt}`, esc(p.projekt_name || ''), '#/');
  const bg = p.baugruppen || [];
  const geschosse = [...new Set(bg.map((b) => b.geschoss || '–'))];
  $('pk').className = '';
  $('pk').innerHTML = `
    <div class="acts" style="margin:0 0 6px"><a class="btn acc" href="${link('m', pfad)}">Montage öffnen</a></div>
    <input class="search" id="q" type="search" placeholder="Baugruppe suchen…" autocomplete="off" style="margin-top:12px">
    <div id="liste"></div>`;
  const zeichne = () => {
    const f = $('q').value.trim().toLowerCase();
    $('liste').innerHTML = geschosse.map((g) => {
      const l = bg.filter((b) => (b.geschoss || '–') === g && (!f || b.baugruppe.toLowerCase().includes(f)));
      if (!l.length) return '';
      return `<h2>${esc(g)}</h2><div class="cards">${l.map((b) => `<a class="card" href="${link('p', pfad, b.pfad)}">
        <span class="t">${esc(b.baugruppe)}</span>
        <span class="k">${b.bauteile} Bauteile${b.bemassungen ? ` · ${b.bemassungen} Masse` : ''}${b.gewicht_kg ? ` · ${fmt(b.gewicht_kg)} kg` : ''}</span></a>`).join('')}</div>`;
    }).join('') || '<p class="msg">Nichts gefunden.</p>';
  };
  $('q').oninput = zeichne;
  zeichne();
}

function datum(iso) {
  const d = new Date(iso);
  return Number.isNaN(d) ? iso : d.toLocaleString('de-CH', { dateStyle: 'short', timeStyle: 'short' });
}

function alertBox(text) {
  const d = document.createElement('div');
  d.className = 'toast';
  d.style.top = '80px';
  d.textContent = text;
  document.body.append(d);
  setTimeout(() => d.remove(), 4000);
}

function netz() {
  const n = $('net');
  n.textContent = navigator.onLine ? '' : 'Offline';
  n.className = navigator.onLine ? 'net' : 'net off';
}

window.addEventListener('hashchange', zeigen);
window.addEventListener('online', netz);
window.addEventListener('offline', netz);
netz();
zeigen();

if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  navigator.serviceWorker.register('sw.js').catch((e) => console.warn('Service Worker:', e));
}
