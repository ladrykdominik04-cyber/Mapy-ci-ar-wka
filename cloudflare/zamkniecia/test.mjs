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
