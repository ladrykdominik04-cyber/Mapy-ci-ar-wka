// Subskrypcja (Google Play): serwer sprawdza zakup u Google i wydaje krótką "sesję" (podpisany token na 48 h),
// bez której /trasa, /korki i /szukaj nie odpowiadają. Włączane zmienną PLATNOSCI=on (domyślnie wyłączone: testerzy nie są blokowani).
// Sekrety (GitHub → Cloudflare): GOOGLE_SA_JSON (klucz konta serwisowego z Google Cloud), SESJA_KLUCZ (dowolny losowy ciąg, min. 32 znaki), PLATNOSCI, opcjonalnie ADMIN_IDS.
const CORS = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' };
const odp = (o, st = 200) => new Response(JSON.stringify(o), { status: st, headers: CORS });
const dev = s => String(s || '').replace(/[^a-z0-9]/gi, '').slice(0, 12);
const enc = new TextEncoder();
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const PRODUKT = env => (env && env.PLAY_PRODUKT) || 'skrzydlata_navi';
const PAKIET = env => (env && env.PLAY_PAKIET) || 'pl.sprytek.nawigacja';
const SESJA_MS = 48 * 3600e3, ADMIN_MS = 7 * 86400e3;
export const platnosciWlaczone = env => !!env && String(env.PLATNOSCI || '').toLowerCase() === 'on';

async function podpis(env, tresc) {
  const k = await crypto.subtle.importKey('raw', enc.encode(env.SESJA_KLUCZ), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64u(await crypto.subtle.sign('HMAC', k, enc.encode(tresc))).slice(0, 32);
}
export async function wydajSesje(env, d, exp) { return exp + '.' + await podpis(env, exp + '.' + dev(d)); }
export async function sesjaPoprawna(env, ses, d) {
  const m = /^(\d{10,14})\.([A-Za-z0-9_-]{32})$/.exec(String(ses || ''));
  if (!m || +m[1] < Date.now() || !env.SESJA_KLUCZ) return false;
  const s = await podpis(env, m[1] + '.' + dev(d));
  let r = 0; for (let i = 0; i < 32; i++) r |= s.charCodeAt(i) ^ m[2].charCodeAt(i);
  return r === 0;
}
// Bramka dla /trasa, /korki, /szukaj: gdy płatności są wyłączone, przepuszcza wszystkich
export async function wymagajSesji(req, env) {
  if (!platnosciWlaczone(env)) return null;
  const u = new URL(req.url);
  if (await sesjaPoprawna(env, u.searchParams.get('ses'), u.searchParams.get('d'))) return null;
  return odp({ blad: 'wymagana subskrypcja' }, 402);
}

let gTok = null;
async function tokenGoogle(env) {
  if (gTok && gTok.exp > Date.now() + 60e3) return gTok.t;
  const sa = JSON.parse(env.GOOGLE_SA_JSON), now = Math.floor(Date.now() / 1000);
  const czesc = o => b64u(enc.encode(JSON.stringify(o)));
  const dane = czesc({ alg: 'RS256', typ: 'JWT' }) + '.' + czesc({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/androidpublisher', aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 });
  const der = Uint8Array.from(atob(sa.private_key.replace(/-----[A-Z ]+-----/g, '').replace(/\s+/g, '')), c => c.charCodeAt(0));
  const klucz = await crypto.subtle.importKey('pkcs8', der, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const jwt = dane + '.' + b64u(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', klucz, enc.encode(dane)));
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: 'grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=' + jwt });
  const j = await r.json();
  if (!j.access_token) throw new Error('token Google: ' + (j.error || r.status));
  gTok = { t: j.access_token, exp: Date.now() + (j.expires_in || 3000) * 1000 };
  return gTok.t;
}
const AKTYWNE = ['SUBSCRIPTION_STATE_ACTIVE', 'SUBSCRIPTION_STATE_IN_GRACE_PERIOD', 'SUBSCRIPTION_STATE_CANCELED'];

// POST /subskrypcja/weryfikuj  {token, produkt, d}
export async function weryfikuj(req, env, zaufany) {
  let b; try { b = JSON.parse(await req.text()) } catch (e) { return odp({ ok: false, blad: 'zły format' }, 400) }
  const d = dev(b.d);
  if (d.length < 6) return odp({ ok: false, blad: 'brak numeru urządzenia' }, 400);
  if (!env.SESJA_KLUCZ) return odp({ ok: false, blad: 'serwer nieskonfigurowany' }, 503);
  if (zaufany && zaufany(d, env)) { const exp = Date.now() + ADMIN_MS; return odp({ ok: true, ses: await wydajSesje(env, d, exp), exp, stan: 'wlasciciel' }); }
  const token = String(b.token || ''), produkt = String(b.produkt || '');
  if (!/^[\w.\-]{20,600}$/.test(token) || produkt !== PRODUKT(env)) return odp({ ok: false, blad: 'zły zakup' }, 400);
  if (!env.GOOGLE_SA_JSON) return odp({ ok: false, blad: 'serwer nieskonfigurowany' }, 503);
  let j;
  try {
    const at = await tokenGoogle(env);
    const r = await fetch('https://androidpublisher.googleapis.com/androidpublisher/v3/applications/' + PAKIET(env) + '/purchases/subscriptionsv2/tokens/' + encodeURIComponent(token), { headers: { Authorization: 'Bearer ' + at } });
    if (r.status === 404 || r.status === 400 || r.status === 410) return odp({ ok: false, blad: 'zakup nie istnieje' }, 403);
    if (!r.ok) return odp({ ok: false, blad: 'Google: ' + r.status }, 502);
    j = await r.json();
    if (j.acknowledgementState === 'ACKNOWLEDGEMENT_STATE_PENDING' && AKTYWNE.includes(j.subscriptionState)) {
      await fetch('https://androidpublisher.googleapis.com/androidpublisher/v3/applications/' + PAKIET(env) + '/purchases/subscriptions/' + produkt + '/tokens/' + encodeURIComponent(token) + ':acknowledge', { method: 'POST', headers: { Authorization: 'Bearer ' + at, 'Content-Type': 'application/json' }, body: '{}' }).catch(() => {});
    }
  } catch (e) { return odp({ ok: false, blad: String(e.message || e).slice(0, 120) }, 502); }
  const poz = (j.lineItems || []).find(x => x.productId === produkt), koniec = poz ? Date.parse(poz.expiryTime) : 0;
  if (!poz || !AKTYWNE.includes(j.subscriptionState) || !(koniec > Date.now())) return odp({ ok: false, blad: 'subskrypcja nieaktywna', stan: j.subscriptionState || null }, 403);
  const exp = Math.min(koniec, Date.now() + SESJA_MS);
  return odp({ ok: true, ses: await wydajSesje(env, d, exp), exp, do: koniec, stan: j.subscriptionState });
}
