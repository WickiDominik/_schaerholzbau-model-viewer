// Service Worker: App offline verfügbar, zuletzt geöffnete Pakete aus dem Cache.
const VERSION = '0.1.0';
const APP = `shb-app-${VERSION}`;
const DATEN = 'shb-daten';
const SHELL = [
  './', 'index.html', 'css/app.css', 'config.json', 'manifest.webmanifest',
  'js/main.js', 'js/util.js', 'js/viewer.js', 'js/paket.js', 'js/produktion.js', 'js/montage.js',
  'profile/produktion.json', 'profile/montage.json', 'vendor/three/three.bundle.js', 'icons/icon.svg',
];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(APP).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith('shb-app-') && k !== APP).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

// Daten (Pakete, Indexdateien, config, Profile): zuerst Netz, sonst Cache -> immer aktuell, offline der letzte Stand.
// App-Dateien: zuerst Cache (Version im Cache-Namen).
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin && !url.pathname.match(/\.(json|glb)$/)) return;
  const istDaten = /\.(json|glb)$/.test(url.pathname) && !url.pathname.endsWith('manifest.webmanifest');
  if (istDaten) {
    e.respondWith((async () => {
      const cache = await caches.open(DATEN);
      try {
        const res = await fetch(req, { cache: 'no-cache' });
        if (res.ok) cache.put(stripQuery(req), res.clone());
        return res;
      } catch (err) {
        const hit = await cache.match(stripQuery(req));
        if (hit) return hit;
        throw err;
      }
    })());
    return;
  }
  e.respondWith(caches.match(req, { ignoreSearch: true }).then((hit) => hit || fetch(req)));
});

function stripQuery(req) {
  const u = new URL(req.url);
  u.search = '';
  return u.toString();
}
