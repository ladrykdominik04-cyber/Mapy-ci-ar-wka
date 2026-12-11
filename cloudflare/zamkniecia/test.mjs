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
for (const k of ['de', 'lt', 'es', 'fi']) console.log(k, JSON.stringify(z.find(x => x.k === k && x.t === 'pelne') || null).slice(0, 300));
if (!z.length) process.exit(1);
