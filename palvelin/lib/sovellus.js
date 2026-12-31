// sovellus.js — AKVERI-sovelluksen rajapinta (/api/v1/...) ja julkinen raportin tarkistus.
//
// Krediittien logiikka (mittauksen hinta krediitteinä asetetaan hallinnassa testityypeittäin, oletus 1):
//   1. Sovellus luo itselleen tilin (tunnus + salainen avain). Tilillä ei ole ilmaisia krediittejä.
//   2. Osto Google Playssa → sovellus lähettää ostotunnuksen → palvelin tarkistaa oston Googlelta → krediitit tilille.
//      Sama osto hyvittyy vain kerran ja vain sille tilille, jolle se tehtiin (Google palauttaa tilin tunnuksen).
//   3. Mittauksen alussa sovellus varaa testiluvan: krediitti veloitetaan heti ja testi saa yksilöllisen tunnuksen,
//      joka tulee raportin QR-koodiin (akveri.fi/v/<tunnus>).
//   4. Mittauksen lopuksi sovellus rekisteröi raportin yhteenvedon. Vasta rekisteröity raportti näkyy tarkistussivulla
//      kelvollisena. Yksi lupa = yksi mittaus: lupaa ei voi käyttää toisen mittauksen raporttiin (raakadatan tarkiste).
//   4b. Testitili (omistaja merkitsee hallinnassa): mittaus ei kuluta krediittiä, mutta lupa merkitään testiksi ja
//      tarkistussivu näyttää sen testimittauksena, joten testitilillä tehty raportti ei kelpaa todistukseksi.
//   5. Jos mittaus keskeytyy pian alun jälkeen (oletus 60 min), sovellus voi perua luvan ja krediitti palautuu.
//      Myöhemmin keskeytyneestä mittauksesta sovellus lähettää hyvityspyynnön, jonka ylläpito käsittelee.
//      Peruttu lupa näkyy tarkistussivulla mitätöitynä, joten perutulla luvalla tehty raportti ei kelpaa.
//
// Henkilötiedot: valmistenumerosta tallennetaan vain alku (valmistajatunnus) ja kuusi viimeistä merkkiä sekä tiiviste,
// jolla ostaja voi tarkistaa oman autonsa numeron. Tilillä ei ole nimeä, sähköpostia eikä puhelinnumeroa.
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { json, Virhe, lueJson, ipOsoite, puhdista, yksiRivi, satunnaisTunnus, vakioaikainenVertailu } = require('./apu');
const { tiiviste } = require('./varasto');

const TUNNUS_RE = /^AK[0-9A-HJKMNP-TV-Z]{10}$/;
const TILI_RE = /^T[0-9A-HJKMNP-TV-Z]{12}$/;
const VIN_RE = /^[A-HJ-NPR-Z0-9]{17}$/;
// Mittaustyypit ja niiden oletushinta krediitteinä. Omistaja muuttaa hinnat hallinnassa (Sivusto ja ehdot → Lataus ja hinnat),
// ja sovellus hakee ne palvelimelta (saldo-kysely), joten muutos näkyy sovelluksessa heti.
const MITTAUSTYYPIT = ['pikatarkastus', 'kapasiteetti', 'taysi', 'ajotesti', 'pika_ajo', 'kuormitus', 'pikalataus', 'itsepurkaus'];
// Oletushinnat: lyhyet testit 1, pidemmät ajo- ja seisontatestit 2, kapasiteettimittaus 3 ja täysi akkutesti 4 krediittiä.
const OLETUSHINTA = 1;   // tyypitön varaus (vanhat sovellusversiot)
const OLETUSHINNAT = { pikatarkastus: 1, pika_ajo: 1, kuormitus: 1, pikalataus: 1, ajotesti: 2, itsepurkaus: 2, kapasiteetti: 3, taysi: 4 };
// Krediittipaketit (Play Consolen tuotetunnukset). Isommat paketit ovat krediittiä kohden edullisempia (yritykset).
const OLETUSTUOTTEET = [
  { tuote: 'akveri_krediitit_1', krediitit: 1 },
  { tuote: 'akveri_krediitit_3', krediitit: 3 },
  { tuote: 'akveri_krediitit_10', krediitit: 10 },
  { tuote: 'akveri_krediitit_30', krediitit: 30 }
];
const OLETUS_HYVITYSAIKA_MIN = 60;
// Sovelluksen versiot: palvelin hyväksyy krediittitoiminnot vain sovellukselta, joka on vähintään vahimmaisversio.
// Rajapinta /api/v1 pidetään taaksepäin yhteensopivana. Jos sitä joskus muutetaan yhteensopimattomasti, uusi rajapinta
// tehdään polkuun /api/v2 ja vanhaa pidetään yllä, kunnes vähimmäisversio on nostettu sen yli.
const OLETUS_VAHIMMAISVERSIO = '1.0.0';
const VERSIO_RE = /^\d{1,3}\.\d{1,3}\.\d{1,3}$/;
function vertaaVersioita(a, b) { const x = a.split('.').map(Number), y = b.split('.').map(Number); for (let i = 0; i < 3; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; }

function muotoileTunnus(t) { return t ? `${t.slice(0, 2)}-${t.slice(2, 7)}-${t.slice(7)}` : ''; }
function normalisoiTunnus(t) { return String(t || '').toUpperCase().replace(/[\s-]/g, '').replace(/O/g, '0').replace(/[IL]/g, '1'); }

// Allekirjoitusavain (Ed25519) syntyy ensimmäisellä käynnistyksellä tietokansioon. Testiluvat allekirjoitetaan sillä,
// joten luvan aitouden voi tarkistaa julkisella avaimella (/api/v1/avain) myös ilman palvelimen tietokantaa.
function lataaAvain(kansio) {
  const polku = path.join(kansio, 'allekirjoitus.pem');
  if (!fs.existsSync(polku)) {
    const { privateKey } = crypto.generateKeyPairSync('ed25519');
    fs.writeFileSync(polku, privateKey.export({ type: 'pkcs8', format: 'pem' }), { mode: 0o600, flag: 'wx' });
  }
  const yksityinen = crypto.createPrivateKey(fs.readFileSync(polku));
  return { yksityinen, julkinen: crypto.createPublicKey(yksityinen).export({ type: 'spki', format: 'der' }).toString('base64') };
}

function luoSovellusRajapinta({ varasto, google, env = process.env, nyt = () => Date.now(), rajoitin, postitus, valvonta = null }) {
  // Tietoturvatapahtuma: virhe merkitään, ja kasittele() kirjaa sen valvontaan pyynnön tiedoin.
  const VT = (viesti, status, tapahtuma) => Object.assign(new Virhe(viesti, status), { tapahtuma });
  const kirjaaTapahtuma = (tyyppi, tiedot) => { if (valvonta) valvonta.kirjaa(tyyppi, tiedot); };
  const avain = lataaAvain(varasto.kansio);
  const tilit = () => varasto.get('tilit');
  const testit = () => varasto.get('testit');
  const ostot = () => varasto.get('ostot');
  const asetukset = () => varasto.get('asetukset');
  // Versiointi aloitettiin alusta versiolla 1.0.0 (aiemmat kehitysversiot 2.0.x). Hallintaan tallennettu 2.x-versio
  // estäisi uudet 1.x-sovellukset, joten se poistetaan kerran, kun palvelin itse on 1.x-versiossa.
  (() => {
    const a = asetukset(), oma = String(env.AKVERI_VERSIO || '');
    if (!/^1\./.test(oma)) return;
    let muuttui = false;
    for (const k of ['vahimmaisversio', 'uusinVersio']) {
      if (VERSIO_RE.test(String(a[k] || '')) && Number(String(a[k]).split('.')[0]) >= 2) { delete a[k]; muuttui = true; }
    }
    if (muuttui) varasto.tallenna('asetukset');
  })();
  const hinnat = () => {
    const a = asetukset().hinnat || {};
    const h = {};
    for (const t of MITTAUSTYYPIT) h[t] = Number.isInteger(a[t]) && a[t] >= 1 ? a[t] : OLETUSHINNAT[t];
    return h;
  };
  const tuotteet = () => (Array.isArray(asetukset().tuotteet) && asetukset().tuotteet.length ? asetukset().tuotteet : OLETUSTUOTTEET);
  const vahimmaisversio = () => (VERSIO_RE.test(String(asetukset().vahimmaisversio)) ? asetukset().vahimmaisversio : OLETUS_VAHIMMAISVERSIO);
  const maksutonJakso = () => asetukset().maksuton === true;
  const betaVaihe = () => asetukset().betaVaihe !== false;
  // Esittelytila kaikille (Googlen tarkastus ja kokeilu ilman autoa). Testitilin oikeudet (raakadata, maksuttomat
  // oikeat mittaukset, TESTIMITTAUS-leima) eivät tule tämän mukana.
  const esittelyKaikille = () => asetukset().esittelyKaikille === true;
  // Myynnin koekäyttö: testitileille myynti näkyy, vaikka se on muilta hyllyllä (oikeiden Play-ostojen testaus
  // lisenssitestaajilla ennen myynnin avaamista). Testitilin mittaukset ovat edelleen maksuttomia testimittauksia.
  const myyntiTestitileille = () => asetukset().myyntiTestitileille === true;
  const uusinVersio = () => (VERSIO_RE.test(String(asetukset().uusinVersio)) ? asetukset().uusinVersio : '');
  // Sovellus kertoo versionsa otsakkeessa X-AKVERI-Versio. Liian vanha versio ei saa luoda tiliä, ostaa krediittejä
  // eikä aloittaa uutta mittausta (426). Ennen vähimmäisversion nostoa aloitetun mittauksen voi viedä loppuun
  // (raportin rekisteröinti, peruminen, hyvityspyyntö), ja saldon, palautteen ja tietojen poiston saa aina.
  const VAIN_VAHIMMAISVERSIOLLE = new Set(['/api/v1/tili', '/api/v1/osto', '/api/v1/testi/varaa']);
  function tarkistaVersio(req, polku) {
    const v = String(req.headers['x-akveri-versio'] || '');
    if (!VERSIO_RE.test(v) || (VAIN_VAHIMMAISVERSIOLLE.has(polku) && vertaaVersioita(v, vahimmaisversio()) < 0)) {
      throw new Virhe(`AKVERIn versio ${v || '(tuntematon)'} on liian vanha. Päivitä AKVERI uusimpaan versioon (vähintään ${vahimmaisversio()}).`, 426);
    }
  }
  const hyvitysaikaMs = () => (Number(asetukset().hyvitysaikaMin) > 0 ? Number(asetukset().hyvitysaikaMin) : OLETUS_HYVITYSAIKA_MIN) * 60000;

  function rajoita(req, nimi, raja, ikkunaMs) {
    if (rajoitin.kayta(nimi + ':' + ipOsoite(req, env), raja, ikkunaMs)) throw new Virhe('Liian monta pyyntöä. Yritä hetken kuluttua uudelleen.', 429);
  }

  // Tunnistus: otsake "Authorization: AKVERI <tilitunnus>.<avain>"
  function tunnista(req) {
    const m = /^AKVERI (T[0-9A-Z]{12})\.([A-Za-z0-9_-]{43})$/.exec(String(req.headers.authorization || ''));
    const tili = m && tilit()[m[1]];
    if (!tili || !vakioaikainenVertailu(tili.avainTiiviste, tiiviste(m[2]))) throw VT('Tunnistus epäonnistui. Sovelluksen tili ei ole voimassa.', 401, 'tunnistus');
    req.akveriTili = tili.id;
    if (tili.suljettu) throw VT('Tili on suljettu. Ota yhteyttä AKVERIn asiakaspalveluun.', 403, 'suljettu_tili');
    // Viimeisin käyttöpäivä ja sovelluksen versio hallintaan (tallennetaan vain, kun jompikumpi muuttuu)
    const pv = new Date(nyt()).toISOString().slice(0, 10);
    const ver = String(req.headers['x-akveri-versio'] || '');
    if (tili.nahty !== pv || (VERSIO_RE.test(ver) && tili.versio !== ver)) {
      tili.nahty = pv;
      if (VERSIO_RE.test(ver)) tili.versio = ver;
      try { varasto.tallenna('tilit'); } catch (e) { /* tieto päivittyy seuraavalla kerralla */ }
    }
    return tili;
  }

  function allekirjoita(teksti) { return crypto.sign(null, Buffer.from(teksti), avain.yksityinen).toString('base64'); }

  function vapaatLuvat(tili) { return Object.values(testit()).filter(t => t.tili === tili && t.tila === 'varattu').length; }

  // ------------------------------------------------------------ toiminnot
  function luoTili(req) {
    rajoita(req, 'tili', 10, 3600000);
    let id;
    do { id = 'T' + satunnaisTunnus(12); } while (tilit()[id]);
    const salainen = crypto.randomBytes(32).toString('base64url');
    tilit()[id] = { id, avainTiiviste: tiiviste(salainen), luotu: new Date(nyt()).toISOString() };
    varasto.tallenna('tilit');
    return { tili: id, avain: salainen };
  }

  function saldo(tili) {
    return { tili: tili.id, saldo: varasto.saldo(tili.id), avoimetLuvat: vapaatLuvat(tili.id), hyvitysaikaMin: hyvitysaikaMs() / 60000, testitili: !!tili.testitili, esittely: !!tili.testitili || esittelyKaikille(), hinnat: hinnat(), maksuton: maksutonJakso() && !(tili.testitili && myyntiTestitileille()), beta: betaVaihe() && !tili.testitili };
  }

  async function osto(tili, body) {
    const tuote = puhdista(body.tuote, 100);
    const ostotunnus = puhdista(body.ostotunnus, 4000);
    const maaritys = tuotteet().find(t => t.tuote === tuote);
    if (!maaritys) throw new Virhe('Tuntematon tuote.');
    if (!ostotunnus) throw new Virhe('Ostotunnus puuttuu.');
    const avainOsto = tiiviste(ostotunnus);
    const aiempi = ostot()[avainOsto];
    if (aiempi) {
      if (aiempi.tili !== tili.id) throw VT('Osto on jo käytetty toisella tilillä.', 409, 'osto_toinen_tili');
      return { ...saldo(tili), hyvitetty: 0, jo: true };
    }
    const g = await google.tarkistaOsto(tuote, ostotunnus);
    if (g.tila === 'odottaa') return { ...saldo(tili), hyvitetty: 0, odottaa: true };
    if (g.tila !== 'maksettu') throw VT('Google Play ei vahvistanut ostoa.', 402, 'osto_hylatty');
    // Osto on sidottu siihen tiliin, jolle sovellus sen teki (obfuscatedAccountId). Toisen tilin ostotunnus ei kelpaa.
    if (g.tili !== tili.id) throw VT('Osto on tehty toiselle tilille.', 409, 'osto_toinen_tili');
    ostot()[avainOsto] = { tili: tili.id, tuote, krediitit: maaritys.krediitit, tilaus: g.tilaus, testiosto: !!g.testiosto, aika: new Date(nyt()).toISOString(), tila: 'hyvitetty' };
    varasto.tallenna('ostot');
    varasto.kirjaa({ tili: tili.id, muutos: maaritys.krediitit, syy: 'osto', viite: g.tilaus || avainOsto.slice(0, 16), selite: tuote + (g.testiosto ? ' (testiosto)' : '') });
    return { ...saldo(tili), hyvitetty: maaritys.krediitit };
  }

  function varaa(tili, body) {
    if (vapaatLuvat(tili.id) >= 5) throw new Virhe('Tilillä on jo viisi avointa testilupaa. Viimeistele tai peru aiemmat mittaukset ensin.', 409);
    const testi = !!tili.testitili;
    // Maksuton jakso (hallinnan asetus): mittaus ei kuluta krediittejä, mutta raportti on aito (ei testileimaa).
    const maksuton = !testi && maksutonJakso();
    // Vanhempi sovellus ei kerro mittaustyyppiä: silloin käytetään oletushintaa.
    const tyyppi = MITTAUSTYYPIT.includes(body.tyyppi) ? body.tyyppi : '';
    if (body.tyyppi !== undefined && !tyyppi) throw new Virhe('Tuntematon mittaustyyppi.');
    const hinta = tyyppi ? hinnat()[tyyppi] : OLETUSHINTA;
    if (!testi && !maksuton && varasto.saldo(tili.id) < hinta) throw new Virhe(`Krediitit eivät riitä. Tämä mittaus maksaa ${hinta} ${hinta === 1 ? 'krediitin' : 'krediittiä'}. Osta krediittejä Krediitit-näkymässä.`, 402);
    let tunnus;
    do { tunnus = 'AK' + satunnaisTunnus(10); } while (testit()[tunnus]);
    const varattu = new Date(nyt()).toISOString();
    const allekirjoitus = allekirjoita(`AKVERI-LUPA|${tunnus}|${tili.id}|${varattu}`);
    testit()[tunnus] = { tunnus, tili: tili.id, tila: 'varattu', varattu, alusta: puhdista(body.alusta, 20), sovellusversio: puhdista(body.versio, 20), allekirjoitus, ...(tyyppi ? { mittaustyyppi: tyyppi } : {}), ...(testi ? { testi: true } : maksuton ? { krediitit: 0, maksuton: true } : { krediitit: hinta }), ...(!testi && betaVaihe() ? { beta: true } : {}) };
    varasto.tallenna('testit');
    if (!testi && !maksuton) varasto.kirjaa({ tili: tili.id, muutos: -hinta, syy: 'testi', viite: tunnus, ...(tyyppi ? { selite: tyyppi } : {}) });
    return { testi, maksuton, beta: !testi && betaVaihe(), hinta: testi || maksuton ? 0 : hinta, tunnus, tunnusNaytto: muotoileTunnus(tunnus), varattu, allekirjoitus, osoite: julkinenOsoite() + '/v/' + tunnus, saldo: varasto.saldo(tili.id), hyvitysaikaMin: hyvitysaikaMs() / 60000 };
  }

  function haeOmaTesti(tili, tunnus) {
    const t = testit()[normalisoiTunnus(tunnus)];
    if (!t || t.tili !== tili.id) throw new Virhe('Testilupaa ei löydy.', 404);
    return t;
  }

  function peru(tili, body) {
    const t = haeOmaTesti(tili, body.tunnus);
    if (t.tila === 'peruttu') return { ok: true, jo: true, saldo: varasto.saldo(tili.id) };
    if (t.tila !== 'varattu') throw new Virhe('Raportti on jo rekisteröity, joten lupaa ei voi perua.', 409);
    if (!t.maksuton && !t.testi && nyt() - Date.parse(t.varattu) > hyvitysaikaMs()) throw new Virhe(`Luvan voi perua ${hyvitysaikaMs() / 60000} minuutin kuluessa. Lähetä hyvityspyyntö, niin ylläpito käsittelee sen.`, 409);
    t.tila = 'peruttu'; t.peruttu = new Date(nyt()).toISOString(); t.perumisenSyy = yksiRivi(puhdista(body.syy, 300));
    varasto.tallenna('testit');
    if (!t.testi && !t.maksuton) { varasto.kirjaa({ tili: tili.id, muutos: t.krediitit || 1, syy: 'peruutus', viite: t.tunnus, selite: t.perumisenSyy }); kirjaaTapahtuma('peruutukset', { tili: tili.id, lisatieto: 'Mittaus ' + muotoileTunnus(t.tunnus) }); }
    return { ok: true, saldo: varasto.saldo(tili.id) };
  }

  function hyvityspyynto(tili, body) {
    const t = haeOmaTesti(tili, body.tunnus);
    if (t.tila !== 'varattu') throw new Virhe('Hyvitystä voi pyytää vain keskeytyneestä mittauksesta, jonka raporttia ei ole rekisteröity.', 409);
    if (t.maksuton || t.testi) throw new Virhe('Mittauksesta ei ole hyvitettävää.', 409);
    if (t.hyvityspyynto) return { ok: true, jo: true };
    t.hyvityspyynto = { aika: new Date(nyt()).toISOString(), syy: puhdista(body.syy, 1500), tiedot: puhdista(body.tiedot, 4000), tila: 'avoin' };
    varasto.tallenna('testit');
    kirjaaTapahtuma('hyvityspyynnot', { tili: tili.id, lisatieto: 'Mittaus ' + muotoileTunnus(t.tunnus) });
    if (postitus) postitus.ilmoitaTaustalla('AKVERI: uusi hyvityspyyntö', `Mittaus ${muotoileTunnus(t.tunnus)}, tili ${tili.id}.\nSyy: ${t.hyvityspyynto.syy || '-'}\n\nKäsittele pyyntö akveri.fi/hallinta → Testit ja hyvitykset.\n`);
    return { ok: true };
  }

  function lukuTaiNull(x, min, max) {
    if (x === null || x === undefined || x === '') return null;
    const n = Number(x);
    if (!Number.isFinite(n) || n < min || n > max) throw VT('Raportin tiedoissa on virheellinen luku.', 400, 'raportti_virheellinen');
    return Math.round(n * 100) / 100;
  }

  // ---- Anonyymi mittausaineisto ohjelmiston kehittämiseen (tietosuojaseloste: "Anonyymi mittausaineisto").
  // Rivillä ei ole tunnisteita (raportin tunnus, tili, valmistenumero, rekisterinumero, suorittaja, tarkka aika).
  // Mittarilukema pyöristetään tuhanteen kilometriin ja aika kuukauteen, ja rivi lisätään satunnaiseen kohtaan, jotta
  // sitä ei voi yhdistää raporttiin rekisteröintijärjestyksen perusteella. Siksi rivi ei poistu tietojen poiston mukana.
  const ANON_TEKSTIT = { alusta: 30, kemia: 40, kennotyyppi: 60, tasaantuminen_ennen: 20, tasaantuminen_jalkeen: 20,
    purku_laatu: 20, kennot_ei_arvioitu: 20 };
  const ANON_LUVUT = { vuosimalli: [1990, 2100], kennoryhmat: [1, 1000], uutena_kwh: [0, 400], jannite_ero_mv: [0, 5000],
    ero_bms_pct: [-100, 100], epavarmuus_kwh: [0, 100], lampo_min_c: [-60, 100], lampo_max_c: [-60, 100],
    soc_alku_pct: [0, 100], soc_loppu_pct: [0, 100], kesto_h: [0, 1000], suojavara_kwh: [0, 50],
    lepo_ennen_s: [0, 86400], lepo_jalkeen_s: [0, 86400], r_akku_mohm: [0, 5000], kunto_bms_pct: [0, 150] };
  function lisaaTilastoon(t, r, y, versio) {
    const a = y.anonyymi && typeof y.anonyymi === 'object' ? y.anonyymi : {};
    const rivi = {
      kuukausi: r.mitattu ? new Date(r.mitattu * 1000).toISOString().slice(0, 7) : new Date(nyt()).toISOString().slice(0, 7),
      mittaustyyppi: t.mittaustyyppi || '', merkki: r.merkki, malli: r.malli,
      mittarilukema_tkm: r.mittarilukema !== null && r.mittarilukema !== undefined ? Math.round(r.mittarilukema / 1000) : null,
      kunto_pct: r.kuntoPct, kapasiteetti_kwh: r.kapasiteettiKwh, versio: yksiRivi(puhdista(versio, 20)), testi: !!t.testi
    };
    for (const [k, n] of Object.entries(ANON_TEKSTIT)) if (typeof a[k] === 'string') rivi[k] = yksiRivi(puhdista(a[k], n));
    for (const [k, [min, max]] of Object.entries(ANON_LUVUT)) {
      const v = Number(a[k]);
      if (a[k] !== null && a[k] !== undefined && a[k] !== '' && Number.isFinite(v) && v >= min && v <= max) rivi[k] = Math.round(v * 10) / 10;
    }
    const tl = varasto.get('tilasto');
    if (!Array.isArray(tl.rivit)) tl.rivit = [];
    tl.rivit.splice(crypto.randomInt(tl.rivit.length + 1), 0, rivi);
    varasto.tallenna('tilasto');
    lisaaKayra(t, r, y, a, rivi);
  }
  function tilasto() { const tl = varasto.get('tilasto'); return Array.isArray(tl.rivit) ? tl.rivit : []; }

  // ---- Anonyymit mittauskäyrät kehitystä varten: aika mittauksen alusta, jännite, virta, varaus, lämpötilat ja
  // kennoryhmien ääriarvot sekä vaiheiden vaihtumishetket. Ei tunnisteita eikä kellonaikaa; rivit satunnaisessa
  // järjestyksessä erillään tilastoriveistä. Enintään 3 000 käyrää (vanhimmat poistuvat).
  const KAYRA_ALUEET = [[0, 4e6], [0, 1500], [-3000, 3000], [0, 100], [0, 100], [-60, 100], [-60, 100], [0, 6], [0, 6]];
  function lisaaKayra(t, r, y, a, tilastorivi) {
    const k = y.anonyymi_kayra;
    if (!k || typeof k !== 'object' || !Array.isArray(k.pisteet) || k.pisteet.length < 2) return;
    const pisteet = [];
    for (const p of k.pisteet.slice(0, 401)) {
      if (!Array.isArray(p) || p.length !== KAYRA_ALUEET.length) return;
      const rivi = p.map((x, i) => {
        if (x === null) return i === 0 ? NaN : null;
        const n = Number(x);
        return Number.isFinite(n) && n >= KAYRA_ALUEET[i][0] && n <= KAYRA_ALUEET[i][1] ? Math.round(n * 10000) / 10000 : NaN;
      });
      if (rivi.some(n => Number.isNaN(n))) return;
      pisteet.push(rivi);
    }
    const vaiheet = [];
    for (const v of (Array.isArray(k.vaiheet) ? k.vaiheet : []).slice(0, 50)) {
      if (!Array.isArray(v) || v.length !== 2 || typeof v[1] !== 'string' || !/^[a-z0-9_]{0,30}$/.test(v[1])) return;
      const s = Number(v[0]); if (!Number.isFinite(s) || s < 0 || s > 4e6) return;
      vaiheet.push([Math.round(s), v[1]]);
    }
    const luku = (x, min, max) => { if (x === null || x === undefined) return null; const n = Number(x); return Number.isFinite(n) && n >= min && n <= max ? Math.round(n * 10000) / 10000 : undefined; };
    const kennot = [];
    for (const kn of (Array.isArray(k.kennot) ? k.kennot : []).slice(0, 12)) {
      if (!kn || typeof kn !== 'object' || !/^[a-z0-9_]{0,30}$/.test(String(kn.nimi || '')) || !Array.isArray(kn.v) || kn.v.length > 1000) continue;
      const v = kn.v.map(x => luku(x, 0, 6));
      const sek = luku(kn.s, 0, 4e6), soc = luku(kn.soc, 0, 100), a = luku(kn.a, -3000, 3000);
      if (v.some(x => x === undefined) || [sek, soc, a].some(x => x === undefined)) continue;
      kennot.push({ nimi: String(kn.nimi || ''), s: sek, soc, a, v });
    }
    // Tapahtumat: vain ohjelman omat vaihetekstit (ei numeroita, tunnuksia, osoitteita eikä polkuja)
    const tapahtumat = [];
    for (const tp of (Array.isArray(k.tapahtumat) ? k.tapahtumat : []).slice(0, 100)) {
      if (!Array.isArray(tp) || tp.length !== 2 || typeof tp[1] !== 'string') continue;
      const sek = luku(tp[0], 0, 4e6), txt = yksiRivi(puhdista(tp[1], 120));
      if (sek === undefined || sek === null || /\d|@|\/|\\|AK-/.test(txt)) continue;
      tapahtumat.push([Math.round(sek), txt]);
    }
    const kayra = { kuukausi: tilastorivi.kuukausi, mittaustyyppi: tilastorivi.mittaustyyppi, merkki: r.merkki, malli: r.malli,
      alusta: tilastorivi.alusta || '', kemia: tilastorivi.kemia || '', versio: tilastorivi.versio, testi: tilastorivi.testi,
      sarakkeet: ['s', 'v', 'a', 'soc', 'soc_naytto', 't_min', 't_max', 'kenno_min', 'kenno_max'], vaiheet, pisteet, kennot, tapahtumat };
    const ka = varasto.get('kayrat');
    if (!Array.isArray(ka.rivit)) ka.rivit = [];
    ka.rivit.splice(crypto.randomInt(ka.rivit.length + 1), 0, kayra);
    if (ka.rivit.length > 3000) ka.rivit.splice(0, ka.rivit.length - 3000);
    varasto.tallenna('kayrat');
  }
  function kayrat() { const ka = varasto.get('kayrat'); return Array.isArray(ka.rivit) ? ka.rivit : []; }

  // ---- Autokohtaiset kokemukset: mihin auto vastasi ja mihin ei, jokaisesta mittauksesta lopputuloksesta riippumatta
  // (valmis, hylätty, keskeytetty, estetty) ja yhteyksistä ilman mittausta (yhteys). Ei tunnisteita: valmistenumerosta vain 8 ensimmäistä merkkiä
  // (valmistaja ja mallikoodi) ja auton pseudonyymi tunniste; rivillä on sovelluksen tili ja aika minuutin tarkkuudella
  // (käyttökertojen yhdistäminen kehityksessä), ei raporttia eikä rekisterinumeroa.
  const KOKEMUS_TEKSTIT = { alusta: 10, malli_id: 40, merkki: 40, malli: 80, sovitin: 60, mittaustyyppi: 20, tila: 20, versio: 20, liitanta: 40,
    sovitin_malli: 20, sovitin_tuki: 12, sovitin_perhe: 4, yhteystapa: 12, syy: 300 };
  const KOKEMUS_TILAT = new Set(['valmis', 'hylatty', 'keskeytetty', 'estetty', 'yhteys', 'kartoitus', 'vaylakartoitus', 'aloitettu', 'tauko', 'jatkettu']);
  const KOKEMUS_NIMI = /^[A-Za-z0-9 .:_+\-–()]{1,40}$/;
  function lisaaKokemus(tili, body) {
    const b = body && typeof body === 'object' ? body : {};
    const rivi = { kuukausi: new Date(nyt()).toISOString().slice(0, 7), testi: !!(tili && tili.testitili) };
    for (const [k, n] of Object.entries(KOKEMUS_TEKSTIT)) if (typeof b[k] === 'string') rivi[k] = yksiRivi(puhdista(b[k], n));
    if (!KOKEMUS_TILAT.has(rivi.tila)) throw new Virhe('Tuntematon mittauksen tila.');
    // Käyttökertojen yhdistäminen kehityksessä: sovelluksen tili, auton pseudonyymi tunniste ja aika (minuutti)
    if (tili && tili.id) rivi.tili = tili.id;
    if (typeof b.auto === 'string' && /^[0-9a-f]{16}$/.test(b.auto)) rivi.auto = b.auto;
    if (typeof b.aika === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\dZ$/.test(b.aika)) rivi.aika = b.aika;
    if (typeof b.vin_alku === 'string' && /^[A-HJ-NPR-Z0-9]{8}$/.test(b.vin_alku)) rivi.vin_alku = b.vin_alku;
    const v = Number(b.vuosimalli); if (Number.isInteger(v) && v >= 1990 && v <= 2100) rivi.vuosimalli = v;
    for (const k of ['kunto_saatu', 'mittarilukema_autosta', 'vin_autosta', 'keskeytetty_sovitin']) if (typeof b[k] === 'boolean') rivi[k] = b[k];
    // Tiedonsiirron laatu: rivit, rikkinäiset rivit ja puskurin ylivuodot sekä laatuseulan mittarit
    if (b.laatu && typeof b.laatu === 'object') {
      const l = {};
      for (const k of ['rivit', 'roska', 'ylivuodot']) { const n = Number(b.laatu[k]); if (Number.isInteger(n) && n >= 0 && n <= 1e10) l[k] = n; }
      for (const k of ['hv_hz', 'hv_max_vali_s', 'roska_pct', 'kysely_ok_pct']) { const n = Number(b.laatu[k]); if (Number.isFinite(n) && n >= 0 && n <= 1e6) l[k] = Math.round(n * 100) / 100; }
      if (['ok', 'heikko', 'odottaa', 'ei_dataa'].includes(b.laatu.tila)) l.tila = b.laatu.tila;
      rivi.laatu = l;
    }
    for (const k of ['kennoryhmat_autosta', 'kennoryhmat_mallissa']) { const n = Number(b[k]); if (Number.isInteger(n) && n >= 0 && n <= 1000) rivi[k] = n; }
    // Varaustilan uskottavuusvahti: akunhallinnan ja kennojännitteistä päätellyn varaustilan vertailu levossa
    if (b.varaustila && typeof b.varaustila === 'object') {
      const vt = {};
      for (const [k, lo, hi] of [['akunhallinta_soc', -10, 110], ['jannite_soc', -10, 110], ['ero', -120, 120], ['kennon_ka_v', 0, 6], ['lepo_min', 0, 1e5]]) {
        const n = Number(b.varaustila[k]); if (Number.isFinite(n) && n >= lo && n <= hi) vt[k] = Math.round(n * 10000) / 10000;
      }
      if (typeof b.varaustila.poikkeama === 'boolean') vt.poikkeama = b.varaustila.poikkeama;
      if (Object.keys(vt).length) rivi.varaustila = vt;
    }
    const kys = {};
    if (b.kyselyt && typeof b.kyselyt === 'object') {
      for (const [nimi, x] of Object.entries(b.kyselyt).slice(0, rivi.tila === 'kartoitus' ? 1500 : 80)) {
        if (!KOKEMUS_NIMI.test(nimi) || !x || typeof x !== 'object') continue;
        const luku = (y, max) => { const n = Number(y); return Number.isInteger(n) && n >= 0 && n <= max ? n : null; };
        kys[nimi] = { vastauksia: luku(x.vastauksia, 1e7), ei_vastausta: luku(x.ei_vastausta, 1e7), kielto: luku(x.kielto, 255), pituus: luku(x.pituus, 4096) };
        // Automaattisen tunnistuksen näytevastaus (heksana, ei valmistenumeroa): tuntemattoman auton tuen rakentamiseen
        if (typeof x.nayte === 'string' && /^[0-9A-F]{2,1024}$/.test(x.nayte)) kys[nimi].nayte = x.nayte;
      }
    }
    rivi.kyselyt = kys;
    // Kartoitus: vastanneet ohjainlaitteet ja käyttäjän antamat auton tiedot (ei tunnisteita)
    if (rivi.tila === 'kartoitus') {
      if (Array.isArray(b.ohjainlaitteet)) rivi.ohjainlaitteet = b.ohjainlaitteet.filter(x => typeof x === 'string' && /^[0-9A-F]{3,8}$/.test(x)).slice(0, 40);
      const kt = b.kayttajan_tiedot && typeof b.kayttajan_tiedot === 'object' ? b.kayttajan_tiedot : {};
      const t = {};
      const a = Number(kt.akku_kwh); if (Number.isFinite(a) && a >= 5 && a <= 250) t.akku_kwh = Math.round(a * 100) / 100;
      const so = Number(kt.soc_naytto); if (Number.isFinite(so) && so >= 0 && so <= 100) t.soc_naytto = Math.round(so * 10) / 10;
      if (typeof kt.lisatiedot === 'string') t.lisatiedot = puhdista(kt.lisatiedot, 300);
      rivi.kayttajan_tiedot = t;
    }
    // Väylän kartoitus: liitännässä kulkeneet viestit ja vastaamatta jääneet kyselyt
    if (rivi.tila === 'vaylakartoitus' && Array.isArray(b.vayla)) {
      rivi.vayla = b.vayla.slice(0, 300).filter(x => x && typeof x === 'object' && /^0x[0-9A-F]{1,8}$/.test(String(x.tunniste))).map(x => {
        const r = { tunniste: String(x.tunniste), kpl: Number.isInteger(x.kpl) && x.kpl >= 0 && x.kpl <= 1e7 ? x.kpl : 0,
          taajuus_hz: Number.isFinite(x.taajuus_hz) && x.taajuus_hz >= 0 && x.taajuus_hz <= 1e5 ? Math.round(x.taajuus_hz * 10) / 10 : 0,
          akku: x.akku === true, vastaamatta: x.vastaamatta === true };
        if (Number.isInteger(x.pituus) && x.pituus >= 0 && x.pituus <= 4096) r.pituus = x.pituus;
        return r;
      });
      if (typeof b.vayla_tulos === 'string' && /^(ok|ei|rajattu)$/.test(b.vayla_tulos)) rivi.vayla_tulos = b.vayla_tulos;
    }
    const vn = Number(b.viesteja); if (Number.isInteger(vn) && vn >= 0 && vn <= 1e9) rivi.viesteja = vn;
    if (b.hylatyt_viestit && typeof b.hylatyt_viestit === 'object') {
      const h = {};
      for (const k of ['pituus', 'hyppy', 'katkennut']) { const n = Number(b.hylatyt_viestit[k]); if (Number.isInteger(n) && n >= 0 && n <= 1e9) h[k] = n; }
      rivi.hylatyt_viestit = h;
    }
    const ko = varasto.get('kokemukset');
    if (!Array.isArray(ko.rivit)) ko.rivit = [];
    ko.rivit.splice(crypto.randomInt(ko.rivit.length + 1), 0, rivi);
    if (ko.rivit.length > 20000) ko.rivit.splice(0, ko.rivit.length - 20000);
    varasto.tallenna('kokemukset');
    return { ok: true };
  }
  // ---- Ongelmailmoitukset: asiakkaan kuvaus, vapaaehtoinen sähköposti vastausta varten ja vapaaehtoinen
  // mittaustiedosto. Ilmoitukset ja liitteet poistetaan 12 kuukauden kuluttua.
  const PALAUTE_KANSIO = path.join(varasto.kansio, 'palautteet');
  const PALAUTE_SAILYTYS = 365 * 86400e3;
  const PALAUTE_LIITE_ENINTAAN = 25 * 1024 * 1024;
  const PALAUTE_KUVA_ENINTAAN = 5 * 1024 * 1024;
  const SPOSTI = /^[^\s@<>]{1,64}@[^\s@<>]{1,190}\.[A-Za-z]{2,}$/;
  // Ilmoituksen liitteet: mittaustiedosto (.akveri) ja kuvakaappaus (.png/.jpg/.webp)
  const KUVAT = { png: [0x89, 0x50, 0x4e, 0x47], jpg: [0xff, 0xd8, 0xff], webp: [0x52, 0x49, 0x46, 0x46] };
  function poistaPalautteenTiedostot(r) {
    fs.rmSync(path.join(PALAUTE_KANSIO, r.id + '.akveri'), { force: true });
    if (r.kuva) fs.rmSync(path.join(PALAUTE_KANSIO, r.id + '.' + r.kuva.tyyppi), { force: true });
  }
  function siivoaPalautteet(pa) {
    const raja = nyt() - PALAUTE_SAILYTYS;
    const vanhat = pa.rivit.filter(r => r.aika < raja);
    for (const r of vanhat) poistaPalautteenTiedostot(r);
    pa.rivit = pa.rivit.filter(r => r.aika >= raja);
    return vanhat.length;
  }
  function lahetaPalaute(tili, body) {
    const b = body && typeof body === 'object' ? body : {};
    const kuvaus = puhdista(String(b.kuvaus || ''), 3000).trim();
    if (kuvaus.length < 3) throw new Virhe('Kirjoita lyhyt kuvaus ongelmasta.');
    const sposti = String(b.sahkoposti || '').trim();
    if (sposti && !SPOSTI.test(sposti)) throw new Virhe('Tarkista sähköpostiosoite.');
    const pa = varasto.get('palautteet');
    if (!Array.isArray(pa.rivit)) pa.rivit = [];
    siivoaPalautteet(pa);
    const vrk = pa.rivit.filter(r => r.tili === tili.id && r.aika > nyt() - 86400e3).length;
    if (vrk >= 10) throw new Virhe('Olet lähettänyt jo useita ilmoituksia tänään. Yritä huomenna uudelleen.', 429);
    const rivi = { id: satunnaisTunnus(12), aika: nyt(), tili: tili.id, kuvaus, sahkoposti: sposti || null, kasitelty: false,
      kieli: ['en', 'sv'].includes(b.kieli) ? b.kieli : 'fi' };   // sovelluksen kieli: vastaus samalla kielellä
    for (const [k, n] of [['versio', 20], ['alusta', 10], ['merkki', 40], ['malli', 80], ['mittaustyyppi', 20], ['tila', 30], ['laite', 60]]) {
      if (typeof b[k] === 'string') rivi[k] = yksiRivi(puhdista(b[k], n));
    }
    let liite = null, kuva = null, kuvaTyyppi = null;
    if (typeof b.liite === 'string' && b.liite) {
      liite = Buffer.from(b.liite, 'base64');
      if (liite.length > PALAUTE_LIITE_ENINTAAN) throw new Virhe('Mittaustiedosto on liian suuri.', 413);
      if (liite.length < 4 || liite.readUInt32LE(0) !== 0x04034b50) throw new Virhe('Liite ei ole AKVERIn mittaustiedosto.');
    }
    if (typeof b.kuva === 'string' && b.kuva) {
      // Kuvakaappaus: vain PNG-, JPEG- tai WebP-kuva (tunnistetaan sisällöstä, ei nimestä)
      kuva = Buffer.from(b.kuva, 'base64');
      if (kuva.length > PALAUTE_KUVA_ENINTAAN) throw new Virhe('Kuva on liian suuri.', 413);
      kuvaTyyppi = Object.keys(KUVAT).find(k => KUVAT[k].every((x, i) => kuva[i] === x)
        && (k !== 'webp' || kuva.slice(8, 12).toString('latin1') === 'WEBP'));
      if (!kuvaTyyppi) throw new Virhe('Liitä kuva PNG-, JPEG- tai WebP-muodossa.');
    }
    if (liite || kuva) tarkistaLevytila((liite ? liite.length : 0) + (kuva ? kuva.length : 0), tili.id);
    if (liite || kuva) fs.mkdirSync(PALAUTE_KANSIO, { recursive: true, mode: 0o700 });
    if (liite) { fs.writeFileSync(path.join(PALAUTE_KANSIO, rivi.id + '.akveri'), liite, { mode: 0o600 }); rivi.liite = liite.length; }
    if (kuva) { fs.writeFileSync(path.join(PALAUTE_KANSIO, rivi.id + '.' + kuvaTyyppi), kuva, { mode: 0o600 }); rivi.kuva = { tyyppi: kuvaTyyppi, koko: kuva.length }; }
    pa.rivit.push(rivi);
    varasto.tallenna('palautteet');
    // Ilmoituksessa ei ole asiakkaan osoitetta eikä kuvausta: ne luetaan hallinnasta, joten postilaatikkoon ei jää henkilötietoja.
    if (postitus) postitus.ilmoitaTaustalla('AKVERI: uusi ongelmailmoitus', [
      'Sovelluksesta tuli uusi ongelmailmoitus.', '', `Auto: ${[rivi.merkki, rivi.malli].filter(Boolean).join(' ') || 'ei tiedossa'}`,
      `Mittaus: ${[rivi.mittaustyyppi, rivi.tila].filter(Boolean).join(', ') || 'ei liity mittaukseen'}`, `Versio: ${rivi.versio || 'ei tiedossa'}`,
      `Liitteet: ${[rivi.liite ? 'mittaustiedosto' : '', rivi.kuva ? 'kuvakaappaus' : ''].filter(Boolean).join(' ja ') || 'ei liitteitä'}`,
      sposti ? 'Asiakas antoi sähköpostiosoitteen ja odottaa vastausta.' : 'Asiakas ei antanut sähköpostiosoitetta.', '',
      `Lue ilmoitus ja vastaa: ${julkinenOsoite()}/hallinta → Asiakkaat.`].join('\n') + '\n');
    return { ok: true, tunnus: rivi.id };
  }
  // Hallinnan lista. Tilitunnuksella haettaessa (tietosuojapyyntö) näytetään vain sen tilin ilmoitukset.
  function palautteet(tiliId) {
    const pa = varasto.get('palautteet');
    if (!Array.isArray(pa.rivit)) pa.rivit = [];
    if (siivoaPalautteet(pa)) varasto.tallenna('palautteet');
    return pa.rivit.filter(r => !tiliId || r.tili === tiliId).sort((a, b) => b.aika - a.aika).map(({ tili, ...r }) => r);
  }
  function palautteenKuva(id) {
    const r = palautteet().find(x => x.id === id && x.kuva);
    return r ? { polku: path.join(PALAUTE_KANSIO, r.id + '.' + r.kuva.tyyppi), tyyppi: r.kuva.tyyppi } : null;
  }
  function poistaTilinPalautteet(tiliId) {
    const pa = varasto.get('palautteet');
    const pois = (pa.rivit || []).filter(r => r.tili === tiliId);
    for (const r of pois) poistaPalautteenTiedostot(r);
    pa.rivit = (pa.rivit || []).filter(r => r.tili !== tiliId);
    varasto.tallenna('palautteet');
    return pois.length;
  }
  // Säilytysajat (ajetaan ajastettuna): ongelmailmoitukset ja kehitystiedostot 12 kuukautta.
  function siivoa() {
    const pa = varasto.get('palautteet');
    if (!Array.isArray(pa.rivit)) pa.rivit = [];
    const palautteita = siivoaPalautteet(pa);
    if (palautteita) varasto.tallenna('palautteet');
    const ennen = kehitysRivit().rivit.length;
    siivoaKehitys();
    return { palautteita, kehitystiedostoja: ennen - kehitysRivit().rivit.length };
  }
  function palautteenLiite(id) {
    const r = palautteet().find(x => x.id === id && x.liite);
    return r ? path.join(PALAUTE_KANSIO, r.id + '.akveri') : null;
  }
  function muokkaaPalautetta(id, { kasitelty, poista } = {}) {
    const pa = varasto.get('palautteet');
    const i = (pa.rivit || []).findIndex(r => r.id === id);
    if (i < 0) throw new Virhe('Ilmoitusta ei löytynyt.', 404);
    if (poista) { poistaPalautteenTiedostot(pa.rivit[i]); pa.rivit.splice(i, 1); }
    else pa.rivit[i].kasitelty = !!kasitelty;
    varasto.tallenna('palautteet');
    return { ok: true };
  }

  // Vastaus lähetetään hallinnasta (hallinta.js), ja se tallennetaan ilmoitukseen.
  function kirjaaPalautteenVastaus(id, teksti) {
    const r = (varasto.get('palautteet').rivit || []).find(x => x.id === id);
    if (!r) return;
    r.vastaukset = [...(r.vastaukset || []), { aika: new Date(nyt()).toISOString(), teksti }].slice(-20);
    r.kasitelty = true;
    varasto.tallenna('palautteet');
  }

  function kokemukset() { const ko = varasto.get('kokemukset'); return Array.isArray(ko.rivit) ? ko.rivit : []; }

  function rekisteroi(tili, body) {
    const t = haeOmaTesti(tili, body.tunnus);
    if (t.tila === 'peruttu' || t.tila === 'mitatoity' || t.tila === 'poistettu') throw VT('Testilupa on peruttu tai poistettu, joten raporttia ei voi rekisteröidä.', 409, 'raportti_ristiriita');
    const tarkiste = String(body.tarkiste || '').toLowerCase();
    if (!/^[0-9a-f]{64}$/.test(tarkiste)) throw new Virhe('Raakadatan tarkiste puuttuu.');
    if (t.raportti && t.raportti.tarkiste !== tarkiste) throw VT('Tällä testiluvalla on jo rekisteröity toinen mittaus. Yksi lupa kelpaa yhteen mittaukseen.', 409, 'raportti_ristiriita');
    const y = body.yhteenveto && typeof body.yhteenveto === 'object' ? body.yhteenveto : {};
    // Raportin mittaustyypin on vastattava ostettua lupaa (hinta määräytyy tyypin mukaan). Sovellus kertoo tyypin
    // aina, paitsi varhaiset kehitysversiot 2.0.0–2.0.2. Versiointi alkoi alusta versiosta 1.0.0, ja 1.x kertoo tyypin.
    const rv = String(body.versio || '');
    const vaatiiTyypin = !/^2\.0\.[0-2]$/.test(rv);
    if (t.mittaustyyppi && (y.mittaustyyppi || vaatiiTyypin) && y.mittaustyyppi !== t.mittaustyyppi) {
      throw VT('Mittauksen tyyppi ei vastaa testilupaa, joten raporttia ei voi rekisteröidä.', 409, 'raportti_ristiriita');
    }
    // Mitattu kunto saadaan vain kapasiteettia mittaavista testeistä; muissa kunto on aina akunhallinnan arvio.
    // Kunto on mahdollisella välillä (sama raja kuin sovelluksen järkevyystarkistuksessa).
    const MITTAAVAT = ['kapasiteetti', 'ajotesti', 'taysi'];
    const tyyppi = String(t.mittaustyyppi || y.mittaustyyppi || '');
    if (y.kunto_lahde === 'mitattu' && tyyppi && !MITTAAVAT.includes(tyyppi)) {
      throw VT('Tämä mittaustyyppi ei mittaa akun kuntoa, joten raporttia ei voi rekisteröidä.', 409, 'raportti_ristiriita');
    }
    if (y.kunto_pct !== undefined && y.kunto_pct !== null && !(Number(y.kunto_pct) >= 40 && Number(y.kunto_pct) <= 110)) {
      throw VT('Akun kunto ei ole mahdollisella välillä, joten raporttia ei voi rekisteröidä.', 409, 'raportti_ristiriita');
    }
    const vin = String(y.vin || '').toUpperCase();
    const raportti = {
      tarkiste,
      tyyppi: yksiRivi(puhdista(y.tyyppi, 60)),
      merkki: yksiRivi(puhdista(y.merkki, 40)),
      malli: yksiRivi(puhdista(y.malli, 140)),
      vinAlku: VIN_RE.test(vin) ? vin.slice(0, 3) : '',
      vinLoppu: VIN_RE.test(vin) ? vin.slice(-6) : '',
      vinTiiviste: VIN_RE.test(vin) ? tiiviste('AKVERI-VIN|' + vin) : '',
      mittarilukema: lukuTaiNull(y.mittarilukema, 0, 3000000),
      kuntoPct: lukuTaiNull(y.kunto_pct, 0, 150),
      // Kunnon lähde: mitattu tai akunhallinnan arvio (vanhat ohjelmaversiot eivät kerro: tyhjä)
      kuntoLahde: ['mitattu', 'akunhallinta'].includes(y.kunto_lahde) ? y.kunto_lahde : '',
      kapasiteettiKwh: lukuTaiNull(y.kapasiteetti_kwh, 0, 400),
      mitattu: lukuTaiNull(y.mitattu, 1.5e9, 4e9),
      paattynyt: lukuTaiNull(y.paattynyt, 1.5e9, 4e9),
      raporttinumero: yksiRivi(puhdista(y.raporttinumero, 30)),
      versio: yksiRivi(puhdista(body.versio, 20)),
      // Mittauksen suorittajaksi ilmoitettu nimi tai yritys (näkyy raportissa ja tarkistussivulla)
      suorittaja: yksiRivi(puhdista(y.suorittaja, 80)),
      riippumaton: y.riippumaton === true ? true : y.riippumaton === false ? false : null
    };
    // Mallin tuki: kokeellinen, kun mallilla ei vielä ole tehty riittävästi mittauksia oikeilla autoilla
    if (y.mallin_tuki === 'kokeellinen' || y.mallin_tuki === 'varmistettu') raportti.mallinTuki = y.mallin_tuki;
    // Lukulaite, jolla mittaus tehtiin, ja sen tuki (lukitaan ensimmäisessä rekisteröinnissä kuten muut tunnistetiedot)
    const sov = yksiRivi(puhdista(y.sovitin, 60));
    if (sov) raportti.sovitin = sov;
    if (y.sovittimen_tuki === 'kokeellinen' || y.sovittimen_tuki === 'varmistettu') raportti.sovittimenTuki = y.sovittimen_tuki;
    const edellinen = t.raportti;
    if (!edellinen) {
      t.raportti = raportti;
      t.rekisteroity = new Date(nyt()).toISOString(); t.tila = 'valmis'; lisaaTilastoon(t, raportti, y, body.versio);
    } else {
      // Uudelleenlaskenta: sama raakadata lasketaan uudemmalla AKVERI-versiolla. Raportin tunnistetiedot (auto,
      // valmistenumero, mittarilukema, ajat, suorittaja, mittaustyyppi) on lukittu ensimmäisessä rekisteröinnissä, eikä
      // niitä voi muuttaa. Tulos päivittyy vain uudemmalla versiolla, ja ensimmäinen tulos näkyy aina tarkistussivulla.
      const uusiVersio = VERSIO_RE.test(raportti.versio) && VERSIO_RE.test(edellinen.versio || '') &&
        vertaaVersioita(raportti.versio, edellinen.versio) > 0;
      if (!uusiVersio) {
        if (['kuntoPct', 'kapasiteettiKwh', 'kuntoLahde'].every(k => raportti[k] === edellinen[k])) {
          return { ok: true, tunnus: t.tunnus, osoite: julkinenOsoite() + '/v/' + t.tunnus, rekisteroity: t.rekisteroity };
        }
        throw VT('Rekisteröidyn raportin tulosta voi päivittää vain uudemmalla AKVERI-versiolla.', 409, 'raportti_ristiriita');
      }
      if (!edellinen.alkuperainen) {
        edellinen.alkuperainen = { kuntoPct: edellinen.kuntoPct, kapasiteettiKwh: edellinen.kapasiteettiKwh,
          kuntoLahde: edellinen.kuntoLahde || '', versio: edellinen.versio || '', mallinTuki: edellinen.mallinTuki || '' };
      }
      Object.assign(edellinen, { kuntoPct: raportti.kuntoPct, kapasiteettiKwh: raportti.kapasiteettiKwh,
        kuntoLahde: raportti.kuntoLahde, versio: raportti.versio });
      if (raportti.mallinTuki) edellinen.mallinTuki = raportti.mallinTuki;
      t.paivitetty = new Date(nyt()).toISOString();
    }
    if (t.hyvityspyynto && t.hyvityspyynto.tila === 'avoin') t.hyvityspyynto.tila = 'raportti rekisteröity';
    varasto.tallenna('testit');
    return { ok: true, tunnus: t.tunnus, osoite: julkinenOsoite() + '/v/' + t.tunnus, rekisteroity: t.rekisteroity };
  }

  // Julkinen tarkistus: näyttää vain raportin tunnistetiedot ja tuloksen, ei tilin tietoja.
  function vahvistus(req, tunnus, vinKysely) {
    rajoita(req, 'vahvistus', 120, 3600000);
    const t = testit()[normalisoiTunnus(tunnus)];
    if (!TUNNUS_RE.test(normalisoiTunnus(tunnus)) || !t) { kirjaaTapahtuma('raportin_haku', { ip: ipOsoite(req, env), lisatieto: 'Haettu tunnus: ' + String(tunnus).slice(0, 20) }); return { loytyi: false }; }
    const r = t.raportti || {};
    const ulos = {
      loytyi: true, tunnus: muotoileTunnus(t.tunnus), tila: t.tila, testi: !!t.testi, beta: !!t.beta && !t.testi, varattu: t.varattu, rekisteroity: t.rekisteroity || null, paivitetty: t.paivitetty || null,
      mitatoinninSyy: t.tila === 'mitatoity' ? (t.mitatoinninSyy || '') : undefined
    };
    if (t.tila === 'poistettu') ulos.poistonSyy = 'Raportin tiedot on poistettu.';
    if (t.tila === 'valmis') Object.assign(ulos, {
      tyyppi: r.tyyppi, merkki: r.merkki, malli: r.malli, vin: r.vinAlku ? `${r.vinAlku}········${r.vinLoppu}` : '',
      mittarilukema: r.mittarilukema, kuntoPct: r.kuntoPct, kuntoLahde: r.kuntoLahde || '', kapasiteettiKwh: r.kapasiteettiKwh, mitattu: r.mitattu, paattynyt: r.paattynyt,
      raporttinumero: r.raporttinumero, tarkiste: r.tarkiste.slice(0, 16), versio: r.versio, suorittaja: r.suorittaja || '', riippumaton: r.riippumaton,
      mallinTuki: r.mallinTuki || '', sovitin: r.sovitin || '', sovittimenTuki: r.sovittimenTuki || '',
      // Uudelleen lasketun raportin ensimmäinen tulos näkyy aina: tulosta ei voi muuttaa huomaamatta
      alkuperainen: r.alkuperainen && (r.alkuperainen.kuntoPct !== r.kuntoPct || r.alkuperainen.kapasiteettiKwh !== r.kapasiteettiKwh
        || (r.alkuperainen.mallinTuki && r.alkuperainen.mallinTuki !== r.mallinTuki))
        ? { kuntoPct: r.alkuperainen.kuntoPct, kapasiteettiKwh: r.alkuperainen.kapasiteettiKwh, versio: r.alkuperainen.versio,
          ...(r.alkuperainen.mallinTuki ? { mallinTuki: r.alkuperainen.mallinTuki } : {}) } : null
    });
    if (vinKysely && t.tila === 'valmis' && r.vinTiiviste) {
      rajoita(req, 'vin', 20, 3600000);
      ulos.vinTasmaa = vakioaikainenVertailu(r.vinTiiviste, tiiviste('AKVERI-VIN|' + String(vinKysely).toUpperCase().replace(/\s/g, '')));
      if (!ulos.vinTasmaa) kirjaaTapahtuma('vin_arvailu', { ip: ipOsoite(req, env), lisatieto: 'Raportti ' + muotoileTunnus(t.tunnus) });
    }
    return ulos;
  }

  function julkinenOsoite() { return String(env.JULKINEN_OSOITE || 'https://akveri.fi').replace(/\/+$/, ''); }

  // ---- Kehitystiedostot (tietosuojaseloste: "Mittaustiedostot kehitykseen"): mittaustiedosto ilman tunnisteita,
  // vain käyttäjän suostumuksella. Säilytys 12 kuukautta. Poistetaan, kun suostumus perutaan, raportin tiedot
  // poistetaan tai tili poistetaan. Yhteensä enintään 5 Gt; vanhimmat poistuvat ensin.
  const KEHITYS_KANSIO = path.join(varasto.kansio, 'kehitysdata');
  // Liitteiden (ongelmailmoitukset ja kehitystiedostot) yhteenlaskettu enimmäiskoko: palvelimen levy ei voi täyttyä
  // lähetyksistä. Oletus 10 Gt (AKVERI_LIITTEET_ENINTAAN_MT).
  function tarkistaLevytila(lisays, tiliId) {
    const raja = (Number(env.AKVERI_LIITTEET_ENINTAAN_MT) > 0 ? Number(env.AKVERI_LIITTEET_ENINTAAN_MT) : 10240) * 1024 * 1024;
    const pa = (varasto.get('palautteet') || {}).rivit || [];
    const nytKaytossa = pa.reduce((a, r) => a + (Number(r.liite) || 0) + ((r.kuva && r.kuva.koko) || 0), 0) + kehitysRivit().rivit.reduce((a, r) => a + (r.koko || 0), 0);
    if (nytKaytossa + lisays > raja) {
      kirjaaTapahtuma('levytila', { tili: tiliId, lisatieto: `Liitteitä ${Math.round(nytKaytossa / 1048576)} Mt, raja ${Math.round(raja / 1048576)} Mt` });
      throw new Virhe('Liitettä ei voi vastaanottaa juuri nyt. Lähetä ilmoitus ilman liitettä tai yritä myöhemmin uudelleen.', 507);
    }
  }
  const KEHITYS_SAILYTYS = 365 * 86400e3;
  const KEHITYS_ENINTAAN = 5 * 1024 * 1024 * 1024;
  function kehitysRivit() { const k = varasto.get('kehitystiedostot'); if (!Array.isArray(k.rivit)) k.rivit = []; return k; }
  function poistaKehitys(ehto) {
    const k = kehitysRivit();
    const pois = k.rivit.filter(ehto);
    if (!pois.length) return 0;
    for (const r of pois) fs.rmSync(path.join(KEHITYS_KANSIO, r.id + '.akveri'), { force: true });
    k.rivit = k.rivit.filter(r => !pois.includes(r));
    varasto.tallenna('kehitystiedostot');
    return pois.length;
  }
  function siivoaKehitys() {
    poistaKehitys(r => r.aika < nyt() - KEHITYS_SAILYTYS);
    const k = kehitysRivit();
    let yht = k.rivit.reduce((a, r) => a + (r.koko || 0), 0);
    const vanhin = k.rivit.slice().sort((a, b) => a.aika - b.aika);
    const pois = [];
    while (yht > KEHITYS_ENINTAAN && vanhin.length) { const r = vanhin.shift(); pois.push(r); yht -= r.koko || 0; }
    if (pois.length) poistaKehitys(r => pois.includes(r));
  }
  function lahetaKehitystiedosto(tili, body) {
    const b = body && typeof body === 'object' ? body : {};
    const x = testit()[normalisoiTunnus(String(b.tunnus || ''))];
    if (!x || x.tili !== tili.id) throw new Virhe('Mittausta ei löydy tältä tililtä.', 404);
    // Keskeytyneestä mittauksesta tiedosto otetaan vastaan (peruttu lupa tai hyvityspyyntö): lukulaitteen tai auton
    // ongelma selvitetään sen avulla. Sovellus lähettää sen vain beta-vaiheessa, testitililtä tai suostumuksella.
    const keskeytynyt = x.tila === 'peruttu' || !!x.hyvityspyynto;
    if (!keskeytynyt && (x.tila !== 'valmis' || !x.raportti)) throw new Virhe('Kehitystiedoston voi lähettää vain rekisteröidystä mittauksesta.', 409);
    const data = Buffer.from(String(b.sisalto || ''), 'base64');
    if (data.length > 25 * 1024 * 1024) throw new Virhe('Mittaustiedosto on liian suuri.', 413);
    if (data.length < 4 || data.readUInt32LE(0) !== 0x04034b50) throw new Virhe('Tiedosto ei ole AKVERIn mittaustiedosto.');
    tarkistaLevytila(data.length - kehitysRivit().rivit.filter(r => r.tunnus === x.tunnus).reduce((a, r) => a + (r.koko || 0), 0), tili.id);
    poistaKehitys(r => r.tunnus === x.tunnus);         // sama mittaus uudelleen: uusin korvaa vanhan
    const rivi = { id: satunnaisTunnus(16), aika: nyt(), tili: tili.id, tunnus: x.tunnus, koko: data.length, testi: !!x.testi,
      ...(keskeytynyt ? { keskeytynyt: true, syy: yksiRivi(puhdista(x.perumisenSyy || '', 200)) } : {}), ...(x.beta ? { beta: true } : {}) };
    for (const [k, n] of [['versio', 20], ['mittaustyyppi', 20], ['merkki', 40], ['malli', 80]]) if (typeof b[k] === 'string') rivi[k] = yksiRivi(puhdista(b[k], n));
    fs.mkdirSync(KEHITYS_KANSIO, { recursive: true, mode: 0o700 });
    fs.writeFileSync(path.join(KEHITYS_KANSIO, rivi.id + '.akveri'), data, { mode: 0o600 });
    kehitysRivit().rivit.push(rivi);
    varasto.tallenna('kehitystiedostot');
    siivoaKehitys();
    return { ok: true };
  }
  function kehitystiedostot() {
    siivoaKehitys();
    return kehitysRivit().rivit.slice().sort((a, b) => b.aika - a.aika)
      .map(({ tili, tunnus, ...r }) => ({ ...r, aika: new Date(r.aika).toISOString() }));
  }
  // Kehitysnippu: kaikki kehitystiedostot, mittauskäyrät ja kokemukset yhtenä zip-arkistona sekä hakemisto, jossa jokaisesta
  // mittauksesta on liputettu kehityksen kannalta kiinnostavat tilanteet (lataus ajon aikana, mahdoton tulos, katkot,
  // tarkkuusvaatimus ei täyttynyt, yhteysongelmat). Arkisto kirjoitetaan virtana, joten se ei kuormita palvelimen muistia.
  const NIPPU_ENINTAAN = 3.5e9;      // zip-arkiston 4 Gt:n raja (ei Zip64-laajennusta)
  function kehitysLiput(data) {
    const zip = require('./zip');
    const tiedot = zip.lue(data, ['mittaus.json', 'tapahtumat.json', 'naytteet.json']);
    const json = n => { try { return tiedot[n] ? JSON.parse(tiedot[n].toString('utf8')) : null; } catch (e) { return null; } };
    const m = json('mittaus.json') || {}, tap = json('tapahtumat.json') || [], nay = json('naytteet.json') || [];
    const mit = m.mittaus || {}, tulos = mit.tulos || {}, meta = tulos.meta || {}, merk = meta.merkinnat || {};
    const pu = tulos.purku || {}, kap = tulos.kapasiteetti || {}, y = tulos.yhteenveto || {};
    const tekstit = (Array.isArray(tap) ? tap : []).map(e => String((e && e.teksti) || ''));
    const huomiot = (tulos.huomiot || []).map(String);
    let aukot = 0, aukotS = 0;
    for (let i = 1; i < nay.length; i++) {
      const dt = (nay[i] && nay[i].t) - (nay[i - 1] && nay[i - 1].t);
      if (dt > 20) { aukot++; aukotS += dt; }
    }
    const jaksot = Array.isArray(merk.ajojaksot) ? merk.ajojaksot : [];
    const lataus = !!(merk.ladattu_ajossa || merk.ladattu_valissa || jaksot.some(j => j && j.syy === 'lataus') ||
      tekstit.some(t => /^Akkua ladat/.test(t) && !/ennen ajon alkua/.test(t)));
    const kunnot = [pu.soh_pct, kap.soh_pct].filter(x => typeof x === 'number');
    const mahdoton = !!(pu.mahdoton || kap.mahdoton || kunnot.some(x => x > 110 || x < 40));
    const tarkkuus = !!(merk.keskeytetty_tarkkuus || huomiot.some(h => /tarkkuusvaatimus/.test(h)));
    const katkoja = Math.max(Number(merk.katkot_ajossa) || 0, tekstit.filter(t => /^Yhteys autoon (oli poikki|katkesi)/.test(t)).length);
    return {
      mittaustyyppi: mit.tyyppi || null, tila: mit.tila || null, ohjelman_versio: m.ohjelman_versio || tulos.versio || null,
      malli_id: (m.ajoneuvo || {}).malli_id || null, kunto_pct: typeof y.kunto_pct === 'number' ? Math.round(y.kunto_pct * 10) / 10 : null,
      kesto_h: typeof mit.kesto_s === 'number' ? Math.round(mit.kesto_s / 360) / 10 : null, osat: meta.osat || pu.osat || 1,
      ajojaksot: pu.jaksot || (jaksot.length ? jaksot.length + 1 : 1),
      lataus_ajossa: lataus, mahdoton_kapasiteetti: mahdoton, tarkkuus_ei_tayttynyt: tarkkuus,
      keskeytetty_tarkkuus: !!merk.keskeytetty_tarkkuus, katkoja, datan_aukkoja: aukot, aukot_min: Math.round(aukotS / 6) / 10,
      yhteysongelmat: katkoja >= 3 || tekstit.some(t => /katkeil/.test(t)),
    };
  }
  async function kehitysnippu(kohde) {
    const zip = require('./zip');
    const z = new zip.ZipVirta(kohde);
    const hakemisto = [];
    for (const r of kehitystiedostot()) {
      const polku = kehitystiedostonPolku(r.id);
      let data;
      try { data = polku && fs.readFileSync(polku); } catch (e) { data = null; }
      if (!data) continue;
      const rivi = { id: r.id, aika: r.aika, merkki: r.merkki || null, malli: r.malli || null, versio: r.versio || null, testi: !!r.testi };
      if (z.siirto + data.length > NIPPU_ENINTAAN) { hakemisto.push({ ...rivi, ohitettu: 'arkiston enimmäiskoko' }); continue; }
      try { Object.assign(rivi, kehitysLiput(data)); } catch (e) { rivi.virhe = String(e.message || e).slice(0, 200); }
      await z.lisaa('kehitystiedostot/kehitys-' + r.id + '.akveri', data, false);
      hakemisto.push(rivi);
    }
    const sarakkeet = ['id', 'aika', 'merkki', 'malli', 'malli_id', 'mittaustyyppi', 'tila', 'versio', 'ohjelman_versio', 'testi', 'kunto_pct',
      'kesto_h', 'osat', 'ajojaksot', 'lataus_ajossa', 'mahdoton_kapasiteetti', 'tarkkuus_ei_tayttynyt', 'keskeytetty_tarkkuus', 'katkoja',
      'datan_aukkoja', 'aukot_min', 'yhteysongelmat', 'virhe', 'ohitettu'];
    const csvArvo = v => { const t = v === null || v === undefined ? '' : String(v); return /[;"\n\r]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t; };
    const csv = '\ufeff' + [sarakkeet.join(';')].concat(hakemisto.map(r => sarakkeet.map(k => csvArvo(r[k])).join(';'))).join('\r\n') + '\r\n';
    await z.lisaa('hakemisto.csv', Buffer.from(csv, 'utf8'));
    await z.lisaa('hakemisto.json', Buffer.from(JSON.stringify(hakemisto, null, 1), 'utf8'));
    await z.lisaa('mittauskayrat.json', Buffer.from(JSON.stringify(kayrat()), 'utf8'));
    await z.lisaa('kokemukset.json', Buffer.from(JSON.stringify(kokemukset()), 'utf8'));
    await z.lisaa('LUEMINUT.txt', Buffer.from([
      'AKVERI – kehitysnippu ' + new Date(nyt()).toISOString().slice(0, 10),
      '',
      'kehitystiedostot/   Käyttäjien suostumuksella lähettämät mittaustiedostot ilman tunnisteita (.akveri).',
      'hakemisto.csv/json  Yksi rivi mittaustiedostoa kohden. Liput: lataus_ajossa (akkua ladattiin ajotestin aikana),',
      '                    mahdoton_kapasiteetti (kunto alle 40 % tai yli 110 %), tarkkuus_ei_tayttynyt,',
      '                    keskeytetty_tarkkuus (ajotesti päätettiin, koska tarkkuutta ei voinut saavuttaa),',
      '                    katkoja (yhteyskatkot ajotestin aikana), datan_aukkoja ja aukot_min (yli 20 s:n aukot näytteissä),',
      '                    yhteysongelmat (vähintään kolme katkoa tai katkeilusta kertova tapahtuma).',
      'mittauskayrat.json  Rekisteröityjen mittausten anonyymit aikasarjat.',
      'kokemukset.json     Jokainen käyttökerta ilman tunnisteita: mittausten lopputulokset, yhteydet ilman mittausta,',
      '                    automaattiset tunnistukset, tuntemattomien autojen kartoitukset (tila kartoitus: kyselyt ja',
      '                    näytevastaukset, ohjainlaitteet, käyttäjän antamat auton tiedot) ja väylän kartoitukset',
      '                    (tila vaylakartoitus). Rivillä on sovelluksen tili (tili), auton pseudonyymi tunniste (auto),',
      '                    aika minuutin tarkkuudella (aika), lukulaite ja yhteystapa.',
      '',
    ].join('\r\n'), 'utf8'));
    await z.lopeta();
    return hakemisto.length;
  }
  function kehitystiedostonPolku(id) {
    const r = kehitysRivit().rivit.find(x => x.id === id);
    return r ? path.join(KEHITYS_KANSIO, r.id + '.akveri') : null;
  }
  function poistaKehitystiedosto(id) {
    if (!poistaKehitys(r => r.id === id)) throw new Virhe('Tiedostoa ei löytynyt.', 404);
    return { ok: true };
  }

  // ------------------------------------------------------------ reititys
  // ---- Tietosuoja (tietosuojaseloste: oikeus saada pääsy tietoihin ja oikeus tietojen poistoon).
  // Samat toiminnot ovat sovelluksessa (asiakas itse) ja akveri.fi-hallinnassa (pyynnöstä).
  // Raportin tiedot: tarkistussivu näyttää sen jälkeen vain "tiedot on poistettu".
  function tyhjennaRaportti(x, syy) {
    poistaKehitys(r => r.tunnus === x.tunnus);
    x.raportti = null; x.tila = 'poistettu'; x.poistettu = new Date(nyt()).toISOString(); x.poistonSyy = syy;
    if (x.hyvityspyynto) { x.hyvityspyynto.syy = ''; x.hyvityspyynto.tiedot = ''; }
  }
  // Tilin poisto: tili lakkaa toimimasta, avoimet testiluvat perutaan ja hyvityspyyntöjen tekstit poistetaan.
  // raportit: true poistaa myös tilin rekisteröityjen raporttien tiedot. Krediittien kirjanpito ja ostot säilytetään
  // kirjanpitolain edellyttämän ajan (niissä on vain satunnainen tilitunnus).
  function poistaTiliTiedot(tiliId, { raportit = false, syy = 'Tili poistettu' } = {}) {
    let raportteja = 0;
    for (const x of Object.values(testit())) {
      if (x.tili !== tiliId) continue;
      if (x.hyvityspyynto) { x.hyvityspyynto.syy = ''; x.hyvityspyynto.tiedot = ''; }
      if (x.tila === 'varattu') { x.tila = 'peruttu'; x.peruttu = new Date(nyt()).toISOString(); x.perumisenSyy = syy; }
      if (raportit && x.raportti) { tyhjennaRaportti(x, syy); raportteja++; }
    }
    varasto.tallenna('testit');
    poistaKehitys(r => r.tili === tiliId);
    // Käyttökerrat (kehitysaineisto, 1.0.20): tilin tunnus, auton tunniste ja tarkka aika poistetaan, jolloin rivi on
    // jälleen nimetön (aika kuukauden tarkkuudella) eikä sitä voi yhdistää tiliin, autoon eikä henkilöön.
    let kayttokertoja = 0;
    for (const r of kokemukset()) {
      if (r.tili !== tiliId) continue;
      delete r.tili; delete r.auto; delete r.aika;
      if (r.kayttajan_tiedot) delete r.kayttajan_tiedot.lisatiedot;   // vapaa teksti voi sisältää henkilötietoja
      kayttokertoja++;
    }
    if (kayttokertoja) varasto.tallenna('kokemukset');
    const palautteita = poistaTilinPalautteet(tiliId);
    if (valvonta) valvonta.poistaTilinTapahtumat(tiliId);
    delete tilit()[tiliId];
    varasto.tallenna('tilit');
    return { ok: true, poistettu: tiliId, raportteja, palautteita, kayttokertoja };
  }
  // Kaikki tiliin liittyvät tiedot luettavassa muodossa (sovelluksen "Lataa tietoni" ja hallinnan vienti).
  function tilinTiedot(tiliId) {
    const t = tilit()[tiliId];
    if (!t) throw new Virhe('Tiliä ei löydy.', 404);
    return {
      muodostettu: new Date(nyt()).toISOString(),
      tili: { tunnus: t.id, luotu: t.luotu, saldo: varasto.saldo(t.id), testitili: !!t.testitili, suljettu: !!t.suljettu },
      kirjanpito: varasto.kirjanpito({ tili: t.id, raja: 100000 }).map(r => ({ aika: r.aika, muutos: r.muutos, syy: r.syy, viite: r.viite || '', selite: r.selite || '' })),
      ostot: Object.values(ostot()).filter(o => o.tili === t.id).map(o => ({ aika: o.aika, tuote: o.tuote, krediitit: o.krediitit, tila: o.tila, testiosto: !!o.testiosto })),
      testit: Object.values(testit()).filter(x => x.tili === t.id).map(x => ({
        tunnus: muotoileTunnus(x.tunnus), tila: x.tila, varattu: x.varattu, rekisteroity: x.rekisteroity || null,
        mittaustyyppi: x.mittaustyyppi || '', krediitit: x.krediitit ?? null,
        raportti: x.raportti ? { tyyppi: x.raportti.tyyppi, merkki: x.raportti.merkki, malli: x.raportti.malli,
          valmistenumero: x.raportti.vinAlku ? `${x.raportti.vinAlku}…${x.raportti.vinLoppu}` : '', mittarilukema: x.raportti.mittarilukema,
          kuntoPct: x.raportti.kuntoPct, kapasiteettiKwh: x.raportti.kapasiteettiKwh, suorittaja: x.raportti.suorittaja || '',
          raporttinumero: x.raportti.raporttinumero } : null,
        hyvityspyynto: x.hyvityspyynto ? { aika: x.hyvityspyynto.aika, tila: x.hyvityspyynto.tila, syy: x.hyvityspyynto.syy || '' } : null
      })),
      kayttokerrat: kokemukset().filter(r => r.tili === t.id).map(r => ({ aika: r.aika || '', kuukausi: r.kuukausi || '', tila: r.tila,
        mittaustyyppi: r.mittaustyyppi || '', merkki: r.merkki || '', malli: r.malli || '', vuosimalli: r.vuosimalli ?? null,
        valmistenumeron_alku: r.vin_alku || '', auton_tunniste: r.auto || '', lukulaite: r.sovitin || '', yhteystapa: r.yhteystapa || '',
        versio: r.versio || '', syy: r.syy || '', kartoituksen_tiedot: r.kayttajan_tiedot || null })),
      kehitystiedostot: kehitysRivit().rivit.filter(r => r.tili === t.id).map(r => ({ aika: new Date(r.aika).toISOString(),
        mittaus: muotoileTunnus(r.tunnus), mittaustyyppi: r.mittaustyyppi || '', koko: r.koko })),
      ongelmailmoitukset: ((varasto.get('palautteet') || {}).rivit || []).filter(r => r.tili === t.id).map(r => ({
        aika: new Date(r.aika).toISOString(), kuvaus: r.kuvaus, sahkoposti: r.sahkoposti || '', merkki: r.merkki || '', malli: r.malli || '',
        mittaustiedosto: !!r.liite, kuvakaappaus: !!r.kuva, kasitelty: !!r.kasitelty, vastaukset: r.vastaukset || [] })),
      tietoturvatapahtumat: valvonta ? valvonta.tilinTapahtumat(t.id) : []
    };
  }
  // Asiakkaan oma raportti pois tarkistuspalvelusta (vain oman tilin raportti)
  function poistaOmaRaportti(tili, body) {
    const x = testit()[normalisoiTunnus(body.tunnus || '')];
    if (!x || x.tili !== tili.id) throw new Virhe('Raporttia ei löydy tältä tililtä.', 404);
    if (!x.raportti) throw new Virhe('Raportin tietoja ei ole palvelussa.', 409);
    tyhjennaRaportti(x, 'Raportin omistajan pyyntö');
    varasto.tallenna('testit');
    return { ok: true, tila: x.tila };
  }

  async function kasittele(req, res, polku, kysely) {
    try {
      if (polku === '/api/v1/tila' && req.method === 'GET') return json(res, 200, { ok: true, palvelu: 'akveri', versio: env.AKVERI_VERSIO || '', ostot: google.kaytossa, rajapinta: 1, vahimmaisversio: vahimmaisversio(), uusinVersio: uusinVersio(), maksuton: maksutonJakso(), beta: betaVaihe(), varmistetutMallit: Array.isArray(asetukset().varmistetutMallit) ? asetukset().varmistetutMallit : [], varmistetutSovittimet: Array.isArray(asetukset().varmistetutSovittimet) ? asetukset().varmistetutSovittimet : [] });
      if (polku === '/api/v1/avain' && req.method === 'GET') return json(res, 200, { algoritmi: 'Ed25519', julkinen: avain.julkinen });
      if (polku === '/api/v1/tuotteet' && req.method === 'GET') return json(res, 200, { tuotteet: tuotteet().map(t => ({ tuote: t.tuote, krediitit: t.krediitit })), hinnat: hinnat() });
      const vm = /^\/api\/v1\/vahvistus\/([A-Za-z0-9-]{10,20})$/.exec(polku);
      if (vm && req.method === 'GET') return json(res, 200, vahvistus(req, vm[1], kysely.get('vin')));
      if (req.method !== 'POST' && polku !== '/api/v1/saldo') throw new Virhe('Tuntematon pyyntö.', 404);
      tarkistaVersio(req, polku);
      if (polku === '/api/v1/tili') return json(res, 200, luoTili(req));
      rajoita(req, 'api', 600, 3600000);
      const tili = tunnista(req);
      if (polku === '/api/v1/saldo' && req.method === 'GET') return json(res, 200, saldo(tili));
      if (polku === '/api/v1/palaute' || polku === '/api/v1/kehitystiedosto') rajoita(req, 'liitteet', 40, 86400000);
      if (polku === '/api/v1/palaute') return json(res, 200, lahetaPalaute(tili, await lueJson(req, 45 * 1024 * 1024)));
      if (polku === '/api/v1/kehitystiedosto') return json(res, 200, lahetaKehitystiedosto(tili, await lueJson(req, 40 * 1024 * 1024)));
      // Auton kartoitus (1.0.19) sisältää satoja vastausnäytteitä: suurempi raja kuin muilla kutsuilla
      if (polku === '/api/v1/kokemus') return json(res, 200, lisaaKokemus(tili, await lueJson(req, 2 * 1024 * 1024)));
      const body = await lueJson(req);
      if (polku === '/api/v1/osto') return json(res, 200, await osto(tili, body));
      if (polku === '/api/v1/testi/varaa') return json(res, 200, varaa(tili, body));
      if (polku === '/api/v1/testi/peru') return json(res, 200, peru(tili, body));
      if (polku === '/api/v1/testi/hyvityspyynto') return json(res, 200, hyvityspyynto(tili, body));
      if (polku === '/api/v1/testi/raportti') return json(res, 200, rekisteroi(tili, body));
      if (polku === '/api/v1/testi/poista-tiedot') return json(res, 200, poistaOmaRaportti(tili, body));
      if (polku === '/api/v1/tili/tiedot') return json(res, 200, tilinTiedot(tili.id));
      // Suostumuksen peruminen poistaa suostumuksella lähetetyt tiedostot. Beta-vaiheen tiedostot ovat osa beta-testausta, ja ne poistuvat tilin poiston yhteydessä.
      if (polku === '/api/v1/kehitystiedosto/poista') return json(res, 200, { ok: true, poistettu: poistaKehitys(r => r.tili === tili.id && !r.beta) });
      if (polku === '/api/v1/tili/poista') {
        if (body.vahvista !== true) throw new Virhe('Vahvista tilin poisto.');
        return json(res, 200, poistaTiliTiedot(tili.id, { raportit: body.raportit === true, syy: 'Tilin omistajan pyyntö' }));
      }
      throw new Virhe('Tuntematon pyyntö.', 404);
    } catch (e) {
      if (e instanceof Virhe) {
        const tyyppi = e.tapahtuma || (e.status === 429 ? 'rajoitus' : e.status === 404 && e.message === 'Tuntematon pyyntö.' ? 'tuntematon' : null);
        if (tyyppi) {
          // Lisätieto: kohteena ollut tili (väärä avain) tai virheen syy. Yleisviestejä ei toisteta.
          const yritetty = tyyppi === 'tunnistus' ? (/^AKVERI (T[0-9A-Z]{12})\./.exec(String(req.headers.authorization || '')) || [])[1] : '';
          const lisatieto = yritetty ? 'Yritetty tili: ' + yritetty : ['tunnistus', 'suljettu_tili', 'rajoitus', 'tuntematon'].includes(tyyppi) ? '' : e.message;
          kirjaaTapahtuma(tyyppi, { ip: ipOsoite(req, env), tili: req.akveriTili || '', polku, lisatieto });
        }
        return json(res, e.status, { virhe: e.message });
      }
      console.error('[api]', e && e.stack || e);
      return json(res, 502, { virhe: e && /Google/.test(e.message) ? e.message : 'Palvelinvirhe. Yritä hetken kuluttua uudelleen.' });
    }
  }

  // Googlessa perutut tai hyvitetyt ostot: krediitit vähennetään (saldo voi mennä miinukselle, jolloin uusia lupia ei saa).
  async function tarkistaPerutut() {
    if (!google.kaytossa) return 0;
    const a = asetukset();
    const alku = Number(a.perututTarkistettu) || (nyt() - 30 * 86400000);
    const lista = await google.perututOstot(alku - 86400000);
    let maara = 0;
    for (const v of lista) {
      const o = ostot()[tiiviste(v.ostotunnus)];
      if (!o || o.tila === 'peruttu') continue;
      o.tila = 'peruttu'; o.peruttu = new Date(v.aika || nyt()).toISOString();
      varasto.kirjaa({ tili: o.tili, muutos: -o.krediitit, syy: 'osto peruttu', viite: o.tilaus, selite: 'Google Play perui tai hyvitti oston' });
      if (varasto.saldo(o.tili) < 0) kirjaaTapahtuma('saldo_miinuksella', { tili: o.tili, lisatieto: `Saldo ${varasto.saldo(o.tili)}, peruttu ${o.tuote}` });
      maara++;
    }
    if (maara) varasto.tallenna('ostot');
    a.perututTarkistettu = nyt();
    varasto.tallenna('asetukset');
    return maara;
  }

  return { kasittele, kirjaaPalautteenVastaus, maksutonJakso, tarkistaPerutut, google, julkinenAvain: avain.julkinen, tuotteet, tyhjennaRaportti, poistaTiliTiedot, tilinTiedot, tilasto, kayrat, kokemukset, kehitystiedostot, kehitysnippu, kehitysLiput, kehitystiedostonPolku, poistaKehitystiedosto, palautteet, palautteenLiite, palautteenKuva, muokkaaPalautetta, siivoa };
}

module.exports = { luoSovellusRajapinta, MITTAUSTYYPIT, OLETUSHINTA, OLETUSHINNAT, muotoileTunnus, normalisoiTunnus, TUNNUS_RE, TILI_RE, OLETUSTUOTTEET, OLETUS_VAHIMMAISVERSIO, vertaaVersioita, VERSIO_RE };
