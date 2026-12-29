import { PRYWATNOSC } from './prywatnosc.js';
import { REGULAMIN } from './regulamin.js';
import { zglosz, ocen, lista as zgLista } from './zgloszenia.js';
import { zglosz as fkZglosz, lista as fkLista, zaufany } from './falszywe.js';
import { weryfikuj as subWeryfikuj, wymagajSesji, platnosciWlaczone } from './subskrypcja.js';
// Skrzydlata Navi: serwer pośredniczący do TomToma (klucz ukryty) + kod źródeł zamknięć (używany w teście).
// GET /zamkniecia.json -> {"v": czas, "z": [...]}   (format jak tools/utrudnienia.py)
// GET /stan            -> stan każdego źródła (kiedy ostatnio się udało, ile pozycji, błąd)
// GET /trasa?p=lat,lon:lat,lon[:...]&t=40&h=4&s=2.55&l=16.5&ax=11.5&n=5&v=90&hz=1&tun=E&d=<id telefonu>
//                      -> {len, time, pts:[[lon,lat],...]} trasa ciężarówki z TomToma (klucz w sekrecie TOMTOM_KEY)
// GET /szukaj?q=...&lat=&lon=&d=<id telefonu> -> {wyniki:[{name, sub, lat, lon, typ}]} wyszukiwanie adresów i firm (TomTom Search)
//
// Pozycja z: {k: kraj, t: "pelne"|"zjazd"|"tir"|"lim", n: nazwa, w: [[od, do], ...] (unix, null = nieznane; [] = trwa),
//             p: [[lon, lat, kurs|null], ...], g?: {m: tony, n: nacisk osi t, h: wys. m, s: szer. m, l: dł. m}}
// Każde źródło osobno: jeśli jedno padnie, zostają jego ostatnie dobre dane (do 24 h).

const UA = { 'User-Agent': 'SkrzydlataNavi/1.0 (+https://github.com/ladrykdominik04-cyber/Mapy-ci-ar-wka)' };
const ZRODLA = { de: zrodloDe, lt: zrodloLt, es: zrodloEs, fi: zrodloFi, nl: zrodloNl, lu: zrodloLu, fr: zrodloFr };

export default {
  // Bez crona: zamknięcia dróg aplikacja bierze raz dziennie z GitHuba (zapas). Serwer służy do TomToma, działa na darmowym planie.
  async fetch(req, env, ctx) {
    const u = new URL(req.url);
    if (req.method === 'OPTIONS') return new Response(null, { headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Max-Age': '86400' } });
    if (u.pathname === '/prywatnosc' || u.pathname === '/privacy') return new Response(PRYWATNOSC, { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'max-age=3600' } });
    if (u.pathname === '/regulamin' || u.pathname === '/terms') return new Response(REGULAMIN, { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'max-age=3600' } });
    if (u.pathname === '/subskrypcja/weryfikuj' && req.method === 'POST') return subWeryfikuj(req, env, zaufany);
    if (u.pathname === '/trasa') { const z = (await wymagajSesji(req, env)) || await bramka(req, env, 'trasa', ['trasy'], 300); if (z) return z; ctx.waitUntil(zuzycie(env, 'trasy')); return trasaTomTom(u, env); }
    if (u.pathname === '/korki') { const z = (await wymagajSesji(req, env)) || await bramka(req, env, 'korki', ['trasy'], 450); if (z) return z; ctx.waitUntil(zuzycie(env, 'trasy')); return korkiTomTom(req, u, env); }
    if (u.pathname === '/szukaj') { const z = (await wymagajSesji(req, env)) || await bramka(req, env, 'szukaj', ['szukaj', 'geokod'], 750); if (z) return z; return szukajTomTom(u, env, ctx); }
    if (u.pathname === '/pogoda') return pogoda(u, ctx);
    // Ustawienia aplikacji zmieniane z serwera (bez nowej wersji): co ile minut korki itd.
    if (u.pathname === '/konfig') return new Response(JSON.stringify({ ...KONFIG, platnosci: platnosciWlaczone(env) }), { headers: { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json', 'Cache-Control': 'max-age=600' } });
    if (u.pathname === '/stan') return new Response(JSON.stringify({ ok: true, tomtom: !!env.TOMTOM_KEY, zuzycie: await zuzycieStan(env) }), { headers: { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json' } });
    // Pośrednicy do darmowych usług OSM (z pamięcią podręczną i identyfikacją aplikacji, zamiast zapytań z każdego telefonu osobno)
    if (u.pathname === '/photon') return osmPosrednik(req, 'https://photon.komoot.io/api/' + u.search, 3600, 'osm', 1500);
    if (u.pathname === '/nominatim') return osmPosrednik(req, 'https://nominatim.openstreetmap.org/search' + u.search, 86400, 'osm', 1500);
    if (u.pathname === '/overpass' && req.method === 'POST') return overpassPosrednik(req);
    // Anonimowe dzienne liczniki zużycia z aplikacji (tylko liczby, bez pozycji i tras) oraz odczyt dnia dla automatu raportów
    if (u.pathname === '/uzycie' && req.method === 'POST') return uzycieZapisz(req, env);
    if (u.pathname === '/zgloszenie' && req.method === 'POST') return zglosz(req, env);
    if (u.pathname === '/zgloszenie/ocena' && req.method === 'POST') return ocen(req, env);
    if (u.pathname === '/zgloszenia') return zgLista(u, env);
    if (u.pathname === '/falszywy' && req.method === 'POST') return fkZglosz(req, env);
    if (u.pathname === '/falszywe') return fkLista(u, env);
    if (u.pathname === '/raport') return raportDnia(req, u, env);
    return new Response('Skrzydlata Navi: /trasa, /korki, /szukaj', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  },
};

// Start: pełna jakość (korki co 10 min do końca trasy). Przy większej liczbie użytkowników stopniowo zwiększać korkiMin / korkiSpokMin / korkiKoniecMin.
const KONFIG = { korkiMin: 10, korkiSpokMin: 10, korkiKoniecMin: 0 };

// Zużycie TomToma w miesiącu (pule: trasy = Routing, szukaj = Search, geokod = Geocoding).
// Liczymy w pamięci podręcznej centrum danych i co 20 zapytań dopisujemy do KV (mało zapisów, wynik przybliżony ±20 na centrum).
const PULE = { trasy: 20000, szukaj: 2500, geokod: 20000 };
export async function zuzycie(env, pula, ctx) {
  try {
    if (typeof caches === 'undefined' || !env.KV) return;
    const mies = new Date().toISOString().slice(0, 7), c = caches.default, k = new Request('https://zuzycie.local/' + mies + '/' + pula);
    const r = await c.match(k), ile = (r ? +(await r.text()) || 0 : 0) + 1;
    if (ile >= 20) {
      const zap = (async () => { const kk = 'uz:' + mies + ':' + pula; const v = +(await env.KV.get(kk)) || 0; await env.KV.put(kk, String(v + ile), { expirationTtl: 3600 * 24 * 100 }); })();
      if (ctx) ctx.waitUntil(zap); else await zap;
      await c.put(k, new Response('0', { headers: { 'Cache-Control': 'max-age=3000000' } }));
    } else await c.put(k, new Response(String(ile), { headers: { 'Cache-Control': 'max-age=3000000' } }));
  } catch (e) {}
}
async function zuzycieStan(env) {
  const mies = new Date().toISOString().slice(0, 7), out = { miesiac: mies };
  for (const p of Object.keys(PULE)) { const v = env.KV ? +(await env.KV.get('uz:' + mies + ':' + p)) || 0 : 0; out[p] = { uzyte: v, limit: PULE[p], proc: Math.round(v * 100 / PULE[p]) }; }
  return out;
}

// Bezpieczniki: (1) limit dzienny na adres IP (numerek telefonu podaje sam telefon, więc sam nie chroni), (2) twardy stop, gdy darmowa pula TomToma w miesiącu
// dojdzie do 95% (żeby nic nie przekroczyło puli i nie zaczęło kosztować). Stan puli sprawdzamy w KV nie częściej niż co 5 minut na centrum danych.
export async function bramka(req, env, nazwa, pule, limitIp) {
  const bl = (m) => new Response(JSON.stringify({ blad: m }), { status: 429, headers: { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
  const ip = req.headers.get('CF-Connecting-IP') || 'brak';
  if (!(await policz('ip:' + nazwa + ':' + new Date().toISOString().slice(0, 10) + ':' + ip, limitIp))) return bl('limit dzienny (adres)');
  try {
    if (typeof caches === 'undefined' || !env.KV) return null;
    const mies = new Date().toISOString().slice(0, 7), c = caches.default;
    for (const p of pule) {
      const k = new Request('https://licznik.local/pula/' + mies + '/' + p), r = await c.match(k);
      let blok;
      if (r) blok = (await r.text()) === '1';
      else {
        const v = +(await env.KV.get('uz:' + mies + ':' + p)) || 0;
        blok = v >= PULE[p] * 0.95;
        await c.put(k, new Response(blok ? '1' : '0', { headers: { 'Cache-Control': 'max-age=300' } }));
      }
      if (blok) return bl('darmowa pula wyczerpana, spróbuj później');
    }
  } catch (e) {}
  return null;
}

// Licznik dzienny na telefon w pamięci podręcznej Cloudflare (darmowa, bez limitu zapisów; liczy w obrębie jednego centrum danych, na ochronę wystarczy)
export async function policz(kl, limit) {
  if (typeof caches === 'undefined') return true;
  const c = caches.default, k = new Request('https://licznik.local/' + encodeURIComponent(kl));
  const r = await c.match(k), ile = r ? +(await r.text()) || 0 : 0;
  if (ile >= limit) return false;
  await c.put(k, new Response(String(ile + 1), { headers: { 'Cache-Control': 'max-age=172800' } }));
  return true;
}

export async function odswiez(env) {
  const teraz = Math.floor(Date.now() / 1000);
  const stan = JSON.parse((await env.KV.get('stan')) || '{}');
  const wyniki = await Promise.allSettled(Object.entries(ZRODLA).map(async ([k, f]) => [k, await f(teraz)]));
  let wszystko = [];
  for (let i = 0; i < wyniki.length; i++) {
    const k = Object.keys(ZRODLA)[i], r = wyniki[i];
    if (r.status === 'fulfilled' && Array.isArray(r.value[1])) {
      const lista = r.value[1];
      await env.KV.put('src:' + k, JSON.stringify({ t: teraz, z: lista }));
      stan[k] = { ok: teraz, ile: lista.length, blad: null };
      wszystko = wszystko.concat(lista);
    } else {
      stan[k] = { ...(stan[k] || {}), blad: String(r.reason && r.reason.message || r.reason).slice(0, 200), proba: teraz };
      const stare = JSON.parse((await env.KV.get('src:' + k)) || 'null');
      if (stare && teraz - stare.t < 24 * 3600) wszystko = wszystko.concat(stare.z);
    }
  }
  const z = filtruj(wszystko, teraz);
  await env.KV.put('z', JSON.stringify({ v: new Date(teraz * 1000).toISOString().slice(0, 19) + 'Z', z }));
  await env.KV.put('stan', JSON.stringify(stan));
  return { z, stan };
}

// okna: bez zakończonych i bez zaczynających się później niż za 48 h; bez duplikatów
export function filtruj(lista, teraz) {
  const out = [], byly = new Set();
  for (const z of lista) {
    if (!z.p || !z.p.length) continue;
    const klucz = z.n + '|' + z.p[0][0] + ',' + z.p[0][1];
    if (byly.has(klucz)) continue;
    byly.add(klucz);
    if (z.w && z.w.length) {
      z.w = z.w.filter(o => !(o[1] && o[1] < teraz) && !(o[0] && o[0] > teraz + 48 * 3600));
      if (!z.w.length) continue;
    }
    out.push(z);
  }
  return out;
}

// ---------- wspólne ----------
async function pobierz(url, typ = 'json', proby = 3) {
  for (let i = 0; ; i++) {
    try {
      const r = await fetch(url, { headers: UA, cf: { cacheTtl: 0 } });
      if (!r.ok) throw new Error('HTTP ' + r.status + ' ' + url);
      return typ === 'json' ? await r.json() : await r.text();
    } catch (e) {
      if (i >= proby - 1) throw e;
      await new Promise(s => setTimeout(s, 1500 * (i + 1)));
    }
  }
}
const R = Math.PI / 180;
function kurs(a, b) {
  const y = Math.sin((b[0] - a[0]) * R) * Math.cos(b[1] * R);
  const x = Math.cos(a[1] * R) * Math.sin(b[1] * R) - Math.sin(a[1] * R) * Math.cos(b[1] * R) * Math.cos((b[0] - a[0]) * R);
  return Math.round((Math.atan2(y, x) / R + 360) % 360);
}
// do 3 punktów (25%, 50%, 75% linii) z kursem jazdy
function punkty(coords, zKursem = true) {
  const c = coords.filter(x => x && x.length >= 2).map(x => [+x[0], +x[1]]);
  if (c.length < 2) return [];
  const n = c.length, f = n < 4 ? [0.5] : [0.25, 0.5, 0.75];
  return f.map(q => {
    const i = Math.min(n - 2, Math.max(0, Math.floor(q * (n - 1)))), a = c[i], b = c[i + 1];
    return [+((a[0] + b[0]) / 2).toFixed(6), +((a[1] + b[1]) / 2).toFixed(6), zKursem ? kurs(a, b) : null];
  });
}
const iso = s => { if (!s) return null; const t = Date.parse(s); return isNaN(t) ? null : Math.floor(t / 1000); };
// czas lokalny w strefie tz -> unix
function lokalnie(y, mo, d, h, mi, tz) {
  const zgad = Date.UTC(y, mo - 1, d, h, mi) / 1000;
  const P = {};
  new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' })
    .formatToParts(new Date(zgad * 1000)).forEach(x => P[x.type] = +x.value);
  const off = (Date.UTC(P.year, P.month - 1, P.day, P.hour % 24, P.minute) / 1000) - zgad;
  return zgad - off;
}
async function poKolei(lista, ile, f) {
  const out = []; let i = 0;
  await Promise.all(Array.from({ length: ile }, async () => { while (i < lista.length) { const j = i++; out[j] = await f(lista[j]); } }));
  return out;
}

// ---------- Niemcy: Die Autobahn GmbH (verkehr.autobahn.de), autostrady ----------
function oknaDe(desc) {
  const D = '(\\d{2})\\.(\\d{2})\\.(\\d{2,4})', H = '(\\d{1,2}):(\\d{2})';
  const ts = (d, m, y, h, mi) => lokalnie(+y + (y.length === 2 ? 2000 : 0), +m, +d, +h === 24 ? 23 : +h, +h === 24 ? 59 : +mi, 'Europe/Berlin') + (+h === 24 ? 60 : 0);
  const out = []; let beg = null, end = null;
  for (const linia of desc || []) {
    const s = String(linia);
    for (const m of s.matchAll(new RegExp(D + '\\s+(?:von\\s+)?' + H + '\\s+bis\\s+(?:zum\\s+)?' + D + '\\s+(?:um\\s+)?' + H, 'g')))
      out.push([ts(m[1], m[2], m[3], m[4], m[5]), ts(m[6], m[7], m[8], m[9], m[10])]);
    for (const m of s.matchAll(new RegExp(D + '\\s+von\\s+' + H + '\\s+bis\\s+' + H + '(?!\\S*\\.\\d)', 'g'))) {
      const a = ts(m[1], m[2], m[3], m[4], m[5]); let b = ts(m[1], m[2], m[3], m[6], m[7]);
      if (b <= a) b += 86400;
      if (!out.some(o => o[0] === a)) out.push([a, b]);
    }
    let m = s.match(new RegExp('Beginn:\\s*' + D + '\\s*um\\s*' + H)); if (m) beg = ts(m[1], m[2], m[3], m[4], m[5]);
    m = s.match(new RegExp('Ende:\\s*' + D + '\\s*um\\s*' + H)); if (m) end = ts(m[1], m[2], m[3], m[4], m[5]);
  }
  if (!out.length && (beg || end)) out.push([beg, end]);
  return out;
}
async function zrodloDe() {
  const baza = 'https://verkehr.autobahn.de/o/autobahn';
  const drogi = ((await pobierz(baza + '/')).roads || []).map(d => d.trim()).filter(Boolean);
  const out = []; let bledy = 0;
  await poKolei(drogi, 8, async d => {
    let j; try { j = await pobierz(`${baza}/${encodeURIComponent(d)}/services/closure`, 'json', 2); } catch (e) { bledy++; return; }
    for (const it of j.closure || []) {
      const dt = it.display_type || '';
      if (!['CLOSURE', 'CLOSURE_ENTRY_EXIT'].includes(dt) && !dt.startsWith('CLOSURE_LOAD')) continue;
      let geo = (it.geometry || {}).coordinates || [];
      if (geo.length && Array.isArray(geo[0][0])) geo = geo.reduce((a, b) => b.length > a.length ? b : a, []);
      let p = punkty(geo);
      if (!p.length) { const q = String(it.point || '').split(',').map(Number); if (q.length >= 2 && !isNaN(q[0])) p = [[q[0], q[1], null]]; else continue; }
      if (dt === 'CLOSURE_ENTRY_EXIT') p = p.slice(0, 1);
      let w = oknaDe(it.description);
      const przyszle = it.future === true || it.future === 'true';
      if (!w.length && przyszle) continue;  // przyszłe bez godzin: nie blokujemy na zapas
      if (!w.length && it.startTimestamp) w = [[iso(it.startTimestamp), null]];
      out.push({ k: 'de', t: dt === 'CLOSURE' ? 'pelne' : dt.startsWith('CLOSURE_LOAD') ? 'tir' : 'zjazd',
        n: [it.title, it.subtitle].filter(Boolean).join(' ').trim().slice(0, 120), w, p });
    }
  });
  if (bledy > drogi.length / 2) throw new Error('de: za dużo błędów ' + bledy + '/' + drogi.length);
  return out;
}

// ---------- Litwa: restrictions.eismoinfo.lt (Via Lietuva) ----------
async function zrodloLt() {
  const j = await pobierz('https://restrictions.eismoinfo.lt/');
  const out = [];
  const KL = { weightLimit: 'm', heightLimit: 'h', widthLimit: 's', axleLoadLimit: 'n', axleWeightLimit: 'n', lengthLimit: 'l' };
  for (const it of j) {
    const loc = it.location || {}, nums = String(loc.polyline || '').trim().split(/\s+/).map(Number);
    const coords = []; for (let i = 0; i + 1 < nums.length; i += 2) coords.push([nums[i + 1], nums[i]]);  // "lat lon"
    if (coords.length < 2) continue;
    let pel = false; const g = {};
    for (const r of it.restrictions || []) {
      const tt = r.transportType || 'All';
      if (!['All', 'HGV', 'Heavy', 'Truck', 'Trucks', 'heavyGoodsVehicle'].includes(tt)) continue;
      if (r.restrictionType === 'roadClosed') pel = true;
      else if (r.value && KL[r.restrictionType]) g[KL[r.restrictionType]] = +r.value;
    }
    if (!pel && !Object.keys(g).length) continue;
    const d = loc.direction || '';
    const p = ['POSITIVE', 'FORWARD', 'ONE_DIRECTION'].includes(d) ? punkty(coords) : ['NEGATIVE', 'BACKWARD'].includes(d) ? punkty(coords.slice().reverse()) : punkty(coords, false);
    const z = { k: 'lt', t: pel ? 'pelne' : 'lim', n: ((it.shortDescription || '') + ' ' + (loc.street || '')).trim().slice(0, 120), w: [[iso(it.startTime), iso(it.endTime)]], p };
    if (!pel) z.g = g;
    out.push(z);
  }
  return out;
}

// ---------- Hiszpania: DGT DATEX II v3.6 (bez Kraju Basków i Katalonii) ----------
async function zrodloEs() {
  const x = await pobierz('https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v36.xml', 'text');
  const tag = (s, n) => { const m = s.match(new RegExp('<(?:\\w+:)?' + n + '\\b[^>]*>([^<]*)<')); return m ? m[1].trim() : ''; };
  const blok = (s, n) => { const m = s.match(new RegExp('<(?:\\w+:)?' + n + '\\b[\\s\\S]*?</(?:\\w+:)?' + n + '>')); return m ? m[0] : ''; };
  const out = [];
  for (const m of x.matchAll(/<(?:\w+:)?situationRecord\b[\s\S]*?<\/(?:\w+:)?situationRecord>/g)) {
    const sr = m[0], mt = tag(sr, 'roadOrCarriagewayOrLaneManagementType');
    if (mt !== 'roadClosed' && mt !== 'carriagewayClosures') continue;
    const vt = [...sr.matchAll(/<(?:\w+:)?vehicleType>([^<]*)</g)].map(v => v[1]);
    if (vt.length && !vt.some(v => ['anyVehicle', 'lorry', 'heavyGoodsVehicle', 'articulatedVehicle', 'goodsVehicle'].includes(v))) continue;
    if (tag(sr, 'validityStatus') === 'suspended') continue;
    const pt = n => { const b = blok(sr, n); const la = tag(b, 'latitude'), lo = tag(b, 'longitude'); return la && lo ? [+lo, +la] : null; };
    const a = pt('from'), b = pt('to');
    if (!a || !b) continue;
    const kier = tag(sr, 'tpegDirectionRoad') || tag(sr, 'tpegDirection'), obie = ['both', 'allDirections', 'bothWays', ''].includes(kier);
    if (mt === 'carriagewayClosures' && obie) continue;  // jedna jezdnia, ale nie wiadomo która
    const coords = [a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], b];
    out.push({ k: 'es', t: 'pelne', n: (tag(sr, 'roadName') + ' ' + tag(sr, 'municipality')).trim().slice(0, 120),
      w: [[iso(tag(sr, 'overallStartTime')), iso(tag(sr, 'overallEndTime'))]], p: punkty(coords, !obie) });
  }
  return out;
}

// ---------- Finlandia: Digitraffic (Fintraffic), Simple JSON ----------
const DNI_EN = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
function oknaFi(faza, teraz) {
  const td = faza.timeAndDuration || {}, a = iso(td.startTime), b = iso(td.endTime), wh = faza.workingHours || [];
  if (!wh.length) return [[a, b]];
  const out = [];
  for (let dz = -1; dz < 3; dz++) {
    const P = {};
    new Intl.DateTimeFormat('en-US', { timeZone: 'Europe/Helsinki', year: 'numeric', month: 'numeric', day: 'numeric', weekday: 'long' })
      .formatToParts(new Date((teraz + dz * 86400) * 1000)).forEach(x => P[x.type] = x.value);
    for (const w of wh) {
      if (w.weekday !== P.weekday) continue;
      const [h1, m1] = String(w.startTime || '').split(':').map(Number), [h2, m2] = String(w.endTime || '').split(':').map(Number);
      if (isNaN(h1) || isNaN(h2)) continue;
      const s = lokalnie(+P.year, +P.month, +P.day, h1, m1, 'Europe/Helsinki');
      let e = lokalnie(+P.year, +P.month, +P.day, h2 % 24, m2, 'Europe/Helsinki'); if (e <= s) e += 86400;
      if ((a == null || e >= a) && (b == null || s <= b)) out.push([Math.max(s, a ?? s), Math.min(e, b ?? e)]);
    }
  }
  return out;
}
async function zrodloFi(teraz) {
  const out = [];
  for (const sc of ['roadworks', 'traffic-announcements', 'weight-restrictions']) {
    const j = await pobierz('https://tie.digitraffic.fi/api/traffic-message/v2/' + sc);
    for (const f of j.features || []) {
      const g = f.geometry || {};
      const coords = g.type === 'MultiLineString' ? (g.coordinates || []).reduce((a, b) => b.length > a.length ? b : a, []) : g.type === 'LineString' ? g.coordinates || [] : [];
      if (coords.length < 2) continue;
      for (const an of (f.properties || {}).announcements || []) {
        let pel = false, okna = []; const lim = {};
        for (const c of an.features || []) {
          const nm = c.name || '';
          if (/^tie (on )?suljettu/i.test(nm)) pel = true;
          if (sc === 'weight-restrictions' && c.quantity && /^(t|tonni|tonnia)$/i.test(c.unit || '')) lim.m = +c.quantity;
        }
        const td = an.timeAndDuration || {}, ogolne = [[iso(td.startTime), iso(td.endTime)]];
        let maFazy = false;
        for (const faza of an.roadWorkPhases || []) {
          if ((faza.restrictions || []).length) maFazy = true;
          if ((faza.restrictions || []).some(r => ['road closed', 'road_closed', 'closed', 'road closure'].includes(String(r.type || '').toLowerCase()))) { pel = true; okna = okna.concat(oknaFi(faza, teraz)); }
        }
        if (!pel && !lim.m) continue;
        if (!okna.length && !maFazy) okna = ogolne;
        if (!okna.length) continue;  // tylko w godzinach pracy, a w najbliższych dniach ich nie ma
        const kier = (((an.locationDetails || {}).roadAddressLocation) || {}).direction;
        const z = { k: 'fi', t: pel ? 'pelne' : 'lim', n: (an.title || '').slice(0, 120), w: okna,
          p: (!kier || kier === 'both' || kier === 'unknown') ? punkty(coords, false) : punkty(kier === 'pos' ? coords : coords.slice().reverse()) };
        if (!pel) z.g = lim;
        out.push(z);
      }
    }
  }
  return out;
}


// ---------- TomTom: trasa dla ciężarówki (klucz ukryty, limit dzienny na telefon) ----------
const LIMIT_DZIENNY = 60;
export async function trasaTomTom(u, env) {
  const nag = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
  const blad = (s, m) => new Response(JSON.stringify({ blad: m }), { status: s, headers: nag });
  if (!env.TOMTOM_KEY) return blad(503, 'brak klucza');
  const p = (u.searchParams.get('p') || '').split(':').map(x => x.split(',').map(Number)).filter(x => x.length === 2 && x.every(isFinite));
  if (p.length < 2 || p.length > 25) return blad(400, 'zle punkty');
  const d = (u.searchParams.get('d') || 'anon').replace(/[^\w-]/g, '').slice(0, 40);
  if (!(await policz('lim:' + new Date().toISOString().slice(0, 10) + ':' + d, LIMIT_DZIENNY))) return blad(429, 'limit dzienny');
  const par = parametryAuta(u, env);
  const zPasami = u.searchParams.get('g') === '1';
  const budujUrl = pr => 'https://api.tomtom.com/routing/1/calculateRoute/' + p.map(x => x[0].toFixed(6) + ',' + x[1].toFixed(6)).join(':') + '/json?' + pr;
  const t0 = Date.now();
  let j;
  try {
    let r, pr = par;
    if (zPasami) { pr = new URLSearchParams(par); pr.append('sectionType', 'lanes'); }
    r = await fetch(budujUrl(pr)); j = await r.json();
    if (!r.ok && zPasami) { r = await fetch(budujUrl(par)); j = await r.json(); }  // klucz bez pasów ruchu: liczymy bez nich
    if (!r.ok) return blad(502, (j.detailedError && j.detailedError.message) || ('HTTP ' + r.status));
  }
  catch (e) { return blad(502, String(e.message || e)); }
  const tr = j.routes && j.routes[0];
  if (!tr) return blad(502, 'brak trasy');
  const w = u.searchParams.get('g') === '1' ? wskazowkiTT(tr) : { pts: punktyTT(tr) };
  return new Response(JSON.stringify({ len: tr.summary.lengthInMeters, time: tr.summary.travelTimeInSeconds, korki: tr.summary.trafficDelayInSeconds || 0, ms: Date.now() - t0, ...w }), { headers: nag });
}

// Pełna trasa TomToma do prowadzenia: punkty + manewry (indeksy w pts) + odcinki autostrad
function wskazowkiTT(tr) {
  const all = [];
  for (const leg of tr.legs || []) for (const pt of leg.points || []) all.push([+pt.longitude.toFixed(6), +pt.latitude.toFixed(6)]);
  const ins = (tr.guidance && tr.guidance.instructions) || [];
  const wazne = new Set(ins.map(x => x.pointIndex));
  for (const sc of tr.sections || []) { wazne.add(sc.startPointIndex); wazne.add(sc.endPointIndex); }
  const map = new Array(all.length), pts = [];
  for (let i = 0; i < all.length; i++) {
    const o = pts[pts.length - 1], q = all[i];
    if (!o || wazne.has(i) || i === all.length - 1 || Math.abs(o[0] - q[0]) + Math.abs(o[1] - q[1]) > 0.00015) pts.push(q);
    map[i] = pts.length - 1;
  }
  const ix = i => map[Math.max(0, Math.min(all.length - 1, i | 0))];
  const man = ins.map(x => ({ m: x.maneuver, i: ix(x.pointIndex), o: x.routeOffsetInMeters, s: x.travelTimeInSeconds, st: x.street || '', rn: x.roadNumbers || [],
    sp: x.signpostText || '', ex: x.exitNumber || '', rx: x.roundaboutExitNumber || 0, jt: x.junctionType || '', a: x.turnAngleInDecimalDegrees }));
  const sek = t => (tr.sections || []).filter(sc => sc.sectionType === t);
  const mw = sek('MOTORWAY').map(sc => [ix(sc.startPointIndex), ix(sc.endPointIndex)]);
  const sl = sek('SPEED_LIMIT').filter(sc => sc.maxSpeedLimitInKmh > 0).map(sc => [ix(sc.startPointIndex), ix(sc.endPointIndex), sc.maxSpeedLimitInKmh]);
  // pasy ruchu: odcinki kończące się przy manewrze (kierunki pasów + zalecane)
  const ln = sek('LANES').map(sc => ({ e: ix(sc.endPointIndex), l: (sc.lanes || []).map(x => ({ d: x.directions || [], f: x.follow || '' })) })).filter(x => x.l.length > 1);
  const ur = sek('URBAN').map(sc => [ix(sc.startPointIndex), ix(sc.endPointIndex)]);
  const kr = sek('COUNTRY').map(sc => [ix(sc.startPointIndex), ix(sc.endPointIndex), sc.countryCode || '']);
  return { pts, man, mw, sl, ur, kr, ln };
}

function punktyTT(tr) {
  const pts = [];
  for (const leg of tr.legs || []) for (const pt of leg.points || []) {
    const q2 = [+pt.longitude.toFixed(5), +pt.latitude.toFixed(5)], o = pts[pts.length - 1];
    if (!o || Math.abs(o[0] - q2[0]) + Math.abs(o[1] - q2[1]) > 0.0004) pts.push(q2);  // ok. co 30-40 m
  }
  return pts;
}

function parametryAuta(u, env) {
  const q = (k, def) => { const v = parseFloat(u.searchParams.get(k)); return isFinite(v) && v > 0 ? v : def; };
  const m = u.searchParams.get('m'), tryb = m === 'bus' ? 'bus' : m === 'van' ? 'van' : 'truck';  // typ pojazdu: ciężarówka / autobus / dostawczak
  const par = new URLSearchParams({
    travelMode: tryb, routeType: 'fastest', traffic: 'true', vehicleCommercial: 'true',
    vehicleWeight: String(Math.round(q('t', 40) * 1000)), vehicleAxleWeight: String(Math.round(q('ax', 11.5) * 1000)),
    vehicleNumberOfAxles: String(Math.round(q('n', 5))), vehicleLength: String(q('l', 16.5)), vehicleWidth: String(q('s', 2.55)),
    vehicleHeight: String(q('h', 4)), vehicleMaxSpeed: String(Math.round(q('v', 90))), key: env.TOMTOM_KEY,
  });
  if (tryb === 'truck' && u.searchParams.get('hz') === '1') par.set('vehicleLoadType', 'otherHazmatGeneral');
  if (u.searchParams.get('g') === '1') { par.set('instructionsType', 'coded'); for (const t of ['motorway', 'speedLimit', 'urban', 'country']) par.append('sectionType', t); }
  const hd = parseFloat(u.searchParams.get('hd')); if (isFinite(hd)) par.set('vehicleHeading', String(Math.round((hd % 360 + 360) % 360)));  // kierunek jazdy na starcie
  const tun = (u.searchParams.get('tun') || '').toUpperCase();
  if (tryb === 'truck' && /^[BCDE]$/.test(tun)) par.set('vehicleAdrTunnelRestrictionCode', tun);
  const av = []; if (u.searchParams.get('tolls') === '1') av.push('tollRoads'); if (u.searchParams.get('ferry') === '1') av.push('ferries'); if (u.searchParams.get('hw') === '1') av.push('motorways'); if (u.searchParams.get('unp') === '1') av.push('unpavedRoads');
  for (const a of av) par.append('avoid', a);
  return par;
}

// ---------- TomTom w czasie jazdy: nasza trasa (punkty) -> czas z korkami + ewentualnie lepsza droga ----------
// POST /korki?d=<id>&t=..&h=.. (parametry auta jak /trasa), treść: {"pts":[[lon,lat],...]} (pozostała część naszej trasy, co ok. 250 m)
// -> {ref:{len,time,korki}, alt:{len,time,korki,pts}|null}
const LIMIT_KORKI = 90;
export async function korkiTomTom(req, u, env) {
  const nag = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
  const blad = (s, m) => new Response(JSON.stringify({ blad: m }), { status: s, headers: nag });
  if (!env.TOMTOM_KEY) return blad(503, 'brak klucza');
  if (req.method !== 'POST') return blad(405, 'tylko POST');
  let pts;
  try { pts = (JSON.parse(await req.text()).pts || []).filter(x => Array.isArray(x) && x.length >= 2 && isFinite(x[0]) && isFinite(x[1])); } catch (e) { return blad(400, 'zła treść'); }
  if (pts.length < 2 || pts.length > 5000) return blad(400, 'zle punkty');
  const d = (u.searchParams.get('d') || 'anon').replace(/[^\w-]/g, '').slice(0, 40);
  if (!(await policz('kk:' + new Date().toISOString().slice(0, 10) + ':' + d, LIMIT_KORKI))) return blad(429, 'limit dzienny');
  const par = parametryAuta(u, env);
  par.set('maxAlternatives', '1'); par.set('alternativeType', 'betterRoute'); par.set('minDeviationDistance', '1000');
  const a = pts[0], b = pts[pts.length - 1];
  const url = 'https://api.tomtom.com/routing/1/calculateRoute/' + a[1].toFixed(6) + ',' + a[0].toFixed(6) + ':' + b[1].toFixed(6) + ',' + b[0].toFixed(6) + '/json?' + par;
  const body = JSON.stringify({ supportingPoints: pts.map(p => ({ latitude: +(+p[1]).toFixed(5), longitude: +(+p[0]).toFixed(5) })) });
  const t0 = Date.now();
  let j;
  try { const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body }); j = await r.json(); if (!r.ok) return blad(502, (j.detailedError && j.detailedError.message) || (j.error && j.error.description) || ('HTTP ' + r.status)); }
  catch (e) { return blad(502, String(e.message || e)); }
  const rr = j.routes || [];
  if (!rr.length) return blad(502, 'brak trasy');
  const s = x => ({ len: x.summary.lengthInMeters, time: x.summary.travelTimeInSeconds, korki: x.summary.trafficDelayInSeconds || 0 });
  const alt = rr[1] ? { ...s(rr[1]), pts: punktyTT(rr[1]) } : null;
  return new Response(JSON.stringify({ ref: s(rr[0]), alt, ms: Date.now() - t0 }), { headers: nag });
}


// ---------- TomTom: wyszukiwanie adresów i firm (osobny limit dzienny na telefon) ----------
const LIMIT_SZUKAJ = 150;
export async function szukajTomTom(u, env, ctx) {
  const nag = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
  const blad = (s, m) => new Response(JSON.stringify({ blad: m }), { status: s, headers: nag });
  if (!env.TOMTOM_KEY) return blad(503, 'brak klucza');
  const q = (u.searchParams.get('q') || '').trim().slice(0, 120);
  if (q.length < 2) return blad(400, 'za krótko');
  const d = (u.searchParams.get('d') || 'anon').replace(/[^\w-]/g, '').slice(0, 40);
  if (!(await policz('sz:' + new Date().toISOString().slice(0, 10) + ':' + d, LIMIT_SZUKAJ))) return blad(429, 'limit dzienny');
  const par = new URLSearchParams({ key: env.TOMTOM_KEY, limit: '8', language: 'pl-PL', typeahead: 'false' });
  const lat = parseFloat(u.searchParams.get('lat')), lon = parseFloat(u.searchParams.get('lon'));
  if (isFinite(lat) && isFinite(lon)) { par.set('lat', lat.toFixed(4)); par.set('lon', lon.toFixed(4)); }
  const t0 = Date.now();
  let j, zrodlo = 'geokod';
  const licz = p => { const z = zuzycie(env, p, ctx); if (ctx) ctx.waitUntil(z); };
  // 1) Geokodowanie (osobna, 8× większa darmowa pula): adresy, miasta, kody pocztowe
  try {
    licz('geokod');
    const r = await fetch('https://api.tomtom.com/search/2/geocode/' + encodeURIComponent(q) + '.json?' + par);
    if (r.ok) j = await r.json();
  } catch (e) {}
  const top = j && j.results && j.results[0], pewnosc = top ? (top.matchConfidence ? top.matchConfidence.score : null) : 0, pewny = top && (pewnosc == null ? (top.score || 0) >= 8 : pewnosc >= 0.7);
  // 2) Wyszukiwanie miejsc (stacje, firmy, parkingi) — gdy adres nie pasuje pewnie
  if (!pewny) {
    zrodlo = 'szukaj';
    try { licz('szukaj'); const r = await fetch('https://api.tomtom.com/search/2/search/' + encodeURIComponent(q) + '.json?' + par); j = await r.json(); if (!r.ok) return blad(502, 'HTTP ' + r.status); }
    catch (e) { return blad(502, String(e.message || e)); }
  }
  const wyniki = (j.results || []).map(x => {
    const a = x.address || {}, poi = x.poi || {};
    const nazwa = poi.name || [a.streetName, a.streetNumber].filter(Boolean).join(' ') || a.municipality || a.freeformAddress || 'Punkt';
    const sub = [poi.name ? [a.streetName, a.streetNumber].filter(Boolean).join(' ') : '', a.postalCode, a.municipality, a.country].filter(Boolean).join(', ');
    return { name: nazwa, sub, lat: x.position && x.position.lat, lon: x.position && x.position.lon, typ: x.type };
  }).filter(x => isFinite(x.lat) && isFinite(x.lon));
  return new Response(JSON.stringify({ wyniki, zrodlo, pewnosc, ms: Date.now() - t0 }), { headers: nag });
}


// ---------- Wspólny odczyt DATEX II (v2 i v3): Holandia (NDW), Luksemburg (CITA), Francja (Bison Futé) ----------
// Zamknięcie: roadClosed / closedPermanentlyForTheWinter (obie strony), carriagewayClosures (jedna jezdnia: tylko z przebiegiem linii),
// a w Luksemburgu także numberOfOperationalLanes = 0.
const POJAZDY_OK = ['anyVehicle', 'lorry', 'heavyGoodsVehicle', 'articulatedVehicle', 'goodsVehicle'];
export function datexZamkniecia(x, kraj, zeroPasow) {
  const tag = (s, n) => { const m = s.match(new RegExp('<(?:\\w+:)?' + n + '\\b[^>]*>([^<]*)<')); return m ? m[1].trim() : ''; };
  const blok = (s, n) => { const m = s.match(new RegExp('<(?:\\w+:)?' + n + '\\b[\\s\\S]*?</(?:\\w+:)?' + n + '>')); return m ? m[0] : ''; };
  const out = [];
  for (const m of x.matchAll(/<(?:\w+:)?situationRecord\b[\s\S]*?<\/(?:\w+:)?situationRecord>/g)) {
    const sr = m[0], mt = tag(sr, 'roadOrCarriagewayOrLaneManagementType');
    const zero = zeroPasow && tag(sr, 'numberOfOperationalLanes') === '0';
    const obieTyp = mt === 'roadClosed' || mt === 'closedPermanentlyForTheWinter';
    if (!obieTyp && mt !== 'carriagewayClosures' && !zero) continue;
    const vt = [...sr.matchAll(/<(?:\w+:)?vehicleType>([^<]*)</g)].map(v => v[1]);
    if (vt.length && !vt.some(v => POJAZDY_OK.includes(v))) continue;
    if (['suspended', 'inactive'].includes(tag(sr, 'validityStatus'))) continue;
    if (tag(sr, 'operatorActionStatus') === 'terminated') continue;
    // przebieg: gml posList (lat lon ...), albo punkty from/to, albo pojedynczy punkt
    let coords = [];
    const pl = tag(sr, 'posList');
    if (pl) { const n = pl.split(/\s+/).map(Number); for (let i = 0; i + 1 < n.length; i += 2) coords.push([n[i + 1], n[i]]); }
    if (coords.length < 2) {
      const pt = s => { const la = tag(s, 'latitude'), lo = tag(s, 'longitude'); return la && lo ? [+lo, +la] : null; };
      const a = pt(blok(sr, 'from')), b = pt(blok(sr, 'to'));
      if (a && b) coords = [a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], b];
      else { const p1 = pt(sr); if (p1) coords = [p1]; }
    }
    coords = coords.filter(c => isFinite(c[0]) && isFinite(c[1]));
    if (!coords.length) continue;
    const jednaJezdnia = mt === 'carriagewayClosures' || (zero && !obieTyp);
    let p;
    if (jednaJezdnia) { if (coords.length < 2) continue; p = punkty(coords); }  // jedna jezdnia: tylko gdy znamy kierunek
    else p = coords.length >= 2 ? punkty(coords, false) : [[+coords[0][0].toFixed(6), +coords[0][1].toFixed(6), null]];
    if (!p.length) continue;
    const opis = [...sr.matchAll(/<(?:\w+:)?value\b[^>]*>([^<]{3,80})</g)].map(v => v[1].trim()).filter(v => !/^(La mesure|DIR |true|false)/.test(v));
    const nazwa = [tag(sr, 'roadName') || tag(sr, 'roadNumber'), opis[0] || ''].filter(Boolean).join(' ').trim();
    out.push({ k: kraj, t: 'pelne', n: (nazwa || (mt === 'closedPermanentlyForTheWinter' ? 'Zamknięte na zimę' : 'Zamknięta droga')).slice(0, 120),
      w: [[iso(tag(sr, 'overallStartTime')), iso(tag(sr, 'overallEndTime'))]], p });
  }
  return out;
}
async function pobierzGz(url) {
  const r = await fetch(url, { headers: UA });
  if (!r.ok) throw new Error('HTTP ' + r.status + ' ' + url);
  const b = new Uint8Array(await r.arrayBuffer());
  if (b[0] === 0x1f && b[1] === 0x8b) return await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
  return new TextDecoder().decode(b);
}
async function zrodloNl() { return datexZamkniecia(await pobierzGz('https://opendata.ndw.nu/actueel_beeld.xml.gz'), 'nl', false); }
async function zrodloLu() { return datexZamkniecia(await pobierz('https://cita.lu/info_trafic/datex/situationrecord36', 'text'), 'lu', true); }
async function zrodloFr() { return datexZamkniecia(await pobierzGz('http://tipi.bison-fute.gouv.fr/bison-fute-ouvert/publicationsDIR/Evenementiel-DIR/grt/RRN/content.xml'), 'fr', false); }


// ---------- Pogoda na trasie: MET Norway (api.met.no, darmowe także komercyjnie, licencja CC BY 4.0) ----------
// GET /pogoda?p=lat,lon:lat,lon... (do 20 punktów) -> {pkt:[{p:[lat,lon], g:[[unix, temp °C, poryw m/s, kierunek wiatru °, opad mm/h, symbol], ...]}]}
// Odpowiedzi MET trzymamy w pamięci podręcznej Cloudflare (punkt zaokrąglony do 0,05°), żeby nie pytać ich za często.
const MET_UA = { 'User-Agent': 'SkrzydlataNavi/1.0 github.com/ladrykdominik04-cyber/Mapy-ci-ar-wka' };
export async function pogoda(u, ctx) {
  const nag = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
  const p = (u.searchParams.get('p') || '').split(':').map(x => x.split(',').map(Number)).filter(x => x.length === 2 && x.every(isFinite)).slice(0, 20);
  if (!p.length) return new Response(JSON.stringify({ blad: 'zle punkty' }), { status: 400, headers: nag });
  const pkt = await Promise.all(p.map(async ([la, lo]) => {
    const lat = (Math.round(la * 20) / 20).toFixed(2), lon = (Math.round(lo * 20) / 20).toFixed(2);
    const url = 'https://api.met.no/weatherapi/locationforecast/2.0/complete?lat=' + lat + '&lon=' + lon;
    const c = typeof caches !== 'undefined' ? caches.default : null, k = new Request('https://pogoda.local/' + lat + ',' + lon);
    let g = null;
    if (c) { const r = await c.match(k); if (r) g = await r.json(); }
    if (!g) {
      try {
        const r = await fetch(url, { headers: MET_UA });
        if (!r.ok) return { p: [+lat, +lon], blad: 'HTTP ' + r.status };
        const j = await r.json(), teraz = Date.now() / 1000;
        g = [];
        for (const s of (j.properties && j.properties.timeseries) || []) {
          const t = Date.parse(s.time) / 1000; if (t < teraz - 3600) continue; if (t > teraz + 30 * 3600) break;
          const d = s.data.instant.details, n1 = s.data.next_1_hours;
          g.push([t, d.air_temperature, d.wind_speed_of_gust != null ? d.wind_speed_of_gust : +(d.wind_speed * 1.5).toFixed(1), d.wind_from_direction,
            n1 && n1.details ? n1.details.precipitation_amount : null, n1 && n1.summary ? n1.summary.symbol_code : '']);
        }
        if (c) ctx.waitUntil(c.put(k, new Response(JSON.stringify(g), { headers: { 'Cache-Control': 'max-age=3600' } })));
      } catch (e) { return { p: [+lat, +lon], blad: String(e.message || e) }; }
    }
    return { p: [+lat, +lon], g };
  }));
  return new Response(JSON.stringify({ pkt, zrodlo: 'MET Norway' }), { headers: nag });
}

// ---- Raporty zużycia: aplikacja raz na kilka godzin wysyła swoje liczniki z danego dnia (nadpisuje poprzednie), automat z GitHuba odczytuje dzień o 23:50 ----
const KLUCZE_LICZNIKOW = ['trasa', 'korki', 'szukaj', 'pogoda', 'nav_min'];
const CORS_JSON = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json' };
export async function uzycieZapisz(req, env) {
  try {
    if (!env.KV) return new Response('{"ok":false}', { status: 503, headers: CORS_JSON });
    const t = await req.text();
    if (t.length > 2000) return new Response('{"ok":false}', { status: 413, headers: CORS_JSON });
    const j = JSON.parse(t), d = String(j.d || '').replace(/[^a-z0-9]/gi, '').slice(0, 8), dzien = String(j.dzien || '');
    if (d.length < 6 || !/^\d{4}-\d{2}-\d{2}$/.test(dzien)) return new Response('{"ok":false}', { status: 400, headers: CORS_JSON });
    const teraz = Date.now(), dz = Date.parse(dzien + 'T00:00:00Z');
    if (!(dz > teraz - 3 * 864e5 && dz < teraz + 864e5)) return new Response('{"ok":false}', { status: 400, headers: CORS_JSON });
    const c = {};
    for (const k of KLUCZE_LICZNIKOW) { const v = j.c && j.c[k]; c[k] = Array.isArray(v) ? [Math.max(0, Math.min(99999, +v[0] || 0)), Math.max(0, Math.min(99999, +v[1] || 0))] : [0, 0]; }
    await env.KV.put('rap:' + dzien + ':' + d, JSON.stringify(c), { expirationTtl: 3600 * 24 * 90 });
    return new Response('{"ok":true}', { headers: CORS_JSON });
  } catch (e) { return new Response('{"ok":false}', { status: 400, headers: CORS_JSON }); }
}
// Dostęp tylko dla automatu z prywatnego repozytorium (jego tymczasowy token GITHUB_TOKEN; sprawdzamy w GitHubie, czy ma dostęp do repozytorium)
const REPO_RAPORTY = 'ladrykdominik04-cyber/Nawigacja-cysterna-';
let tokenOk = {};
export async function raportDozwolony(req, fetchFn) {
  const h = req.headers.get('Authorization') || '', tok = h.startsWith('Bearer ') ? h.slice(7).trim() : '';
  if (tok.length < 20) return false;
  const now = Date.now();
  if (tokenOk[tok] && now - tokenOk[tok] < 300000) return true;
  const r = await (fetchFn || fetch)('https://api.github.com/repos/' + REPO_RAPORTY, { headers: { Authorization: 'Bearer ' + tok, 'User-Agent': 'SkrzydlataNavi', Accept: 'application/vnd.github+json' } });
  if (!r.ok) return false;
  const j = await r.json().catch(() => null);
  if (!j || j.full_name !== REPO_RAPORTY) return false;
  tokenOk = { [tok]: now };
  return true;
}
export async function raportDnia(req, u, env, fetchFn) {
  if (!(await raportDozwolony(req, fetchFn))) return new Response('{"blad":"brak dostępu"}', { status: 403, headers: CORS_JSON });
  const dzien = u.searchParams.get('dzien') || '';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dzien) || !env.KV) return new Response('{"blad":"zły dzień"}', { status: 400, headers: CORS_JSON });
  const lista = [], razem = {}; KLUCZE_LICZNIKOW.forEach(k => razem[k] = [0, 0]);
  let cursor;
  do {
    const l = await env.KV.list({ prefix: 'rap:' + dzien + ':', cursor });
    for (const k of l.keys) {
      const c = JSON.parse((await env.KV.get(k.name)) || 'null'); if (!c) continue;
      const o = { d: k.name.split(':')[2] };
      for (const q of KLUCZE_LICZNIKOW) { o[q] = c[q] || [0, 0]; razem[q][0] += o[q][0]; razem[q][1] += o[q][1]; }
      lista.push(o);
    }
    cursor = l.list_complete ? undefined : l.cursor;
  } while (cursor);
  return new Response(JSON.stringify({ dzien, urzadzen: lista.length, razem, lista }), { headers: CORS_JSON });
}

// ---- Pośrednicy OSM ----
// Zasady usług: Nominatim (limit 1 zapytanie/s na całą aplikację, wymagana identyfikacja), Photon (uczciwe użycie), Overpass (limity dzienne, użycie komercyjne = własny lub płatny serwer).
// Pośrednik: jedna identyfikacja (User-Agent), pamięć podręczna, dzienny limit na adres IP, jedno miejsce do podmiany dostawcy na płatnego.
const OSM_UA = { 'User-Agent': 'SkrzydlataNavi/1.0 (+https://github.com/ladrykdominik04-cyber/Mapy-ci-ar-wka)', Accept: 'application/json' };
const OSM_CORS = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8' };
export async function osmPosrednik(req, url, ttl, pula, limit, fetchFn) {
  try {
    if (url.length > 1500) return new Response('{"blad":"za dlugie"}', { status: 414, headers: OSM_CORS });
    const ip = req.headers.get('CF-Connecting-IP') || 'x';
    if (!(await policz(pula + ':' + ip + ':' + new Date().toISOString().slice(0, 10), limit))) return new Response('{"blad":"limit dzienny"}', { status: 429, headers: OSM_CORS });
    const r = await (fetchFn || fetch)(url, { headers: OSM_UA, cf: { cacheTtl: ttl, cacheEverything: true } });
    return new Response(r.body, { status: r.status, headers: { ...OSM_CORS, 'Cache-Control': 'public, max-age=' + Math.min(ttl, 600) } });
  } catch (e) { return new Response('{"blad":"serwer"}', { status: 502, headers: OSM_CORS }); }
}
const OVERPASS_SERWERY = ['https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter'];
export async function overpassPosrednik(req, fetchFn) {
  try {
    const t = await req.text();
    if (t.length > 20000 || !t.startsWith('data=')) return new Response('{"blad":"zle zapytanie"}', { status: 400, headers: OSM_CORS });
    const ip = req.headers.get('CF-Connecting-IP') || 'x';
    if (!(await policz('ovp:' + ip + ':' + new Date().toISOString().slice(0, 10), 3000))) return new Response('{"blad":"limit dzienny"}', { status: 429, headers: OSM_CORS });
    const c = typeof caches !== 'undefined' ? caches.default : null;
    const h = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)))).map(b => b.toString(16).padStart(2, '0')).join('');
    const k = new Request('https://overpass.local/' + h);
    if (c) { const r = await c.match(k); if (r) return new Response(r.body, { headers: OSM_CORS }); }
    for (const sv of OVERPASS_SERWERY) {
      try {
        const r = await (fetchFn || fetch)(sv, { method: 'POST', headers: { ...OSM_UA, 'Content-Type': 'application/x-www-form-urlencoded' }, body: t });
        if (!r.ok) continue;
        const tekst = await r.text();
        if (c) await c.put(k, new Response(tekst, { headers: { 'Cache-Control': 'max-age=600' } }));
        return new Response(tekst, { headers: OSM_CORS });
      } catch (e) {}
    }
    return new Response('{"blad":"serwery OSM nie odpowiadaja"}', { status: 502, headers: OSM_CORS });
  } catch (e) { return new Response('{"blad":"serwer"}', { status: 502, headers: OSM_CORS }); }
}
