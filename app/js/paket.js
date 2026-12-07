// Exportpakete (manifest.json + model.glb) laden und Knoten den Bauteilen zuordnen.
import { THREE } from './viewer.js';
import { GLTFLoader } from 'three';

export const SCHEMA = 'shb-fabrication/1';

let CONFIG = null;
export async function config() {
  if (!CONFIG) {
    try {
      CONFIG = await (await fetch('config.json', { cache: 'no-cache' })).json();
    } catch {
      CONFIG = {};
    }
    CONFIG.daten = (CONFIG.daten || 'daten/').replace(/\/?$/, '/');
  }
  return CONFIG;
}

async function json(url) {
  const r = await fetch(url, { cache: 'no-cache' });
  if (!r.ok) throw new Error(`${url}: ${r.status} ${r.statusText}`);
  return r.json();
}

export async function projekte() {
  const c = await config();
  return json(`${c.daten}projekte.json`);
}

export async function projekt(pfad) {
  const c = await config();
  return json(`${c.daten}${enc(pfad)}/projekt.json`);
}

const enc = (s) => encodeURIComponent(s);

export async function paketUrl(projekt, baugruppe) {
  const c = await config();
  return `${c.daten}${enc(projekt)}/${enc(baugruppe)}/`;
}

/** Paket über die Ablage laden. */
export async function laden(projekt, baugruppe) {
  const basis = await paketUrl(projekt, baugruppe);
  const manifest = await json(`${basis}manifest.json`);
  const glb = await (await fetchOk(`${basis}model.glb`)).arrayBuffer();
  return aufbauen(manifest, glb);
}

async function fetchOk(url) {
  const r = await fetch(url, { cache: 'no-cache' });
  if (!r.ok) throw new Error(`${url}: ${r.status} ${r.statusText}`);
  return r;
}

/** Paket aus lokal gewählten Dateien (Dateien-App des iPads). */
export async function ausDateien(files) {
  const list = [...files];
  const mf = list.find((f) => /\.json$/i.test(f.name));
  const gl = list.find((f) => /\.gl(b|tf)$/i.test(f.name));
  if (!mf || !gl) throw new Error('Bitte manifest.json und model.glb zusammen auswählen.');
  const manifest = JSON.parse(await mf.text());
  return aufbauen(manifest, await gl.arrayBuffer());
}

function pruefen(m) {
  if (!m || typeof m !== 'object' || !Array.isArray(m.elemente)) throw new Error('Kein gültiges manifest.json');
  if (m.schema && !String(m.schema).startsWith('shb-fabrication/')) throw new Error(`Unbekanntes Paketformat: ${m.schema}`);
  m.bauschritte ||= [];
  m.bemassungen ||= [];
  m.nicht_zugeordnet ||= [];
  m.ursprung_mm ||= [0, 0, 0];
  m.elemente.forEach((e, i) => {
    e.guid ||= e.knoten || `#${i}`;
    e.art ||= 'bauteil';
    e.attribute ||= {};
  });
  return m;
}

async function aufbauen(manifest, glb) {
  const m = pruefen(manifest);
  const gltf = await new GLTFLoader().parseAsync(glb, '');
  const nachSchluessel = new Map();
  m.elemente.forEach((e) => {
    nachSchluessel.set(String(e.knoten || e.guid), e);
    nachSchluessel.set(String(e.guid), e);
    if (e.id != null) nachSchluessel.set(`id:${e.id}`, e);
  });
  // Knoten zuordnen: extras.guid, Knotenname, extras.id; sonst Reihenfolge der Knoten unter der Szene.
  const finde = (o) => {
    for (let x = o; x; x = x.parent) {
      const u = x.userData || {};
      const e = (u.guid && nachSchluessel.get(String(u.guid))) || (x.name && nachSchluessel.get(x.name)) ||
        (u.id != null && nachSchluessel.get(`id:${u.id}`));
      if (e) return e;
    }
    return null;
  };
  const meshes = [];
  gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse((o) => { if (o.isMesh) meshes.push(o); });
  const top = gltf.scene.children;
  const objekte = new Map(); // guid -> Mesh[]
  const ohne = [];
  for (const mesh of meshes) {
    let e = finde(mesh);
    if (!e) {
      const k = top.indexOf(topOf(mesh, gltf.scene));
      e = k >= 0 && top.length === m.elemente.length ? m.elemente[k] : null;
    }
    const geo = mesh.geometry.clone().applyMatrix4(mesh.matrixWorld);
    const flach = geo.index ? geo.toNonIndexed() : geo;
    flach.computeVertexNormals();
    const neu = new THREE.Mesh(flach, new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 }));
    const kanten = new THREE.LineSegments(new THREE.EdgesGeometry(geo, 25), new THREE.LineBasicMaterial({ color: 0x1d232a, transparent: true, opacity: 0.55 }));
    neu.add(kanten);
    neu.userData = { e, kanten };
    if (!e) { ohne.push(neu); continue; }
    if (!objekte.has(e.guid)) objekte.set(e.guid, []);
    objekte.get(e.guid).push(neu);
  }
  return { manifest: m, objekte, ohneZuordnung: ohne };
}

function topOf(o, scene) {
  let x = o;
  while (x.parent && x.parent !== scene) x = x.parent;
  return x;
}

/** Versatz eines Pakets gegenüber einem Referenz-Ursprung (Montage: mehrere Pakete in einer Szene). */
export function versatz(manifest, ref) {
  const u = manifest.ursprung_mm || [0, 0, 0];
  return new THREE.Vector3((u[0] - ref[0]) / 1000, (u[2] - ref[2]) / 1000, -(u[1] - ref[1]) / 1000);
}
