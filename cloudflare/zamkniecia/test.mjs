// Test na GitHubie (Node 22): pobiera wszystkie źródła tak jak Worker, KV w pamięci.
import { odswiez } from './src/index.js';
const pam = new Map();
const env = { KV: { get: async k => pam.get(k) ?? null, put: async (k, v) => { pam.set(k, v) } } };
const t0 = Date.now();
const { z, stan } = await odswiez(env);
console.log('czas', ((Date.now() - t0) / 1000).toFixed(1), 's');
console.log('stan', JSON.stringify(stan));
const ile = {}; for (const x of z) ile[x.k + ':' + x.t] = (ile[x.k + ':' + x.t] || 0) + 1;
console.log('pozycji', z.length, JSON.stringify(ile), 'rozmiar', (pam.get('z').length / 1024).toFixed(0), 'KB');
for (const k of ['de', 'lt', 'es', 'fi', 'nl', 'lu', 'fr']) console.log(k, JSON.stringify(z.find(x => x.k === k && x.t === 'pelne') || null).slice(0, 300));
if (!z.length) process.exit(1);
// Test /trasa (gdy jest klucz TomTom)
if (process.env.TOMTOM_KEY) {
  const { trasaTomTom } = await import('./src/index.js');
  const env2 = { ...env, TOMTOM_KEY: process.env.TOMTOM_KEY };
  const t1 = Date.now();
  const r = await trasaTomTom(new URL('https://x/trasa?p=58.3859,24.4971:54.6872,25.2797&t=40&h=4&hz=1&tun=E&d=test'), env2);  // Parnawa -> Wilno
  const j = await r.json();
  console.log('trasa TomTom: HTTP', r.status, 'km', (j.len / 1000).toFixed(0), 'czas', Math.round(j.time / 60), 'min, TomTom', j.ms, 'ms, razem', Date.now() - t1, 'ms, punktow', j.pts && j.pts.length, j.blad || '');
}
if (process.env.TOMTOM_KEY) {
  const { szukajTomTom } = await import('./src/index.js');
  const env3 = { ...env, TOMTOM_KEY: process.env.TOMTOM_KEY };
  for (const q of ['Kowno Savanorių 10', 'Orlen Kaunas', 'Ikea Jarny', 'Tallinn Peterburi tee 2']) {
    const r = await szukajTomTom(new URL('https://x/szukaj?d=test&lat=55&lon=24&q=' + encodeURIComponent(q)), env3); const j = await r.json();
    console.log('szukaj', q, '->', r.status, j.ms + ' ms', (j.wyniki || []).slice(0, 2).map(w => w.name + ' | ' + w.sub + ' (' + w.typ + ')').join(' ;; '), j.blad || '');
  }
}
// Test /korki: trasa „przez Valgę” jako nasza (gorsza), TomTom powinien podać czas z korkami i lepszą drogę przez Pärnu
if (process.env.TOMTOM_KEY) {
  const { trasaTomTom, korkiTomTom } = await import('./src/index.js');
  const env4 = { TOMTOM_KEY: process.env.TOMTOM_KEY };
  const r0 = await trasaTomTom(new URL('https://x/trasa?p=58.9,25.6:57.78,26.05:55.73,24.36&d=test'), env4);  // Paide -> Valga -> Poniewież
  const j0 = await r0.json();
  const co = []; let last = null; for (const p of j0.pts || []) { if (!last || Math.hypot(p[0] - last[0], p[1] - last[1]) > 0.003) { co.push(p); last = p } }
  const t1 = Date.now();
  const r = await korkiTomTom(new Request('https://x/korki?d=test&t=40&h=4', { method: 'POST', body: JSON.stringify({ pts: co }) }), new URL('https://x/korki?d=test&t=40&h=4'), env4);
  const j = await r.json();
  console.log('korki: HTTP', r.status, 'punktów wysłano', co.length, 'nasza', j.ref && Math.round(j.ref.len / 1000) + ' km ' + Math.round(j.ref.time / 60) + ' min (korki ' + Math.round(j.ref.korki / 60) + ' min)',
    'lepsza', j.alt ? Math.round(j.alt.len / 1000) + ' km ' + Math.round(j.alt.time / 60) + ' min' : 'brak', j.ms + ' ms, razem', Date.now() - t1, 'ms', j.blad || '');
}
// Test /pogoda: Pärnu, Ryga, Kowno
{
  const { pogoda } = await import('./src/index.js');
  const t1 = Date.now();
  const r = await pogoda(new URL('https://x/pogoda?p=58.38,24.5:56.95,24.1:54.9,23.9'), { waitUntil() {} });
  const j = await r.json();
  console.log('pogoda: HTTP', r.status, Date.now() - t1, 'ms', JSON.stringify(j.pkt.map(x => ({ p: x.p, godzin: x.g && x.g.length, pierwsza: x.g && x.g[0], blad: x.blad }))));
  if (!j.pkt.every(x => x.g && x.g.length > 10)) process.exit(1);
}
