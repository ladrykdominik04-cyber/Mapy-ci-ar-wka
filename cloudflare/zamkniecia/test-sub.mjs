import { weryfikuj, wymagajSesji, platnosciWlaczone, sesjaPoprawna } from './src/subskrypcja.js';
import { zaufany } from './src/falszywe.js';
import assert from 'node:assert';
const kp = await crypto.subtle.generateKey({ name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' }, true, ['sign', 'verify']);
const pkcs8 = Buffer.from(await crypto.subtle.exportKey('pkcs8', kp.privateKey)).toString('base64');
const pem = '-----BEGIN PRIVATE KEY-----\n' + pkcs8.match(/.{1,64}/g).join('\n') + '\n-----END PRIVATE KEY-----\n';
const env = { SESJA_KLUCZ: 'x'.repeat(40), GOOGLE_SA_JSON: JSON.stringify({ client_email: 'a@b.iam.gserviceaccount.com', private_key: pem }), PLATNOSCI: 'on', ADMIN_IDS: 'ADMINADMIN12' };
let stanGoogle = { subscriptionState: 'SUBSCRIPTION_STATE_ACTIVE', acknowledgementState: 'ACKNOWLEDGEMENT_STATE_PENDING', lineItems: [{ productId: 'skrzydlata_navi', expiryTime: new Date(Date.now() + 20 * 86400e3).toISOString() }] };
const wywolania = [];
globalThis.fetch = async (url, o = {}) => {
  wywolania.push(String(url).replace(/tokens\/[^:?]+/, 'tokens/T'));
  if (String(url).startsWith('https://oauth2.googleapis.com/token')) {
    const jwt = o.body.split('assertion=')[1]; const [h, c, s] = jwt.split('.');
    const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', kp.publicKey, Buffer.from(s, 'base64url'), new TextEncoder().encode(h + '.' + c));
    assert(ok, 'podpis JWT'); assert.equal(JSON.parse(Buffer.from(c, 'base64url')).scope, 'https://www.googleapis.com/auth/androidpublisher');
    return new Response(JSON.stringify({ access_token: 'AT', expires_in: 3600 }));
  }
  assert.equal(o.headers.Authorization, 'Bearer AT');
  if (String(url).includes('NIEMA')) return new Response('{}', { status: 404 });
  if (String(url).includes(':acknowledge')) return new Response('{}');
  return new Response(JSON.stringify(stanGoogle));
};
const post = (b) => new Request('https://x/subskrypcja/weryfikuj', { method: 'POST', body: JSON.stringify(b) });
const TOK = 'abcdefghij1234567890ABCDEF.-_';
const get = (q) => new Request('https://x/trasa?' + q);
// 1. płatności wyłączone: przepuszcza
assert.equal(await wymagajSesji(get('d=abc'), { PLATNOSCI: 'off' }), null);
assert.equal(platnosciWlaczone({}), false);
// 2. włączone: bez sesji 402
assert.equal((await wymagajSesji(get('d=telefon123456'), env)).status, 402);
// 3. weryfikacja aktywnej
let r = await weryfikuj(post({ token: TOK, produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany); let j = await r.json();
assert.equal(r.status, 200); assert(j.ok && j.ses); assert(wywolania.some(x => x.includes(':acknowledge')), 'potwierdzenie zakupu');
assert(j.exp - Date.now() <= 48 * 3600e3 + 5000);
// 4. sesja działa na tym urządzeniu, nie na innym, nie po zmianie czasu
assert.equal(await wymagajSesji(get('d=telefon123456&ses=' + j.ses), env), null);
assert.equal((await wymagajSesji(get('d=inny00000000&ses=' + j.ses), env)).status, 402);
assert.equal((await wymagajSesji(get('d=telefon123456&ses=' + j.ses.replace(/^\d+/, '99999999999999')), env)).status, 402);
assert.equal(await sesjaPoprawna(env, (Date.now() - 1000) + '.' + j.ses.split('.')[1], 'telefon123456'), false);
// 5. anulowana, ale opłacona do końca okresu: aktywna
stanGoogle = { ...stanGoogle, subscriptionState: 'SUBSCRIPTION_STATE_CANCELED', acknowledgementState: 'ACKNOWLEDGEMENT_STATE_ACKNOWLEDGED' };
assert.equal((await weryfikuj(post({ token: TOK, produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany)).status, 200);
// 6. wygasła / wstrzymana / zły produkt / brak zakupu
stanGoogle = { ...stanGoogle, subscriptionState: 'SUBSCRIPTION_STATE_EXPIRED' };
assert.equal((await weryfikuj(post({ token: TOK, produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany)).status, 403);
stanGoogle = { ...stanGoogle, subscriptionState: 'SUBSCRIPTION_STATE_ON_HOLD' };
assert.equal((await weryfikuj(post({ token: TOK, produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany)).status, 403);
stanGoogle = { subscriptionState: 'SUBSCRIPTION_STATE_ACTIVE', lineItems: [{ productId: 'skrzydlata_navi', expiryTime: new Date(Date.now() - 1000).toISOString() }] };
assert.equal((await weryfikuj(post({ token: TOK, produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany)).status, 403);
assert.equal((await weryfikuj(post({ token: TOK, produkt: 'inny_produkt', d: 'telefon123456' }), env, zaufany)).status, 400);
assert.equal((await weryfikuj(post({ token: 'NIEMA_TOKENA_1234567890abc', produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany)).status, 403);
assert.equal((await weryfikuj(post({ token: '<script>', produkt: 'skrzydlata_navi', d: 'telefon123456' }), env, zaufany)).status, 400);
// 7. właściciel dostaje sesję bez zakupu; zwykłe urządzenie bez tokenu nie
r = await weryfikuj(post({ d: 'ADMINADMIN12' }), env, zaufany); assert.equal(r.status, 200); assert((await r.json()).stan === 'wlasciciel');
assert.equal((await weryfikuj(post({ d: 'telefon123456' }), env, zaufany)).status, 400);
// 8. serwer bez konfiguracji
assert.equal((await weryfikuj(post({ token: TOK, produkt: 'skrzydlata_navi', d: 'telefon123456' }), { ...env, SESJA_KLUCZ: '' }, zaufany)).status, 503);
console.log('subskrypcja: wszystkie testy OK');
