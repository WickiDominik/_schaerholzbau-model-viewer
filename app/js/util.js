export const $ = (id) => document.getElementById(id);
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const fmt = (n, d = 0) => (n == null || Number.isNaN(Number(n)) ? '–' : Number(n).toLocaleString('de-CH', { maximumFractionDigits: d, minimumFractionDigits: d }));
export const hue = (s) => { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h} 45% 62%)`; };
export const sortDe = (a, b) => String(a).localeCompare(String(b), 'de', { numeric: true });

export const EYE = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>';

// Lokaler Speicher (pro Gerät): zuletzt geöffnet, Montagestatus.
const KEY = 'shb-viewer';
function lesen() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } }
function schreiben(d) { try { localStorage.setItem(KEY, JSON.stringify(d)); } catch { /* voll/privat */ } }

export const speicher = {
  zuletzt() { return lesen().zuletzt || []; },
  merken(eintrag) {
    const d = lesen();
    const liste = (d.zuletzt || []).filter((x) => x.hash !== eintrag.hash);
    liste.unshift({ ...eintrag, zeit: new Date().toISOString() });
    d.zuletzt = liste.slice(0, 12);
    schreiben(d);
  },
  montiert(projekt) { return new Set((lesen().montiert || {})[projekt] || []); },
  setzeMontiert(projekt, set) {
    const d = lesen();
    d.montiert = { ...(d.montiert || {}), [projekt]: [...set] };
    schreiben(d);
  },
};

export function toast(host, text, ms = 1800) {
  const t = document.createElement('div');
  t.className = 'toast';
  t.textContent = text;
  host.append(t);
  setTimeout(() => t.remove(), ms);
}

export async function profil(id) {
  const r = await fetch(`profile/${id}.json`);
  if (!r.ok) throw new Error(`Profil ${id} fehlt`);
  return r.json();
}
