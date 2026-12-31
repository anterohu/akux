// AKVERI-palvelimen testit: krediitit, ostot, testiluvat, raportin tarkistus, hallinta ja sivusto.
// Ajo: node --test palvelin/testit/
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const zlib = require('zlib');
const { luoPalvelin } = require('../server');
const totp = require('../lib/totp');
const { kokoa } = require('../kokoa');

const ALKUTUNNUS = 'a'.repeat(48);
const PAKETTI = 'fi.akveri.app';

// Google Play -rajapinnan korvike: palvelutilin avain, OAuth ja ostojen tiedot muistissa.
function googleKorvike() {
  const { privateKey } = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
  const ostot = new Map(); // ostotunnus -> vastaus
  const perutut = [];
  const kutsut = [];
  async function haku(url, o = {}) {
    kutsut.push(url);
    const vastaa = (status, d) => ({ ok: status === 200, status, json: async () => d });
    if (url === 'https://oauth2.googleapis.com/token') {
      const assertion = new URLSearchParams(o.body).get('assertion');
      const [h, s, a] = assertion.split('.');
      const ok = crypto.verify('RSA-SHA256', Buffer.from(h + '.' + s), crypto.createPublicKey(privateKey), Buffer.from(a, 'base64url'));
      return ok ? vastaa(200, { access_token: 'tunnus', expires_in: 3600 }) : vastaa(401, { error: 'invalid_grant' });
    }
    assert.equal(o.headers.Authorization, 'Bearer tunnus');
    const m = /\/applications\/([^/]+)\/purchases\/products\/([^/]+)\/tokens\/(.+)$/.exec(url);
    if (m) { assert.equal(m[1], PAKETTI); const v = ostot.get(decodeURIComponent(m[3])); return v && v.tuote === decodeURIComponent(m[2]) ? vastaa(200, v.vastaus) : vastaa(404, {}); }
    if (/voidedpurchases/.test(url)) return vastaa(200, { voidedPurchases: perutut });
    return vastaa(404, {});
  }
  const tili = { client_email: 'akveri@projekti.iam.gserviceaccount.com', private_key: privateKey.export({ type: 'pkcs8', format: 'pem' }) };
  return { haku, tili, ostot, perutut, kutsut };
}

async function kaynnista(t, { lisaEnv = {}, kello, oletukset = false, asetuksia = {} } = {}) {
  const kansio = fs.mkdtempSync(path.join(os.tmpdir(), 'akveri-palvelin-'));
  if (!oletukset) {
    // Testit käyttävät kiinteitä testituotteita ja yhden krediitin hintoja; oletushinnat testataan erikseen.
    fs.mkdirSync(path.join(kansio, 'data'), { recursive: true });
    fs.writeFileSync(path.join(kansio, 'data', 'asetukset.json'), JSON.stringify({
      tuotteet: [{ tuote: 'akveri_testi_1', krediitit: 1 }, { tuote: 'akveri_testi_5', krediitit: 5 }, { tuote: 'akveri_testi_20', krediitit: 20 }],
      hinnat: { pikatarkastus: 1, kapasiteetti: 1, taysi: 1, ajotesti: 1, pika_ajo: 1, kuormitus: 1, pikalataus: 1, itsepurkaus: 1 },
      ...asetuksia
    }));
  }
  const g = googleKorvike();
  const tiliTiedosto = path.join(kansio, 'palvelutili.json');
  fs.writeFileSync(tiliTiedosto, JSON.stringify(g.tili));
  const aika = kello || { t: Date.parse('2026-11-13T10:00:00Z') };
  const palvelin = luoPalvelin({
    env: { DB_DIR: path.join(kansio, 'data'), JULKINEN_OSOITE: 'https://akveri.fi', AKVERI_ALKUTUNNUS: ALKUTUNNUS, GOOGLE_PLAY_PAKETTI: PAKETTI, GOOGLE_PALVELUTILI: tiliTiedosto, ...lisaEnv },
    nyt: () => aika.t, haku: g.haku
  });
  await new Promise(r => palvelin.listen(0, '127.0.0.1', r));
  const osoite = `http://127.0.0.1:${palvelin.address().port}`;
  t.after(() => { palvelin.close(); fs.rmSync(kansio, { recursive: true, force: true }); });
  async function pyynto(polku, { method = 'GET', body, auth, otsakkeet = {}, evaste } = {}) {
    const h = { ...otsakkeet };
    if (body !== undefined) h['Content-Type'] = 'application/json';
    if (auth) h.Authorization = `AKVERI ${auth.tili}.${auth.avain}`;
    if (polku.startsWith('/api/v1/') && !('X-AKVERI-Versio' in h) && !otsakkeet.ilmanVersiota) h['X-AKVERI-Versio'] = '1.0.0';
    delete h.ilmanVersiota;
    if (evaste) h.Cookie = evaste;
    const r = await fetch(osoite + polku, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), redirect: 'manual' });
    const raaka = Buffer.from(await r.arrayBuffer());
    const teksti = new TextDecoder().decode(raaka);   // kuten fetch: tavujärjestysmerkki poistetaan
    let d = null; try { d = JSON.parse(teksti); } catch (e) { d = teksti; }
    return { status: r.status, d, h: r.headers, raaka };
  }
  return { palvelin, pyynto, g, aika, kansio };
}

function osto(g, ostotunnus, tuote, tili, lisa = {}) {
  g.ostot.set(ostotunnus, { tuote, vastaus: { purchaseState: 0, consumptionState: 0, orderId: 'GPA.1234-' + ostotunnus, obfuscatedExternalAccountId: tili, purchaseTimeMillis: '1763000000000', ...lisa } });
}
const TARKISTE = 'ab'.repeat(32);
const VIN = '5YJ3E7EB1LF000123';

test('tili alkaa nollasta, eikä mittausta voi aloittaa ilman krediittiä', async (t) => {
  const { pyynto } = await kaynnista(t);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  assert.match(tili.tili, /^T[0-9A-Z]{12}$/);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.saldo, 0);
  const v = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} });
  assert.equal(v.status, 402);
  assert.equal((await pyynto('/api/v1/saldo', { auth: { tili: tili.tili, avain: 'x'.repeat(43) } })).status, 401);
});

test('Google Play -osto hyvittyy kerran ja vain omalle tilille', async (t) => {
  const { pyynto, g } = await kaynnista(t);
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const b = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'token-1', 'akveri_testi_5', a.tili);
  const r1 = await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'token-1' } });
  assert.equal(r1.status, 200); assert.equal(r1.d.hyvitetty, 5); assert.equal(r1.d.saldo, 5);
  const r2 = await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'token-1' } });
  assert.equal(r2.d.hyvitetty, 0); assert.equal(r2.d.saldo, 5);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: b, body: { tuote: 'akveri_testi_5', ostotunnus: 'token-1' } })).status, 409);
  osto(g, 'token-2', 'akveri_testi_1', a.tili);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: b, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-2' } })).status, 409, 'toisen tilin osto ei kelpaa');
  osto(g, 'token-3', 'akveri_testi_1', b.tili, { purchaseState: 2 });
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: b, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-3' } })).d.odottaa, true);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: b, body: { tuote: 'akveri_testi_1', ostotunnus: 'keksitty' } })).status, 402);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: b, body: { tuote: 'tuntematon', ostotunnus: 'x' } })).status, 400);
  assert.equal((await pyynto('/api/v1/saldo', { auth: b })).d.saldo, 0);
});

test('testilupa, rekisteröinti ja julkinen tarkistus', async (t) => {
  const { pyynto, g } = await kaynnista(t);
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'token-1', 'akveri_testi_1', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-1' } });
  const lupa = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { alusta: 'android', versio: '2.0.0' } })).d;
  assert.match(lupa.tunnus, /^AK[0-9A-Z]{10}$/);
  assert.equal(lupa.saldo, 0);
  assert.equal(lupa.osoite, 'https://akveri.fi/v/' + lupa.tunnus);
  const avain = (await pyynto('/api/v1/avain')).d.julkinen;
  const julkinen = crypto.createPublicKey({ key: Buffer.from(avain, 'base64'), format: 'der', type: 'spki' });
  assert.ok(crypto.verify(null, Buffer.from(`AKVERI-LUPA|${lupa.tunnus}|${a.tili}|${lupa.varattu}`), julkinen, Buffer.from(lupa.allekirjoitus, 'base64')), 'lupa on allekirjoitettu');

  let v = (await pyynto('/api/v1/vahvistus/' + lupa.tunnusNaytto)).d;
  assert.equal(v.tila, 'varattu'); assert.equal(v.kuntoPct, undefined);

  const yv = { tyyppi: 'Täysi akkutesti', merkki: 'Tesla', malli: 'Model 3 Long Range', vin: VIN, mittarilukema: 61234, kunto_pct: 93.7, kapasiteetti_kwh: 72.6, mitattu: 1763020000, paattynyt: 1763060000, raporttinumero: '2026-00009', riippumaton: true, suorittaja: 'Autoliike Esimerkki Oy\r\nX-Injektio: 1' };
  const r = await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: yv, versio: '2.0.0' } });
  assert.equal(r.status, 200);
  v = (await pyynto('/api/v1/vahvistus/' + lupa.tunnus.toLowerCase())).d;
  assert.equal(v.tila, 'valmis'); assert.equal(v.kuntoPct, 93.7); assert.equal(v.vin, '5YJ········000123');
  assert.equal(v.tarkiste, TARKISTE.slice(0, 16));
  assert.equal(v.suorittaja, 'Autoliike Esimerkki Oy X-Injektio: 1', 'mittauksen suorittaja näkyy tarkistussivulla yhtenä rivinä');
  assert.equal(JSON.stringify(v).includes(VIN), false, 'koko valmistenumeroa ei näytetä');
  assert.equal((await pyynto(`/api/v1/vahvistus/${lupa.tunnus}?vin=${VIN}`)).d.vinTasmaa, true);
  assert.equal((await pyynto(`/api/v1/vahvistus/${lupa.tunnus}?vin=5YJ3E7EB1LF000124`)).d.vinTasmaa, false);
  // Sama lupa ei kelpaa toiseen mittaukseen. Saman mittauksen tulosta voi päivittää vain uudemmalla versiolla, ja
  // tunnistetiedot (valmistenumero, mittarilukema, suorittaja, ajat) pysyvät ensimmäisen rekisteröinnin mukaisina.
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: 'cd'.repeat(32), yhteenveto: yv } })).status, 409);
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: { ...yv, kunto_pct: 99.9 }, versio: '2.0.0' } })).status, 409,
    'samalla versiolla tulosta ei voi muuttaa');
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: yv, versio: '2.0.0' } })).status, 200,
    'saman tuloksen uudelleenlähetys hyväksytään');
  const muokattu = { ...yv, kunto_pct: 93.5, vin: '5YJ3E7EB1LF999999', mittarilukema: 1000, suorittaja: 'Joku muu', mitattu: 1763990000, kunto_lahde: 'mitattu' };
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: muokattu, versio: '2.0.1' } })).status, 200);
  v = (await pyynto('/api/v1/vahvistus/' + lupa.tunnus)).d;
  assert.equal(v.kuntoPct, 93.5); assert.ok(v.paivitetty); assert.equal(v.versio, '2.0.1');
  assert.equal(v.vin, '5YJ········000123', 'valmistenumeroa ei voi vaihtaa'); assert.equal(v.mittarilukema, 61234);
  assert.equal(v.suorittaja, 'Autoliike Esimerkki Oy X-Injektio: 1'); assert.equal(v.mitattu, 1763020000);
  assert.deepEqual(v.alkuperainen, { kuntoPct: 93.7, kapasiteettiKwh: 72.6, versio: '2.0.0' }, 'ensimmäinen tulos näkyy');
  assert.equal(v.kuntoLahde, 'mitattu');
  // Vanhempaan versioon ei voi palata, ja seuraava päivitys säilyttää ensimmäisen tuloksen
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: { ...yv, kunto_pct: 80 }, versio: '2.0.0' } })).status, 409);
  for (const [lahde, odotettu, ver] of [['akunhallinta', 'akunhallinta', '2.0.2'], ['keksitty', '', '2.0.3']]) {
    assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: { ...yv, kunto_lahde: lahde }, versio: ver } })).status, 200);
    v = (await pyynto('/api/v1/vahvistus/' + lupa.tunnus)).d;
    assert.equal(v.kuntoLahde, odotettu);
  }
  assert.deepEqual(v.alkuperainen, null, 'sama tulos kuin alkuperäinen: erillistä riviä ei näytetä');
  // Mitattua kuntoa ei voi rekisteröidä testistä, joka ei mittaa kuntoa, eikä mahdotonta kuntoa
  const lupa3 = await (async () => { osto(g, 'token-mk', 'akveri_testi_1', a.tili); await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-mk' } });
    return (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { alusta: 'android', versio: '1.0.11', tyyppi: 'pikatarkastus' } })).d; })();
  const pika = { ...yv, mittaustyyppi: 'pikatarkastus', tyyppi: 'Pikatarkastus' };
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa3.tunnus, tarkiste: '12'.repeat(32), yhteenveto: { ...pika, kunto_lahde: 'mitattu' }, versio: '1.0.11' } })).status, 409);
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa3.tunnus, tarkiste: '12'.repeat(32), yhteenveto: { ...pika, kunto_lahde: 'akunhallinta', kunto_pct: 140 }, versio: '1.0.11' } })).status, 409);
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa3.tunnus, tarkiste: '12'.repeat(32), yhteenveto: { ...pika, kunto_lahde: 'akunhallinta' }, versio: '1.0.11' } })).status, 200);
  // Mallin tuki näkyy tarkistussivulla
  const lupa2 = await (async () => { osto(g, 'token-mt', 'akveri_testi_1', a.tili); await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-mt' } });
    return (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { alusta: 'android', versio: '2.0.0' } })).d; })();
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa2.tunnus, tarkiste: 'ef'.repeat(32), yhteenveto: { ...yv, mallin_tuki: 'kokeellinen', sovitin: 'Vgate vLinker FS (STN2120 v5.6.19)\n<b>', sovittimen_tuki: 'kokeellinen' }, versio: '2.0.0' } })).status, 200);
  const v2 = (await pyynto('/api/v1/vahvistus/' + lupa2.tunnus)).d;
  assert.equal(v2.mallinTuki, 'kokeellinen');
  // Lukulaite ja sen tuki näkyvät tarkistussivulla (yksirivisenä, ilman merkintöjä)
  assert.equal(v2.sovittimenTuki, 'kokeellinen');
  assert.ok(v2.sovitin.startsWith('Vgate vLinker FS (STN2120 v5.6.19)') && !v2.sovitin.includes('\n'), v2.sovitin);
  // Malli varmistetaan myöhemmin: uudempi versio rekisteröi tuloksen varmistettuna, ja historiaan jää kokeellinen tuki
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa2.tunnus, tarkiste: 'ef'.repeat(32), yhteenveto: { ...yv, mallin_tuki: 'varmistettu', sovitin: 'Toinen' }, versio: '2.0.1' } })).status, 200);
  const v3 = (await pyynto('/api/v1/vahvistus/' + lupa2.tunnus)).d;
  assert.equal(v3.mallinTuki, 'varmistettu');
  assert.equal(v3.alkuperainen && v3.alkuperainen.mallinTuki, 'kokeellinen', JSON.stringify(v3.alkuperainen));
  assert.ok(v3.sovitin.startsWith('Vgate vLinker FS'), 'lukulaite on tunnistetieto, jota uudelleenrekisteröinti ei muuta');
  // Rekisteröityä lupaa ei voi perua
  assert.equal((await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus } })).status, 409);
  assert.equal((await pyynto('/api/v1/vahvistus/AK0000000000')).d.loytyi, false);
  // Toinen tili ei näe eikä käytä toisen lupaa
  const b = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: b, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: yv } })).status, 404);
});

test('peruminen palauttaa krediitin vain perumisajan sisällä, ja peruttu lupa ei kelpaa raporttiin', async (t) => {
  const { pyynto, g, aika } = await kaynnista(t);
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'token-1', 'akveri_testi_5', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'token-1' } });
  const l1 = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: {} })).d;
  aika.t += 30 * 60000;
  const p = await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, body: { tunnus: l1.tunnus, syy: 'Sovitin ei vastannut' } });
  assert.equal(p.status, 200); assert.equal(p.d.saldo, 5);
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: l1.tunnus, tarkiste: TARKISTE, yhteenveto: {} } })).status, 409);
  assert.equal((await pyynto('/api/v1/vahvistus/' + l1.tunnus)).d.tila, 'peruttu');
  const l2 = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: {} })).d;
  aika.t += 61 * 60000;
  assert.equal((await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, body: { tunnus: l2.tunnus } })).status, 409);
  assert.equal((await pyynto('/api/v1/testi/hyvityspyynto', { method: 'POST', auth: a, body: { tunnus: l2.tunnus, syy: 'Mittaus jumittui' } })).status, 200);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.saldo, 4);
});

test('Google Playssa peruttu osto vähentää krediitit', async (t) => {
  const { pyynto, g, palvelin } = await kaynnista(t);
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'token-1', 'akveri_testi_5', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'token-1' } });
  g.perutut.push({ purchaseToken: 'token-1', orderId: 'GPA.1234-token-1', voidedTimeMillis: String(Date.now()) });
  assert.equal(await palvelin.sovellus.tarkistaPerutut(), 1);
  assert.equal(await palvelin.sovellus.tarkistaPerutut(), 0, 'sama peruminen vähennetään vain kerran');
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.saldo, 0);
});

async function kirjauduHallintaan(pyynto, aika) {
  const H = { 'X-AKVERI-Hallinta': '1' };
  const a = await pyynto('/api/hallinta/alusta', { method: 'POST', otsakkeet: H, body: { alkutunnus: ALKUTUNNUS, nimi: 'Antero Omistaja', sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123' } });
  assert.equal(a.status, 200);
  assert.equal((await pyynto('/api/hallinta/alusta/vahvista', { method: 'POST', otsakkeet: H, body: { alkutunnus: ALKUTUNNUS, koodi: totp.koodiNyt(a.d.salaisuus, aika.t) } })).status, 200);
  aika.t += 31000;
  const k = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: H, body: { sahkoposti: 'Omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(a.d.salaisuus, aika.t) } });
  assert.equal(k.status, 200);
  const cookie = k.h.get('set-cookie');
  assert.match(cookie, /HttpOnly; SameSite=Strict; Path=\/; Secure/);
  return { evaste: cookie.split(';')[0], otsakkeet: H, salaisuus: a.d.salaisuus };
}

test('hallinta: käyttöönotto, kirjautuminen ja krediittien käsittely', async (t) => {
  const { pyynto, aika, palvelin } = await kaynnista(t);
  const H = { 'X-AKVERI-Hallinta': '1' };
  assert.equal((await pyynto('/api/hallinta/alusta', { method: 'POST', otsakkeet: H, body: { alkutunnus: 'b'.repeat(48), nimi: 'X Y', sahkoposti: 'x@y.fi', salasana: 'pitka-salasana-123' } })).status, 403);
  const s = await kirjauduHallintaan(pyynto, aika);
  // Uutta tunnusta ei voi luoda, kun tunnus on olemassa
  assert.equal((await pyynto('/api/hallinta/alusta', { method: 'POST', otsakkeet: H, body: { alkutunnus: ALKUTUNNUS, nimi: 'Toinen', sahkoposti: 't@akveri.fi', salasana: 'toinen-salasana-123' } })).status, 409);
  // Sama koodi ei kelpaa toiseen kirjautumiseen
  assert.equal((await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: H, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(s.salaisuus, aika.t) } })).status, 401);
  // Ilman istuntoa tai ilman otsaketta ei pääse
  assert.equal((await pyynto('/api/hallinta/yhteenveto')).status, 401);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  assert.equal((await pyynto(`/api/hallinta/tilit/${tili.tili}/krediitit`, { method: 'POST', evaste: s.evaste, body: { muutos: 3, selite: 'Oma tili' } })).status, 403, 'muutos vaatii hallinnan otsakkeen');
  assert.equal((await pyynto(`/api/hallinta/tilit/${tili.tili}/krediitit`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { muutos: 3 } })).status, 400, 'syy on pakollinen');
  const m = await pyynto(`/api/hallinta/tilit/${tili.tili}/krediitit`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { muutos: 3, selite: 'Oma tili' } });
  assert.equal(m.d.saldo, 3);
  const lupa = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).d;
  await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: tili, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: { vin: VIN } } });
  assert.equal((await pyynto(`/api/hallinta/testit/${lupa.tunnus}/hyvita`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { selite: 'Virheellinen mittaus' } })).status, 409, 'rekisteröidyn raportin hyvitys vaatii mitätöinnin vahvistuksen');
  const hv = await pyynto(`/api/hallinta/testit/${lupa.tunnus}/hyvita`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { selite: 'Virheellinen mittaus', mitatoi: true } });
  assert.equal(hv.d.tila, 'mitatoity');
  assert.equal((await pyynto('/api/v1/vahvistus/' + lupa.tunnus)).d.tila, 'mitatoity');
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.saldo, 3);
  assert.equal((await pyynto(`/api/hallinta/testit/${lupa.tunnus}/hyvita`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { selite: 'uudelleen', mitatoi: true } })).status, 409, 'ei toista hyvitystä');
  const yv = (await pyynto('/api/hallinta/yhteenveto', { evaste: s.evaste })).d;
  assert.equal(yv.kirjanpitoEhja, true); assert.equal(yv.googleKaytossa, true);
  // Kirjanpidon muokkaus palvelimen ulkopuolelta havaitaan
  const kp = path.join(palvelin.varasto.kansio, 'kirjanpito.jsonl');
  fs.writeFileSync(kp, fs.readFileSync(kp, 'utf8').replace('"muutos":3', '"muutos":30'));
  const { Varasto } = require('../lib/varasto');
  assert.equal(new Varasto(palvelin.varasto.kansio).kirjanpitoEhja, false);
});

test('hallinta: asetukset, asiakirjat, lataukset ja IP-rajaus', async (t) => {
  const { pyynto, aika, palvelin } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  assert.equal((await put({ yhteystiedot: { nimi: 'Testi Oy', yTunnus: '123' } })).status, 400);
  assert.equal((await put({ yhteystiedot: { nimi: 'Testi Oy', yTunnus: '1234567-8' } })).status, 400);   // väärä tarkistusnumero
  // Kopioitu tunnus: ajatusviiva tai sitova tavuviiva ja sitovat välilyönnit kelpaavat ja tallentuvat tavallisella viivalla
  for (const t of ['3342893\u20135', '3342893\u20115', '\u00a03342893-5\u00a0', '3342893 - 5']) {
    const r = await put({ yhteystiedot: { nimi: 'Testi Oy', yTunnus: t } });
    assert.equal(r.status, 200, t);
    assert.equal((await pyynto('/api/sivusto/tiedot')).d.yhteystiedot.yTunnus, '3342893-5', t);
  }
  assert.equal((await put({ yhteystiedot: { nimi: 'Testi Oy', yTunnus: '1234567-1', sahkoposti: 'tuki@akveri.fi' } })).status, 200);
  assert.equal((await put({ playLinkki: 'https://example.com/apk' })).status, 400, 'lataus vain Google Playn kautta');
  assert.equal((await put({ playLinkki: 'https://play.google.com/store/apps/details?id=fi.akveri.app' })).status, 200);
  assert.equal((await put({ tuotteet: [{ tuote: 'akveri_testi_1', krediitit: 1 }, { tuote: 'akveri_testi_1', krediitit: 2 }] })).status, 400);
  assert.equal((await put({ asiakirja: { tyyppi: 'ehdot', teksti: '## Ehdot\n\nPalvelun tarjoaa {{nimi}}.' } })).status, 200);
  const tiedot = (await pyynto('/api/sivusto/tiedot')).d;
  assert.equal(tiedot.yhteystiedot.nimi, 'Testi Oy'); assert.match(tiedot.playLinkki, /^https:\/\/play\.google\.com/);
  assert.match((await pyynto('/api/sivusto/asiakirja/ehdot')).d.teksti, /\{\{nimi\}\}/);
  // Kullakin kielellä oma muokattava teksti; muokkaamaton kieli näyttää oletustekstin
  assert.deepEqual((await pyynto('/api/sivusto/asiakirja/ehdot?kieli=en')).d, {});
  assert.equal((await put({ asiakirja: { tyyppi: 'ehdot', kieli: 'en', teksti: '## Terms\n\nProvided by {{nimi}}.' } })).status, 200);
  assert.match((await pyynto('/api/sivusto/asiakirja/ehdot?kieli=en')).d.teksti, /^## Terms/);
  assert.match((await pyynto('/api/sivusto/asiakirja/ehdot?kieli=fi')).d.teksti, /^## Ehdot/);
  assert.equal((await put({ asiakirja: { tyyppi: 'ehdot', kieli: 'de', teksti: 'x' } })).status, 400);
  // Editoriin esitäytetään voimassa oleva oletusteksti kaikilla kielillä (myynti ja hylly)
  const ol = (await pyynto('/api/hallinta/asetukset', { evaste: s.evaste, otsakkeet: s.otsakkeet })).d.oletusasiakirjat;
  for (const n of ['ehdot', 'tietosuoja']) for (const k of ['fi', 'en', 'sv']) {
    assert.match(ol[n][k].myynti, /^## /); assert.match(ol[n][k].hylly, /^## /);
    assert.doesNotMatch(ol[n][k].myynti + ol[n][k].hylly, /<[a-z/]/i, 'ei HTML-merkintää');
  }
  assert.match(ol.tietosuoja.fi.myynti, /\[\[yTunnus\|, Y-tunnus \{\{yTunnus\}\}\]\]/);
  assert.doesNotMatch(ol.tietosuoja.fi.hylly, /krediit/i);
  // Omat lataukset vain kirjautuneelle, ei polkujen ohitusta
  fs.mkdirSync(path.join(palvelin.varasto.kansio, 'lataukset'));
  fs.writeFileSync(path.join(palvelin.varasto.kansio, 'lataukset', 'AKVERI-2.0.0.exe'), 'MZ');
  assert.equal((await pyynto('/api/hallinta/lataukset/AKVERI-2.0.0.exe')).status, 401);
  const l = await pyynto('/api/hallinta/lataukset/AKVERI-2.0.0.exe', { evaste: s.evaste });
  assert.equal(l.status, 200); assert.equal(l.d, 'MZ');
  assert.equal((await pyynto('/api/hallinta/lataukset/..%2Fomistaja.json', { evaste: s.evaste })).status, 404);
  // Omien latausten lisäksi palvelinpaketin sisäiset raportit (tuetut mallit, tarkastusraportti)
  const lista = (await pyynto('/api/hallinta/lataukset', { evaste: s.evaste })).d.lataukset;
  assert.equal(lista.filter(x => !x.raportti).length, 1);
  assert.ok(lista.some(x => x.raportti && x.nimi === 'TUETUT_MALLIT.md'));
  const rap = await pyynto('/api/hallinta/lataukset/TUETUT_MALLIT.md', { evaste: s.evaste });
  assert.equal(rap.status, 200); assert.match(String(rap.d), /tuetut mallit/i);
  assert.equal((await pyynto('/api/hallinta/lataukset/TUETUT_MALLIT.md')).status, 401);
  assert.equal((await pyynto('/raportit/TUETUT_MALLIT.md')).status, 404);
  // Julkisella sivustolla ei ole asennustiedostoja
  assert.equal((await pyynto('/AKVERI-2.0.0.exe')).status, 404);
  assert.equal((await pyynto('/lataukset/AKVERI-2.0.0.exe')).status, 404);
});

test('hallinnan IP-rajaus piilottaa sivun ja rajapinnan', async (t) => {
  const { pyynto } = await kaynnista(t, { lisaEnv: { HALLINTA_SALLITUT_IP: '203.0.113.5' } });
  assert.equal((await pyynto('/hallinta')).status, 404);
  assert.equal((await pyynto('/hallinta.js')).status, 404);
  assert.equal((await pyynto('/api/hallinta/tila')).status, 404);
  assert.equal((await pyynto('/')).status, 200);
});

test('sivusto: sivut, suojausotsakkeet ja yhteydenottolomake', async (t) => {
  const { pyynto } = await kaynnista(t);
  for (const s of ['/', '/tarkista', '/v/AK7H2QKM4XPC', '/ehdot', '/tietosuoja', '/yhteystiedot', '/hallinta', '/sivusto.css', '/sivusto.js', '/tarkista.js', '/qr.js', '/logo.svg', '/robots.txt']) {
    const r = await pyynto(s);
    assert.equal(r.status, 200, s);
  }
  const etusivu = await pyynto('/');
  assert.match(etusivu.h.get('content-security-policy'), /script-src 'self'; /);
  assert.doesNotMatch(etusivu.h.get('content-security-policy'), /unsafe-inline/);
  assert.equal(etusivu.h.get('x-frame-options'), 'DENY');
  assert.equal(etusivu.h.get('strict-transport-security'), 'max-age=31536000');
  assert.equal((await pyynto('/hallinta')).h.get('x-robots-tag'), 'noindex, nofollow, noarchive');
  assert.equal((await pyynto('/ei-ole')).status, 404);
  assert.equal((await pyynto('/../server.js')).status, 404);
  assert.equal((await pyynto('/lib/varasto.js')).status, 404);
  // Sivuilla ei ole inline-tyylejä eikä -skriptejä (tiukka sisältöpolitiikka estäisi ne)
  const kansio = path.join(__dirname, '..', 'sivusto');
  for (const f of fs.readdirSync(kansio).filter(n => n.endsWith('.html'))) {
    const html = fs.readFileSync(path.join(kansio, f), 'utf8');
    assert.doesNotMatch(html, / style="|<style|<script>|onclick=/, f);
    assert.doesNotMatch(html, /\.apk|\.exe/, f + ': asennustiedostoja ei jaeta sivustolla');
  }
  const ok = await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Matti', sahkoposti: 'matti@example.com', viesti: 'Kysymys', suostumus: true } });
  assert.equal(ok.status, 200);
  assert.equal((await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Matti', sahkoposti: 'x', viesti: 'Kysymys', suostumus: true } })).status, 400);
  assert.equal((await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Matti', sahkoposti: 'matti@example.com', viesti: 'Kysymys' } })).status, 400);
});

test('julkaisupaketti sisältää manifestin ja oikeat tiedostot', async (t) => {
  const kansio = fs.mkdtempSync(path.join(os.tmpdir(), 'akveri-paketti-'));
  t.after(() => fs.rmSync(kansio, { recursive: true, force: true }));
  const tulos = kokoa(kansio);
  const zip = fs.readFileSync(tulos.polku);
  // Luetaan keskushakemisto
  const eocd = zip.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  const maara = zip.readUInt16LE(eocd + 10);
  let p = zip.readUInt32LE(eocd + 16);
  const tiedostot = {};
  for (let i = 0; i < maara; i++) {
    const koko = zip.readUInt32LE(p + 20), nimiPit = zip.readUInt16LE(p + 28), lisa = zip.readUInt16LE(p + 30), komm = zip.readUInt16LE(p + 32), paikka = zip.readUInt32LE(p + 42);
    const nimi = zip.toString('utf8', p + 46, p + 46 + nimiPit);
    const alku = paikka + 30 + zip.readUInt16LE(paikka + 26) + zip.readUInt16LE(paikka + 28);
    tiedostot[nimi] = zlib.inflateRawSync(zip.subarray(alku, alku + koko));
    p += 46 + nimiPit + lisa + komm;
  }
  const manifest = JSON.parse(tiedostot['manifest.json']);
  assert.equal(manifest.tuote, 'akveri-palvelin');
  assert.equal(manifest.versio, require('../package.json').version);
  assert.ok(tiedostot['server.js'] && tiedostot['sivusto/index.html'] && tiedostot['lib/varasto.js']);
  assert.equal(Object.keys(tiedostot).some(n => /testit\/|data\//.test(n)), false);
  for (const [nimi, sha] of Object.entries(manifest.tiedostot)) assert.equal(crypto.createHash('sha256').update(tiedostot[nimi]).digest('hex'), sha, nimi);
  // Jokaisen paketin JavaScript-tiedoston paikallisen require-viittauksen on löydyttävä paketista (myös funktioiden sisältä).
  const puuttuvat = [];
  for (const [nimi, data] of Object.entries(tiedostot)) {
    if (!nimi.endsWith('.js') || nimi.startsWith('sivusto/')) continue;
    for (const m of data.toString('utf8').matchAll(/require\(\s*['"](\.{1,2}\/[^'"]+)['"]\s*\)/g)) {
      const kohde = path.posix.normalize(path.posix.join(path.posix.dirname(nimi), m[1]));
      if (![kohde, kohde + '.js', kohde + '.json', kohde + '/index.js'].some(k => k in tiedostot)) puuttuvat.push(`${nimi} → ${m[1]}`);
    }
  }
  assert.deepEqual(puuttuvat, [], 'Paketista puuttuu tiedostoja');
  // Puretaan paketti ja varmistetaan, että hallinnan asetukset latautuvat purettuna (oletusasiakirjat mukaan lukien).
  const purettu = path.join(kansio, 'purettu');
  for (const [nimi, data] of Object.entries(tiedostot)) { fs.mkdirSync(path.join(purettu, path.dirname(nimi)), { recursive: true }); fs.writeFileSync(path.join(purettu, nimi), data); }
  const { muokattavaTeksti } = require(path.join(purettu, 'sivut.js'));
  assert.ok(muokattavaTeksti('tietosuoja', true, 'fi').length > 200);
});

test('testitili: mittaus ei kuluta krediittiä ja tarkistus näyttää testimittauksen', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  assert.equal((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).status, 402);
  const r = await pyynto(`/api/hallinta/tilit/${tili.tili}/tila`, { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { testitili: true } });
  assert.equal(r.d.testitili, true);
  const lupa = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).d;
  assert.equal(lupa.testi, true); assert.equal(lupa.saldo, 0);
  await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: tili, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: { kunto_pct: 90 } } });
  const v = (await pyynto('/api/v1/vahvistus/' + lupa.tunnus)).d;
  assert.equal(v.tila, 'valmis'); assert.equal(v.testi, true);
  assert.equal((await pyynto(`/api/hallinta/testit/${lupa.tunnus}/hyvita`, { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { selite: 'x', mitatoi: true } })).status, 409);
  const l2 = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).d;
  await pyynto('/api/v1/testi/peru', { method: 'POST', auth: tili, body: { tunnus: l2.tunnus } });
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.saldo, 0, 'testiluvan peruminen ei luo krediittiä');
  // Testitilan poisto palauttaa normaalin veloituksen
  await pyynto(`/api/hallinta/tilit/${tili.tili}/tila`, { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { testitili: false } });
  assert.equal((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).status, 402);
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: s.evaste })).d.testimittaukset30, 2);
});

test('maksuton jakso: mittaukset eivät kuluta krediittejä, raportti on aito ja maksut voi ottaa käyttöön myöhemmin', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  assert.equal((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: { tyyppi: 'pikatarkastus' } })).status, 402, 'ilman krediittejä');
  assert.equal((await put({ maksuton: true })).status, 200);
  assert.equal((await pyynto('/api/v1/tila')).d.maksuton, true);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.maksuton, true);
  const v = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: { tyyppi: 'ajotesti' } });
  assert.equal(v.status, 200); assert.equal(v.d.hinta, 0); assert.equal(v.d.maksuton, true); assert.equal(v.d.testi, false);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.saldo, 0);
  // Beta-vaiheen mittaus merkitään tarkistussivulla (ei kelpaa todistukseksi)
  assert.equal((await pyynto('/api/v1/vahvistus/' + v.d.tunnus)).d.beta, true);
  // Peruminen onnistuu myöhemminkin eikä lisää krediittejä; hyvitettävää ei ole
  aika.t += 3 * 3600000;
  const v2 = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: { tyyppi: 'pikatarkastus' } });
  assert.equal((await pyynto('/api/v1/testi/hyvityspyynto', { method: 'POST', auth: tili, body: { tunnus: v2.d.tunnus, syy: 'x' } })).status, 409);
  aika.t += 3 * 3600000;
  assert.equal((await pyynto('/api/v1/testi/peru', { method: 'POST', auth: tili, body: { tunnus: v2.d.tunnus, syy: 'Keskeytyi' } })).status, 200);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.saldo, 0);
  // Hallinta: hyllytila näkyy tilassa ja yhteenvedossa, eikä maksutonta mittausta voi hyvittää krediitiksi
  const hv = (u, o = {}) => pyynto('/api/hallinta' + u, { evaste: s.evaste, otsakkeet: s.otsakkeet, ...o });
  aika.t += 31000;
  const k1 = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: s.otsakkeet, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(s.salaisuus, aika.t) } });
  s.evaste = k1.h.get('set-cookie').split(';')[0];
  assert.equal((await hv('/tila')).d.hylly, true);
  assert.equal((await hv('/yhteenveto')).d.hylly, true);
  assert.equal((await hv('/testit/' + v.d.tunnus + '/hyvita', { method: 'POST', body: { selite: 'Testi' } })).status, 409);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).d.saldo, 0);
  // Maksujen käyttöönotto: seuraava mittaus veloitetaan taas (kirjaudutaan uudelleen, istunto vanheni)
  aika.t += 31000;
  const k2 = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: s.otsakkeet, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(s.salaisuus, aika.t) } });
  s.evaste = k2.h.get('set-cookie').split(';')[0];
  assert.equal((await put({ maksuton: false })).status, 200);
  assert.equal((await pyynto('/api/v1/tila')).d.maksuton, false);
  assert.equal((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: { tyyppi: 'pikatarkastus' } })).status, 402);
  const a = (await pyynto('/api/hallinta/asetukset', { evaste: s.evaste })).d;
  assert.equal(a.maksuton, false);
});

test('krediitit hyllyllä: sivustolla ei puhuta krediiteistä, hinnoista eikä ostoista millään kielellä', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  const polut = ['/', '/en', '/sv', '/ehdot', '/tietosuoja', '/yhteystiedot', '/tarkista', '/en/terms', '/en/privacy', '/en/contact', '/en/verify',
    '/sv/villkor', '/sv/dataskydd', '/sv/kontakt', '/sv/kontrollera', '/v/AK0000000000'];
  const KIELLETYT = /krediit|credit|kredit|\bhinta\b|hinnat|\bprices?\b|\bpriser\b|\bpris\b|maksetaan|\bostot?\b|\bostaa\b|purchas|\bköp\b|maksuton|free of charge|kostnadsfri|id="hinta"/i;
  const hae = async (p) => String((await pyynto(p)).d);
  // Oletuksena krediitit ovat käytössä: hinta näkyy
  assert.match(await hae('/'), /id="hinta"/);
  assert.equal((await put({ maksuton: true })).status, 200);
  for (const p of polut) {
    const html = (await hae(p)).replace(/<[^>]+>/g, ' ');
    const m = html.match(KIELLETYT);
    assert.equal(m, null, `${p}: "${m && html.slice(Math.max(0, m.index - 60), m.index + 40)}"`);
  }
  assert.doesNotMatch(await hae('/'), /href="#hinta"/);
  assert.equal((await put({ maksuton: false })).status, 200);
  assert.match(await hae('/en'), /Credits|credits/);
});

test('hallinnan istunto päättyy 30 minuutin käyttämättömyyden jälkeen', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const hae = () => pyynto('/api/hallinta/yhteenveto', { evaste: s.evaste });
  assert.equal((await hae()).status, 200);
  // Käytössä oleva istunto jatkuu: 20 min välein tehdyt pyynnöt pitävät sen voimassa
  for (let k = 0; k < 4; k++) { aika.t += 20 * 60000; assert.equal((await hae()).status, 200, `käyttö ${k}`); }
  // 31 minuuttia ilman pyyntöjä: istunto on päättynyt eikä palaa, vaikka sivua käytettäisiin taas
  aika.t += 31 * 60000;
  assert.equal((await hae()).status, 401);
  assert.equal((await hae()).status, 401);
  assert.equal((await pyynto('/api/hallinta/tila', { evaste: s.evaste })).d.kirjautunut, false);
  // Enimmäiskesto 8 h on voimassa käytöstä huolimatta
  aika.t += 31000;
  const k2 = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: s.otsakkeet, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(s.salaisuus, aika.t) } });
  assert.equal(k2.status, 200);
  const e2 = k2.h.get('set-cookie').split(';')[0];
  for (let k = 0; k < 23; k++) { aika.t += 20 * 60000; assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: e2 })).status, 200); }
  aika.t += 25 * 60000;   // yhteensä yli 8 h kirjautumisesta, vaikka edellisestä pyynnöstä on alle 30 min
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: e2 })).status, 401, 'yli 8 h');
});

test('vanha sovellusversio ei saa krediittitoimintoja, ja vähimmäisversiota voi nostaa hallinnassa', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  assert.equal((await pyynto('/api/v1/tili', { method: 'POST', otsakkeet: { ilmanVersiota: true } })).status, 426);
  assert.equal((await pyynto('/api/v1/tili', { method: 'POST', otsakkeet: { 'X-AKVERI-Versio': '0.9.1' } })).status, 426);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  let tila = (await pyynto('/api/v1/tila')).d;
  assert.equal(tila.vahimmaisversio, '1.0.0'); assert.equal(tila.rajapinta, 1);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  assert.equal((await put({ vahimmaisversio: '2.1' })).status, 400);
  assert.equal((await put({ vahimmaisversio: '2.1.0', uusinVersio: '2.0.5' })).status, 400, 'uusin ei voi olla vähimmäistä pienempi');
  assert.equal((await put({ vahimmaisversio: '2.1.0', uusinVersio: '2.2.0' })).status, 200);
  tila = (await pyynto('/api/v1/tila')).d;
  assert.equal(tila.uusinVersio, '2.2.0');
  // Oikeilla autoilla varmistetut mallit asetetaan hallinnassa ilman uutta sovellusversiota
  assert.deepEqual(tila.varmistetutMallit, []);
  assert.equal((await put({ varmistetutMallit: 'hy-kona-64, <script>' })).status, 400);
  assert.equal((await put({ varmistetutMallit: 'HY-KONA-64, vw-meb-77,hy-kona-64' })).status, 200);
  assert.deepEqual((await pyynto('/api/v1/tila')).d.varmistetutMallit, ['hy-kona-64', 'vw-meb-77']);
  // Varmistetut lukulaitteet välittyvät sovelluksille samoin
  assert.deepEqual((await pyynto('/api/v1/tila')).d.varmistetutSovittimet, []);
  assert.equal((await put({ varmistetutSovittimet: 'obdlink-mxplus, <x>' })).status, 400);
  assert.equal((await put({ varmistetutSovittimet: 'OBDLink-MXplus obdlink-lx' })).status, 200);
  assert.deepEqual((await pyynto('/api/v1/tila')).d.varmistetutSovittimet, ['obdlink-mxplus', 'obdlink-lx']);
  // Vanha versio ei voi luoda tiliä, ostaa eikä aloittaa uutta mittausta
  for (const polku of ['/api/v1/testi/varaa', '/api/v1/osto']) {
    const r = await pyynto(polku, { method: 'POST', auth: tili, body: {} });
    assert.equal(r.status, 426, polku); assert.match(r.d.virhe, /vähintään 2\.1\.0/);
  }
  assert.equal((await pyynto('/api/v1/tili', { method: 'POST' })).status, 426);
  // Saldon näkee, ja ennen nostoa aloitetun mittauksen voi viedä loppuun tai perua vanhallakin versiolla
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).status, 200);
  for (const polku of ['/api/v1/testi/raportti', '/api/v1/testi/peru']) {
    assert.notEqual((await pyynto(polku, { method: 'POST', auth: tili, body: {} })).status, 426, polku);
  }
  assert.notEqual((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {}, otsakkeet: { 'X-AKVERI-Versio': '2.1.0' } })).status, 426);
  // Versio-otsake on silti pakollinen
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili, otsakkeet: { ilmanVersiota: true } })).status, 426);
  // Julkinen tarkistus toimii versiosta riippumatta (raportin vastaanottajalla ei ole sovellusta)
  assert.equal((await pyynto('/api/v1/vahvistus/AK0000000000', { otsakkeet: { ilmanVersiota: true } })).status, 200);
});

test('hallinnan käyttäjät: kutsu ylläpitokomennolla, käyttöönotto, kirjautuminen ja poisto katkaisee istunnon', async (t) => {
  const { pyynto, aika, palvelin } = await kaynnista(t);
  const omistaja = await kirjauduHallintaan(pyynto, aika);
  const { suorita } = require('../yllapito');
  const env = { DB_DIR: palvelin.varasto.kansio, JULKINEN_OSOITE: 'https://akveri.fi' };
  const rivit = []; const ulos = (x) => rivit.push(x);
  assert.throws(() => suorita(['lisaa-kayttaja', 'ei-posti', 'Matti'], { env, ulos }), /Sähköposti/);
  suorita(['lisaa-kayttaja', 'matti@akveri.fi', 'Matti Mittaaja'], { env, ulos, nyt: () => aika.t });
  const kutsu = /#kutsu=([A-Za-z0-9_-]{43})$/.exec(rivit.pop())[1];
  const H = { 'X-AKVERI-Hallinta': '1' };
  assert.deepEqual((await pyynto('/api/hallinta/kutsu', { method: 'POST', otsakkeet: H, body: { kutsu } })).d, { nimi: 'Matti Mittaaja', sahkoposti: 'matti@akveri.fi' });
  const a = await pyynto('/api/hallinta/alusta', { method: 'POST', otsakkeet: H, body: { kutsu, salasana: 'mattin-salasana-1' } });
  assert.equal(a.status, 200);
  assert.equal((await pyynto('/api/hallinta/alusta/vahvista', { method: 'POST', otsakkeet: H, body: { kutsu, koodi: totp.koodiNyt(a.d.salaisuus, aika.t) } })).status, 200);
  assert.equal((await pyynto('/api/hallinta/kutsu', { method: 'POST', otsakkeet: H, body: { kutsu } })).status, 404, 'kutsu on kertakäyttöinen');
  aika.t += 31000;
  const k = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: H, body: { sahkoposti: 'matti@akveri.fi', salasana: 'mattin-salasana-1', koodi: totp.koodiNyt(a.d.salaisuus, aika.t) } });
  assert.equal(k.status, 200);
  const matti = k.h.get('set-cookie').split(';')[0];
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: matti })).status, 200);
  const lista = JSON.parse((() => { suorita(['lista-kayttajat'], { env, ulos }); return rivit.pop(); })());
  assert.equal(lista.kayttajat.length, 2);
  suorita(['poista-kayttaja', 'matti@akveri.fi'], { env, ulos });
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: matti })).status, 401, 'poisto katkaisee kirjautumisen heti');
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: omistaja.evaste })).status, 200);
  assert.throws(() => suorita(['poista-kayttaja', 'omistaja@akveri.fi'], { env, ulos }), /Viimeistä käyttäjää/);
  // Vanhentunut kutsu ei kelpaa
  suorita(['lisaa-kayttaja', 'liisa@akveri.fi', 'Liisa'], { env, ulos, nyt: () => aika.t });
  const vanha = /#kutsu=(.+)$/.exec(rivit.pop())[1];
  aika.t += 25 * 3600000;
  assert.equal((await pyynto('/api/hallinta/kutsu', { method: 'POST', otsakkeet: H, body: { kutsu: vanha } })).status, 404);
});

test('tietosuoja: tilin ja raportin tietojen poisto sekä säilytysajat', async (t) => {
  const { pyynto, aika, palvelin } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const H = s.otsakkeet;
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  await pyynto(`/api/hallinta/tilit/${tili.tili}/krediitit`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { muutos: 2, selite: 'Testi' } });
  const l1 = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).d;
  await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: tili, body: { tunnus: l1.tunnus, tarkiste: TARKISTE, yhteenveto: { vin: VIN, kunto_pct: 90 } } });
  const l2 = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: tili, body: {} })).d;
  // Raportin tietojen poisto
  assert.equal((await pyynto(`/api/hallinta/testit/${l1.tunnus}/poista-tiedot`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: {} })).status, 400, 'syy vaaditaan');
  await pyynto(`/api/hallinta/testit/${l1.tunnus}/poista-tiedot`, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { syy: 'Rekisteröidyn pyyntö' } });
  const v = (await pyynto('/api/v1/vahvistus/' + l1.tunnus)).d;
  assert.equal(v.tila, 'poistettu'); assert.equal(v.kuntoPct, undefined);
  assert.equal(JSON.stringify(palvelin.varasto.get('testit')[l1.tunnus]).includes('000123'), false, 'valmistenumero poistettu');
  // Tilin poisto vaatii vahvistuksen; avoin lupa perutaan ja tili lakkaa toimimasta
  assert.equal((await pyynto(`/api/hallinta/tilit/${tili.tili}`, { method: 'DELETE', evaste: s.evaste, otsakkeet: H, body: { vahvista: 'väärä' } })).status, 400);
  assert.equal((await pyynto(`/api/hallinta/tilit/${tili.tili}`, { method: 'DELETE', evaste: s.evaste, otsakkeet: H, body: { vahvista: tili.tili } })).status, 200);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).status, 401);
  assert.equal((await pyynto('/api/v1/vahvistus/' + l2.tunnus)).d.tila, 'peruttu');
  assert.ok(palvelin.varasto.kirjanpito({ tili: tili.tili }).length >= 2, 'kirjanpito säilyy (kirjanpitolaki)');
  // Säilytysajat: viestit 2 vuotta
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Matti', sahkoposti: 'matti@example.com', viesti: 'Kysymys', suostumus: true } });
  assert.deepEqual(palvelin.hallinta.sailytysajat(), { viestit: 0, raportit: 0, pyynnot: 0, testaajat: 0 });
  aika.t += 2 * 366 * 86400000;
  assert.equal(palvelin.hallinta.sailytysajat().viestit, 1, 'yli kaksi vuotta vanha viesti poistuu');
  assert.equal(Object.keys(palvelin.varasto.get('viestit')).length, 0);
});

test('etusivu: kolme kieltä samasta lähteestä, kielivalinta ja ei teknistä sanastoa', async (t) => {
  const etusivu = require('../etusivu');
  for (const s of etusivu.kaikki()) assert.equal(fs.readFileSync(path.join(__dirname, '..', 'sivusto', s.tiedosto), 'utf8'), s.sisalto, `${s.tiedosto} on ajan tasalla (aja node palvelin/etusivu.js)`);
  const { pyynto } = await kaynnista(t);
  for (const [polku, kieli] of [['/', 'fi'], ['/en', 'en'], ['/sv', 'sv']]) {
    const r = await pyynto(polku);
    assert.equal(r.status, 200, polku);
    assert.match(r.d, new RegExp(`<html lang="${kieli}">`));
    for (const k of ['/', '/en', '/sv']) assert.ok(r.d.includes(`href="${k}"`), `${polku}: linkki kieleen ${k}`);
    assert.doesNotMatch(r.d, /SOH|kennoj|akunhallin|diagnostiikka|BMS|style="/i, `${polku}: ei teknistä sanastoa eikä inline-tyylejä`);
    assert.match(r.d, /data-play/);
    assert.doesNotMatch(r.d, /Tulossa|Coming soon|Kommer snart|Ilmoitamme julkaisusta/i, `${polku}: ei "tulossa"-viestejä`);
  }
  const js = fs.readFileSync(path.join(__dirname, '..', 'sivusto', 'sivusto.js'), 'utf8');
  assert.doesNotMatch(js, /Tulossa|Coming soon|Kommer snart|aria-disabled/, 'sivusto.js ei näytä "tulossa"-tilaa eikä himmennä painikkeita');
});

test('tietosuoja ja anonyymi aineisto: oma raportti ja tili pois, tiedot ladattavissa, tilasto ilman tunnisteita, tyyppi tarkistetaan', async (t) => {
  const { pyynto, g, palvelin, aika } = await kaynnista(t);
  const V3 = { 'X-AKVERI-Versio': '2.0.3' };
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const b = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'tok-a', 'akveri_testi_5', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'tok-a' } });
  const rekisteroi = async (tyyppi, raporttiTyyppi, suorittaja = 'Matti Mittaaja') => {
    const l = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: V3, body: { versio: '2.0.3', tyyppi } })).d;
    const yv = { tyyppi: 'Testi', mittaustyyppi: raporttiTyyppi, merkki: 'Tesla', malli: 'Model 3', vin: VIN, mittarilukema: 61234, kunto_pct: 93.7,
      kapasiteetti_kwh: 72.6, mitattu: 1763020000, raporttinumero: '2026-00010', suorittaja,
      anonyymi: { kemia: 'NCA', kennoryhmat: 96, vuosimalli: 2021, jannite_ero_mv: 12, lampo_min_c: 18, tunniste: 'EI SAA TALLENTUA', vin: VIN,
        lepo_jalkeen_s: 95, tasaantuminen_jalkeen: 'tasaantunut', purku_laatu: 'Hyvä', r_akku_mohm: 62.5, kunto_bms_pct: 93.1 },
      anonyymi_kayra: { vaiheet: [[0, 'lepo_ajo_alku'], [70, 'ajo']], pisteet: [[0, 395.1, 1.2, 90.1, 88.0, 21, 23, 4.101, 4.112, 99], [5, 380.2, 120.5, 90, 88, 21, 23, 3.9, 3.95]] } };
    const r = await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, otsakkeet: V3, body: { tunnus: l.tunnus, tarkiste: TARKISTE, yhteenveto: yv, versio: '2.0.3' } });
    return { l, r };
  };
  // Mittaustyypin on vastattava lupaa (ei halvempaa lupaa kalliimmalle mittaukselle)
  const vaara = await rekisteroi('pikatarkastus', 'taysi');
  assert.equal(vaara.r.status, 409, 'eri mittaustyyppi hylätään');
  const ilmanTyyppia = await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, otsakkeet: V3, body: { tunnus: vaara.l.tunnus, tarkiste: TARKISTE, yhteenveto: { merkki: 'Tesla' }, versio: '2.0.3' } });
  assert.equal(ilmanTyyppia.status, 409, 'uusi sovellus ei voi jättää tyyppiä pois');
  const ok1 = await rekisteroi('taysi', 'taysi');
  assert.equal(ok1.r.status, 200);
  const ok2 = await rekisteroi('kapasiteetti', 'kapasiteetti', 'Toinen Henkilö');
  assert.equal(ok2.r.status, 200);
  // Anonyymi aineisto: ei tunnisteita, pyöristetty lukema ja kuukausi
  const tl = palvelin.varasto.get('tilasto').rivit;
  assert.equal(tl.length, 2);
  const json = JSON.stringify(tl);
  for (const kielletty of [VIN, VIN.slice(-6), ok1.l.tunnus, a.tili, 'Matti Mittaaja', '2026-00010', 'EI SAA TALLENTUA', '61234', 'tunniste']) assert.ok(!json.includes(kielletty), kielletty);
  assert.equal(tl[0].mittarilukema_tkm, 61); assert.match(tl[0].kuukausi, /^\d{4}-\d{2}$/); assert.equal(tl[0].kemia, 'NCA');
  assert.equal(tl[0].lepo_jalkeen_s, 95); assert.equal(tl[0].tasaantuminen_jalkeen, 'tasaantunut'); assert.equal(tl[0].r_akku_mohm, 62.5);
  // Mittauskäyrä hylätään kokonaan, jos yksikin piste on virheellinen (tässä ylimääräinen sarake)
  assert.equal((palvelin.varasto.get('kayrat').rivit || []).length, 0);
  const ok3 = await (async () => {
    const l = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: V3, body: { versio: '2.0.3', tyyppi: 'ajotesti' } })).d;
    const yv = { tyyppi: 'Ajotesti', mittaustyyppi: 'ajotesti', merkki: 'Tesla', malli: 'Model 3', vin: VIN, mittarilukema: 61234, mitattu: 1763020000,
      raporttinumero: '2026-00011', suorittaja: 'Matti Mittaaja', anonyymi: { kemia: 'NCA' },
      anonyymi_kayra: { vaiheet: [[0, 'lepo_ajo_alku'], [70, 'ajo']], pisteet: [[0, 395.1, 1.2, 90.1, 88.0, 21, 23, 4.101, 4.112], [5, 380.2, 120.5, 90, 88, 21, 23, 3.9, 3.95]] } };
    return pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, otsakkeet: V3, body: { tunnus: l.tunnus, tarkiste: TARKISTE, yhteenveto: yv, versio: '2.0.3' } });
  })();
  assert.equal(ok3.status, 200);
  const kr = palvelin.varasto.get('kayrat').rivit;
  assert.equal(kr.length, 1); assert.equal(kr[0].pisteet.length, 2); assert.deepEqual(kr[0].vaiheet[1], [70, 'ajo']);
  const kjson = JSON.stringify(kr);
  for (const kielletty of [VIN, 'Matti Mittaaja', '2026-00011', a.tili, '1763020000']) assert.ok(!kjson.includes(kielletty), kielletty);
  // Tilin tiedot (oikeus saada pääsy tietoihin)
  const tiedot = (await pyynto('/api/v1/tili/tiedot', { method: 'POST', auth: a, body: {} })).d;
  assert.equal(tiedot.tili.tunnus, a.tili); assert.equal(tiedot.testit.length, 4); assert.ok(tiedot.kirjanpito.length >= 3);
  assert.ok(!JSON.stringify(tiedot).includes(VIN), 'koko valmistenumeroa ei anneta');
  // Oma raportti pois palvelusta; toisen tilin raporttia ei voi poistaa
  assert.equal((await pyynto('/api/v1/testi/poista-tiedot', { method: 'POST', auth: b, body: { tunnus: ok1.l.tunnus } })).status, 404);
  assert.equal((await pyynto('/api/v1/testi/poista-tiedot', { method: 'POST', auth: a, body: { tunnus: ok1.l.tunnus } })).status, 200);
  assert.equal((await pyynto('/api/v1/vahvistus/' + ok1.l.tunnus)).d.tila, 'poistettu');
  // Hallinta: suorittajan nimen poisto, tilin tiedot, yhteydenotot sähköpostilla, anonyymi aineisto
  const s = await kirjauduHallintaan(pyynto, aika);
  const H = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  assert.equal((await pyynto(`/api/hallinta/testit/${ok2.l.tunnus}/poista-suorittaja`, { method: 'POST', ...H, body: {} })).status, 200);
  const v2 = (await pyynto('/api/v1/vahvistus/' + ok2.l.tunnus)).d;
  assert.equal(v2.tila, 'valmis'); assert.equal(v2.suorittaja, '');
  assert.equal((await pyynto(`/api/hallinta/tilit/${a.tili}/tiedot`, H)).d.tili.tunnus, a.tili);
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Anna', sahkoposti: 'Anna@Example.com', viesti: 'Poistakaa tietoni', suostumus: true } });
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Bo', sahkoposti: 'bo@example.com', viesti: 'Hej', suostumus: true } });
  assert.equal((await pyynto('/api/hallinta/tietosuoja/viestit?sahkoposti=anna@example.com', H)).d.viestit.length, 1);
  assert.equal((await pyynto('/api/hallinta/tietosuoja/viestit?sahkoposti=anna@example.com', { method: 'DELETE', ...H })).d.poistettu, 1);
  assert.equal(Object.keys(palvelin.varasto.get('viestit')).length, 1, 'muut viestit säilyvät');
  assert.equal((await pyynto('/api/hallinta/tilasto', H)).d.rivit.length, 3);
  assert.equal((await pyynto('/api/hallinta/kayrat', H)).d.rivit.length, 1);
  assert.equal((await pyynto('/api/hallinta/yhteenveto', H)).d.tilastoRiveja, 3);
  // Tilin poisto sovelluksesta raporttien kanssa: tili lakkaa toimimasta, kirjanpito ja anonyymi aineisto säilyvät
  assert.equal((await pyynto('/api/v1/tili/poista', { method: 'POST', auth: a, body: {} })).status, 400, 'vaatii vahvistuksen');
  const pois = (await pyynto('/api/v1/tili/poista', { method: 'POST', auth: a, body: { vahvista: true, raportit: true } })).d;
  assert.equal(pois.raportteja, 2);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).status, 401);
  assert.equal((await pyynto('/api/v1/vahvistus/' + ok2.l.tunnus)).d.tila, 'poistettu');
  assert.ok(palvelin.varasto.kirjanpito({ tili: a.tili }).length >= 3, 'kirjanpito säilyy');
  assert.equal(palvelin.varasto.get('tilasto').rivit.length, 3, 'anonyymi aineisto säilyy');
});

test('alasivut kolmella kielellä: ajan tasalla, reitit, kielivalinta, ei suomea englannin- ja ruotsinkielisillä sivuilla', async (t) => {
  const sivut = require('../sivut');
  for (const s of sivut.tiedostot()) assert.equal(fs.readFileSync(path.join(__dirname, '..', 'sivusto', s.tiedosto), 'utf8'), s.sisalto, `${s.tiedosto} on ajan tasalla (aja node palvelin/sivut.js)`);
  const { pyynto, palvelin } = await kaynnista(t);
  const SUOMEA = /\b(ja|tai|Tarkista|raportti\w*|mittau\w*|Yhteystiedot|Käyttöehdot|Tietosuoja\w*|sähköposti|Lähetä|Viesti|Kysymys)\b/;
  for (const s of sivut.kaikki()) {
    const r = await pyynto(s.polku);
    assert.equal(r.status, 200, s.polku);
    // Palvelin kirjoittaa yrityksen tiedot sivuun (tässä ei asetettu: vain puuttuvat rivit piilotetaan)
    assert.equal(r.d, require('../server').kirjoitaYhteystiedot(s.sisalto, {}), `${s.polku} → ${s.tiedosto}`);
    assert.match(r.d, new RegExp(`<html lang="${s.kieli}">`));
    for (const k of ['fi', 'en', 'sv']) assert.ok(r.d.includes(`hreflang="${k}"`), `${s.polku}: kieliversio ${k}`);
    assert.doesNotMatch(r.d, /style="|<script>/, `${s.polku}: ei inline-tyylejä eikä -skriptejä`);
    if (s.kieli !== 'fi') {
      const naky = r.d.replace(/<head>[\s\S]*?<\/head>/, '').replace(/<[^>]+>/g, ' ').replace(/\[[^\]]+\]/g, '').replace(/tietosuoja\.fi/g, '');
      assert.doesNotMatch(naky, SUOMEA, `${s.polku}: näkyvä teksti on käännetty`);

    }
  }
  // Ehdot vastaavat mittaustyyppikohtaista hinnoittelua
  for (const k of ['fi', 'en', 'sv']) assert.doesNotMatch(sivut.TEKSTIT.ehdot[k].teksti, /Yksi krediitti|One credit|En kredit/);
  assert.match(sivut.TEKSTIT.ehdot.fi.teksti, /riippuu mittaustyypistä/);
  // Tarkistuksen ja lomakkeen skriptit tuntevat kaikki kielet
  const tj = fs.readFileSync(path.join(__dirname, '..', 'sivusto', 'tarkista.js'), 'utf8');
  for (const k of ['fi', 'en', 'sv']) assert.match(tj, new RegExp(`\\n    ${k}: \\{`));
  const sj = fs.readFileSync(path.join(__dirname, '..', 'sivusto', 'sivusto.js'), 'utf8');
  assert.match(sj, /kieli: KIELI/);
  // Yhteydenoton kieli tallentuu, jotta vastaus osataan kirjoittaa samalla kielellä
  const v = await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Anna', sahkoposti: 'anna@example.com', aihe: 'Kysymys', viesti: 'Hello', suostumus: true, kieli: 'en' } });
  assert.equal(v.status, 200);
  const w = await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Bo', sahkoposti: 'bo@example.com', viesti: 'Hej', suostumus: true, kieli: '<x>' } });
  assert.equal(w.status, 200);
  const kielet = Object.values(palvelin.varasto.get('viestit')).map(x => x.nimi + ':' + x.kieli).sort();
  assert.deepEqual(kielet, ['Anna:en', 'Bo:fi'], 'tuntematon kieli tallentuu suomeksi');
});

test('huoltotila: vain sivusto tai sivusto ja sovelluksen palvelu; hallinta, ehdot ja kirjautunut käyttäjä toimivat', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (huoltotila) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { huoltotila } });
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  assert.equal((await put({ tila: 'jotain' })).status, 400);
  assert.equal((await put({ tila: 'sivusto', viesti: 'x'.repeat(501) })).status, 400);
  const r = await put({ tila: 'sivusto', viesti: 'Huolto <klo 22>' });
  assert.equal(r.status, 200); assert.equal(r.d.huoltotila.tila, 'sivusto');
  for (const sivu of ['/', '/en', '/sv', '/tarkista', '/v/AK7H2QKM4XPC', '/yhteystiedot']) {
    const v = await pyynto(sivu);
    assert.equal(v.status, 503, sivu);
    assert.match(v.d, /Huolto &lt;klo 22&gt;/);
  }
  for (const sivu of ['/ehdot', '/tietosuoja', '/en/terms', '/en/privacy', '/sv/villkor', '/sv/dataskydd', '/hallinta', '/sivusto.css', '/logo.svg']) assert.equal((await pyynto(sivu)).status, 200, `${sivu} toimii huollon aikana`);
  for (const sivu of ['/en/verify', '/sv/kontakt']) assert.equal((await pyynto(sivu)).status, 503, sivu);
  assert.equal((await pyynto('/', { evaste: s.evaste })).status, 200, 'kirjautunut näkee sivuston');
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).status, 200, 'sovellus toimii, kun vain sivusto on huollossa');
  assert.equal((await put({ tila: 'kaikki', viesti: 'Huolto' })).status, 200);
  const sov = await pyynto('/api/v1/saldo', { auth: tili });
  assert.equal(sov.status, 503); assert.equal(sov.d.huolto, true); assert.match(sov.d.virhe, /huollossa/);
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: s.evaste })).status, 200, 'hallinta toimii');
  assert.equal((await put({ tila: 'pois', viesti: '' })).status, 200);
  assert.equal((await pyynto('/')).status, 200);
  assert.equal((await pyynto('/api/v1/saldo', { auth: tili })).status, 200);
});

test('mittausten hinnat: hallinnassa testityypeittäin, sovellus saa ne saldon mukana, veloitus ja palautus hinnan mukaan', async (t) => {
  const { pyynto, g, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.hinnat.taysi, 1, 'oletushinta 1');
  assert.equal((await put({ hinnat: { taysi: 0 } })).status, 400);
  assert.equal((await put({ hinnat: { taysi: 1.5 } })).status, 400);
  const r = await put({ hinnat: { taysi: 3, pikatarkastus: 1 } });
  assert.equal(r.status, 200); assert.equal(r.d.hinnat.taysi, 3); assert.equal(r.d.hinnat.kapasiteetti, 1);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.hinnat.taysi, 3, 'muutos näkyy sovellukselle heti');
  assert.equal((await pyynto('/api/v1/tuotteet')).d.hinnat.taysi, 3);
  osto(g, 'tok-h', 'akveri_testi_5', a.tili);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'tok-h' } })).d.saldo, 5);
  assert.equal((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { tyyppi: 'tuntematon' } })).status, 400);
  const v = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { tyyppi: 'taysi' } });
  assert.equal(v.status, 200); assert.equal(v.d.hinta, 3); assert.equal(v.d.saldo, 2);
  const liian = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { tyyppi: 'taysi' } });
  assert.equal(liian.status, 402); assert.match(liian.d.virhe, /3 krediittiä/);
  assert.equal((await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, body: { tunnus: v.d.tunnus, syy: 'keskeytyi' } })).d.saldo, 5, 'peruminen palauttaa koko hinnan');
  const p = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: { tyyppi: 'pikatarkastus' } });
  assert.equal(p.d.hinta, 1); assert.equal(p.d.saldo, 4);
  assert.equal((await put({ hinnat: { pikatarkastus: 2 } })).status, 200);
  assert.equal((await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, body: { tunnus: p.d.tunnus } })).d.saldo, 5, 'palautus aloitushetken hinnalla');
  assert.equal((await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: {} })).d.hinta, 1, 'vanha sovellus ilman tyyppiä: oletushinta');
});

// Pieni SMTP-palvelin testeihin: kirjaa komennot ja viestit.
function smtpPalvelin() {
  const net = require('net');
  const viestit = []; const komennot = [];
  const s = net.createServer((c) => {
    c.setEncoding('utf8'); c.write('220 testi ESMTP\r\n');
    let data = false, puskuri = '', nyky = {};
    c.on('data', (d) => {
      puskuri += d;
      let i;
      while ((i = puskuri.indexOf('\r\n')) >= 0) {
        const rivi = puskuri.slice(0, i); puskuri = puskuri.slice(i + 2);
        if (data) { if (rivi === '.') { data = false; viestit.push(nyky); nyky = {}; c.write('250 ok\r\n'); } else nyky.data = (nyky.data || '') + rivi + '\n'; continue; }
        komennot.push(rivi);
        if (/^EHLO/.test(rivi)) c.write('250-testi\r\n250 AUTH PLAIN LOGIN\r\n');
        else if (/^AUTH PLAIN /.test(rivi)) c.write(Buffer.from(rivi.slice(11), 'base64').toString() === '\0posti\0salainen' ? '235 ok\r\n' : '535 väärä\r\n');
        else if (/^MAIL FROM:/.test(rivi)) { nyky.from = rivi; c.write('250 ok\r\n'); }
        else if (/^RCPT TO:/.test(rivi)) { nyky.to = rivi; c.write('250 ok\r\n'); }
        else if (rivi === 'DATA') { data = true; c.write('354 jatka\r\n'); }
        else if (rivi === 'QUIT') { c.write('221 hei\r\n'); c.end(); }
        else c.write('500 ?\r\n');
      }
    });
  });
  return new Promise(r => s.listen(0, '127.0.0.1', () => r({ portti: s.address().port, viestit, komennot, sulje: () => s.close() })));
}

test('sähköposti: ilmoitukset noreply-osoitteesta vastaanottajalle, vastaus info-osoitteesta, salasanaa ei palauteta', async (t) => {
  const smtp = await smtpPalvelin(); t.after(smtp.sulje);
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  const posti = { host: '127.0.0.1', port: smtp.portti, user: 'posti', pass: 'salainen', lahettaja: 'AKVERI <noreply@akveri.fi>', lahettajaOmat: 'AKVERI <info@akveri.fi>', vastaanottaja: 'omistaja@akveri.fi' };
  assert.equal((await put({ posti: { ...posti, lahettaja: 'ei osoite' } })).status, 400);
  assert.equal((await put({ posti: { ...posti, vastaanottaja: '' } })).status, 400);
  const r = await put({ posti });
  assert.equal(r.status, 200); assert.equal(r.d.posti.salasanaAsetettu, true); assert.equal(r.d.posti.pass, undefined);
  assert.ok(!JSON.stringify((await pyynto('/api/hallinta/asetukset', { evaste: s.evaste })).d).includes('salainen'), 'salasana ei näy selaimelle');
  assert.equal((await put({ posti: { ...posti, pass: '' } })).status, 200, 'tyhjä salasana säilyttää tallennetun');
  assert.equal((await pyynto('/api/hallinta/posti/testi', { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet })).status, 200);
  assert.equal(smtp.viestit.length, 1);
  assert.match(smtp.viestit[0].from, /<noreply@akveri\.fi>/); assert.match(smtp.viestit[0].to, /<omistaja@akveri\.fi>/);
  assert.match(smtp.viestit[0].data, /Reply-To: info@akveri\.fi/);
  // yhteydenotto → ilmoitus omistajalle
  const v = await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Olli Ostaja', sahkoposti: 'olli@esim.fi', aihe: 'Raportti', viesti: 'Kysymys\nraportista', suostumus: true } });
  assert.equal(v.status, 200);
  for (let i = 0; i < 50 && smtp.viestit.length < 2; i++) await new Promise(r => setTimeout(r, 20));
  assert.equal(smtp.viestit.length, 2); assert.match(smtp.viestit[1].data, /Subject: AKVERI: uusi yhteydenotto \(Raportti\)/);
  assert.match(Buffer.from(smtp.viestit[1].data.split('\n\n')[1].replace(/\n/g, ''), 'base64').toString(), /Olli Ostaja <olli@esim\.fi>/);
  // vastaus info-osoitteesta
  const id = (await pyynto('/api/hallinta/viestit', { evaste: s.evaste })).d.viestit[0].id;
  assert.equal((await pyynto(`/api/hallinta/viestit/${id}/vastaa`, { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { teksti: ' ' } })).status, 400);
  const va = await pyynto(`/api/hallinta/viestit/${id}/vastaa`, { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { teksti: 'Hei Olli,\n\nkiitos.' } });
  assert.equal(va.status, 200, JSON.stringify(va.d));
  assert.match(smtp.viestit[2].from, /<info@akveri\.fi>/); assert.match(smtp.viestit[2].to, /<olli@esim\.fi>/);
  assert.equal((await pyynto('/api/hallinta/viestit', { evaste: s.evaste })).d.viestit[0].vastaukset.length, 1);
  assert.equal((await pyynto('/api/sivusto/tiedot')).d.yhteystiedot.sahkoposti, 'info@akveri.fi', 'julkinen osoite on info');
  assert.ok(smtp.komennot.some(k => k.startsWith('AUTH PLAIN')));
});

test('sähköposti: otsakkeisiin ei voi syöttää rivinvaihtoja', () => {
  const posti = require('../lib/posti');
  assert.throws(() => posti.rakennaViesti({ from: 'a@b.fi', to: 'c@d.fi\r\nBcc: x@y.fi', subject: 'x', text: 'y' }), /rivinvaihto/);
  assert.match(posti.rakennaViesti({ from: 'AKVERI <a@b.fi>', to: 'c@d.fi', subject: 'Hei', text: 'x' }), /^From: AKVERI <a@b\.fi>\r\n/);
});

test('hallinnan sähköposti: ohje verkkotunnuksen omalle sähköpostille sekä lähetyspalvelun valinta (sama kuin vuoropiste.fi:ssä)', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'sivusto', 'hallinta.html'), 'utf8');
  const js = fs.readFileSync(path.join(__dirname, '..', 'sivusto', 'hallinta.js'), 'utf8');
  assert.match(html, /class="posti-ohje"/);
  assert.match(html, /SPF-tietue/);
  assert.match(html, /vain sähköpostin ohjaus/);
  assert.match(html, /id="po-vastaus"/);
  assert.match(html, /<select id="po-palvelu">.*webhotelli.*gmail.*muu/s);
  assert.doesNotMatch(html + js, /brevo/i);
  assert.match(js, /hostingpalvelu/);
  assert.match(js, /smtp\.gmail\.com/);
  // Sama ohjeteksti molemmissa hallinnoissa (verkkotunnusta lukuun ottamatta)
  const vp = path.join(__dirname, '..', '..', '..', 'vuoro', 'myyja-tyokalut', 'vuoropiste-sivusto', 'sivusto', 'yllapito.html');
  if (fs.existsSync(vp)) {
    const ohje = (s) => (/<details class="posti-ohje">[\s\S]*?<\/details>/.exec(s) || [''])[0].replace(/akveri\.fi|vuoropiste\.fi/g, 'X').replace(/\s+/g, ' ');
    assert.equal(ohje(html), ohje(fs.readFileSync(vp, 'utf8')));
  }
});

// Paikallinen SMTP-palvelin (127.0.0.1, salaamaton vain testissä): AUTH PLAIN/LOGIN, hylkää vieraan lähettäjän.
function smtpKorvike(t, { kayttaja = 'noreply@akveri.fi', salasana = 'postin-salasana' } = {}) {
  const net = require('net');
  const viestit = [];
  const palvelin = net.createServer((s) => {
    let puskuri = '', data = null, auth = false, tila = '';
    const w = (r) => s.write(r + '\r\n');
    w('220 testi ESMTP');
    s.on('data', (d) => {
      puskuri += d.toString();
      let i;
      while ((i = puskuri.indexOf('\r\n')) >= 0) {
        const l = puskuri.slice(0, i); puskuri = puskuri.slice(i + 2);
        if (data !== null) { if (l === '.') { viestit.push(data); data = null; w('250 OK'); } else data += l + '\n'; continue; }
        if (tila === 'u') { tila = Buffer.from(l, 'base64').toString() === kayttaja ? 'p' : 'x'; w('334 UGFzc3dvcmQ6'); continue; }
        if (tila === 'p' || tila === 'x') { auth = tila === 'p' && Buffer.from(l, 'base64').toString() === salasana; tila = ''; w(auth ? '235 OK' : '535 5.7.8 Authentication failed'); continue; }
        const k = l.slice(0, 4).toUpperCase();
        if (k === 'EHLO') { s.write('250-testi\r\n250 AUTH LOGIN\r\n'); }
        else if (k === 'AUTH') { tila = 'u'; w('334 VXNlcm5hbWU6'); }
        else if (k === 'MAIL') { if (!auth) w('530 Authentication required'); else if (!l.includes('<' + kayttaja + '>')) w('553 5.7.1 Sender address rejected'); else w('250 OK'); }
        else if (k === 'RCPT') w('250 OK');
        else if (k === 'DATA') { data = ''; w('354 Go'); }
        else if (k === 'QUIT') { w('221 Bye'); s.end(); }
        else w('250 OK');
      }
    });
    s.on('error', () => {});
  });
  return new Promise((ok) => palvelin.listen(0, '127.0.0.1', () => { t.after(() => palvelin.close()); ok({ portti: palvelin.address().port, viestit }); }));
}

test('sähköposti: verkkotunnuksen oma postilaatikko toimii, ja virheistä kerrotaan selkeästi', async (t) => {
  const smtp = await smtpKorvike(t);
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const put = (body) => pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body });
  const testi = () => pyynto('/api/hallinta/posti/testi', { method: 'POST', evaste: s.evaste, otsakkeet: s.otsakkeet, body: {} });
  const asetus = { host: '127.0.0.1', port: smtp.portti, secure: false, user: 'noreply@akveri.fi', pass: 'postin-salasana', lahettaja: 'AKVERI <noreply@akveri.fi>', lahettajaOmat: 'AKVERI <noreply@akveri.fi>', vastaanottaja: 'omistaja@example.com' };
  assert.equal((await put({ posti: asetus })).status, 200);
  const ok = await testi();
  assert.equal(ok.status, 200, JSON.stringify(ok.d));
  assert.match(ok.d.viesti, /omistaja@example\.com/);
  assert.equal(smtp.viestit.length, 1);
  assert.match(smtp.viestit[0], /^From: AKVERI <noreply@akveri\.fi>$/m);
  // Gmail-tapa: lähettäjä on Gmail-osoite, vastaukset ohjataan verkkotunnuksen osoitteeseen
  assert.equal((await put({ posti: { ...asetus, vastausosoite: 'info@akveri.fi' } })).status, 200);
  assert.equal((await pyynto('/api/hallinta/asetukset', { evaste: s.evaste, otsakkeet: s.otsakkeet })).d.posti.vastausosoite, 'info@akveri.fi');
  assert.equal((await testi()).status, 200);
  assert.match(smtp.viestit[1], /^Reply-To: info@akveri\.fi$/m);
  assert.equal((await put({ posti: { ...asetus, vastausosoite: 'ei osoite' } })).status, 400);
  assert.equal((await put({ posti: asetus })).status, 200);
  smtp.viestit.length = 1;
  // Uusi yhteydenotto lähettää ilmoituksen omistajalle
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Matti', sahkoposti: 'matti@example.com', viesti: 'Kysymys akusta', suostumus: true } });
  for (let i = 0; i < 50 && smtp.viestit.length < 2; i++) await new Promise((r) => setTimeout(r, 20));
  assert.equal(smtp.viestit.length, 2, 'yhteydenotosta lähtee ilmoitus');
  // Väärä salasana
  assert.equal((await put({ posti: { ...asetus, pass: 'vaara' } })).status, 200);
  const v1 = await testi();
  assert.equal(v1.status, 502); assert.match(v1.d.virhe, /^Kirjautuminen epäonnistui\. Tarkista käyttäjätunnus \(koko sähköpostiosoite\) ja salasana\./);
  // Lähettäjä eri kuin käyttäjätunnus
  assert.equal((await put({ posti: { ...asetus, lahettaja: 'AKVERI <info@akveri.fi>' } })).status, 200);
  const v2 = await testi();
  assert.equal(v2.status, 502); assert.match(v2.d.virhe, /lähettäjää info@akveri\.fi\. Käytä lähettäjänä samaa osoitetta kuin käyttäjätunnus/);
  // Väärä portti
  assert.equal((await put({ posti: { ...asetus, port: 1 } })).status, 200);
  const v3 = await testi();
  assert.equal(v3.status, 502); assert.match(v3.d.virhe, /ei saatu yhteyttä porttiin 1\. Tarkista portti/);
});

test('oletushinnat ja krediittipaketit: lyhyet testit 1, ajo- ja itsepurkaustesti 2, kapasiteetti 3, täysi 4; paketit 1, 3, 10 ja 30', async (t) => {
  const { pyynto } = await kaynnista(t, { oletukset: true });
  const d = (await pyynto('/api/v1/tuotteet')).d;
  assert.deepEqual(d.tuotteet.map(x => [x.tuote, x.krediitit]), [['akveri_krediitit_1', 1], ['akveri_krediitit_3', 3], ['akveri_krediitit_10', 10], ['akveri_krediitit_30', 30]]);
  assert.deepEqual(d.hinnat, { pikatarkastus: 1, kapasiteetti: 3, taysi: 4, ajotesti: 2, pika_ajo: 1, kuormitus: 1, pikalataus: 1, itsepurkaus: 2 });
});

test('autojen kokemukset: tunnisteet karsitaan ja aineisto näkyy hallinnassa', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const kokemus = {
    tila: 'estetty', mittaustyyppi: 'pikatarkastus', alusta: 'meb', merkki: 'Volkswagen', malli: 'ID.4 77 kWh',
    vin_alku: 'WVGZZZE2', vin: 'WVGZZZE2ZMP032376', rekisteri: 'ABC-123', mittaaja: 'Antero', vuosimalli: 2021,
    kunto_saatu: false, mittarilukema_autosta: true, kennoryhmat_autosta: 96,
    kyselyt: { 'BMS 2250CE': { vastauksia: 0, ei_vastausta: 3, kielto: 49, pituus: 0 }, '<script>': { vastauksia: 1 } },
    viesteja: 138211, hylatyt_viestit: { pituus: 1004, hyppy: 3, katkennut: 0, muu: 'x' },
    sovitin_malli: 'elm327', sovitin_tuki: 'kokeellinen', sovitin_perhe: 'elm', keskeytetty_sovitin: false, syy: 'Mittausta ei voi aloittaa.',
    laatu: { tila: 'heikko', rivit: 5000, roska: 12, ylivuodot: 3, hv_hz: 0.42, kysely_ok_pct: 55, muu: 'x', hv_max_vali_s: -1 }
  };
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: kokemus })).status, 200);
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: { ...kokemus, tila: 'muu' } })).status, 400);
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: { ...kokemus, tila: 'yhteys', mittaustyyppi: '' } })).status, 200, 'yhteys ilman mittausta (1.0.19)');
  // Kartoitus: satoja vastausnäytteitä, ohjainlaitteet ja käyttäjän tiedot hyväksytään, muut karsitaan
  const kys = {}; for (let i = 0; i < 300; i++) kys['7E7 22' + i.toString(16).toUpperCase().padStart(4, '0')] = { vastauksia: 1, ei_vastausta: 0, kielto: null, pituus: 2, nayte: 'A1B2' };
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: { ...kokemus, tila: 'kartoitus', kyselyt: kys, ohjainlaitteet: ['7E7', '18DADBF1', 'paha<'], kayttajan_tiedot: { akku_kwh: 60.48, soc_naytto: 61, lisatiedot: 'x'.repeat(400), muu: 1 } } })).status, 200, 'kartoitus (1.0.19)');
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', body: kokemus })).status, 401);
  const s = await kirjauduHallintaan(pyynto, aika);
  const r = (await pyynto('/api/hallinta/kokemukset', { evaste: s.evaste, otsakkeet: s.otsakkeet })).d.rivit;
  assert.equal(r.length, 3);
  assert.deepEqual(r.map(x => x.tila).sort(), ['estetty', 'kartoitus', 'yhteys']);
  const ka = r.find(x => x.tila === 'kartoitus');
  assert.equal(Object.keys(ka.kyselyt).length, 300); assert.deepEqual(ka.ohjainlaitteet, ['7E7', '18DADBF1']);
  assert.deepEqual(ka.kayttajan_tiedot, { akku_kwh: 60.48, soc_naytto: 61, lisatiedot: 'x'.repeat(300) });
  const k = r.find(x => x.tila === 'estetty');
  assert.equal(k.vin_alku, 'WVGZZZE2');
  for (const pois of ['vin', 'rekisteri', 'mittaaja']) assert.equal(k[pois], undefined, pois);
  assert.match(k.tili, /^T[0-9A-Z]{12}$/, 'tili tulee tunnistuksesta (1.0.20)');
  assert.deepEqual(Object.keys(k.kyselyt), ['BMS 2250CE']);
  assert.equal(k.kyselyt['BMS 2250CE'].kielto, 49);
  assert.equal(k.kunto_saatu, false);
  assert.equal(k.viesteja, 138211); assert.deepEqual(k.hylatyt_viestit, { pituus: 1004, hyppy: 3, katkennut: 0 });
  assert.equal(k.sovitin_malli, 'elm327'); assert.equal(k.sovitin_tuki, 'kokeellinen'); assert.equal(k.keskeytetty_sovitin, false);
  assert.deepEqual(k.laatu, { rivit: 5000, roska: 12, ylivuodot: 3, hv_hz: 0.42, kysely_ok_pct: 55, tila: 'heikko' });
  assert.match(k.kuukausi, /^\d{4}-\d{2}$/);
});

test('kehitysdata 1.0.20: aika, auton tunniste, tili, pitkät näytteet, väylän kartoitus ja tilin viimeisin käyttö', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const pohja = { tila: 'kartoitus', mittaustyyppi: 'kartoitus', merkki: 'MG', malli: 'Marvel R', versio: '1.0.20', yhteystapa: 'bluetooth',
    sovitin: 'Vgate vLinker FS (STN2120 v5.8.1)', aika: '2026-12-30T19:45Z', auto: '0123456789abcdef' };
  const pitka = 'AB'.repeat(400);
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: { ...pohja, kyselyt: { '7E5 22B0ED': { vastauksia: 2, ei_vastausta: 0, kielto: 0, pituus: 400, nayte: pitka }, '7E5 22B0EC': { vastauksia: 1, nayte: 'AB'.repeat(513) } } } })).status, 200);
  const vayla = [{ tunniste: '0x7ED', kpl: 40, taajuus_hz: 4.04, akku: true, vastaamatta: false, pituus: 7 }, { tunniste: 'paha', kpl: 1 }, { tunniste: '0x7EB', kpl: 0, taajuus_hz: 0, vastaamatta: true }];
  assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: { ...pohja, tila: 'vaylakartoitus', mittaustyyppi: 'vaylakartoitus', vayla, vayla_tulos: 'ok', aika: 'eilen', auto: 'EI-TIIVISTE' } })).status, 200);
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const r = (await pyynto('/api/hallinta/kokemukset', h)).d.rivit;
  const ka = r.find(x => x.tila === 'kartoitus'), va = r.find(x => x.tila === 'vaylakartoitus');
  assert.equal(ka.aika, '2026-12-30T19:45Z'); assert.equal(ka.auto, '0123456789abcdef'); assert.equal(ka.tili, va.tili); assert.match(ka.tili, /^T[0-9A-Z]{12}$/);
  assert.equal(ka.kyselyt['7E5 22B0ED'].nayte, pitka, 'koko 400 tavun vastaus');
  assert.equal(ka.kyselyt['7E5 22B0EC'].nayte, undefined, 'yli 512 tavun näyte hylätään');
  assert.equal(va.aika, undefined); assert.equal(va.auto, undefined, 'virheellinen aika ja tunniste karsitaan');
  assert.deepEqual(va.vayla, [{ tunniste: '0x7ED', kpl: 40, taajuus_hz: 4, akku: true, vastaamatta: false, pituus: 7 }, { tunniste: '0x7EB', kpl: 0, taajuus_hz: 0, akku: false, vastaamatta: true }]);
  assert.equal(va.vayla_tulos, 'ok');
  // Tilit-näkymä: viimeisin käyttöpäivä, versio ja käyttökerrat
  const tt = (await pyynto('/api/hallinta/tilit', h)).d.tilit.find(x => x.id === ka.tili);
  assert.match(tt.nahty, /^\d{4}-\d\d-\d\d$/); assert.ok(tt.versio); assert.equal(tt.kayttokerrat, 2); assert.equal(tt.autot, 1);
  // Mittauksen kulku (alku, tauko, jatko) kirjataan, vaikka mittaus ei koskaan valmistuisi
  for (const tila of ['aloitettu', 'tauko', 'jatkettu']) {
    assert.equal((await pyynto('/api/v1/kokemus', { method: 'POST', auth: tili, body: { ...pohja, tila, mittaustyyppi: 'pikatarkastus' } })).status, 200, tila);
  }
  // Tietosuoja: tilin tietojen vienti sisältää käyttökerrat, ja tilin poisto tekee riveistä jälleen nimettömiä
  const vienti = (await pyynto('/api/hallinta/tilit/' + ka.tili + '/tiedot', h)).d;
  assert.equal(vienti.kayttokerrat.length, 5); assert.equal(vienti.kayttokerrat.find(x => x.tila === 'kartoitus').auton_tunniste, '0123456789abcdef');
  assert.equal((await pyynto('/api/hallinta/tilit/' + ka.tili, { method: 'DELETE', ...h, body: { vahvista: ka.tili } })).d.kayttokertoja, 5);
  const jalkeen = (await pyynto('/api/hallinta/kokemukset', h)).d.rivit;
  assert.equal(jalkeen.length, 5, 'kehitysaineisto säilyy');
  assert.ok(jalkeen.every(x => !x.tili && !x.auto && !x.aika && x.kuukausi), 'ei tiliä, autoa eikä tarkkaa aikaa');
  // Kehitysnipun kuvaus mainitsee kartoitukset
  const z = await pyynto('/api/hallinta/kehitysnippu', { ...h, raaka: true });
  assert.equal(z.status, 200);
});

test('yrityksen tiedot kirjoitetaan sivuihin jo palvelimella (näkyvät ilman JavaScriptiä)', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const teksti = async (polku) => new TextDecoder().decode((await pyynto(polku)).raaka);
  // Ennen asetusta oletusteksti jää näkyviin, jotta puute huomataan, ja Y-tunnuksen rivi piilotetaan
  assert.match(await teksti('/tietosuoja'), /\[yrityksen nimi\]/);
  assert.match(await teksti('/yhteystiedot'), /data-yt-rivi="yTunnus" class="piilossa"/);
  const s = await kirjauduHallintaan(pyynto, aika);
  assert.equal((await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet,
    body: { yhteystiedot: { nimi: 'Testi & Poika Tmi', yTunnus: '1234567-1', osoite: 'Kylätie 1, 85800 Perho', sahkoposti: 'info@akveri.fi' } } })).status, 200);
  for (const polku of ['/', '/en', '/sv', '/yhteystiedot', '/en/contact', '/ehdot', '/tietosuoja', '/en/privacy', '/sv/dataskydd', '/menetelma']) {
    const h = await teksti(polku);
    assert.doesNotMatch(h, /\[yrityksen nimi\]|\[Y-tunnus\]/, polku);
    assert.match(h, /Testi &amp; Poika Tmi/, polku + ': nimi HTML-turvallisesti');
  }
  const yt = await teksti('/yhteystiedot');
  assert.match(yt, /1234567-1/); assert.match(yt, /Kylätie 1, 85800 Perho/);
  assert.doesNotMatch(yt, /data-yt-rivi="yTunnus" class="piilossa"/);
  // Hallinnan sivua ei muokata
  assert.doesNotMatch(await teksti('/hallinta'), /Testi &amp; Poika Tmi/);
});

test('beta-testaaja käsin (1.0.20): lisäys, sama Google-tili vain kerran ja tarkistukset', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const post = (body) => pyynto('/api/hallinta/testaajat', { method: 'POST', ...h, body });
  const r = await post({ nimi: 'Esa', sahkoposti: 'Esa@Example.com', auto: 'MG Marvel R 2022', lukulaite: 'vLinker FS', kieli: 'fi', muistiinpano: 'Facebook' });
  assert.equal(r.status, 200); assert.equal(r.d.googleTili, 'esa@example.com'); assert.equal(r.d.tila, 'uusi'); assert.equal(r.d.kasin, true);
  assert.equal((await post({ nimi: 'Esa 2', sahkoposti: 'toinen@example.com', googleTili: 'esa@example.com' })).status, 409, 'sama Google-tili');
  assert.equal((await post({ nimi: '', sahkoposti: 'x@example.com' })).status, 400);
  assert.equal((await post({ nimi: 'X', sahkoposti: 'ei-osoite' })).status, 400);
  const en = await post({ nimi: 'Bob', sahkoposti: 'bob@example.com', googleTili: 'bob.g@gmail.com', kieli: 'xx' });
  assert.equal(en.d.kieli, 'fi'); assert.equal(en.d.googleTili, 'bob.g@gmail.com');
  const d = (await pyynto('/api/hallinta/testaajat', h)).d;
  assert.equal(d.testaajat.length, 2);
  assert.ok([401, 403].includes((await pyynto('/api/hallinta/testaajat', { method: 'POST', body: { nimi: 'X', sahkoposti: 'x@example.com' } })).status), 'vain kirjautuneelle');
});

test('ongelmailmoitus: kuvaus, vapaaehtoinen sähköposti ja mittaustiedosto näkyvät hallinnassa', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const zip = Buffer.concat([Buffer.from([0x50, 0x4b, 0x03, 0x04]), Buffer.alloc(200, 7)]);
  const ok = await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: {
    kuvaus: 'Pikatarkastus jäi kesken.\nAuto: ID.4', sahkoposti: 'asiakas@example.fi', merkki: 'Volkswagen', malli: 'ID.4',
    mittaustyyppi: 'pikatarkastus', tila: 'keskeytetty', versio: '2.0.21', liite: zip.toString('base64') } });
  assert.equal(ok.status, 200);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: { kuvaus: 'x' } })).status, 400);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: { kuvaus: 'Hei', sahkoposti: 'ei-osoite' } })).status, 400);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: { kuvaus: 'Hei', liite: Buffer.from('roskaa').toString('base64') } })).status, 400);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', body: { kuvaus: 'Hei' } })).status, 401);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: { kuvaus: 'Ilman yhteystietoja' } })).status, 200);
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const lista = (await pyynto('/api/hallinta/palautteet', h)).d.palautteet;
  assert.equal(lista.length, 2);
  const p = lista.find(x => x.sahkoposti);
  assert.equal(p.kuvaus, 'Pikatarkastus jäi kesken.\nAuto: ID.4');
  assert.equal(p.liite, zip.length);
  assert.equal(p.tili, undefined);
  assert.equal(lista.find(x => !x.sahkoposti).liite, undefined);
  const liite = await pyynto('/api/hallinta/palautteet/' + p.id + '/liite', { ...h, raaka: true });
  assert.equal(liite.status, 200);
  assert.equal((await pyynto('/api/hallinta/palautteet/' + p.id + '/kasitelty', { method: 'POST', ...h, body: { kasitelty: true } })).status, 200);
  assert.equal((await pyynto('/api/hallinta/palautteet', h)).d.palautteet.find(x => x.id === p.id).kasitelty, true);
  assert.equal((await pyynto('/api/hallinta/palautteet/' + p.id, { method: 'DELETE', ...h })).status, 200);
  assert.equal((await pyynto('/api/hallinta/palautteet', h)).d.palautteet.length, 1);
});

test('ongelmailmoitus: kuvakaappaus, haku tilitunnuksella, tilin poisto ja automaattinen poisto 12 kk:n jälkeen', async (t) => {
  const { pyynto, aika, palvelin, kansio } = await kaynnista(t);
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const b = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const png = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(300, 3)]);
  const zip = Buffer.concat([Buffer.from([0x50, 0x4b, 0x03, 0x04]), Buffer.alloc(200, 7)]);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: a, body: { kuvaus: 'Näkymä jäi tyhjäksi', kuva: png.toString('base64'), liite: zip.toString('base64') } })).status, 200);
  // Vain kuvat kelpaavat kuvakaappaukseksi (sisällön perusteella), ja kuvalla on kokoraja
  const html = Buffer.from('<html><script>alert(1)</script></html>').toString('base64');
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: a, body: { kuvaus: 'Hei', kuva: html } })).status, 400);
  const iso = Buffer.concat([png, Buffer.alloc(6 * 1024 * 1024)]).toString('base64');
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: a, body: { kuvaus: 'Hei', kuva: iso } })).status, 413);
  assert.equal((await pyynto('/api/v1/palaute', { method: 'POST', auth: b, body: { kuvaus: 'Toisen tilin ilmoitus' } })).status, 200);
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  assert.equal((await pyynto('/api/hallinta/palautteet', h)).d.palautteet.length, 2);
  const omat = (await pyynto('/api/hallinta/palautteet?tili=' + a.tili, h)).d.palautteet;
  assert.equal(omat.length, 1);
  assert.deepEqual(omat[0].kuva, { tyyppi: 'png', koko: png.length });
  const kuva = await pyynto('/api/hallinta/palautteet/' + omat[0].id + '/kuva', h);
  assert.equal(kuva.status, 200);
  assert.match(kuva.h.get('content-disposition'), /^attachment;/);
  assert.equal(kuva.h.get('content-type'), 'application/octet-stream');
  assert.equal((await pyynto('/api/hallinta/palautteet/' + omat[0].id + '/kuva')).status, 401);
  // Tietopyyntö sisältää ilmoitukset, tilin poisto poistaa ne liitteineen
  const tiedot = (await pyynto('/api/hallinta/tilit/' + a.tili + '/tiedot', h)).d;
  assert.equal(tiedot.ongelmailmoitukset.length, 1);
  assert.equal(tiedot.ongelmailmoitukset[0].kuvakaappaus, true);
  const kansioP = path.join(kansio, 'data', 'palautteet');
  assert.equal(fs.readdirSync(kansioP).length, 2);
  assert.equal((await pyynto('/api/hallinta/tilit/' + a.tili, { method: 'DELETE', ...h, body: { vahvista: a.tili } })).d.palautteita, 1);
  assert.equal(fs.readdirSync(kansioP).length, 0);
  assert.equal((await pyynto('/api/hallinta/palautteet', h)).d.palautteet.length, 1);
  // Automaattinen poisto: ajastettu siivous poistaa yli 12 kk vanhat ilman, että hallintaa avataan
  aika.t += 366 * 86400000;
  assert.deepEqual(palvelin.sovellus.siivoa(), { palautteita: 1, kehitystiedostoja: 0 });
});

test('yhteydenotot: käsitelty viesti poistuu automaattisesti puolen vuoden kuluttua, käsittelemätön viimeistään kahden vuoden kuluttua', async (t) => {
  const { pyynto, aika, palvelin } = await kaynnista(t);
  for (const n of ['Eka', 'Toka']) {
    assert.equal((await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: n, sahkoposti: n.toLowerCase() + '@example.com', viesti: 'Kysymys', suostumus: true } })).status, 200);
  }
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const v = (await pyynto('/api/hallinta/viestit', h)).d.viestit;
  assert.equal(v.length, 2);
  const eka = v.find(x => x.nimi === 'Eka');
  assert.equal((await pyynto('/api/hallinta/viestit/' + eka.id, { method: 'POST', ...h, body: { kasitelty: true } })).status, 200);
  aika.t += 150 * 86400000;
  assert.equal(palvelin.hallinta.sailytysajat().viestit, 0);
  aika.t += 40 * 86400000;
  assert.equal(palvelin.hallinta.sailytysajat().viestit, 1);
  assert.deepEqual(Object.values(palvelin.varasto.get('viestit')).map(x => x.nimi), ['Toka']);
  aika.t += 2 * 365 * 86400000;
  assert.equal(palvelin.hallinta.sailytysajat().viestit, 1);
});

test('kehitysnippu: kaikki kehitystiedostot, käyrät ja kokemukset yhtenä zipinä, hakemistossa kehityksen liput', async (t) => {
  const { pyynto, g, aika } = await kaynnista(t);
  const zipLib = require('../lib/zip');
  const { PassThrough } = require('stream');
  const V = { 'X-AKVERI-Versio': '1.0.8' };
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'tok-n', 'akveri_testi_5', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'tok-n' } });
  const teeZip = async (tiedostot) => {
    const v = new PassThrough(); const osat = []; v.on('data', c => osat.push(c));
    const z = new zipLib.ZipVirta(v);
    for (const [nimi, obj] of Object.entries(tiedostot)) await z.lisaa(nimi, Buffer.from(JSON.stringify(obj)));
    await z.lopeta();
    return Buffer.concat(osat);
  };
  // Vanhan version ajotesti: lataus tauon aikana, mahdoton kapasiteetti, yhteyskatkoja
  const vanha = await teeZip({
    'mittaus.json': { muoto: 'akveri-kehitysdata', ohjelman_versio: '2.0.30', ajoneuvo: { malli_id: 'hy-ioniq-38' },
      mittaus: { tyyppi: 'ajotesti', tila: 'valmis', kesto_s: 314130, tulos: { versio: '2.0.30', purku: { soh_pct: 133.3, valmis: true },
        huomiot: ['Ajotesti ei täyttänyt raportin tarkkuusvaatimusta (epävarmuus ±6,5 %-yksikköä, vaatimus enintään ±3).'],
        meta: { osat: 5, merkinnat: { ladattu_ajossa: 299242 } } } } },
    'tapahtumat.json': [{ t: 0, teksti: 'Mittaus aloitettu (ajotesti)' }, { t: 32628, teksti: 'Akkua ladattiin mittauksen tauon aikana (61,9 kWh)' }],
    'naytteet.json': [{ t: 0 }, { t: 5 }, { t: 1039 }, { t: 1044 }],
  });
  // Uuden version ajotesti: lataus rajattu ajojaksojen väliin, katkot, päätetty tarkkuuden vuoksi
  const uusi = await teeZip({
    'mittaus.json': { muoto: 'akveri-kehitysdata', ohjelman_versio: '1.0.8', ajoneuvo: { malli_id: 'kia-ev6-77' },
      mittaus: { tyyppi: 'ajotesti', tila: 'valmis', kesto_s: 7200, tulos: { purku: { valmis: true, soh_pct: 92.1, jaksot: 3 }, yhteenveto: { kunto_pct: 92.14 },
        meta: { merkinnat: { ajojaksot: [{ syy: 'lataus' }, { syy: 'katko' }], katkot_ajossa: 4, keskeytetty_tarkkuus: 'syy' } } } } },
    'tapahtumat.json': [{ t: 10, teksti: 'Yhteys autoon oli poikki 40 s' }],
    'naytteet.json': [{ t: 0 }, { t: 5 }],
  });
  const tunnukset = [];
  for (const sisalto of [vanha, uusi]) {
    const l = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: V, body: { versio: '1.0.8', tyyppi: 'ajotesti' } })).d;
    const yv = { tyyppi: 'Ajotesti', mittaustyyppi: 'ajotesti', merkki: 'Hyundai', malli: 'Ioniq', vin: VIN, mittarilukema: 1000, mitattu: 1763020000, raporttinumero: '2026-00030' };
    assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus: l.tunnus, tarkiste: TARKISTE, yhteenveto: yv, versio: '1.0.8' } })).status, 200);
    assert.equal((await pyynto('/api/v1/kehitystiedosto', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus: l.tunnus, versio: '1.0.8', mittaustyyppi: 'ajotesti', merkki: 'Hyundai', malli: 'Ioniq', sisalto: sisalto.toString('base64') } })).status, 200);
    tunnukset.push(l.tunnus);
  }
  assert.equal((await pyynto('/api/hallinta/kehitysnippu')).status === 200, false, 'ilman kirjautumista ei saa ladata');
  const s = await kirjauduHallintaan(pyynto, aika);
  const r = await pyynto('/api/hallinta/kehitysnippu', { evaste: s.evaste, otsakkeet: s.otsakkeet });
  assert.equal(r.status, 200);
  assert.match(r.h.get('content-disposition'), /akveri-kehitysnippu-\d{4}-\d{2}-\d{2}\.zip/);
  const sis = zipLib.lue(r.raaka);
  const nimet = Object.keys(sis);
  for (const n of ['hakemisto.csv', 'hakemisto.json', 'mittauskayrat.json', 'kokemukset.json', 'LUEMINUT.txt']) assert.ok(nimet.includes(n), n);
  const akverit = nimet.filter(n => n.startsWith('kehitystiedostot/'));
  assert.equal(akverit.length, 2);
  for (const n of akverit) assert.equal(sis[n].readUInt32LE(0), 0x04034b50, 'mittaustiedosto sellaisenaan');
  const h = JSON.parse(sis['hakemisto.json'].toString('utf8'));
  const hv = h.find(x => x.ohjelman_versio === '2.0.30'), hu = h.find(x => x.ohjelman_versio === '1.0.8');
  assert.ok(hv.lataus_ajossa && hv.mahdoton_kapasiteetti && hv.tarkkuus_ei_tayttynyt && !hv.keskeytetty_tarkkuus, JSON.stringify(hv));
  assert.equal(hv.datan_aukkoja, 1); assert.equal(hv.osat, 5);
  assert.ok(hu.lataus_ajossa && !hu.mahdoton_kapasiteetti && hu.keskeytetty_tarkkuus && hu.yhteysongelmat, JSON.stringify(hu));
  assert.equal(hu.katkoja, 4); assert.equal(hu.ajojaksot, 3); assert.equal(hu.kunto_pct, 92.1);
  const kaikki = r.raaka.toString('latin1') + sis['hakemisto.csv'].toString('utf8');
  for (const kielletty of [a.tili, ...tunnukset, VIN]) assert.ok(!kaikki.includes(kielletty), 'tunniste nipussa: ' + kielletty);
  assert.ok(sis['hakemisto.csv'].toString('utf8').split('\r\n')[0].includes('lataus_ajossa;mahdoton_kapasiteetti'));
});

test('kehitystiedostot: vain rekisteröidystä mittauksesta, hallinnassa ilman tilitunnusta, poisto suostumuksen perumisella, raportin ja tilin poistolla', async (t) => {
  const { pyynto, g, palvelin, aika } = await kaynnista(t);
  palvelin.varasto.get('asetukset').betaVaihe = false;     // suostumuksella lähetetyt (beta-vaihe erikseen alla)
  const V = { 'X-AKVERI-Versio': '2.0.25' };
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const b = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'tok-k', 'akveri_testi_5', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'tok-k' } });
  const zip = Buffer.concat([Buffer.from([0x50, 0x4b, 0x03, 0x04]), Buffer.alloc(200, 1)]).toString('base64');
  const mittaus = async (rekisteroi = true) => {
    const l = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: V, body: { versio: '2.0.25', tyyppi: 'ajotesti' } })).d;
    if (rekisteroi) {
      const yv = { tyyppi: 'Ajotesti', mittaustyyppi: 'ajotesti', merkki: 'Tesla', malli: 'Model 3', vin: VIN, mittarilukema: 61234, mitattu: 1763020000, raporttinumero: '2026-00020' };
      assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus: l.tunnus, tarkiste: TARKISTE, yhteenveto: yv, versio: '2.0.25' } })).status, 200);
    }
    return l.tunnus;
  };
  const laheta = (tili, tunnus, sisalto = zip) => pyynto('/api/v1/kehitystiedosto', { method: 'POST', auth: tili, otsakkeet: V, body: { tunnus, versio: '2.0.25', mittaustyyppi: 'ajotesti', merkki: 'Tesla', malli: 'Model 3', sisalto } });
  const kesken = await mittaus(false);
  assert.equal((await laheta(a, kesken)).status, 409, 'rekisteröimätöntä ei hyväksytä');
  const m1 = await mittaus(), m2 = await mittaus(), m3 = await mittaus();
  assert.equal((await laheta(b, m1)).status, 404, 'toisen tilin mittausta ei hyväksytä');
  assert.equal((await laheta(a, m1, Buffer.from('ei zip').toString('base64'))).status, 400);
  for (const m of [m1, m2, m3]) assert.equal((await laheta(a, m)).status, 200);
  assert.equal((await laheta(a, m1)).status, 200, 'sama mittaus korvaa aiemman');
  const kansio = path.join(palvelin.varasto.kansio, 'kehitysdata');
  assert.equal(fs.readdirSync(kansio).length, 3);
  const s = await kirjauduHallintaan(pyynto, aika);
  const H = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const lista = (await pyynto('/api/hallinta/kehitystiedostot', H)).d.rivit;
  assert.equal(lista.length, 3);
  const lj = JSON.stringify(lista);
  for (const kielletty of [a.tili, m1, m2, VIN]) assert.ok(!lj.includes(kielletty), kielletty);
  const lataus = await pyynto('/api/hallinta/kehitystiedostot/' + lista[0].id, H);
  assert.equal(lataus.status, 200);
  // Pääsy omiin tietoihin näyttää lähetetyt tiedostot
  assert.equal((await pyynto('/api/v1/tili/tiedot', { method: 'POST', auth: a, body: {} })).d.kehitystiedostot.length, 3);
  // Raportin tietojen poisto poistaa sen kehitystiedoston
  await pyynto('/api/v1/testi/poista-tiedot', { method: 'POST', auth: a, body: { tunnus: m3 } });
  assert.equal(fs.readdirSync(kansio).length, 2);
  // Suostumuksen peruminen poistaa kaikki tilin tiedostot
  assert.equal((await pyynto('/api/v1/kehitystiedosto/poista', { method: 'POST', auth: a, otsakkeet: V, body: {} })).d.poistettu, 2);
  assert.equal(fs.readdirSync(kansio).length, 0);
  // Tilin poisto poistaa tiedostot
  await laheta(a, m1);
  assert.equal(fs.readdirSync(kansio).length, 1);
  await pyynto('/api/v1/tili/poista', { method: 'POST', auth: a, body: { vahvista: true } });
  assert.equal(fs.readdirSync(kansio).length, 0);
  // Säilytysaika 12 kuukautta
  const c = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'tok-c', 'akveri_testi_5', c.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: c, body: { tuote: 'akveri_testi_5', ostotunnus: 'tok-c' } });
  const l = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: c, otsakkeet: V, body: { versio: '2.0.25', tyyppi: 'ajotesti' } })).d;
  await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: c, otsakkeet: V, body: { tunnus: l.tunnus, tarkiste: TARKISTE, yhteenveto: { tyyppi: 'Ajotesti', mittaustyyppi: 'ajotesti', merkki: 'Tesla', malli: 'Model 3', mitattu: 1763020000 }, versio: '2.0.25' } });
  assert.equal((await laheta(c, l.tunnus)).status, 200);
  aika.t += 366 * 86400e3;
  assert.equal(palvelin.sovellus.kehitystiedostot().length, 0);
  assert.equal(fs.readdirSync(kansio).length, 0);
});

test('versiointi alusta: hallintaan tallennettu 2.x-versio poistuu, kun palvelin on 1.x, ja sovellus 1.0.0 toimii', async (t) => {
  const vanha = { vahimmaisversio: '2.0.33', uusinVersio: '2.0.33' };
  const { pyynto } = await kaynnista(t, { asetuksia: vanha });
  const tila = (await pyynto('/api/v1/tila')).d;
  assert.equal(tila.versio, require('../package.json').version);
  assert.equal(tila.vahimmaisversio, '1.0.0');
  assert.equal(tila.uusinVersio, '');
  const a = (await pyynto('/api/v1/tili', { method: 'POST', otsakkeet: { 'X-AKVERI-Versio': '1.0.0' } })).d;
  const v = await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: { 'X-AKVERI-Versio': '1.0.0' }, body: { versio: '1.0.0', tyyppi: 'pikatarkastus' } });
  assert.notEqual(v.status, 426);
  // Kun numerointi myöhemmin luonnostaan ylittää 2.0.0, tallennettuja versioita ei enää poisteta
  const k2 = await kaynnista(t, { asetuksia: vanha, lisaEnv: { AKVERI_VERSIO: '2.1.0' } });
  assert.equal((await k2.pyynto('/api/v1/tila')).d.vahimmaisversio, '2.0.33');
});

test('raportin mittaustyyppi vaaditaan versiolta 1.0.0', async (t) => {
  const { pyynto } = await kaynnista(t, { asetuksia: { maksuton: true } });
  const V = { 'X-AKVERI-Versio': '1.0.0' };
  const a = (await pyynto('/api/v1/tili', { method: 'POST', otsakkeet: V })).d;
  const l = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: V, body: { alusta: 'android', versio: '1.0.0', tyyppi: 'ajotesti' } })).d;
  assert.ok(l.tunnus, JSON.stringify(l));
  const r = await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus: l.tunnus, tarkiste: TARKISTE, versio: '1.0.0', yhteenveto: { kunto_pct: 90 } } });
  assert.equal(r.status, 409);
});

test('tietoturva: väärinkäytökset kirjataan, ilmoitetaan sähköpostiin ja koneelliset yritykset estetään', async (t) => {
  const smtp = await smtpPalvelin(); t.after(smtp.sulje);
  const { pyynto, aika, palvelin, g } = await kaynnista(t, { lisaEnv: { LUOTETTU_PROXY: '1' } });
  const s = await kirjauduHallintaan(pyynto, aika);
  const H = s.otsakkeet;
  const posti = { host: '127.0.0.1', port: smtp.portti, lahettaja: 'AKVERI <noreply@akveri.fi>', vastaanottaja: 'omistaja@akveri.fi' };
  assert.equal((await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: H, body: { posti } })).status, 200);
  const odotaPostia = async (n) => { for (let i = 0; i < 100 && smtp.viestit.length < n; i++) await new Promise(r => setTimeout(r, 20)); return smtp.viestit.length; };
  const otsikot = () => smtp.viestit.map(v => v.data);
  const ip = (osoite) => ({ 'X-Forwarded-For': osoite });
  const tt = async (kysely = '') => (await pyynto('/api/hallinta/tietoturva' + kysely, { evaste: s.evaste })).d;

  // 1. Sama osto toiselle tilille → vakava tapahtuma ja ilmoitus heti
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const b = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'token-x', 'akveri_testi_1', a.tili);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-x' } })).status, 200);
  assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: b, otsakkeet: ip('198.51.100.7'), body: { tuote: 'akveri_testi_1', ostotunnus: 'token-x' } })).status, 409);
  assert.equal(await odotaPostia(1), 1);
  assert.match(otsikot()[0], /Subject: =\?UTF-8\?|Subject: AKVERI: TIETOTURVAH/);
  let d = await tt();
  const ostoRivi = d.rivit.find(r => r.tyyppi === 'osto_toinen_tili');
  assert.ok(ostoRivi && ostoRivi.taso === 'vakava' && ostoRivi.tili === b.tili && ostoRivi.ip === '198.51.100.7' && ostoRivi.ilmoitettu);

  // 2. Väärät tunnukset samasta osoitteesta: 20 → ilmoitus (kerran), 200 → automaattinen esto tunniksi
  const vaara = { tili: a.tili, avain: 'x'.repeat(43) };
  for (let i = 0; i < 19; i++) await pyynto('/api/v1/saldo', { auth: vaara, otsakkeet: ip('203.0.113.5') });
  assert.equal(smtp.viestit.length, 1, '19 yritystä ei vielä ilmoita');
  await pyynto('/api/v1/saldo', { auth: vaara, otsakkeet: ip('203.0.113.5') });
  assert.equal(await odotaPostia(2), 2);
  for (let i = 0; i < 30; i++) await pyynto('/api/v1/saldo', { auth: vaara, otsakkeet: ip('203.0.113.5') });
  await new Promise(r => setTimeout(r, 100));
  assert.equal(smtp.viestit.length, 2, 'sama asia ilmoitetaan vain kerran kuudessa tunnissa');
  d = await tt();
  const tunnistus = d.rivit.find(r => r.tyyppi === 'tunnistus');
  assert.equal(tunnistus.maara, 50, 'toistuvat yritykset kootaan yhdelle riville');
  for (let i = 0; i < 150; i++) await pyynto('/api/v1/saldo', { auth: vaara, otsakkeet: ip('203.0.113.5') });
  assert.equal(await odotaPostia(3), 3, 'automaattisesta estosta ilmoitetaan');
  assert.match(Buffer.from(smtp.viestit[2].data.split('\n\n')[1].replace(/\n/g, ''), 'base64').toString(), /estettiin automaattisesti/);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a, otsakkeet: ip('203.0.113.5') })).status, 403, 'estetty osoite ei pääse oikeallakaan tunnuksella');
  assert.equal((await pyynto('/', { otsakkeet: ip('203.0.113.5') })).status, 403, 'estetty osoite ei näe sivustoa');
  assert.equal((await pyynto('/api/v1/saldo', { auth: a, otsakkeet: ip('203.0.113.6') })).status, 200, 'muut osoitteet toimivat');
  assert.ok((await tt()).estot.some(e => e.ip === '203.0.113.5' && e.tekija === 'automaattinen'));
  // Jos omistaja on estänyt itsensä, palvelimen ylläpitokomento vapauttaa eston käynnissä olevalta palvelimelta
  const { suorita } = require('../yllapito');
  const ulos = []; await new Promise(r => setTimeout(r, 20));
  assert.equal(suorita(['vapauta-estot', '203.0.113.5'], { env: { DB_DIR: palvelin.varasto.kansio }, ulos: (x) => ulos.push(x), nyt: () => aika.t }), 0);
  assert.match(ulos[0], /Vapautettu: 203\.0\.113\.5/);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a, otsakkeet: ip('203.0.113.5') })).status, 200, 'vapautus tulee voimaan heti');
  aika.t += 3600000 + 1000;
  // Hallinnan istunto vanheni ajan kuluessa: kirjaudutaan uudelleen samasta (tutusta) osoitteesta
  aika.t += 31000;
  const uusi = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: H, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(s.salaisuus, aika.t) } });
  assert.equal(uusi.status, 200); s.evaste = uusi.h.get('set-cookie').split(';')[0];

  // 3. Raportin muutosyritys: toinen mittaus samalle luvalle
  osto(g, 'token-y', 'akveri_testi_1', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_1', ostotunnus: 'token-y' } });
  const lupa = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: {} })).d;
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: TARKISTE, yhteenveto: { vin: VIN, mittaustyyppi: 'pikatarkastus' } } })).status, 200);
  assert.equal((await pyynto('/api/v1/testi/raportti', { method: 'POST', auth: a, body: { tunnus: lupa.tunnus, tarkiste: 'cd'.repeat(32), yhteenveto: { vin: VIN, mittaustyyppi: 'pikatarkastus' } } })).status, 409);
  assert.ok((await tt()).rivit.some(r => r.tyyppi === 'raportti_ristiriita' && r.tili === a.tili));
  // Valmistenumeron arvailu ja tunnusten arvailu tarkistussivulla
  for (let i = 0; i < 10; i++) await pyynto('/api/v1/vahvistus/' + lupa.tunnus + '?vin=5YJ3E7EB1LF00' + String(1000 + i), { otsakkeet: ip('192.0.2.44') });
  for (let i = 0; i < 30; i++) await pyynto('/api/v1/vahvistus/AK' + String(i).padStart(10, '0'), { otsakkeet: ip('192.0.2.44') });
  d = await tt();
  assert.ok(d.rivit.some(r => r.tyyppi === 'vin_arvailu' && r.ip === '192.0.2.44' && r.maara === 10));
  assert.ok(d.rivit.some(r => r.tyyppi === 'raportin_haku' && r.maara === 30));
  // Haavoittuvuuksien haku tuntemattomiin osoitteisiin
  for (let i = 0; i < 30; i++) await pyynto('/api/wp-admin' + i, { otsakkeet: ip('192.0.2.99') });
  assert.ok((await tt()).rivit.some(r => r.tyyppi === 'tuntematon' && r.maara === 30));

  // 4. Hallinnan kirjautumisyritykset ja kirjautuminen uudesta osoitteesta
  const ennen = await odotaPostia(99);
  for (let i = 0; i < 5; i++) await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: { ...H, ...ip('198.51.100.66') }, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'vaara-salasana-000', koodi: '000000' } });
  assert.ok(await odotaPostia(ennen + 1) > ennen, 'toistuvista kirjautumisyrityksistä ilmoitetaan');
  assert.ok((await tt()).rivit.some(r => r.tyyppi === 'kirjautuminen' && r.taso === 'vakava'));
  aika.t += 31000;
  const kk = await pyynto('/api/hallinta/kirjaudu', { method: 'POST', otsakkeet: { ...H, ...ip('198.51.100.200') }, body: { sahkoposti: 'omistaja@akveri.fi', salasana: 'pitka-salasana-123', koodi: totp.koodiNyt(s.salaisuus, aika.t) } });
  assert.equal(kk.status, 200);
  d = await tt();
  assert.ok(d.rivit.some(r => r.tyyppi === 'uusi_osoite' && r.kayttaja), 'kirjautuminen uudesta osoitteesta kirjataan');
  assert.ok(!d.rivit.some(r => r.tyyppi === 'uusi_osoite' && r.ip === '127.0.0.1'), 'ensimmäinen kirjautuminen ei ole hälytys');

  // 5. Käsin esto ja vapautus; omaa osoitetta ei voi estää
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { ip: '127.0.0.1' } })).status, 409);
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { ip: 'ei osoite' } })).status, 400);
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { ip: '192.0.2.99', kesto: '7vrk', syy: 'Skanneri' } })).status, 200);
  assert.equal((await pyynto('/api/v1/tila', { otsakkeet: ip('192.0.2.99') })).status, 403);
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'DELETE', evaste: s.evaste, otsakkeet: H, body: { ip: '192.0.2.99' } })).d.ok, true);
  assert.equal((await pyynto('/api/v1/tila', { otsakkeet: ip('192.0.2.99') })).status, 200);
  // IPv6: esto koskee liittymän koko /64-verkkoa, joten osoitetta vaihtamalla ei pääse ohi
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { ip: '2001:db8:1:2::9', kesto: '1h' } })).status, 200);
  assert.equal((await pyynto('/api/v1/tila', { otsakkeet: ip('2001:db8:1:2:aaaa::77') })).status, 403);
  assert.equal((await pyynto('/api/v1/tila', { otsakkeet: ip('2001:db8:1:3::77') })).status, 200);
  assert.ok((await tt()).estot.some(e => e.ip === '2001:db8:1:2::/64'));
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'DELETE', evaste: s.evaste, otsakkeet: H, body: { ip: '2001:db8:1:2::/64' } })).d.ok, true);
  // Muutokset vaativat kirjautumisen ja hallinnan otsakkeen
  assert.equal((await pyynto('/api/hallinta/tietoturva')).status, 401);
  assert.equal((await pyynto('/api/hallinta/tietoturva/esto', { method: 'POST', evaste: s.evaste, body: { ip: '192.0.2.1' } })).status, 403);

  // 6. Käsittely, yhteenveto ja tietosuoja (tilin tiedot, tilin poisto)
  const id = (await tt()).rivit[0].id;
  assert.equal((await pyynto('/api/hallinta/tietoturva/' + id, { method: 'POST', evaste: s.evaste, otsakkeet: H, body: { kasitelty: true } })).status, 200);
  assert.ok(!(await tt('?avoimet=1')).rivit.some(r => r.id === id));
  assert.ok((await pyynto('/api/hallinta/yhteenveto', { evaste: s.evaste })).d.tietoturva.vakavat >= 1);
  assert.ok((await pyynto('/api/v1/tili/tiedot', { method: 'POST', auth: b, body: {} })).d.tietoturvatapahtumat.length >= 1);
  assert.equal((await pyynto('/api/v1/tili/poista', { method: 'POST', auth: b, body: { vahvista: true } })).status, 200);
  assert.ok(!(await tt()).rivit.some(r => r.tili === b.tili), 'tilin poisto poistaa sen tapahtumat');
  // Ilmoitukset voi ottaa pois käytöstä
  assert.deepEqual((await pyynto('/api/hallinta/tietoturva/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: H, body: { ilmoitukset: false } })).d, { ilmoitukset: false, autoesto: true });
  const n = await odotaPostia(99);
  for (let i = 0; i < 25; i++) await pyynto('/api/v1/saldo', { auth: vaara, otsakkeet: ip('203.0.113.77') });
  await new Promise(r => setTimeout(r, 100));
  assert.equal(smtp.viestit.length, n);

  // 7. Kirjanpidon muutos palvelimen ulkopuolelta havaitaan ajoitetussa tarkistuksessa
  const kp = path.join(palvelin.varasto.kansio, 'kirjanpito.jsonl');
  fs.writeFileSync(kp, fs.readFileSync(kp, 'utf8').replace('"muutos":1', '"muutos":9'));
  assert.equal(palvelin.varasto.tarkistaKirjanpito(), false);

  // 8. Tapahtumat poistuvat 90 päivän kuluttua
  aika.t += 91 * 86400000;
  palvelin.valvonta.siivoa();
  assert.equal(palvelin.valvonta.lista().rivit.length, 0);
  assert.ok(JSON.parse(fs.readFileSync(path.join(palvelin.varasto.kansio, 'tapahtumat.json'), 'utf8')).rivit.length === 0);
});

test('esittelytila kaikille: hallinnan valinta avaa esittelyn kaikille tileille ilman testitilin oikeuksia', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  let saldo = (await pyynto('/api/v1/saldo', { auth: a })).d;
  assert.equal(saldo.esittely, false); assert.equal(saldo.testitili, false);
  assert.equal((await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { esittelyKaikille: true } })).d.esittelyKaikille, true);
  saldo = (await pyynto('/api/v1/saldo', { auth: a })).d;
  assert.equal(saldo.esittely, true, 'esittely avautuu kaikille');
  assert.equal(saldo.testitili, false, 'testitilin oikeudet eivät tule mukana');
  assert.equal((await pyynto('/api/hallinta/yhteenveto', { evaste: s.evaste })).d.esittelyKaikille, true);
  // Hylätty tallennus ei saa muuttaa mitään: esittelytila ja muut kentät pysyvät ennallaan, vaikka pyynnössä oli muitakin arvoja
  const ennen = (await pyynto('/api/hallinta/asetukset', { evaste: s.evaste })).d;
  const hylatty = await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { playLinkki: '', hinnasto: '', esittelyKaikille: false, myyntiTestitileille: true, hyvitysaikaMin: 0 } });
  assert.equal(hylatty.status, 400);
  const jalkeen = (await pyynto('/api/hallinta/asetukset', { evaste: s.evaste })).d;
  assert.deepEqual(jalkeen, ennen, 'hylätty tallennus muutti asetuksia');
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.esittely, true);
  // Testitilin luvat ja maksuttomuus eivät muutu: mittauslupa on tavallinen (ei testi)
  const lupa = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: {} }));
  assert.notEqual(lupa.d && lupa.d.testi, true);
  // Valinnan voi poistaa, ja muut asetukset säilyvät
  assert.equal((await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: s.otsakkeet, body: { esittelyKaikille: false } })).d.esittelyKaikille, false);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.esittely, false);
  // Vain kirjautunut omistaja voi muuttaa valintaa
  assert.ok([401, 403].includes((await pyynto('/api/hallinta/asetukset', { method: 'PUT', body: { esittelyKaikille: true } })).status));
});

test('kirjanpito: kuukausiyhteenveto, testiostojen erottelu ja CSV-viennit kirjanpitoon', async (t) => {
  const { pyynto, aika, g } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const H = s.otsakkeet;
  // Tuotteiden hinnat kirjanpidon arviota varten (pilkku desimaalina kelpaa)
  const as = await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: H, body: { tuotteet: [
    { tuote: 'akveri_krediitit_1', krediitit: 1, hinta: '4,90' }, { tuote: 'akveri_krediitit_10', krediitit: 10, hinta: 39.9 }, { tuote: 'akveri_krediitit_3', krediitit: 3, hinta: '' }] } });
  assert.equal(as.status, 200);
  assert.deepEqual(as.d.tuotteet.map(x => x.hinta), [4.9, 39.9, undefined]);
  assert.equal((await pyynto('/api/hallinta/asetukset', { method: 'PUT', evaste: s.evaste, otsakkeet: H, body: { tuotteet: [{ tuote: 'akveri_krediitit_1', krediitit: 1, hinta: 'ilmainen' }] } })).status, 400);
  // Sovellus ei saa hintoja tuotelistassa (Play näyttää oikean hinnan)
  assert.deepEqual(Object.keys((await pyynto('/api/v1/tuotteet')).d.tuotteet[0]).sort(), ['krediitit', 'tuote']);

  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  const kk = new Date(aika.t).toISOString().slice(0, 7);
  osto(g, 'k1', 'akveri_krediitit_10', a.tili);
  osto(g, 'k2', 'akveri_krediitit_1', a.tili);
  osto(g, 'k3', 'akveri_krediitit_1', a.tili, { purchaseType: 0 });   // lisenssitestaajan testiosto
  for (const [tok, tuote] of [['k1', 'akveri_krediitit_10'], ['k2', 'akveri_krediitit_1'], ['k3', 'akveri_krediitit_1']])
    assert.equal((await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote, ostotunnus: tok } })).status, 200);
  const lupa = (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, body: {} })).d;
  assert.ok(lupa.tunnus);

  const r = (await pyynto(`/api/hallinta/kirjanpito/raportti?alku=${kk}&loppu=${kk}`, { evaste: s.evaste })).d;
  const m = r.kuukaudet[0];
  assert.equal(m.ostoja, 2, 'testiosto ei ole myyntiä');
  assert.equal(m.ostetutKrediitit, 11);
  assert.equal(m.testiostoja, 1);
  assert.equal(m.arvioEur, 44.8);
  assert.equal(m.kaytetyt, 1);
  assert.equal(m.saldoKaudenLopussa, 11, 'käyttämättömät krediitit kauden lopussa (testiosto mukana saldossa)');
  assert.equal(r.yhteensa.ostoja, 2);

  const y = await pyynto(`/api/hallinta/kirjanpito/yhteenveto.csv?alku=${kk}&loppu=${kk}`, { evaste: s.evaste });
  assert.equal(y.status, 200);
  assert.match(y.h.get('content-type'), /text\/csv/);
  assert.match(y.h.get('content-disposition'), /attachment; filename="akveri-krediitit-yhteenveto-/);
  assert.match(y.d, /Kuukausi;Ostoja \(kpl\);Ostetut krediitit/);
  assert.match(y.d, new RegExp(kk + ';2;11;44,80;'), 'desimaalipilkku ja puolipiste');
  const tp = await pyynto(`/api/hallinta/kirjanpito/tapahtumat.csv?alku=${kk}&loppu=${kk}`, { evaste: s.evaste });
  assert.equal(tp.status, 200);
  assert.match(tp.d, /^Päivämäärä;Kellonaika;Tapahtuma/);
  assert.match(tp.d, /GPA\.1234-k1/);
  assert.match(tp.d, /testiosto, ei myyntiä/);
  // BOM (Excel tunnistaa UTF-8:n) ja kaavojen suojaus
  const kr = require('../lib/kirjanpitoraportti');
  assert.ok(kr.tapahtumatCsv({ rivit: [], ostot: {}, alku: kk, loppu: kk }).startsWith('\ufeff'));
  const vaarallinen = kr.tapahtumatCsv({ rivit: [{ aika: new Date(aika.t).toISOString(), tili: 'T1', muutos: 1, syy: 'ylläpito', viite: '', tekija: '=HYPERLINK("x")', selite: '+1' }], ostot: {}, alku: kk, loppu: kk });
  assert.match(vaarallinen, /;'\+1;/); assert.match(vaarallinen, /"'=HYPERLINK\(""x""\)"/);
  // Virheellinen kausi ja kirjautumaton pyyntö
  assert.equal((await pyynto('/api/hallinta/kirjanpito/raportti?alku=2026-13&loppu=2026-01', { evaste: s.evaste })).status, 400);
  assert.equal((await pyynto(`/api/hallinta/kirjanpito/tapahtumat.csv?alku=${kk}&loppu=${kk}`)).status, 401);
});

const SMTP = (smtp) => ({ host: '127.0.0.1', port: smtp.portti, user: 'posti', pass: 'salainen', lahettaja: 'AKVERI <noreply@akveri.fi>', lahettajaOmat: 'AKVERI <info@akveri.fi>', vastaanottaja: 'omistaja@akveri.fi' });
const runko = (v) => Buffer.from(v.data.split('\n\n')[1].replace(/\n/g, ''), 'base64').toString('utf8');
const odota = async (ehto) => { for (let i = 0; i < 100 && !ehto(); i++) await new Promise(r => setTimeout(r, 20)); assert.ok(ehto(), 'odotettu tila ei toteutunut'); };
const BETA = { nimi: 'Tess Tester', sahkoposti: 'tess@example.com', aihe: 'Beta-testaus', googleTili: 'Tess.Tester@gmail.com', auto: 'Kia EV6 2022', lukulaite: 'OBDLink MX+', puhelin: 'Pixel 8', maa: 'Latvia', viesti: '', suostumus: true, kieli: 'en' };

test('beta-testaajahaku: lomakkeen omat kentät ja tieto Googlesta kolmella kielellä, ilmoittautuminen tulee testaajiin eikä viesteihin', async (t) => {
  const { pyynto, aika, palvelin } = await kaynnista(t);
  assert.equal((await pyynto('/api/sivusto/tiedot')).d.betaHaku, false, 'oletuksena pois');
  // Aihe, ohje ja kentät ovat sivulla valmiina mutta piilossa, myös maksuttoman jakson sivuilla
  for (const [nimi, aihe, google, laite] of [['yhteystiedot', 'Beta-testaus', /Osoite välittyy silloin Googlelle/, /Emme korvaa lukulaitteen hankintaa/],
    ['yhteystiedot-en', 'Beta testing', /address is passed on to Google/, /do not refund the cost of the reader/], ['yhteystiedot-sv', 'Betatestning', /Adressen lämnas då ut till Google/, /ersätter inte kostnaden för läsaren/]]) {
    for (const loppu of ['.html', '.hylly.html']) {
      const html = fs.readFileSync(path.join(__dirname, '..', 'sivusto', nimi + loppu), 'utf8');
      assert.ok(html.includes('<option value="Beta-testaus" data-beta hidden disabled>' + aihe + '</option>'), nimi + loppu);
      assert.match(html, /<div class="piilossa" id="y-beta"/); assert.match(html, /<div class="piilossa" data-vain-beta>\s*<label for="y-google">/);
      assert.match(html, google); assert.match(html, laite); assert.doesNotMatch(html, /TIETOSUOJA/);
    }
  }
  const lomake = (muutos = {}) => pyynto('/api/sivusto/viesti', { method: 'POST', body: { ...BETA, ...muutos } });
  assert.equal((await lomake()).status, 409, 'haku pois: ilmoittautumista ei oteta vastaan');
  palvelin.varasto.get('asetukset').betaHaku = true;
  aika.t += 3600001;   // pyyntöraja nollautuu
  // Virheet kävijän kielellä
  assert.match((await lomake({ googleTili: 'ei osoite' })).d.virhe, /Google account/);
  assert.match((await lomake({ auto: '', kieli: 'sv' })).d.virhe, /bilens märke/);
  assert.match((await lomake({ suostumus: false, kieli: 'fi' })).d.virhe, /Vahvista/);
  assert.equal((await lomake()).status, 200);
  assert.equal((await lomake({ sahkoposti: 'uusi@example.com' })).status, 200, 'sama vastaus myös toisella kerralla');
  assert.equal((await lomake({ googleTili: 'x@gmail.com' })).status, 429, 'pyyntöraja koskee myös beta-lomaketta');
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  assert.equal((await pyynto('/api/hallinta/asetukset', { method: 'PUT', ...h, body: { betaHaku: true } })).d.betaHaku, true);
  const d = (await pyynto('/api/hallinta/testaajat', h)).d;
  assert.equal(d.testaajat.length, 1, 'sama Google-tili vain kerran');
  const x = d.testaajat[0];
  assert.equal(x.googleTili, 'tess.tester@gmail.com'); assert.equal(x.sahkoposti, 'uusi@example.com'); assert.equal(x.auto, 'Kia EV6 2022'); assert.equal(x.maa, 'Latvia');
  assert.equal(x.tila, 'uusi'); assert.equal(x.googleTieto, true); assert.equal(x.kieli, 'en');
  assert.equal((await pyynto('/api/hallinta/viestit', h)).d.viestit.length, 0);
  assert.equal((await pyynto('/api/hallinta/yhteenveto', h)).d.beta.kopioimatta, 1);
  assert.equal((await pyynto('/api/hallinta/testaajat')).status, 401, 'vain kirjautuneelle');
});

test('beta-testaajat 1.0.19: odottavat, valittujen vienti, oma ja yhteinen viesti omalla kielellä, testiviesti ja ohjeviestin päivitys', async (t) => {
  const smtp = await smtpPalvelin(); t.after(smtp.sulje);
  // Versiolle 1.0.18 muokattu ohjeviesti korvataan kerran uudella oletuksella (aiempi tallessa)
  const { pyynto, aika, palvelin } = await kaynnista(t, { asetuksia: { betaHaku: true, betaViestit: { fi: { otsikko: 'Vanha', teksti: 'Lisää ensin auto {linkki}' } } } });
  const a = palvelin.varasto.get('asetukset');
  assert.equal(a.betaViestitVersio, 20); assert.deepEqual(a.betaViestit, {}); assert.equal(a.betaViestitAiemmat.fi.otsikko, 'Vanha');
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const post = (p, body) => pyynto('/api/hallinta' + p, { method: 'POST', ...h, body: body || {} });
  const put = (p, body) => pyynto('/api/hallinta' + p, { method: 'PUT', ...h, body });
  for (const [kieli, nimi] of [['fi', 'Aino'], ['en', 'Bob'], ['sv', 'Cia']]) assert.equal((await pyynto('/api/sivusto/viesti', { method: 'POST', body: { ...BETA, kieli, nimi, sahkoposti: kieli + '@example.com', googleTili: kieli + '@gmail.com' } })).status, 200);
  let d = (await pyynto('/api/hallinta/testaajat', h)).d;
  assert.ok(d.pohjat.malli_ei_viela.fi.teksti.includes('{nimi}') && d.pohjat.odottaa_paikat.sv.otsikko && d.aiemmatViestit);
  assert.doesNotMatch(d.viestipohjat.fi.teksti, /Lisää ensin auto/); assert.match(d.viestipohjat.fi.teksti, /pikatarkastuksesta/);
  const id = (k) => d.testaajat.find(x => x.kieli === k).id;
  // Odottava testaaja ei ole vietävissä Play Consoleen, mutta pysyy listalla
  assert.equal((await post('/testaajat/' + id('sv'), { tila: 'odottaa' })).d.tila, 'odottaa');
  assert.deepEqual((await pyynto('/api/hallinta/testaajat/google?vain=uudet', h)).d.tilit.map(x => x.googleTili).sort(), ['en@gmail.com', 'fi@gmail.com']);
  // Vain valittujen vienti ja merkintä
  const val = (await pyynto('/api/hallinta/testaajat/google?vain=uudet&idt=' + id('fi') + ',' + id('sv'), h)).d.tilit;
  assert.deepEqual(val.map(x => x.googleTili), ['fi@gmail.com']);
  assert.equal((await post('/testaajat/kopioitu', { idt: val.map(x => x.id) })).d.merkitty, 1);
  assert.equal((await post('/testaajat/' + id('fi'), { kopioitu: false })).d.kopioitu, null, 'merkinnän voi poistaa');
  // Kielen vaihto kortilta
  assert.equal((await post('/testaajat/' + id('en'), { kieli: 'fi' })).d.kieli, 'fi');
  assert.equal((await post('/testaajat/' + id('en'), { kieli: 'de' })).status, 400);
  assert.equal((await post('/testaajat/' + id('en'), { kieli: 'en' })).d.kieli, 'en');
  // Yhteinen viesti: estetään, jos jonkun kielellä ei ole tekstiä
  const VIESTIT = { fi: { otsikko: 'Tiedote', teksti: 'Hei {nimi}, kiitos.' }, en: { otsikko: 'News', teksti: 'Hi {nimi}, thanks.' } };
  assert.match((await post('/testaajat/viesti', { idt: [id('fi'), id('en'), id('sv')], viestit: VIESTIT })).d.virhe, /Sähköpostia ei ole asetettu/);
  assert.equal((await put('/asetukset', { posti: SMTP(smtp) })).status, 200);
  assert.match((await post('/testaajat/viesti', { idt: [id('fi'), id('en'), id('sv')], viestit: VIESTIT })).d.virhe, /ruotsinkielinen/);
  assert.deepEqual((await post('/testaajat/esikatselu', { idt: [id('fi'), id('en'), id('sv')] })).d.kielittain, { fi: 1, en: 1, sv: 1 });
  // Testiviesti omaan osoitteeseen jokaisella kielellä, jolla tekstiä on
  let alku = smtp.viestit.length;
  assert.equal((await post('/testaajat/viesti', { testi: true, viestit: VIESTIT })).d.testi, 2);
  assert.equal(smtp.viestit.length - alku, 2); assert.match(smtp.viestit[alku].to, /omistaja@akveri\.fi/);
  // Lähetys kaikille: jokainen saa oman viestinsä omalla kielellään, odottava myös
  alku = smtp.viestit.length;
  const r = (await post('/testaajat/viesti', { idt: [id('fi'), id('en'), id('sv')], viestit: { ...VIESTIT, sv: { otsikko: 'Nytt', teksti: 'Hej {nimi}.' } } })).d;
  assert.equal(r.lahetetty, 3); assert.deepEqual(r.virheet, []);
  const v = smtp.viestit.slice(alku);
  assert.equal(runko(v[0]).trim(), 'Hei Aino, kiitos.'); assert.match(v[0].to, /<fi@example\.com>/);
  assert.equal(runko(v[2]).trim(), 'Hej Cia.'); assert.ok(!v[2].data.includes('fi@example.com'));
  // {linkki} ilman tallennettua linkkiä estetään
  assert.match((await post('/testaajat/viesti', { idt: [id('fi')], viestit: { fi: { otsikko: 'X', teksti: '{linkki}' } } })).d.virhe, /liittymislinkkiä/);
  // Lopettanut jätetään yhteisestä viestistä pois, mutta oman viestin voi lähettää
  await post('/testaajat/' + id('en'), { tila: 'lopettanut' });
  assert.equal((await post('/testaajat/esikatselu', { idt: [id('fi'), id('en')] })).d.vastaanottajia, 1);
  assert.equal((await post('/testaajat/viesti', { idt: [id('en')], viestit: VIESTIT })).d.lahetetty, 1);
  d = (await pyynto('/api/hallinta/testaajat', h)).d;
  assert.ok(d.testaajat.find(x => x.nimi === 'Aino').viimeisinViesti);
  assert.ok([401, 403].includes((await pyynto('/api/hallinta/testaajat/viesti', { method: 'POST', body: {} })).status), 'vain kirjautuneelle');
});

test('beta-testaajat: Google-tilit Play Consoleen, ohjeet jokaiselle omana viestinä omalla kielellä, lopettaminen ja poisto', async (t) => {
  const smtp = await smtpPalvelin(); t.after(smtp.sulje);
  const { pyynto, aika, palvelin } = await kaynnista(t, { asetuksia: { betaHaku: true } });
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const post = (p, body) => pyynto('/api/hallinta' + p, { method: 'POST', ...h, body: body || {} });
  const put = (p, body) => pyynto('/api/hallinta' + p, { method: 'PUT', ...h, body });
  for (const [kieli, nimi] of [['fi', 'Aino $& Koe'], ['en', 'Bob'], ['sv', 'Cia']]) assert.equal((await pyynto('/api/sivusto/viesti', { method: 'POST', body: { ...BETA, kieli, nimi, sahkoposti: kieli + '@example.com', googleTili: kieli + '@gmail.com' } })).status, 200);
  const lista = async () => (await pyynto('/api/hallinta/testaajat', h)).d;
  const haeK = async (k) => (await lista()).testaajat.find(x => x.kieli === k);
  const fi = await haeK('fi');
  // Järjestys pakotetaan: posti, linkki ja Google-tili ennen ohjeita
  assert.match((await post(`/testaajat/${fi.id}/laheta`, { tyyppi: 'ohje' })).d.virhe, /Sähköpostia ei ole asetettu/);
  assert.equal((await put('/asetukset', { posti: SMTP(smtp) })).status, 200);
  assert.match((await post(`/testaajat/${fi.id}/laheta`, { tyyppi: 'ohje' })).d.virhe, /liittymislinkki/);
  assert.equal((await put('/asetukset', { betaLinkki: 'https://play.google.com.paha.example/apps/testing/x' })).status, 400);
  const LINKKI = 'https://play.google.com/apps/testing/fi.akveri.app';
  assert.equal((await put('/asetukset', { betaLinkki: LINKKI })).d.betaLinkki, LINKKI);
  assert.match((await post(`/testaajat/${fi.id}/laheta`, { tyyppi: 'ohje' })).d.virhe, /Play Consoleen/);
  const uudet = (await pyynto('/api/hallinta/testaajat/google?vain=uudet', h)).d.tilit;
  assert.deepEqual(uudet.map(x => x.googleTili).sort(), ['en@gmail.com', 'fi@gmail.com', 'sv@gmail.com']);
  assert.equal((await post('/testaajat/kopioitu', { idt: uudet.map(x => x.id) })).d.merkitty, 3);
  assert.equal((await pyynto('/api/hallinta/testaajat/google?vain=uudet', h)).d.tilit.length, 0);
  assert.equal((await pyynto('/api/hallinta/testaajat/google', h)).d.tilit.length, 3, 'koko luettelo CSV-tiedostoon');
  // Oma viestipohja yhdelle kielelle, linkki vaaditaan
  assert.equal((await put('/testaajat/viestipohja', { kieli: 'sv', otsikko: 'X', teksti: 'ilman' })).status, 400);
  assert.equal((await put('/testaajat/viestipohja', { kieli: 'sv', otsikko: 'Egen rubrik', teksti: 'Hej {nimi}: {linkki}' })).d.viestipohjat.sv.oma, true);
  const alku = smtp.viestit.length;
  for (const k of ['fi', 'en', 'sv']) assert.equal((await post(`/testaajat/${(await haeK(k)).id}/laheta`, { tyyppi: 'ohje' })).status, 200);
  const v = smtp.viestit.slice(alku);
  assert.equal(v.length, 3);
  for (const [i, k] of ['fi', 'en', 'sv'].entries()) {
    assert.match(v[i].to, new RegExp(`<${k}@example\\.com>`), 'jokaisella vain oma osoite'); assert.match(v[i].from, /info@akveri\.fi/);
    const r = runko(v[i]); assert.ok(r.includes(LINKKI)); assert.doesNotMatch(r, /\{nimi\}|\{linkki\}/);
    for (const m of ['fi', 'en', 'sv']) if (m !== k) assert.ok(!v[i].data.includes(m + '@example.com'));
  }
  assert.ok(runko(v[0]).startsWith('Hei Aino $& Koe,')); assert.match(runko(v[0]), /Emme korvaa sen hankintaa/); assert.match(runko(v[1]), /at least 14 days/); assert.equal(runko(v[2]).trim(), 'Hej Cia: ' + LINKKI);
  assert.equal((await put('/testaajat/viestipohja', { kieli: 'sv', oletus: true })).d.viestipohjat.sv.oma, false);
  let d = await lista();
  assert.deepEqual([d.maarat.kutsuttuja, d.maarat.uusia, d.maarat.ohjeOdottaa], [3, 0, 0]);
  // Kutsutun testaajan osoitetta ei voi vaihtaa lomakkeelta
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { ...BETA, googleTili: 'fi@gmail.com', sahkoposti: 'paha@example.com' } });
  assert.equal((await haeK('fi')).sahkoposti, 'fi@example.com');
  // Google-tilin muutos: osoite viedään uudelleen; samaa tiliä ei voi antaa toiselle
  assert.equal((await post('/testaajat/' + fi.id, { googleTili: 'en@gmail.com' })).status, 409);
  assert.equal((await post('/testaajat/' + fi.id, { googleTili: 'uusi@gmail.com' })).d.kopioitu, null);
  // Lopettanut ei saa viestejä eikä ole luettelossa; palautus vie alkuun
  assert.equal((await post('/testaajat/' + fi.id, { tila: 'lopettanut' })).d.tila, 'lopettanut');
  assert.equal((await post(`/testaajat/${fi.id}/laheta`, { tyyppi: 'ohje' })).status, 409);
  assert.equal((await pyynto('/api/hallinta/testaajat/google', h)).d.tilit.length, 2);
  const en = await haeK('en');
  assert.equal((await pyynto('/api/hallinta/testaajat/' + en.id, { method: 'DELETE', ...h })).status, 200);
  // Säilytys: lopettaneen tiedot puoli vuotta, kaikki viimeistään kaksi vuotta
  aika.t += 182 * 86400000; assert.equal(palvelin.hallinta.sailytysajat().testaajat, 0);
  aika.t += 2 * 86400000; assert.equal(palvelin.hallinta.sailytysajat().testaajat, 1);
  aika.t += 2 * 365 * 86400000; assert.equal(palvelin.hallinta.sailytysajat().testaajat, 1);
  assert.deepEqual(palvelin.varasto.get('testaajat'), {});
});

test('beta-testaajat: ilmoitus ilman henkilötietoja, vanhat viestit siirretään ja lupa Google-tilin välittämiseen pyydetään', async (t) => {
  const smtp = await smtpPalvelin(); t.after(smtp.sulje);
  const { pyynto, aika, palvelin } = await kaynnista(t, { asetuksia: { betaHaku: true, posti: SMTP(smtp) } });
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  await odota(() => true); smtp.viestit.length = 0;
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: BETA });
  await odota(() => smtp.viestit.some(v => /beta-testaaja/.test(v.data)));
  const ilmo = smtp.viestit.find(v => /beta-testaaja/.test(v.data));
  assert.doesNotMatch(runko(ilmo) + ilmo.data, /Tess|tess|gmail|Latvia/);
  // Ennen versiota 1.0.16 tulleet ilmoittautumiset viesteistä
  const V = palvelin.varasto.get('viestit');
  const vv = (id, x) => { V[id.repeat(16)] = { aika: new Date(aika.t).toISOString(), aihe: 'Beta-testaus', testitunnus: '', kieli: 'en', kasitelty: false, ...x }; };
  vv('a', { nimi: 'Jan', sahkoposti: 'jan@firma.de', viesti: 'Google: Jan.K@gmail.com. VW ID.4 2021, vLinker' });
  vv('b', { nimi: 'Ieva', sahkoposti: 'ieva@inbox.lv', viesti: 'Nissan Leaf 40, no reader yet' });
  vv('c', { nimi: 'Kysyjä', sahkoposti: 'k@example.com', viesti: 'Moi', aihe: 'Kysymys' });
  assert.equal((await pyynto('/api/hallinta/yhteenveto', h)).d.beta.viesteissa, 2);
  assert.equal((await pyynto('/api/hallinta/asiakkaat', h)).d.rivit.length, 1, 'beta-viestit eivät ole asiakkaissa');
  assert.equal((await pyynto('/api/hallinta/testaajat/siirra', { method: 'POST', ...h })).d.siirretty, 2);
  assert.deepEqual(Object.values(V).map(x => x.nimi), ['Kysyjä']);
  let l = (await pyynto('/api/hallinta/testaajat', h)).d;
  const jan = l.testaajat.find(x => x.nimi === 'Jan'), ieva = l.testaajat.find(x => x.nimi === 'Ieva');
  assert.equal(jan.googleTili, 'jan.k@gmail.com'); assert.equal(ieva.googleTili, ''); assert.equal(l.maarat.lupaPuuttuu, 2);
  assert.ok(!(await pyynto('/api/hallinta/testaajat/google', h)).d.tilit.some(x => x.googleTili === 'jan.k@gmail.com'), 'osoitetta ei viedä Googlelle ennen lupaa');
  assert.equal((await pyynto('/api/hallinta/testaajat/kopioitu', { method: 'POST', ...h, body: { idt: [jan.id] } })).d.merkitty, 0);
  smtp.viestit.length = 0;
  assert.equal((await pyynto(`/api/hallinta/testaajat/${jan.id}/laheta`, { method: 'POST', ...h, body: { tyyppi: 'lupa' } })).status, 200);
  assert.match(runko(smtp.viestit[0]), /passed on to Google/);
  await pyynto('/api/hallinta/testaajat/' + jan.id, { method: 'POST', ...h, body: { googleTieto: true } });
  assert.ok((await pyynto('/api/hallinta/testaajat/google?vain=uudet', h)).d.tilit.some(x => x.googleTili === 'jan.k@gmail.com'));
  // Vanha välimuistissa oleva lomake (vain vapaa teksti): testaajiin, mutta lupa puuttuu
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Vanha', sahkoposti: 'v@example.com', aihe: 'Beta-testaus', viesti: 'vanha@gmail.com MG4', suostumus: true } });
  const vanha = (await pyynto('/api/hallinta/testaajat', h)).d.testaajat.find(x => x.nimi === 'Vanha');
  assert.equal(vanha.googleTili, 'vanha@gmail.com'); assert.equal(vanha.googleTieto, false);
  // Testauksen päättäminen
  assert.equal((await pyynto('/api/hallinta/testaajat/paata', { method: 'POST', ...h })).d.lopetettu, 4);
});

test('asiakkaat: viestit ja ongelmailmoitukset samassa listassa, ilmoitus omistajalle, vastaus asiakkaan kielellä ja tietosuojahaku osoitteella', async (t) => {
  const smtp = await smtpPalvelin(); t.after(smtp.sulje);
  const { pyynto, aika } = await kaynnista(t, { asetuksia: { betaHaku: true, posti: SMTP(smtp) } });
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const tili = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  smtp.viestit.length = 0;
  await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: { kuvaus: 'Salainen kuvaus', sahkoposti: 'Kund@example.se', merkki: 'Kia', malli: 'EV6', versio: '1.0.16', kieli: 'sv' } });
  await odota(() => smtp.viestit.length === 1);
  assert.match(smtp.viestit[0].data, /Subject: AKVERI: uusi ongelmailmoitus/); assert.match(runko(smtp.viestit[0]), /Kia EV6/);
  assert.doesNotMatch(runko(smtp.viestit[0]), /Salainen|kund@/i, 'ei henkilötietoja postiin');
  await pyynto('/api/v1/palaute', { method: 'POST', auth: tili, body: { kuvaus: 'Ilman osoitetta' } });
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { nimi: 'Kund', sahkoposti: 'kund@example.se', aihe: 'Mittaus tai raportti', viesti: 'Hej', suostumus: true, kieli: 'sv' } });
  await pyynto('/api/sivusto/viesti', { method: 'POST', body: { ...BETA, sahkoposti: 'kund@example.se', googleTili: 'kund@gmail.com' } });
  const y = (await pyynto('/api/hallinta/yhteenveto', h)).d;
  assert.deepEqual([y.uudetViestit, y.uudetIlmoitukset, y.beta.uusia, y.postiKaytossa], [1, 2, 1, true]);
  const d = (await pyynto('/api/hallinta/asiakkaat', h)).d;
  assert.equal(d.rivit.length, 3); assert.ok(!JSON.stringify(d.rivit).includes(tili.tili), 'tilitunnusta ei näytetä');
  for (const p of d.vastauspohjat.POHJAT) for (const k of ['fi', 'en', 'sv']) assert.ok(p.teksti[k].length > 30, p.id + k);
  const il = d.rivit.find(x => x.laji === 'ilmoitus' && x.sahkoposti), ilman = d.rivit.find(x => x.laji === 'ilmoitus' && !x.sahkoposti), vi = d.rivit.find(x => x.laji === 'viesti');
  assert.equal(il.kieli, 'sv');
  await odota(() => smtp.viestit.length >= 4); smtp.viestit.length = 0;
  assert.equal((await pyynto(`/api/hallinta/palautteet/${ilman.id}/vastaa`, { method: 'POST', ...h, body: { teksti: 'Hei' } })).status, 409);
  assert.equal((await pyynto(`/api/hallinta/palautteet/${il.id}/vastaa`, { method: 'POST', ...h, body: { teksti: ' ' } })).status, 400);
  assert.equal((await pyynto(`/api/hallinta/palautteet/${il.id}/vastaa`, { method: 'POST', ...h, body: { teksti: 'Hej, tack.' } })).status, 200);
  assert.match(smtp.viestit[0].to, /<?Kund@example\.se/); assert.match(smtp.viestit[0].data, /Subject: AKVERI: din rapport/);
  assert.equal((await pyynto(`/api/hallinta/viestit/${vi.id}/vastaa`, { method: 'POST', ...h, body: { teksti: 'Hej Kund' } })).status, 200);
  assert.match(smtp.viestit[1].data, /Subject: Re: AKVERI: Test eller rapport/, 'aihe asiakkaan kielellä');
  const d2 = (await pyynto('/api/hallinta/asiakkaat', h)).d.rivit;
  assert.equal(d2[0].id, ilman.id, 'käsittelemätön ensin'); assert.equal(d2.find(x => x.id === il.id).vastaukset[0].teksti, 'Hej, tack.'); assert.equal(d2.find(x => x.id === il.id).kasitelty, true);
  // Tietosuoja: samalla osoitteella kaikki tiedot, myös Google-tilin osoitteella
  const ts = (await pyynto('/api/hallinta/tietosuoja/viestit?sahkoposti=KUND@example.se', h)).d;
  assert.deepEqual([ts.viestit.length, ts.ongelmailmoitukset.length, ts.testaajat.length], [1, 1, 1]);
  assert.equal((await pyynto('/api/hallinta/tietosuoja/viestit?sahkoposti=kund@gmail.com', h)).d.testaajat.length, 1);
  const p = (await pyynto('/api/hallinta/tietosuoja/viestit?sahkoposti=kund@example.se', { method: 'DELETE', ...h })).d;
  assert.equal(p.poistettu, 3); assert.deepEqual(p.googleTilit, ['kund@gmail.com']);
  assert.equal((await pyynto('/api/hallinta/asiakkaat', h)).d.rivit.length, 1);
});

test('tietosuojaseloste ja ehdot: beta-testaajat, Google, sähköpostin keruu ja lukulaitteen hankinta kaikilla kielillä', () => {
  const { TEKSTIT, muokattavaTeksti } = require('../sivut');
  const V = { fi: [/Beta-testaajat/, /välittyy silloin Googlelle/, /tallennetaan vain, jos annat sen itse/, /ei myy lukulaitteita eikä vastaa/], en: [/Beta testers/, /passed on to Google/, /stored only if you give it/, /does not sell readers/], sv: [/Betatestare/, /lämnas då ut till Google/, /sparas endast om du själv/, /säljer inte läsare/] };
  for (const [k, [a, b, c, e]] of Object.entries(V)) for (const hylly of [false, true]) {
    const ts = muokattavaTeksti('tietosuoja', hylly, k), eh = muokattavaTeksti('ehdot', hylly, k);
    assert.match(ts, a); assert.match(ts, b); assert.match(ts, c); assert.match(eh, e); assert.ok(TEKSTIT.tietosuoja[k]);
  }
});

test('muokatut ehdot ja tietosuojaseloste: hallinta kertoo, jos uudet kohdat puuttuvat', async (t) => {
  const { pyynto, aika } = await kaynnista(t);
  const s = await kirjauduHallintaan(pyynto, aika);
  const h = { evaste: s.evaste, otsakkeet: s.otsakkeet };
  const put = (tyyppi, kieli, teksti) => pyynto('/api/hallinta/asetukset', { method: 'PUT', ...h, body: { asiakirja: { tyyppi, kieli, teksti } } });
  const puuttuu = async () => (await pyynto('/api/hallinta/yhteenveto', h)).d.puuttuvatKohdat.map(x => x.tyyppi + ':' + x.kieli);
  assert.deepEqual(await puuttuu(), [], 'oletustekstit ovat ajan tasalla');
  await put('ehdot', 'fi', '## Omat ehdot\n\nVanha teksti.'); await put('tietosuoja', 'en', '## Own policy\n\nOld text.');
  assert.deepEqual(await puuttuu(), ['ehdot:fi', 'tietosuoja:en', 'tietosuoja:en', 'tietosuoja:en'], 'beta-testaajat, yhteyskokemus ja kartoitus (1.0.19)');
  const { muokattavaTeksti } = require('../sivut');
  await put('ehdot', 'fi', muokattavaTeksti('ehdot', false, 'fi') + '\n\nLisäys.'); await put('tietosuoja', 'en', '');
  assert.deepEqual(await puuttuu(), []);
});

test('palvelinkatko: pitkä katko kirjataan ja ilmoitetaan, lyhyt uudelleenkäynnistys ei', () => {
  const { luoKayntiaika } = require('../lib/kayntiaika');
  const kansio = fs.mkdtempSync(path.join(os.tmpdir(), 'akveri-katko-'));
  try {
    let aika = Date.parse('2026-12-29T10:00:00Z'); const kirjatut = [];
    const k = luoKayntiaika({ kansio, nyt: () => aika, valvonta: { kirjaa: (t, x) => kirjatut.push([t, x.lisatieto]) } });
    assert.equal(k.tarkistaKatko(), 0, 'ensimmäinen käynnistys'); k.merkitse();
    aika += 90000; assert.equal(k.tarkistaKatko(), 0, 'päivityksen uudelleenkäynnistys');
    k.merkitse(); aika += 3 * 3600000 + 5 * 60000; assert.ok(k.tarkistaKatko() > 0);
    assert.equal(kirjatut.length, 1); assert.equal(kirjatut[0][0], 'katko'); assert.match(kirjatut[0][1], /noin 3 h 5 min/);
  } finally { fs.rmSync(kansio, { recursive: true, force: true }); }
});

test('beta-vaihe erillään myynnistä: BETA-merkintä ja kehitystiedosto myös keskeytyneestä, ei poistu suostumuksen perumisella', async (t) => {
  const { pyynto, g, palvelin } = await kaynnista(t);
  const A = palvelin.varasto.get('asetukset');
  const V = { 'X-AKVERI-Versio': '2.0.25' };
  const a = (await pyynto('/api/v1/tili', { method: 'POST' })).d;
  osto(g, 'tok-b', 'akveri_testi_5', a.tili);
  await pyynto('/api/v1/osto', { method: 'POST', auth: a, body: { tuote: 'akveri_testi_5', ostotunnus: 'tok-b' } });
  const zip = Buffer.concat([Buffer.from([0x50, 0x4b, 0x03, 0x04]), Buffer.alloc(100, 2)]).toString('base64');
  const varaa = async () => (await pyynto('/api/v1/testi/varaa', { method: 'POST', auth: a, otsakkeet: V, body: { versio: '2.0.25', tyyppi: 'ajotesti' } })).d;
  const laheta = (tunnus) => pyynto('/api/v1/kehitystiedosto', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus, versio: '2.0.25', mittaustyyppi: 'ajotesti', merkki: 'Tesla', malli: 'Model S', sisalto: zip } });
  // Oletuksena beta on päällä ja myynti käytössä (krediitit kuluvat): kytkimet ovat toisistaan riippumattomat
  assert.equal(A.maksuton, undefined);
  assert.equal((await pyynto('/api/v1/tila')).d.beta, true);
  assert.equal((await pyynto('/api/v1/saldo', { auth: a })).d.beta, true);
  const l1 = await varaa();
  assert.equal(l1.beta, true); assert.equal(l1.maksuton, false); assert.ok(l1.hinta > 0, 'myynti käytössä betan aikana');
  assert.equal((await pyynto('/api/v1/vahvistus/' + l1.tunnus)).d.beta, true);
  // Keskeytynyt beta-mittaus: kehitystiedosto otetaan vastaan ja merkitään
  assert.equal((await laheta(l1.tunnus)).status, 409, 'kesken olevasta ei vielä');
  assert.equal((await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus: l1.tunnus, syy: 'Sovitin ei pysy mukana' } })).status, 200);
  assert.equal((await laheta(l1.tunnus)).status, 200);
  const rivit = palvelin.sovellus.kehitystiedostot();
  assert.equal(rivit.length, 1); assert.equal(rivit[0].keskeytynyt, true); assert.equal(rivit[0].beta, true); assert.match(rivit[0].syy, /Sovitin/);
  // Suostumuksen peruminen ei poista beta-vaiheen tiedostoa
  assert.equal((await pyynto('/api/v1/kehitystiedosto/poista', { method: 'POST', auth: a, otsakkeet: V, body: {} })).d.poistettu, 0);
  // Beta pois, myynti edelleen käytössä: ei merkintää. Keskeytyneen tiedosto otetaan vastaan (sovellus lähettää sen vain
  // suostumuksella), ja suostumuksen peruminen poistaa sen, toisin kuin beta-vaiheen tiedoston.
  A.betaVaihe = false;
  const l2 = await varaa();
  assert.equal(l2.beta, false); assert.equal((await pyynto('/api/v1/vahvistus/' + l2.tunnus)).d.beta, false);
  await pyynto('/api/v1/testi/peru', { method: 'POST', auth: a, otsakkeet: V, body: { tunnus: l2.tunnus, syy: 'x' } });
  assert.equal((await laheta(l2.tunnus)).status, 200);
  assert.equal((await pyynto('/api/v1/kehitystiedosto/poista', { method: 'POST', auth: a, otsakkeet: V, body: {} })).d.poistettu, 1);
  // Myynti pois ja beta pois: maksuton ilman merkintää; beta takaisin päälle: maksuton ja merkitty
  A.maksuton = true;
  const l3 = await varaa();
  assert.equal(l3.maksuton, true); assert.equal(l3.beta, false);
  A.betaVaihe = true;
  const l4 = await varaa();
  assert.equal(l4.maksuton, true); assert.equal(l4.beta, true);
});
