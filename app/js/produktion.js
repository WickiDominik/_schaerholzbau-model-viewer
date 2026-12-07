// Produktionsansicht: eine Baugruppe (Wand/Decke/Dach) mit Bauschritten, Schichten und Cadwork-Bemassungen.
import { Viewer, THREE, cwRichtung, masskette } from './viewer.js';
import { $, esc, fmt, hue, sortDe, EYE, toast, profil } from './util.js';

const CW_FARBEN = { 97: '#d9a066', 29: '#8593a3', 102: '#3f4a56', 19: '#ead7aa', 6: '#c98c4a', 90: '#6f9f62', 8: '#9aa6b2', 10: '#d9a066', 9: '#a9c1d6', 3: '#e0b000', 1: '#d0d4d8', 2: '#8593a3' };
const AUSWAHL = '#00a862';

export async function produktion(host, lader, q, ort) {
  const P = await profil('produktion');
  host.innerHTML = `<div class="main">
    <div class="view" id="view">
      <div class="load" id="load">Modell wird geladen…</div>
      <div class="steps" id="steps"></div>
      <div class="tools">
        <button id="bFit">Einpassen</button>
        <button id="bRef" hidden>Referenzseite</button>
        <button id="bGeg" hidden>Gegenseite</button>
        <button id="b3d">3D</button>
        <button id="bDim" class="on" hidden>Masse</button>
        <button id="bDimV" hidden>Massansicht</button>
        <button id="bXray">Röntgen</button>
        <button id="bFarbe">Farbe: Schicht</button>
      </div>
    </div>
    <aside>
      <div class="seg"><button id="tSel" class="on">Bauteil</button><button id="tList">Liste</button><button id="tInfo">Info</button></div>
      <div class="pane" id="pSel"><div class="empty">Bauteil im Modell antippen, um seine Attribute zu sehen.</div></div>
      <div class="pane" id="pList" hidden><input class="search" id="q" type="search" placeholder="Suchen: Name, Material…" autocomplete="off"><div class="filters" id="filter"></div><div id="tree"></div></div>
      <div class="pane" id="pInfo" hidden></div>
    </aside>
  </div>`;

  const view = $('view');
  let sel = null; // guid
  const viewer = new Viewer(view, { onTap: (m) => waehle(m?.userData.e?.guid || null) });
  const paket = await lader();
  const M = paket.manifest;
  $('load')?.remove();

  // Elemente -> Gruppen in der Szene
  const nachGuid = new Map();
  for (const e of M.elemente) {
    const g = new THREE.Group();
    g.userData.e = e;
    (paket.objekte.get(e.guid) || []).forEach((m) => g.add(m));
    if (!g.children.length) continue;
    viewer.root.add(g);
    nachGuid.set(e.guid, g);
    g.children.forEach((m) => {
      viewer.pickables.push(m);
      if (e.art !== 'bauteil') { m.userData.pickbar = false; m.userData.einpassen = e.art === 'huelle'; }
    });
  }
  const fehlend = M.elemente.filter((e) => e.art === 'bauteil' && !nachGuid.has(e.guid));
  const ohneZuordnung = paket.ohneZuordnung.length;

  // Bemassungen
  const dimGruppen = M.bemassungen.map((d) => { const g = masskette(d, M.ursprung_mm); viewer.dims.add(g); return g; });

  // Zustand
  const schritte = M.bauschritte;
  let schritt = q.has('schritt') ? Number(q.get('schritt')) : (schritte.length ? schritte[schritte.length - 1].id : 'alle');
  if (schritt !== 'alle' && !schritte.some((s) => s.id === schritt)) schritt = 'alle';
  const schichtAus = new Set();
  let huelleAn = !!P.huelle_anzeigen;
  let nzAn = P.nicht_zugeordnete_anzeigen !== false;
  let masseAn = true;
  let xray = false;
  let farbModus = P.einfaerben || 'schicht';
  const versteckt = new Set(); // von Hand ausgeblendet
  let nurDieses = null;

  const schrittDef = () => schritte.find((s) => s.id === schritt);
  const schichtName = (s) => {
    if (s == null) return 'Nicht zugeordnet';
    const st = schritte.find((x) => anzeigeSchicht(x) === s);
    return `Schicht ${s}${st ? ' · ' + st.name : ''}`;
  };
  // wie Fabrication BuildingStep.display_layer: äusserste Schicht ohne Core, sonst Core
  function anzeigeSchicht(st) {
    const aussen = st.schichten.filter((l) => l !== 0);
    return aussen.length ? (st.id >= 0 ? Math.max(...aussen) : Math.min(...aussen)) : 0;
  }
  const aktuelleSchicht = () => (schrittDef() ? anzeigeSchicht(schrittDef()) : null);

  function farbe(e) {
    if (farbModus === 'material') return hue(e.material || e.attribute.Material || '–');
    if (farbModus === 'cadwork') return CW_FARBEN[e.farbe] || hue('c' + e.farbe);
    const f = P.schichtfarben || {};
    return e.schicht == null ? f.ohne || '#c3c8ce' : f[String(e.schicht)] || hue('s' + e.schicht);
  }

  function istSichtbar(e) {
    if (nurDieses) return e.guid === nurDieses;
    if (versteckt.has(e.guid)) return false;
    if (e.art !== 'bauteil') return huelleAn;
    if (e.schicht == null) return nzAn;
    if (schichtAus.has(e.schicht)) return false;
    const st = schrittDef();
    return !st || st.schichten.includes(e.schicht);
  }

  function anwenden() {
    const neu = aktuelleSchicht();
    for (const [guid, g] of nachGuid) {
      const e = g.userData.e;
      g.visible = istSichtbar(e);
      const istSel = guid === sel;
      const huelle = e.art !== 'bauteil';
      const c = new THREE.Color(istSel ? AUSWAHL : farbe(e));
      // frühere Schichten im Bauschritt etwas heller, die neue Schicht kräftig
      if (!istSel && farbModus === 'schicht' && neu != null && e.schicht != null && e.schicht !== neu) c.lerp(new THREE.Color('#ffffff'), 0.35);
      const op = huelle ? 0.1 : (xray && !istSel ? 0.18 : 1);
      g.children.forEach((m) => {
        m.material.color.copy(c);
        m.material.emissive?.set(istSel ? AUSWAHL : '#000000');
        if (m.material.emissive) m.material.emissiveIntensity = istSel ? 0.35 : 0;
        m.material.transparent = op < 1;
        m.material.opacity = op;
        m.material.depthWrite = op === 1;
        m.renderOrder = op < 1 ? 1 : 0;
        m.userData.kanten.material.opacity = huelle ? 0.35 : (xray && !istSel ? 0.25 : 0.55);
      });
    }
    dimGruppen.forEach((g) => {
      const d = g.userData.bemassung;
      g.visible = masseAn && (schritt === 'alle' || d.bauschritt == null || d.bauschritt === schritt);
    });
    const dimSichtbar = dimGruppen.some((g) => g.visible);
    $('bDimV').hidden = !dimSichtbar;
    $('bDim').hidden = !dimGruppen.length;
    $('bDim').classList.toggle('on', masseAn);
    $('bXray').classList.toggle('on', xray);
    $('bFarbe').textContent = 'Farbe: ' + { schicht: 'Schicht', material: 'Material', cadwork: 'cadwork' }[farbModus];
    zeichneSchritte();
    zeichneFilter();
    syncListe();
    viewer.render();
  }

  // ----- Bauschritt-Leiste -----
  function zeichneSchritte() {
    const s = $('steps');
    if (!schritte.length) { s.innerHTML = ''; return; }
    s.innerHTML = schritte.map((st, k) => `<button data-s="${st.id}" class="${st.id === schritt ? 'on' : ''}"><span class="nr">${k + 1}</span>${esc(st.name || 'Schritt ' + st.id)}</button>`).join('') +
      `<button data-s="alle" class="${schritt === 'alle' ? 'on' : ''}">Alle</button>`;
  }
  $('steps').addEventListener('click', (ev) => {
    const b = ev.target.closest('button[data-s]');
    if (!b) return;
    schritt = b.dataset.s === 'alle' ? 'alle' : Number(b.dataset.s);
    nurDieses = null;
    urlSetzen();
    anwenden();
  });

  function urlSetzen() {
    const [pfad] = location.hash.split('?');
    const p = new URLSearchParams();
    if (schritt !== 'alle') p.set('schritt', schritt);
    if (sel) p.set('bauteil', sel);
    history.replaceState(null, '', pfad + (p.toString() ? '?' + p : ''));
  }

  // ----- Ansichten -----
  const LS = M.lokales_system;
  const zl = LS?.zl ? cwRichtung(LS.zl) : null;
  $('bRef').hidden = $('bGeg').hidden = !zl;
  const iso = new THREE.Vector3(-1, 0.8, 1.3).normalize();
  $('bFit').onclick = () => viewer.fit();
  $('bRef').onclick = () => viewer.fit(null, zl.clone().negate());
  $('bGeg').onclick = () => viewer.fit(null, zl.clone());
  $('b3d').onclick = () => viewer.fit(null, iso);
  $('bXray').onclick = () => { xray = !xray; anwenden(); };
  $('bDim').onclick = () => { masseAn = !masseAn; anwenden(); };
  $('bFarbe').onclick = () => { farbModus = { schicht: 'material', material: 'cadwork', cadwork: 'schicht' }[farbModus]; anwenden(); zeigeAuswahl(); };
  $('bDimV').onclick = () => {
    const g = dimGruppen.find((x) => x.visible);
    if (!g) return;
    const d = g.userData.bemassung;
    let n = cwRichtung(d.ebene_normal || [0, 0, 1]);
    if (n.dot(viewer.camera.position.clone().sub(viewer.controls.target)) < 0) n.negate();
    masseAn = true;
    anwenden();
    viewer.fit([g, ...[...nachGuid.values()].filter((x) => x.visible && x.userData.e.art === 'bauteil')], n);
  };

  // ----- Auswahl -----
  function waehle(guid, zoom = false) {
    sel = guid;
    if (guid && nachGuid.get(guid) && !nachGuid.get(guid).visible) versteckt.delete(guid);
    anwenden();
    zeigeAuswahl();
    urlSetzen();
    if (guid && zoom) viewer.fit([nachGuid.get(guid)]);
    if (guid) tab('sel');
  }

  function zeigeAuswahl() {
    const p = $('pSel');
    const g = sel && nachGuid.get(sel);
    if (!g) { p.innerHTML = '<div class="empty">Bauteil im Modell antippen, um seine Attribute zu sehen.</div>'; return; }
    const e = g.userData.e;
    const [b, h, l] = e.masse_mm || [];
    const gleich = M.elemente.filter((x) => x.art === 'bauteil' && x.name === e.name && JSON.stringify(x.masse_mm) === JSON.stringify(e.masse_mm)).length;
    const keys = [];
    const liste = P.attribute || ['*'];
    for (const k of liste) {
      if (k === '*') Object.keys(e.attribute).forEach((x) => !keys.includes(x) && keys.push(x));
      else if (e.attribute[k] != null && !keys.includes(k)) keys.push(k);
    }
    const geo = e.geometrie && e.geometrie !== 'ok' ? `<span class="chip warn">Geometrie ${esc(e.geometrie === 'ersatz' ? 'als Quader' : 'unvollständig')}</span>` : '';
    p.innerHTML = `<div class="nm">${esc(e.name || 'Ohne Name')}</div>
      <div class="chips"><span class="chip"><span class="sw" style="background:${esc(farbe(e))}"></span>${esc(schichtName(e.schicht))}</span>${e.material ? `<span class="chip">${esc(e.material)}</span>` : ''}${geo}</div>
      <div class="big"><div><small>Länge mm</small><span>${fmt(l)}</span></div><div><small>Breite mm</small><span>${fmt(b)}</span></div><div><small>Höhe mm</small><span>${fmt(h)}</span></div></div>
      <div class="big"><div><small>Volumen m³</small><span>${fmt(e.volumen_m3, 3)}</span></div><div><small>Gewicht kg</small><span>${fmt(e.gewicht_kg, 1)}</span></div><div><small>Gleiche Teile</small><span>${gleich}</span></div></div>
      <h3>Attribute</h3><table>${keys.map((k) => `<tr><td>${esc(k)}</td><td>${esc(e.attribute[k])}</td></tr>`).join('')}
      <tr><td>GUID</td><td style="font-weight:400;font-size:12px">${esc(e.guid)}</td></tr></table>
      <div class="acts"><button class="btn" id="aZoom">Heranzoomen</button><button class="btn" id="aIso">${nurDieses ? 'Alle zeigen' : 'Nur dieses'}</button><button class="btn" id="aHide">Ausblenden</button></div>`;
    $('aZoom').onclick = () => viewer.fit([g]);
    $('aIso').onclick = () => { nurDieses = nurDieses ? null : sel; anwenden(); zeigeAuswahl(); if (nurDieses) viewer.fit([g]); };
    $('aHide').onclick = () => { versteckt.add(sel); waehle(null); };
  }

  // ----- Liste -----
  function tab(t) {
    for (const [b, p] of [['tSel', 'pSel'], ['tList', 'pList'], ['tInfo', 'pInfo']]) {
      $(b).classList.toggle('on', p === { sel: 'pSel', list: 'pList', info: 'pInfo' }[t]);
      $(p).hidden = p !== { sel: 'pSel', list: 'pList', info: 'pInfo' }[t];
    }
  }
  $('tSel').onclick = () => tab('sel');
  $('tList').onclick = () => tab('list');
  $('tInfo').onclick = () => tab('info');

  function zeichneFilter() {
    const schichten = [...new Set(M.elemente.filter((e) => e.art === 'bauteil' && e.schicht != null).map((e) => e.schicht))].sort((a, b) => a - b);
    const hatNz = M.elemente.some((e) => e.art === 'bauteil' && e.schicht == null);
    const hatH = M.elemente.some((e) => e.art !== 'bauteil' && nachGuid.has(e.guid));
    $('filter').innerHTML = schichten.map((s) => `<button class="chip-btn ${schichtAus.has(s) ? '' : 'on'}" data-f="s${s}">Schicht ${s}</button>`).join('') +
      (hatNz ? `<button class="chip-btn ${nzAn ? 'on' : ''}" data-f="nz">Nicht zugeordnet</button>` : '') +
      (hatH ? `<button class="chip-btn ${huelleAn ? 'on' : ''}" data-f="h">Hülle</button>` : '') +
      (versteckt.size || nurDieses ? '<button class="chip-btn" data-f="alle">Ausgeblendete zeigen</button>' : '');
  }
  $('filter').addEventListener('click', (ev) => {
    const f = ev.target.closest('[data-f]')?.dataset.f;
    if (!f) return;
    if (f === 'nz') nzAn = !nzAn;
    else if (f === 'h') huelleAn = !huelleAn;
    else if (f === 'alle') { versteckt.clear(); nurDieses = null; }
    else { const s = Number(f.slice(1)); schichtAus.has(s) ? schichtAus.delete(s) : schichtAus.add(s); }
    anwenden();
  });

  function zeichneListe() {
    const f = $('q').value.trim().toLowerCase();
    const gruppen = new Map();
    for (const e of M.elemente) {
      if (!nachGuid.has(e.guid)) continue;
      const hay = `${e.name || ''} ${e.material || ''} ${Object.values(e.attribute).join(' ')}`.toLowerCase();
      if (f && !hay.includes(f)) continue;
      const k = e.art !== 'bauteil' ? 'Hülle / Container' : schichtName(e.schicht);
      if (!gruppen.has(k)) gruppen.set(k, []);
      gruppen.get(k).push(e);
    }
    const keys = [...gruppen.keys()].sort((a, b) => (a.startsWith('Schicht') ? 0 : 1) - (b.startsWith('Schicht') ? 0 : 1) || sortDe(a, b));
    $('tree').innerHTML = keys.length ? keys.map((k) => {
      const l = gruppen.get(k).sort((a, b) => sortDe(a.name || '', b.name || ''));
      const kg = l.reduce((s, e) => s + (e.gewicht_kg || 0), 0);
      return `<details${f ? ' open' : ''}><summary><span class="t">${esc(k)}</span><span class="c">${l.length} Stk${kg ? ' · ' + fmt(kg) + ' kg' : ''}</span></summary>
        ${l.map((e) => `<div class="row" data-g="${esc(e.guid)}"><span class="n">${esc(e.name || 'Ohne Name')}</span><span class="k">${e.masse_mm?.[2] ? fmt(e.masse_mm[2]) + ' mm' : ''}</span><button class="eye" data-g="${esc(e.guid)}" aria-label="ein/aus">${EYE}</button></div>`).join('')}</details>`;
    }).join('') : '<div class="empty">Nichts gefunden.</div>';
    syncListe();
  }
  function syncListe() {
    document.querySelectorAll('#tree .row').forEach((r) => {
      r.classList.toggle('sel', r.dataset.g === sel);
      r.querySelector('.eye').classList.toggle('off', !nachGuid.get(r.dataset.g)?.visible);
    });
  }
  $('tree').addEventListener('click', (ev) => {
    const eye = ev.target.closest('.eye');
    if (eye) {
      ev.stopPropagation();
      const g = eye.dataset.g;
      if (nachGuid.get(g).visible) versteckt.add(g); else { versteckt.delete(g); forceShow(g); }
      anwenden();
      return;
    }
    const row = ev.target.closest('.row');
    if (row) { forceShow(row.dataset.g); waehle(row.dataset.g, true); }
  });
  function forceShow(guid) {
    const e = nachGuid.get(guid)?.userData.e;
    if (!e || istSichtbar(e)) return;
    versteckt.delete(guid);
    if (e.art !== 'bauteil') huelleAn = true;
    else if (e.schicht == null) nzAn = true;
    else { schichtAus.delete(e.schicht); if (schrittDef() && !schrittDef().schichten.includes(e.schicht)) schritt = 'alle'; }
    nurDieses = null;
  }
  $('q').addEventListener('input', zeichneListe);

  // ----- Info -----
  function zeichneInfo() {
    const teile = M.elemente.filter((e) => e.art === 'bauteil');
    const ersatz = teile.filter((e) => e.geometrie && e.geometrie !== 'ok').length;
    const zeit = M.exportiert ? new Date(M.exportiert).toLocaleString('de-CH', { dateStyle: 'medium', timeStyle: 'short' }) : '–';
    $('pInfo').innerHTML = `<div class="nm">${esc(M.baugruppe || '–')}</div>
      <table>
        <tr><td>Projekt</td><td>${esc(M.projekt || '')} ${esc(M.projekt_name || '')}</td></tr>
        <tr><td>Bauuntergruppe</td><td>${esc(M.bauuntergruppe || '–')}</td></tr>
        <tr><td>Art</td><td>${esc({ wall: 'Wand', floor: 'Decke', roof: 'Dach' }[M.huelle] || '–')}</td></tr>
        <tr><td>Bauteile</td><td>${teile.length}</td></tr>
        <tr><td>Gewicht</td><td>${fmt(M.gewicht_kg ?? teile.reduce((s, e) => s + (e.gewicht_kg || 0), 0))} kg</td></tr>
        <tr><td>Bemassungen</td><td>${M.bemassungen.length}</td></tr>
        <tr><td>Nicht zugeordnet</td><td>${M.nicht_zugeordnet.length}</td></tr>
        <tr><td>Exportiert</td><td>${esc(zeit)}</td></tr>
        <tr><td>Quelle</td><td>${esc(M.quelle?.art === 'konverter' ? 'Konverter (.3d)' : M.plugin_version ? 'Fabrication-Plugin ' + M.plugin_version : '–')}</td></tr>
      </table>
      ${ersatz ? `<p class="note err">${ersatz} Bauteile mit unvollständiger Geometrie (Freiformflächen). Masse und Attribute stimmen.</p>` : ''}
      ${fehlend.length || ohneZuordnung ? `<p class="note err">${fehlend.length} Bauteile ohne Geometrie im GLB, ${ohneZuordnung} Knoten ohne Bauteil im Manifest.</p>` : ''}
      <div class="acts"><button class="btn" id="aLink">Link kopieren</button><button class="btn" id="aReload">Neu laden</button></div>`;
    $('aLink').onclick = async () => {
      try { await navigator.clipboard.writeText(location.href); toast(view, 'Link kopiert'); } catch { toast(view, location.href, 4000); }
    };
    $('aReload').onclick = () => location.reload();
  }

  // ----- Start -----
  zeichneListe();
  zeichneInfo();
  anwenden();
  viewer.size();
  const start = P.start_ansicht === 'referenzseite' && zl ? zl.clone().negate() : iso;
  const qs = q.get('bauteil');
  if (qs && nachGuid.has(qs)) { forceShow(qs); waehle(qs, true); viewer.fit(null, start); viewer.fit([nachGuid.get(qs)]); }
  else viewer.fit(null, start);
  return { dispose: () => viewer.dispose() };
}
