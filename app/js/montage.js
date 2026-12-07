// Montageansicht: ganzes Projekt, Baugruppen als Ganzes, Reihenfolge durchblättern, Status "montiert".
import { Viewer, THREE, masskette } from './viewer.js';
import { $, esc, fmt, sortDe, speicher, profil, toast } from './util.js';
import * as paketMod from './paket.js';
import { link } from './main.js';

export async function montage(host, projektPfad, q) {
  const P = await profil('montage');
  const F = P.farben || {};
  host.innerHTML = `<div class="main">
    <div class="view" id="view">
      <div class="load" id="load">Projekt wird geladen…</div>
      <div class="steps" id="geschosse"></div>
      <div class="tools">
        <button id="bFit">Einpassen</button>
        <button id="b3d">3D</button>
        <button id="bOben">Oben</button>
        <button id="bPrev">‹ Zurück</button>
        <button id="bNext">Weiter ›</button>
        <button id="bOffen" class="on">Offene zeigen</button>
      </div>
    </div>
    <aside>
      <div class="seg"><button id="tSel" class="on">Element</button><button id="tList">Reihenfolge</button></div>
      <div class="pane" id="pSel"></div>
      <div class="pane" id="pList" hidden><div id="liste"></div><p class="note">Status "montiert" wird nur auf diesem Tablet gespeichert.</p></div>
    </aside>
  </div>`;
  const view = $('view');
  const viewer = new Viewer(view, { onTap: (m) => { let x = m; while (x && !x.userData.bg) x = x.parent; waehle(x?.userData.bg.pfad || null); } });

  const idx = await paketMod.projekt(projektPfad);
  const liste = (idx.baugruppen || []).filter((b) => b.bauteile > 0);
  // Reihenfolge: wie im Projektindex (Reihenfolge-Nummer, dann Name)
  liste.sort((a, b) => (a.reihenfolge ?? 1e9) - (b.reihenfolge ?? 1e9) || sortDe(a.baugruppe, b.baugruppe));
  const montiert = speicher.montiert(projektPfad);
  let geschoss = 'alle';
  let sel = q.get('baugruppe') || null;
  let offenZeigen = true;
  const geschosse = [...new Set(liste.map((b) => b.geschoss || '–'))].sort(sortDe);
  const gruppen = new Map(); // pfad -> THREE.Group
  let ref = null;
  let geladen = 0;
  const fehler = [];
  const load = $('load');
  const fortschritt = () => { if (load) load.textContent = `Projekt wird geladen… ${geladen} / ${liste.length}`; };
  fortschritt();

  // Pakete parallel (max. 4 gleichzeitig) laden
  const queue = [...liste];
  async function worker() {
    while (queue.length) {
      const b = queue.shift();
      try {
        const pk = await paketMod.laden(projektPfad, b.pfad);
        const M = pk.manifest;
        ref ||= M.ursprung_mm || [0, 0, 0];
        const g = new THREE.Group();
        g.position.copy(paketMod.versatz(M, ref));
        g.userData.bg = { ...b, manifest: M };
        for (const e of M.elemente) {
          const huelle = e.art !== 'bauteil';
          if (huelle && !P.huelle_anzeigen) continue;
          for (const m of pk.objekte.get(e.guid) || []) { g.add(m); viewer.pickables.push(m); }
        }
        if (P.masse === 'kennung') {
          M.bemassungen.filter((d) => d.kennung === P.masse_kennung).forEach((d) => g.add(masskette(d, M.ursprung_mm)));
        }
        viewer.root.add(g);
        gruppen.set(b.pfad, g);
      } catch (err) {
        fehler.push(`${b.baugruppe}: ${err.message}`);
      }
      geladen++;
      fortschritt();
      anwenden();
    }
  }
  const erstesFit = setTimeout(() => viewer.fit(null, new THREE.Vector3(-1, 0.9, 1.2).normalize()), 600);
  await Promise.all([worker(), worker(), worker(), worker()]);
  clearTimeout(erstesFit);
  load?.remove();
  if (fehler.length) toast(view, `${fehler.length} Baugruppen nicht geladen`, 4000);


  function imFilter(b) { return geschoss === 'alle' || (b.geschoss || '–') === geschoss; }
  function gefiltert() { return liste.filter(imFilter); }
  function naechstes() { return gefiltert().find((b) => !montiert.has(b.pfad)) || null; }

  function anwenden() {
    const nx = naechstes();
    for (const [pfad, g] of gruppen) {
      const b = g.userData.bg;
      const istM = montiert.has(pfad), istN = nx?.pfad === pfad, istS = sel === pfad;
      g.visible = imFilter(b) && (istM || istN || istS || offenZeigen);
      const farbe = istS ? F.auswahl : istN ? F.naechstes : istM ? F.montiert : F.offen;
      const op = istM || istN || istS ? 1 : (P.offene_anzeigen === 'transparent' ? 0.22 : 1);
      g.traverse((m) => {
        if (!m.isMesh) return;
        const e = m.userData.e;
        const huelle = e && e.art !== 'bauteil';
        m.material.color.set(farbe || '#d9a066');
        m.material.emissive?.set(istS || istN ? farbe : '#000000');
        if (m.material.emissive) m.material.emissiveIntensity = istS || istN ? 0.25 : 0;
        const o = huelle ? Math.min(op, 0.1) : op;
        m.material.transparent = o < 1;
        m.material.opacity = o;
        m.material.depthWrite = o === 1;
        m.renderOrder = o < 1 ? 1 : 0;
        m.userData.kanten.material.opacity = o < 1 ? 0.15 : 0.45;
      });
    }
    $('bOffen').classList.toggle('on', offenZeigen);
    zeichneGeschosse();
    zeichneListe();
    zeigeAuswahl();
    viewer.render();
  }

  function zeichneGeschosse() {
    if (geschosse.length < 2) { $('geschosse').innerHTML = ''; return; }
    $('geschosse').innerHTML = `<button data-g="alle" class="${geschoss === 'alle' ? 'on' : ''}">Alle</button>` +
      geschosse.map((g) => `<button data-g="${esc(g)}" class="${g === geschoss ? 'on' : ''}">${esc(g)}</button>`).join('');
  }
  $('geschosse').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-g]');
    if (!b) return;
    geschoss = b.dataset.g;
    anwenden();
    viewer.fit();
  });

  function waehle(pfad, zoom = false) {
    sel = pfad;
    const [p] = location.hash.split('?');
    history.replaceState(null, '', p + (pfad ? '?baugruppe=' + encodeURIComponent(pfad) : ''));
    anwenden();
    if (pfad && zoom && gruppen.get(pfad)) viewer.fit([gruppen.get(pfad)]);
    if (pfad) tab('sel');
  }

  function zeigeAuswahl() {
    const p = $('pSel');
    const nx = naechstes();
    const b = liste.find((x) => x.pfad === (sel || nx?.pfad));
    const fertig = gefiltert().filter((x) => montiert.has(x.pfad)).length;
    const kopfzeile = `<div class="chips"><span class="chip">${fertig} / ${gefiltert().length} montiert</span>${geschoss !== 'alle' ? `<span class="chip">${esc(geschoss)}</span>` : ''}</div>`;
    if (!b) { p.innerHTML = kopfzeile + '<div class="empty">Alle Elemente sind montiert.</div>'; return; }
    const g = gruppen.get(b.pfad);
    const M = g?.userData.bg.manifest;
    const status = montiert.has(b.pfad) ? 'montiert' : nx?.pfad === b.pfad ? 'als Nächstes' : 'offen';
    const nr = liste.indexOf(b) + 1;
    let stueck = '';
    if (M && P.stueckliste) {
      const z = new Map();
      M.elemente.filter((e) => e.art === 'bauteil').forEach((e) => z.set(e.name || 'Ohne Name', (z.get(e.name || 'Ohne Name') || 0) + 1));
      stueck = `<h3>Stückliste</h3><table>${[...z].sort((a, b2) => sortDe(a[0], b2[0])).map(([n, c]) => `<tr><td>${esc(n)}</td><td>${c} Stk</td></tr>`).join('')}</table>`;
    }
    p.innerHTML = kopfzeile + `<div class="nm">${esc(b.baugruppe)}</div>
      <div class="chips"><span class="chip"><span class="sw" style="background:${esc(montiert.has(b.pfad) ? F.montiert : nx?.pfad === b.pfad ? F.naechstes : F.offen)}"></span>${esc(status)}</span><span class="chip">Nr. ${nr}</span></div>
      <div class="big"><div><small>Gewicht kg</small><span>${fmt(b.gewicht_kg)}</span></div><div><small>Geschoss</small><span>${esc(b.geschoss || '–')}</span></div><div><small>Bauteile</small><span>${b.bauteile}</span></div></div>
      <div class="acts"><button class="btn ${montiert.has(b.pfad) ? '' : 'acc'}" id="aMont">${montiert.has(b.pfad) ? 'Montiert ✓ (rückgängig)' : 'Als montiert markieren'}</button>
      <button class="btn" id="aZoom">Heranzoomen</button><a class="btn" href="${link('p', projektPfad, b.pfad)}">Produktionsansicht</a></div>
      ${stueck}`;
    $('aMont').onclick = () => {
      montiert.has(b.pfad) ? montiert.delete(b.pfad) : montiert.add(b.pfad);
      speicher.setzeMontiert(projektPfad, montiert);
      if (sel === b.pfad && montiert.has(b.pfad)) sel = null; // weiter zum nächsten
      anwenden();
    };
    $('aZoom').onclick = () => g && viewer.fit([g]);
  }

  function zeichneListe() {
    const nx = naechstes();
    $('liste').innerHTML = gefiltert().map((b) => `<div class="row ${montiert.has(b.pfad) ? 'done' : ''} ${sel === b.pfad || (!sel && nx?.pfad === b.pfad) ? 'sel' : ''}" data-p="${esc(b.pfad)}">
      <input type="checkbox" class="check" data-c="${esc(b.pfad)}" ${montiert.has(b.pfad) ? 'checked' : ''} aria-label="montiert">
      <span class="n">${liste.indexOf(b) + 1}. ${esc(b.baugruppe)}</span><span class="k">${b.gewicht_kg ? fmt(b.gewicht_kg) + ' kg' : ''}</span></div>`).join('') || '<div class="empty">Keine Elemente.</div>';
  }
  $('liste').addEventListener('click', (ev) => {
    const c = ev.target.closest('[data-c]');
    if (c) {
      c.checked ? montiert.add(c.dataset.c) : montiert.delete(c.dataset.c);
      speicher.setzeMontiert(projektPfad, montiert);
      anwenden();
      return;
    }
    const r = ev.target.closest('.row');
    if (r) waehle(r.dataset.p, true);
  });

  function tab(t) {
    $('tSel').classList.toggle('on', t === 'sel'); $('tList').classList.toggle('on', t !== 'sel');
    $('pSel').hidden = t !== 'sel'; $('pList').hidden = t === 'sel';
  }
  $('tSel').onclick = () => tab('sel');
  $('tList').onclick = () => tab('list');

  const schritt = (d) => {
    const l = gefiltert();
    const cur = sel || naechstes()?.pfad;
    let i = l.findIndex((b) => b.pfad === cur);
    i = Math.max(0, Math.min(l.length - 1, (i < 0 ? 0 : i) + d));
    if (l[i]) waehle(l[i].pfad, true);
  };
  $('bPrev').onclick = () => schritt(-1);
  $('bNext').onclick = () => schritt(1);
  $('bFit').onclick = () => viewer.fit();
  $('b3d').onclick = () => viewer.fit(null, new THREE.Vector3(-1, 0.9, 1.2).normalize());
  $('bOben').onclick = () => viewer.fit(null, new THREE.Vector3(0, 1, 0));
  $('bOffen').onclick = () => { offenZeigen = !offenZeigen; anwenden(); };

  anwenden();
  viewer.size();
  viewer.fit(null, new THREE.Vector3(-1, 0.9, 1.2).normalize());
  if (sel && gruppen.get(sel)) viewer.fit([gruppen.get(sel)]);
  return { dispose: () => viewer.dispose() };
}
