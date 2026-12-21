// "Fałszywy fotoradar": kierowcy zgłaszają, że fotoradar z OpenStreetMap nie istnieje.
// Po zgłoszeniu przez 2 RÓŻNE urządzenia: (1) aplikacja przestaje go pokazywać wszystkim, (2) wysyłamy RAZ zwykłą notatkę (Notes) do OpenStreetMap,
// żeby lokalni mapujący sprawdzili i poprawili mapę. Nic nie edytujemy w mapie automatycznie. Notatka nie wymaga konta.
const CORS = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json' };
const KRATKA = 0.2, MAX = 300, LIMIT = 20;
const kr = (lat, lon) => Math.floor(lat / KRATKA) + ':' + Math.floor(lon / KRATKA);
const dev = s => String(s || '').replace(/[^a-z0-9]/gi, '').slice(0, 12);
const odp = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: CORS });
async function limit(d) {
  try { if (typeof caches === 'undefined') return true; const c = caches.default, k = new Request('https://fkrl.local/' + d + '/' + Math.floor(Date.now() / 3600e3)), r = await c.match(k), n = (r ? +(await r.text()) || 0 : 0) + 1; await c.put(k, new Response(String(n), { headers: { 'Cache-Control': 'max-age=3700' } })); return n <= LIMIT } catch (e) { return true }
}
async function czytaj(env, k) { try { return JSON.parse((await env.KV.get('fk:' + k)) || '[]') } catch (e) { return [] } }
async function zapisz(env, k, l) { await env.KV.put('fk:' + k, JSON.stringify(l.slice(-MAX)), { expirationTtl: 400 * 86400 }) }

// zaufane urządzenia (właściciel aplikacji): lista numerów w ukrytej zmiennej ADMIN_IDS na serwerze, nie w kodzie
export const zaufany = (d, env) => !!(env && env.ADMIN_IDS) && String(env.ADMIN_IDS).split(/[,\s]+/).map(dev).filter(x => x.length >= 6).includes(d);

async function notatka(z) {
  try {
    const tekst = 'Skrzydlata Navi (aplikacja dla kierowców): 2 różnych kierowców zgłosiło, że fotoradaru tu nie ma (węzeł OSM ' + z.id + '). Prosimy o weryfikację na miejscu. / '
      + 'Two different drivers using a navigation app report that the speed camera mapped here (node ' + z.id + ') does not exist. Please verify on the ground.';
    const r = await fetch('https://api.openstreetmap.org/api/0.6/notes.json', { method: 'POST', headers: { 'User-Agent': 'SkrzydlataNavi/1.0 (notes from drivers; contact via app privacy page)', 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'lat=' + z.lat + '&lon=' + z.lon + '&text=' + encodeURIComponent(tekst) });
    return r.ok;
  } catch (e) { return false }
}

export async function notatkaNowy(z) {
  try {
    const tekst = 'Skrzydlata Navi (aplikacja dla kierowców): 2 różnych kierowców zgłosiło w tym miejscu stały fotoradar, którego nie ma w mapie. Prosimy o weryfikację na miejscu. / '
      + 'Two different drivers using a navigation app report a fixed speed camera here that is missing from the map. Please verify on the ground and map it (highway=speed_camera) if it exists.';
    const r = await fetch('https://api.openstreetmap.org/api/0.6/notes.json', { method: 'POST', headers: { 'User-Agent': 'SkrzydlataNavi/1.0 (notes from drivers; contact via app privacy page)', 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'lat=' + z.lat + '&lon=' + z.lon + '&text=' + encodeURIComponent(tekst) });
    return r.ok;
  } catch (e) { return false }
}

export async function zglosz(req, env, wyslij = notatka) {
  try {
    if (!env.KV) return odp({ ok: false }, 503);
    const t = await req.text(); if (t.length > 400) return odp({ ok: false }, 413);
    const j = JSON.parse(t), d = dev(j.d), id = String(j.id || '').replace(/[^0-9]/g, '').slice(0, 15), lat = +j.lat, lon = +j.lon;
    if (d.length < 6 || !id || !(lat > -90 && lat < 90 && lon > -180 && lon < 180)) return odp({ ok: false }, 400);
    if (!(await limit(d))) return odp({ ok: false, blad: 'limit' }, 429);
    const k = kr(lat, lon), l = await czytaj(env, k);
    let z = l.find(x => x.id === id);
    if (!z) { z = { id, lat: +lat.toFixed(6), lon: +lon.toFixed(6), ds: [], n: 0 }; l.push(z) }
    if (!z.ds.includes(d)) z.ds.push(d);
    if (zaufany(d, env) && !z.ds.includes('adm')) z.ds.push('adm');
    let nowa = false;
    if (z.ds.length >= 2 && !z.n) { z.n = 1; nowa = true }
    await zapisz(env, k, l);
    if (nowa) await wyslij(z);
    return odp({ ok: true, ukryty: z.ds.length >= 2 });
  } catch (e) { return odp({ ok: false }, 400) }
}

// GET /falszywe?lat=&lon= : numery węzłów OSM ukryte (potwierdzone przez 2 urządzenia), kratki 3x3 wokół punktu
export async function lista(u, env) {
  try {
    if (!env.KV) return odp({ id: [] });
    const lat = +u.searchParams.get('lat'), lon = +u.searchParams.get('lon'); if (!(lat > -90 && lat < 90 && lon > -180 && lon < 180)) return odp({ id: [] }, 400);
    const a = Math.floor(lat / KRATKA), b = Math.floor(lon / KRATKA), out = [];
    const cz = await Promise.all([-1, 0, 1].flatMap(da => [-1, 0, 1].map(db => czytaj(env, (a + da) + ':' + (b + db)))));
    for (const l of cz) for (const z of l) if (z.ds.length >= 2) out.push(z.id);
    return new Response(JSON.stringify({ id: out }), { headers: { ...CORS, 'Cache-Control': 'public, max-age=60' } });
  } catch (e) { return odp({ id: [] }) }
}
