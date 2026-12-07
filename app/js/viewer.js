// 3D-Ansicht: three.js-Szene, Touch-Steuerung, Antippen, Einpassen, Bemassungen.
// Koordinaten in der Szene: Meter, Y oben (wie glTF). Manifest-Werte: mm, cadwork-global, Z oben.
import * as THREE from 'three';
import { OrbitControls } from 'three';

export { THREE };

/** cadwork-Punkt (mm, Z oben) -> Szene (m, Y oben), relativ zum Ursprung des Pakets. */
export function cwPunkt(p, ursprung = [0, 0, 0]) {
  return new THREE.Vector3((p[0] - ursprung[0]) / 1000, (p[2] - ursprung[2]) / 1000, -(p[1] - ursprung[1]) / 1000);
}
/** cadwork-Richtung -> Szene. */
export function cwRichtung(v) {
  return new THREE.Vector3(v[0], v[2], -v[1]).normalize();
}

export class Viewer {
  constructor(host, { onTap } = {}) {
    this.host = host;
    this.onTap = onTap;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    host.prepend(this.renderer.domElement);
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.05, 2000);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.screenSpacePanning = true;
    this.controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8f96, 2.2));
    const sun = new THREE.DirectionalLight(0xffffff, 1.6);
    sun.position.set(-30, 60, 45);
    this.scene.add(sun);
    this.grid = new THREE.GridHelper(60, 60, 0x9aa3ad, 0xc9ced4);
    this.grid.material.transparent = true;
    this.grid.material.opacity = 0.35;
    this.scene.add(this.grid);
    this.root = new THREE.Group();
    this.scene.add(this.root);
    this.dims = new THREE.Group();
    this.dims.renderOrder = 10;
    this.scene.add(this.dims);
    this.pickables = [];
    this.needs = true;
    this.controls.addEventListener('change', () => (this.needs = true));
    this.ro = new ResizeObserver(() => this.size());
    this.ro.observe(host);
    this._tapHandlers();
    this._alive = true;
    const loop = () => {
      if (!this._alive) return;
      requestAnimationFrame(loop);
      if (this.controls.update() || this.needs) {
        this.renderer.render(this.scene, this.camera);
        this.needs = false;
      }
    };
    loop();
  }

  dispose() {
    this._alive = false;
    this.ro.disconnect();
    this.controls.dispose();
    this.scene.traverse((o) => {
      o.geometry?.dispose();
      if (o.material) [].concat(o.material).forEach((m) => { m.map?.dispose(); m.dispose(); });
    });
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }

  size() {
    const w = this.host.clientWidth, h = this.host.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.needs = true;
  }

  _tapHandlers() {
    const el = this.renderer.domElement;
    const ray = new THREE.Raycaster();
    let down = null;
    el.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, t: performance.now() }; });
    el.addEventListener('pointerup', (e) => {
      if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 8 || performance.now() - down.t > 600) return;
      const r = el.getBoundingClientRect();
      ray.setFromCamera({ x: ((e.clientX - r.left) / r.width) * 2 - 1, y: -((e.clientY - r.top) / r.height) * 2 + 1 }, this.camera);
      const ziele = this.pickables.filter((m) => sichtbar(m) && m.userData.pickbar !== false);
      const hit = ray.intersectObjects(ziele, false)[0];
      this.onTap?.(hit ? hit.object : null);
    });
  }

  /** Kamera auf Objekte (oder alles Sichtbare) ausrichten. dir = Blickrichtung vom Ziel zur Kamera. */
  fit(objekte, dir) {
    const box = new THREE.Box3();
    const liste = objekte && objekte.length ? objekte : this.pickables.filter((m) => sichtbar(m) && m.userData.einpassen !== false);
    liste.forEach((o) => box.expandByObject(o));
    // sichtbare Masslinien gehören zum Bild (ohne die Schrift-Sprites, die haben keine feste Grösse)
    if (!objekte || !objekte.length) {
      this.dims.children.filter((g) => sichtbar(g)).forEach((g) => g.children.forEach((c) => c.isLineSegments && box.expandByObject(c)));
    }
    if (box.isEmpty()) return;
    const c = box.getCenter(new THREE.Vector3());
    const r = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 0.2);
    const d = (dir ? dir.clone() : this.camera.position.clone().sub(this.controls.target)).normalize();
    if (!d.lengthSq()) d.set(-1, 0.8, 1.3).normalize();
    const fov = THREE.MathUtils.degToRad(this.camera.fov / 2);
    const dist = (r / Math.sin(fov)) * (this.camera.aspect < 1 ? 1.3 / this.camera.aspect : 1.15);
    this.controls.target.copy(c);
    this.camera.position.copy(c).addScaledVector(d, dist);
    // "oben" am Bildschirm: Welt-Y, ausser beim Blick von oben
    this.camera.up.set(0, 1, 0);
    if (Math.abs(d.y) > 0.99) this.camera.up.set(0, 0, -1);
    this.camera.near = Math.max(dist / 500, 0.01);
    this.camera.far = dist * 50;
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.grid.position.y = box.min.y - 0.002;
    this.needs = true;
  }

  render() { this.needs = true; }
}

export function sichtbar(o) {
  for (let x = o; x; x = x.parent) if (!x.visible) return false;
  return true;
}

// ---------- Bemassungen ----------
const DIM_FARBE = '#d62828';

function textSprite(text) {
  const f = 64;
  const c = document.createElement('canvas');
  const x = c.getContext('2d');
  x.font = `600 ${f}px system-ui,-apple-system,sans-serif`;
  const w = Math.ceil(x.measureText(text).width) + 28;
  c.width = w;
  c.height = f + 22;
  x.font = `600 ${f}px system-ui,-apple-system,sans-serif`;
  x.fillStyle = 'rgba(255,255,255,.94)';
  x.fillRect(0, 0, w, c.height);
  x.fillStyle = DIM_FARBE;
  x.textBaseline = 'middle';
  x.fillText(text, 14, c.height / 2 + 2);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: false, transparent: true, sizeAttenuation: false }));
  const h = 0.03; // Bildschirmhöhe (konstant, dreht sich immer zum Betrachter)
  sp.scale.set((h * w) / c.height, h, 1);
  sp.renderOrder = 11;
  return sp;
}

const fmtZahl = (n, d = 0) => Number(n).toLocaleString('de-CH', { maximumFractionDigits: d, minimumFractionDigits: d });

/**
 * Masskette aus dem Manifest zeichnen.
 * punkte_mm: Messpunkte; abstand_mm: Vektor Messpunkt -> Masslinie; xl: Messrichtung.
 */
export function masskette(d, ursprung) {
  const g = new THREE.Group();
  g.userData.bemassung = d;
  const pts = (d.punkte_mm || []).map((p) => cwPunkt(p, ursprung));
  if (pts.length < 2) return g;
  const off = new THREE.Vector3(d.abstand_mm[0], d.abstand_mm[2], -d.abstand_mm[1]).divideScalar(1000);
  const X = cwRichtung(d.xl);
  let n = off.clone();
  if (n.lengthSq() < 1e-10) n = cwRichtung(d.ebene_normal || [0, 0, 1]).cross(X);
  n.normalize();
  const L = pts.map((p) => p.clone().add(off));
  const seg = [];
  const push = (a, b) => seg.push(a.x, a.y, a.z, b.x, b.y, b.z);
  const tick = X.clone().add(n).normalize().multiplyScalar(0.03);
  pts.forEach((p, i) => {
    push(p.clone().addScaledVector(n, 0.02), L[i].clone().addScaledVector(n, 0.05)); // Hilfslinie
    push(L[i].clone().sub(tick), L[i].clone().add(tick)); // Endmarke
  });
  push(L[0].clone().addScaledVector(X, -0.05), L[L.length - 1].clone().addScaledVector(X, 0.05)); // Masslinie
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(seg, 3));
  const ls = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color: DIM_FARBE, depthTest: false, transparent: true }));
  ls.renderOrder = 10;
  g.add(ls);
  const werte = d.segmente_mm || pts.slice(1).map((p, k) => p.clone().sub(pts[k]).dot(X) * 1000);
  werte.forEach((v, k) => {
    const txt = d.texte?.[k + 1] || fmtZahl(v, d.dezimalen || 0);
    const sp = textSprite(txt);
    const lift = werte.length > 2 && k % 2 ? -0.09 : 0.08; // kurze Segmente abwechselnd ober-/unterhalb
    sp.position.copy(L[k]).lerp(L[k + 1], 0.5).addScaledVector(n, lift);
    g.add(sp);
  });
  if (d.total && pts.length > 2) {
    const sum = werte.reduce((a, b) => a + b, 0);
    const sp = textSprite(fmtZahl(sum, d.dezimalen || 0));
    sp.position.copy(L[0]).lerp(L[L.length - 1], 0.5).addScaledVector(n, 0.2);
    g.add(sp);
  }
  return g;
}
