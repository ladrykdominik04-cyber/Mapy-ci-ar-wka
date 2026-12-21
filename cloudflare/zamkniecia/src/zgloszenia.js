// Zgłoszenia kierowców: fotoradar, policja, kontrola, wypadek, przeszkoda.
// Zgłoszenie staje się widoczne dla innych dopiero, gdy potwierdzą je 2 RÓŻNE urządzenia (jedno urządzenie nie dubluje się).
// Zapis w KV: klucz zg:<kratka> (kratka 0,2 stopnia), wartość = tablica zgłoszeń. Urządzenia trzymamy tylko jako krótki skrót.
import { notatkaNowy, zaufany } from './falszywe.js';
const CORS = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json' };
// typ: [czas życia w sekundach, promień łączenia zgłoszeń w metrach]
// trzeci element: ile RÓŻNYCH urządzeń musi zgłosić, żeby zgłoszenie pokazało się innym (mobilny fotoradar od razu, bo szybko znika)
export const TYPY = { fotoradar: [180 * 86400, 150, 2], fotomobilny: [3 * 3600, 500, 1], policja: [2 * 3600, 500, 2], kontrola: [2 * 3600, 500, 2], wypadek: [3 * 3600, 400, 2], przeszkoda: [3 * 3600, 300, 2] };
const KRATKA = 0.2, MAX_W_KRATCE = 400, LIMIT_NA_GODZINE = 12;
const kr = (lat, lon) => Math.floor(lat / KRATKA) + ':' + Math.floor(lon / KRATKA);
function dist(a, b, c, d) { const r = Math.PI / 180, x = (d - b) * r * Math.cos((a + c) / 2 * r), y = (c - a) * r; return Math.sqrt(x * x + y * y) * 6371000; }
const dev = s => String(s || '').replace(/[^a-z0-9]/gi, '').slice(0, 12);
const odp = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: CORS });
async function limit(d) {
  try { if (typeof caches === 'undefined') return true; const c = caches.default, k = new Request('https://zgrl.local/' + d + '/' + Math.floor(Date.now() / 3600e3)), r = await c.match(k), n = (r ? +(await r.text()) || 0 : 0) + 1; await c.put(k, new Response(String(n), { headers: { 'Cache-Control': 'max-age=3600' } })); return n <= LIMIT_NA_GODZINE } catch (e) { return true }
}
async function czytaj(env, klucz) { try { return JSON.parse((await env.KV.get('zg:' + klucz)) || '[]') } catch (e) { return [] } }
async function zapisz(env, klucz, lista) { await env.KV.put('zg:' + klucz, JSON.stringify(lista.slice(-MAX_W_KRATCE)), { expirationTtl: 190 * 86400 }) }
const zywe = (z, t) => (t - z.ts) / 1000 < TYPY[z.t][0];

export async function zglosz(req, env, wyslij = notatkaNowy) {
  try {
    if (!env.KV) return odp({ ok: false }, 503);
    const t = await req.text(); if (t.length > 600) return odp({ ok: false }, 413);
    const j = JSON.parse(t), d = dev(j.d), typ = String(j.t || ''), lat = +j.lat, lon = +j.lon;
    if (d.length < 6 || !TYPY[typ] || !(lat > -90 && lat < 90 && lon > -180 && lon < 180)) return odp({ ok: false }, 400);
    if (!(await limit(d))) return odp({ ok: false, blad: 'limit' }, 429);
    const teraz = Date.now(), klucz = kr(lat, lon);
    let lista = (await czytaj(env, klucz)).filter(z => TYPY[z.t] && zywe(z, teraz));
    const hd = isFinite(+j.hd) ? Math.round(+j.hd) : null;
    let z = lista.find(x => x.t === typ && dist(x.lat, x.lon, lat, lon) < TYPY[typ][1]);
    if (z) { if (!z.ds.includes(d)) z.ds.push(d); z.ts = teraz; z.nz = (z.nz || []).filter(x => x !== d) }
    else { z = { id: Math.random().toString(36).slice(2, 10), t: typ, lat: +lat.toFixed(5), lon: +lon.toFixed(5), hd, ts: teraz, ds: [d], nz: [] }; lista.push(z) }
    if (zaufany(d, env) && !z.ds.includes('adm')) z.ds.push('adm');
    // nowy stały fotoradar, którego nie ma w OSM (aplikacja sprawdza to u siebie): po 2 różnych urządzeniach jedna notatka do OSM
    if (typ === 'fotoradar') { const bo = j.bo === true; z.bo = z.bo === undefined ? bo : (z.bo && bo) }
    let nota = false;
    if (typ === 'fotoradar' && z.ds.length >= 2 && z.bo && !z.nn) { z.nn = 1; nota = true }
    await zapisz(env, klucz, lista);
    if (nota) await wyslij(z);
    return odp({ ok: true, potwierdzone: z.ds.length >= TYPY[typ][2], ile: z.ds.length });
  } catch (e) { return odp({ ok: false }, 400) }
}

// Ocena istniejącego zgłoszenia: ok=true "nadal tam jest" (odświeża, liczy jako kolejne urządzenie), ok=false "już nie ma" (2 różne urządzenia usuwają).
export async function ocen(req, env) {
  try {
    if (!env.KV) return odp({ ok: false }, 503);
    const j = JSON.parse(await req.text()), d = dev(j.d), id = String(j.id || '').slice(0, 12), lat = +j.lat, lon = +j.lon;
    if (d.length < 6 || !id || !(lat > -90 && lat < 90)) return odp({ ok: false }, 400);
    if (!(await limit(d))) return odp({ ok: false, blad: 'limit' }, 429);
    const klucz = kr(lat, lon), teraz = Date.now(); let lista = (await czytaj(env, klucz)).filter(z => TYPY[z.t] && zywe(z, teraz));
    const z = lista.find(x => x.id === id); if (!z) return odp({ ok: true });
    if (j.ok) { if (!z.ds.includes(d)) z.ds.push(d); z.ts = teraz; z.nz = (z.nz || []).filter(x => x !== d) }
    else { if (!(z.nz || (z.nz = [])).includes(d)) z.nz.push(d); if (zaufany(d, env) && !z.nz.includes('adm')) z.nz.push('adm'); if (z.nz.length >= 2) lista = lista.filter(x => x !== z) }
    await zapisz(env, klucz, lista);
    return odp({ ok: true });
  } catch (e) { return odp({ ok: false }, 400) }
}

// GET /zgloszenia?lat=&lon= : potwierdzone zgłoszenia w promieniu ok. 45 km (kratki 3x3 wokół punktu)
export async function lista(u, env) {
  try {
    if (!env.KV) return odp({ z: [] });
    const lat = +u.searchParams.get('lat'), lon = +u.searchParams.get('lon'); if (!(lat > -90 && lat < 90 && lon > -180 && lon < 180)) return odp({ z: [] }, 400);
    const teraz = Date.now(), a = Math.floor(lat / KRATKA), b = Math.floor(lon / KRATKA), out = [];
    const czesci = await Promise.all([-1, 0, 1].flatMap(da => [-1, 0, 1].map(db => czytaj(env, (a + da) + ':' + (b + db)))));
    for (const l of czesci) for (const z of l) if (TYPY[z.t] && zywe(z, teraz) && z.ds.length >= TYPY[z.t][2] && dist(lat, lon, z.lat, z.lon) < 45000) out.push({ id: z.id, t: z.t, lat: z.lat, lon: z.lon, hd: z.hd, ts: z.ts, n: z.ds.length });
    return new Response(JSON.stringify({ z: out }), { headers: { ...CORS, 'Cache-Control': 'public, max-age=45' } });
  } catch (e) { return odp({ z: [] }) }
}
