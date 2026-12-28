// valvonta.js — väärinkäytösten ja murtoyritysten tunnistus, ilmoitukset ja IP-osoitteiden esto.
//
// Palvelin kirjaa epäilyttävät tapahtumat (esim. väärät tunnukset, uudelleenkäytetty osto, raportin väärentämisyritys,
// tuntemattomien osoitteiden haravointi, hallinnan kirjautumisyritykset). Kun tapahtumatyypin raja ylittyy, omistajalle
// lähtee sähköposti-ilmoitus (enintään kerran kuudessa tunnissa samasta asiasta). Vakavissa toistuvissa yrityksissä
// osoite estetään automaattisesti tunniksi. Omistaja voi estää ja vapauttaa osoitteita hallinnassa (Tietoturva).
//
// Tietosuoja: tapahtumaan tallennetaan IP-osoite ja mahdollinen sovelluksen tilitunnus. Tapahtumat poistetaan
// automaattisesti 90 päivän kuluttua (siivoa). Hallinnan tunnetut kirjautumisosoitteet tallennetaan tiivisteinä.
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const net = require('net');

const MIN = 60000, H = 3600000, VRK = 86400000;
// peruste: mihin laskuri kohdistuu (ip, tili tai järjestelmä). kynnys tapahtumaa ikkunan aikana → ilmoitus.
// esto: { kynnys, ikkuna } → osoite estetään automaattisesti tunniksi (vain selvästi koneellinen yritys).
const TYYPIT = {
  tunnistus: { nimi: 'Sovelluksen tunnistus epäonnistui toistuvasti', taso: 'huomio', kynnys: 20, ikkuna: 10 * MIN, peruste: 'ip', esto: { kynnys: 200, ikkuna: 10 * MIN },
    ohje: 'Joku yrittää käyttää rajapintaa väärällä tai keksityllä tilitunnuksella. Yksittäinen sovellus ei tee tätä. Harkitse osoitteen estämistä.' },
  rajoitus: { nimi: 'Pyyntörajoitus ylittyi toistuvasti', taso: 'huomio', kynnys: 5, ikkuna: H, peruste: 'ip',
    ohje: 'Osoitteesta tulee poikkeuksellisen paljon pyyntöjä. Palvelin hylkää ylimääräiset pyynnöt automaattisesti.' },
  tuntematon: { nimi: 'Tuntemattomia rajapintapyyntöjä (haavoittuvuuksien haku)', taso: 'huomio', kynnys: 30, ikkuna: 10 * MIN, peruste: 'ip', esto: { kynnys: 150, ikkuna: 10 * MIN },
    ohje: 'Osoitteesta kokeillaan osoitteita, joita AKVERI ei käytä. Tyypillisesti automaattinen haavoittuvuusskanneri.' },
  suljettu_tili: { nimi: 'Suljetulla tilillä yritetään toimintoja', taso: 'huomio', kynnys: 5, ikkuna: H, peruste: 'tili',
    ohje: 'Suljettu tili yrittää edelleen käyttää palvelua.' },
  osto_toinen_tili: { nimi: 'Sama osto yritettiin hyvittää toiselle tilille', taso: 'vakava', kynnys: 1, ikkuna: VRK, peruste: 'tili',
    ohje: 'Ostotunnusta yritettiin käyttää uudelleen toisella tilillä. Tämä viittaa ostotietojen kopiointiin. Tarkista tili ja harkitse sen sulkemista.' },
  osto_hylatty: { nimi: 'Google Play ei vahvistanut ostoja', taso: 'huomio', kynnys: 3, ikkuna: H, peruste: 'tili',
    ohje: 'Tililtä lähetetään ostoja, joita Google Play ei tunnista maksetuiksi. Mahdollinen väärennetty osto.' },
  raportti_ristiriita: { nimi: 'Raporttia yritettiin vaihtaa tai rekisteröidä väärällä luvalla', taso: 'vakava', kynnys: 1, ikkuna: VRK, peruste: 'tili',
    ohje: 'Testiluvalle yritettiin rekisteröidä toinen mittaus, eri mittaustyyppi tai peruttu lupa. Tarkista tilin mittaukset.' },
  raportti_virheellinen: { nimi: 'Raportissa mahdottomia arvoja', taso: 'huomio', kynnys: 2, ikkuna: VRK, peruste: 'tili',
    ohje: 'Rekisteröitävässä raportissa on arvoja, joita sovellus ei tuota. Mahdollinen muokattu sovellus tai käsin tehty pyyntö.' },
  hyvityspyynnot: { nimi: 'Toistuvia hyvityspyyntöjä samalta tililtä', taso: 'huomio', kynnys: 3, ikkuna: 30 * VRK, peruste: 'tili',
    ohje: 'Tili pyytää hyvityksiä tavallista useammin. Tarkista pyynnöt ennen hyväksymistä.' },
  peruutukset: { nimi: 'Toistuvia testilupien peruutuksia', taso: 'huomio', kynnys: 5, ikkuna: 7 * VRK, peruste: 'tili',
    ohje: 'Tili peruu testilupia tavallista useammin. Tarkista, keskeytyvätkö mittaukset teknisen vian vuoksi.' },
  saldo_miinuksella: { nimi: 'Krediitit käytetty ja osto peruttu jälkikäteen', taso: 'vakava', kynnys: 1, ikkuna: VRK, peruste: 'tili',
    ohje: 'Google Play perui tai hyvitti oston, jonka krediitit oli jo käytetty, ja tilin saldo on miinuksella. Tili ei saa uusia lupia ennen kuin saldo on nolla tai yli.' },
  raportin_haku: { nimi: 'Raporttitunnusten arvailu tarkistussivulla', taso: 'huomio', kynnys: 30, ikkuna: 10 * MIN, peruste: 'ip', esto: { kynnys: 200, ikkuna: 10 * MIN },
    ohje: 'Osoitteesta haetaan paljon raportteja, joita ei ole olemassa.' },
  vin_arvailu: { nimi: 'Valmistenumeron arvailu tarkistussivulla', taso: 'huomio', kynnys: 10, ikkuna: H, peruste: 'ip',
    ohje: 'Osoitteesta kokeillaan useita valmistenumeroita samaan raporttiin.' },
  kirjautuminen: { nimi: 'Hallinnan kirjautuminen epäonnistui toistuvasti', taso: 'vakava', kynnys: 5, ikkuna: 15 * MIN, peruste: 'ip', esto: { kynnys: 20, ikkuna: H },
    ohje: 'Joku yrittää kirjautua hallintaan. Jos et yrittänyt itse, varmista että salasana on vahva eikä ole käytössä muualla.' },
  uusi_osoite: { nimi: 'Hallintaan kirjauduttiin uudesta osoitteesta', taso: 'huomio', kynnys: 1, ikkuna: VRK, peruste: 'kayttaja', aina: true,
    ohje: 'Jos et kirjautunut itse, vaihda salasana heti (Tunnus-välilehti) ja tarkista kaksivaiheisen tunnistuksen sovellus.' },
  alustus: { nimi: 'Hallinnan käyttöönottoa yritettiin väärällä alkutunnuksella', taso: 'vakava', kynnys: 2, ikkuna: H, peruste: 'ip', esto: { kynnys: 10, ikkuna: H },
    ohje: 'Joku yrittää luoda hallinnan tunnusta. Hallintatyökalu poistaa alkutunnuksen käytöstä, kun tunnus on luotu.' },
  kutsu: { nimi: 'Kutsulinkkejä arvaillaan', taso: 'huomio', kynnys: 10, ikkuna: H, peruste: 'ip',
    ohje: 'Osoitteesta kokeillaan kutsulinkkejä, jotka eivät ole voimassa.' },
  hallinta_estetty: { nimi: 'Hallintaa yritettiin avata sallittujen osoitteiden ulkopuolelta', taso: 'huomio', kynnys: 20, ikkuna: H, peruste: 'ip',
    ohje: 'Hallinta on rajattu sallittuihin IP-osoitteisiin. Yritykset muista osoitteista hylätään.' },
  levytila: { nimi: 'Liitteiden tallennustila täynnä', taso: 'vakava', kynnys: 1, ikkuna: VRK, peruste: 'jarjestelma',
    ohje: 'Ongelmailmoitusten ja kehitystiedostojen liitteet ovat saavuttaneet enimmäiskoon, joten uusia liitteitä ei oteta vastaan. Poista vanhoja liitteitä hallinnassa (Asiakkaat ja Kehitys) tai selvitä, lähettääkö joku liitteitä toistuvasti.' },
  node_paivitys: { nimi: 'Palvelimen Node.js tarvitsee tietoturvapäivityksen', taso: 'vakava', kynnys: 1, ikkuna: 7 * VRK, peruste: 'jarjestelma',
    ohje: 'Palvelimen Node.js-versioon on julkaistu tietoturvakorjaus tai version tuki on päättynyt. Asenna uusin tuettu Node.js palvelinkoneelle ja käynnistä AKVERI-palvelin uudelleen.' },
  node_tuki: { nimi: 'Palvelimen Node.js-version tuki päättyy pian', taso: 'huomio', kynnys: 1, ikkuna: 7 * VRK, peruste: 'jarjestelma', aina: true,
    ohje: 'Versio toimii ja saa tietoturvakorjauksia päättymispäivään asti. Sovi siirto uudempaan pitkäaikaistuettuun versioon hyvissä ajoin. Sama Node.js on käytössä kaikilla palvelinkoneen palveluilla, joten siirrä ne samalla kertaa.' },
  katko: { nimi: 'Palvelin oli poissa käytöstä', taso: 'huomio', kynnys: 1, ikkuna: VRK, peruste: 'jarjestelma', aina: true,
    ohje: 'Palvelin on taas käynnissä. Jos et käynnistänyt palvelinkonetta itse uudelleen, tarkista syy palvelimen lokista (Hallintatyökalu → AKVERI → Tarkista tila).' },
  kirjanpito: { nimi: 'Krediittien kirjanpitoa on muutettu palvelimen ulkopuolelta', taso: 'vakava', kynnys: 1, ikkuna: 7 * VRK, peruste: 'jarjestelma',
    ohje: 'Kirjanpidon tarkisteketju ei täsmää. Joku on muokannut palvelimen tiedostoja suoraan. Selvitä syy ja palauta tarvittaessa varmuuskopio.' }
};
const SAILYTYS = 90 * VRK;
const RIVEJA_ENINTAAN = 5000;
const UUSINTA = 6 * H;            // sama asia ilmoitetaan uudelleen aikaisintaan kuuden tunnin päästä
const POSTEJA_VRK = 30;           // ilmoituksia enintään vuorokaudessa (tulvan aikana ei täytetä postilaatikkoa)
const AUTOESTO = H;

function normalisoiIp(ip) {
  let a = String(ip || '').trim().toLowerCase();
  if (a.startsWith('::ffff:') && net.isIPv4(a.slice(7))) a = a.slice(7);
  return a;
}

// IPv6: yhdellä liittymällä on koko /64-verkko, joten laskurit ja estot koskevat verkkoa (osoitetta vaihtamalla ei pääse ohi).
function verkko(ip) {
  const a = normalisoiIp(ip);
  if (!net.isIPv6(a)) return a;
  const [alku, loppu = ''] = a.split('::');
  const v = alku ? alku.split(':') : [], l = loppu ? loppu.split(':') : [];
  const osat = a.includes('::') ? [...v, ...Array(8 - v.length - l.length).fill('0'), ...l] : v;
  return osat.slice(0, 4).map(x => (parseInt(x, 16) || 0).toString(16)).join(':') + '::/64';
}

function luoValvonta({ varasto, nyt = () => Date.now(), postitus, julkinenOsoite = () => '' }) {
  const d = () => {
    const x = varasto.get('tapahtumat');
    if (!Array.isArray(x.rivit)) x.rivit = [];
    if (!x.estot || typeof x.estot !== 'object') x.estot = {};
    if (!x.ilmoitetut || typeof x.ilmoitetut !== 'object') x.ilmoitetut = {};
    if (!x.tunnetut || typeof x.tunnetut !== 'object') x.tunnetut = {};
    if (!x.asetukset || typeof x.asetukset !== 'object') x.asetukset = {};
    return x;
  };
  const laskurit = new Map();   // "tyyppi|kohde" → aikaleimat (muistissa)
  let ajastin = null;
  let posteja = { paiva: '', maara: 0, rajaIlmoitettu: false };

  // Ylläpitokomento (yllapito.js vapauta-estot) voi muuttaa tiedostoa palvelimen ollessa käynnissä. Muutos huomataan,
  // kun estettyä osoitetta käytetään: tiedosto luetaan uudelleen, jos se on muuttunut palvelimen oman tallennuksen jälkeen.
  const tiedosto = path.join(varasto.kansio, 'tapahtumat.json');
  const muutettu = () => { try { return fs.statSync(tiedosto).mtimeMs; } catch (e) { return 0; } };
  let omaMuutos = muutettu();
  function tallenna() { varasto.tallenna('tapahtumat'); omaMuutos = muutettu(); }
  function tallennaHeti() { if (ajastin) { clearTimeout(ajastin); ajastin = null; } tallenna(); }
  // Tulvan aikana levylle kirjoitetaan enintään kerran viidessä sekunnissa.
  function tallennaPian() {
    if (ajastin) return;
    ajastin = setTimeout(() => { ajastin = null; try { tallenna(); } catch (e) { console.error('[valvonta]', e.message); } }, 5000);
    if (ajastin.unref) ajastin.unref();
  }

  const asetukset = () => ({ ilmoitukset: d().asetukset.ilmoitukset !== false, autoesto: d().asetukset.autoesto !== false });

  function estetty(ip) {
    let x = d().estot;
    let avain = [normalisoiIp(ip), verkko(ip)].find(k => x[k]);
    if (!avain) return false;
    if (muutettu() > omaMuutos + 1) {
      // Vain estot luetaan levyltä: muistissa olevat, vielä tallentamattomat tapahtumat säilyvät.
      try { const levy = JSON.parse(fs.readFileSync(tiedosto, 'utf8')); d().estot = levy && levy.estot && typeof levy.estot === 'object' ? levy.estot : {}; } catch (e) { console.error('[valvonta]', e.message); }
      omaMuutos = muutettu();
      x = d().estot;
      avain = [normalisoiIp(ip), verkko(ip)].find(k => x[k]);
      if (!avain) return false;
    }
    const e = x[avain];
    if (e.asti && Date.parse(e.asti) <= nyt()) { delete x[avain]; tallennaPian(); return false; }
    return true;
  }

  function esta(ip, { kesto = 24 * H, syy = '', tekija = 'omistaja' } = {}) {
    if (!net.isIP(normalisoiIp(ip))) throw new Error('Virheellinen IP-osoite.');
    const a = verkko(ip);
    d().estot[a] = { lisatty: new Date(nyt()).toISOString(), asti: kesto ? new Date(nyt() + kesto).toISOString() : null, syy: String(syy).slice(0, 200), tekija };
    tallennaHeti();
    return d().estot[a];
  }
  function vapauta(ip) { const x = d().estot; let ok = false; for (const k of [String(ip || '').trim(), normalisoiIp(ip), verkko(ip)]) if (x[k]) { delete x[k]; ok = true; } tallennaHeti(); return ok; }

  function postiraja() {
    const paiva = new Date(nyt()).toISOString().slice(0, 10);
    if (posteja.paiva !== paiva) posteja = { paiva, maara: 0, rajaIlmoitettu: false };
    if (posteja.maara < POSTEJA_VRK) { posteja.maara++; return 'ok'; }
    if (!posteja.rajaIlmoitettu) { posteja.rajaIlmoitettu = true; return 'raja'; }
    return 'ei';
  }

  function ilmoita(tyyppi, m, rivi, maara, esto) {
    if (!postitus || !asetukset().ilmoitukset || !postitus.kaytossa() || !((varasto.get('asetukset').posti || {}).vastaanottaja)) return false;
    const tila = postiraja();
    if (tila === 'ei') return false;
    if (tila === 'raja') {
      postitus.ilmoitaTaustalla('AKVERI: tietoturvailmoitusten vuorokausiraja täynnä',
        `Tänään on lähetetty ${POSTEJA_VRK} tietoturvailmoitusta. Uusia ilmoituksia ei lähetetä ennen huomista, mutta tapahtumat kirjataan edelleen.\n\nKatso tapahtumat: ${julkinenOsoite()}/hallinta → Tietoturva.\n`);
      return true;
    }
    const otsikko = (m.taso === 'vakava' ? 'AKVERI: TIETOTURVAHÄLYTYS – ' : 'AKVERI: tietoturvahuomio – ') + m.nimi;
    const rivit = [
      m.nimi + '.', '',
      `Aika: ${new Date(nyt()).toLocaleString('fi-FI', { timeZone: 'Europe/Helsinki' })}`,
      m.aina ? null : `Tapahtumia: ${maara} (${Math.round(m.ikkuna / MIN) >= 1440 ? Math.round(m.ikkuna / VRK) + ' vrk' : Math.round(m.ikkuna / MIN) >= 60 ? Math.round(m.ikkuna / H) + ' h' : Math.round(m.ikkuna / MIN) + ' min'} sisällä)`,
      rivi.ip ? `IP-osoite: ${rivi.ip}` : null,
      rivi.tili ? `Sovelluksen tili: ${rivi.tili}` : null,
      rivi.kayttaja ? `Hallinnan käyttäjä: ${rivi.kayttaja}` : null,
      rivi.polku ? `Pyyntö: ${rivi.polku}` : null,
      rivi.lisatieto ? `Lisätieto: ${rivi.lisatieto}` : null,
      esto ? `Osoite estettiin automaattisesti ${Math.round(AUTOESTO / MIN)} minuutiksi.` : null,
      '', m.ohje, '',
      `Tapahtumat ja osoitteiden esto: ${julkinenOsoite()}/hallinta → Tietoturva.`
    ].filter(x => x !== null);
    postitus.ilmoitaTaustalla(otsikko, rivit.join('\n') + '\n');
    return true;
  }

  // Kirjaa tapahtuman. tiedot: { ip, tili, kayttaja, polku, lisatieto }
  function kirjaa(tyyppi, tiedot = {}) {
    const m = TYYPIT[tyyppi];
    if (!m) return;
    try {
      const t = nyt();
      const ip = normalisoiIp(tiedot.ip);
      const rivi = { ip: ip || '', tili: tiedot.tili || '', kayttaja: tiedot.kayttaja || '', polku: String(tiedot.polku || '').slice(0, 120), lisatieto: String(tiedot.lisatieto || '').slice(0, 300) };
      const kohde = m.peruste === 'ip' ? verkko(rivi.ip) : m.peruste === 'tili' ? (rivi.tili || rivi.ip) : m.peruste === 'kayttaja' ? rivi.kayttaja : 'jarjestelma';
      const avain = tyyppi + '|' + kohde;
      const pisin = Math.max(m.ikkuna, m.esto ? m.esto.ikkuna : 0);
      const ajat = (laskurit.get(avain) || []).filter(x => t - x < pisin);
      ajat.push(t);
      if (ajat.length > 500) ajat.splice(0, ajat.length - 500);
      laskurit.set(avain, ajat);
      if (laskurit.size > 20000) laskurit.delete(laskurit.keys().next().value);
      const maara = ajat.filter(x => t - x < m.ikkuna).length;

      // Saman asian toistuvat tapahtumat kootaan yhdelle riville (tunnin sisällä)
      const x = d();
      let r = null;
      for (let i = x.rivit.length - 1; i >= 0 && i >= x.rivit.length - 200; i--) {
        const y = x.rivit[i];
        if (t - Date.parse(y.viimeksi) > H) break;
        if (y.tyyppi === tyyppi && y.ip === rivi.ip && y.tili === rivi.tili && y.kayttaja === rivi.kayttaja) { r = y; break; }
      }
      if (r) { r.maara++; r.viimeksi = new Date(t).toISOString(); if (rivi.lisatieto) r.lisatieto = rivi.lisatieto; if (rivi.polku) r.polku = rivi.polku; }
      else {
        r = { id: crypto.randomBytes(6).toString('hex'), tyyppi, taso: m.taso, aika: new Date(t).toISOString(), viimeksi: new Date(t).toISOString(), maara: 1, ...rivi };
        x.rivit.push(r);
        if (x.rivit.length > RIVEJA_ENINTAAN) x.rivit.splice(0, x.rivit.length - RIVEJA_ENINTAAN);
      }

      let esto = false;
      if (m.esto && rivi.ip && asetukset().autoesto && !estetty(rivi.ip) && ajat.filter(y => t - y < m.esto.ikkuna).length >= m.esto.kynnys) {
        x.estot[verkko(rivi.ip)] = { lisatty: new Date(t).toISOString(), asti: new Date(t + AUTOESTO).toISOString(), syy: 'Automaattinen: ' + m.nimi.toLowerCase(), tekija: 'automaattinen' };
        r.estetty = true;
        esto = true;
      }
      if (maara >= m.kynnys || esto) {
        const edellinen = Number(x.ilmoitetut[avain]) || 0;
        if (esto || t - edellinen >= UUSINTA) {
          x.ilmoitetut[avain] = t;
          if (ilmoita(tyyppi, m, rivi, maara, esto)) r.ilmoitettu = true;
        }
      }
      if (esto || m.taso === 'vakava') tallennaHeti(); else tallennaPian();
    } catch (e) { console.error('[valvonta]', e && e.message); }
  }

  // Hallintaan kirjautuminen: uusi osoite (tiivisteenä) → ilmoitus. Ensimmäinen kirjautuminen ei ilmoita.
  function kirjautui(kayttaja, ip) {
    const x = d();
    const tiiv = crypto.createHash('sha256').update('AKVERI-HALLINTA|' + normalisoiIp(ip)).digest('hex').slice(0, 32);
    const lista = Array.isArray(x.tunnetut[kayttaja]) ? x.tunnetut[kayttaja] : [];
    const uusi = !lista.includes(tiiv);
    if (uusi) {
      x.tunnetut[kayttaja] = [...lista, tiiv].slice(-20);
      if (lista.length) kirjaa('uusi_osoite', { ip, kayttaja });
      else tallennaHeti();
    }
    return uusi;
  }

  function siivoa() {
    const x = d();
    const ennen = x.rivit.length;
    x.rivit = x.rivit.filter(r => nyt() - Date.parse(r.viimeksi || r.aika) < SAILYTYS);
    let estoja = 0;
    for (const [ip, e] of Object.entries(x.estot)) if (e.asti && Date.parse(e.asti) <= nyt()) { delete x.estot[ip]; estoja++; }
    for (const [k, v] of Object.entries(x.ilmoitetut)) if (nyt() - Number(v) > 7 * VRK) delete x.ilmoitetut[k];
    const poistettu = ennen - x.rivit.length;
    if (poistettu || estoja) tallennaHeti();
    return poistettu;
  }

  function lista({ taso = '', kasittelemattomat = false } = {}) {
    const x = d();
    return {
      rivit: x.rivit.filter(r => (!taso || r.taso === taso) && (!kasittelemattomat || !r.kasitelty)).slice(-1000).reverse()
        .map(r => ({ ...r, nimi: (TYYPIT[r.tyyppi] || {}).nimi || r.tyyppi, ohje: (TYYPIT[r.tyyppi] || {}).ohje || '' })),
      estot: Object.entries(x.estot).filter(([, e]) => !e.asti || Date.parse(e.asti) > nyt()).map(([ip, e]) => ({ ip, ...e })),
      asetukset: asetukset()
    };
  }
  function merkitse(id, kasitelty) {
    const r = d().rivit.find(y => y.id === id);
    if (!r) return false;
    if (kasitelty) r.kasitelty = new Date(nyt()).toISOString(); else delete r.kasitelty;
    tallennaHeti();
    return true;
  }
  function merkitseKaikki() { let n = 0; for (const r of d().rivit) if (!r.kasitelty) { r.kasitelty = new Date(nyt()).toISOString(); n++; } tallennaHeti(); return n; }
  function asetaAsetukset({ ilmoitukset, autoesto }) {
    if (typeof ilmoitukset === 'boolean') d().asetukset.ilmoitukset = ilmoitukset;
    if (typeof autoesto === 'boolean') d().asetukset.autoesto = autoesto;
    tallennaHeti();
    return asetukset();
  }
  function yhteenveto() {
    const x = d();
    const vrk = x.rivit.filter(r => nyt() - Date.parse(r.viimeksi) < VRK);
    return { vakavat: x.rivit.filter(r => r.taso === 'vakava' && !r.kasitelty).length, kasittelemattomat: x.rivit.filter(r => !r.kasitelty).length, vrk: vrk.length, estot: lista().estot.length };
  }
  // Tilin tapahtumat (tietosuojapyyntö: tilin tiedot ja poisto)
  function tilinTapahtumat(tili) { return d().rivit.filter(r => r.tili === tili).map(r => ({ aika: r.aika, tapahtuma: (TYYPIT[r.tyyppi] || {}).nimi || r.tyyppi, maara: r.maara })); }
  function poistaTilinTapahtumat(tili) { const x = d(); const ennen = x.rivit.length; x.rivit = x.rivit.filter(r => r.tili !== tili); if (ennen !== x.rivit.length) tallennaHeti(); return ennen - x.rivit.length; }

  return { normalisoi: verkko, kirjaa, kirjautui, estetty, esta, vapauta, siivoa, lista, merkitse, merkitseKaikki, asetaAsetukset, yhteenveto, tilinTapahtumat, poistaTilinTapahtumat, tallennaHeti, TYYPIT };
}

module.exports = { luoValvonta, TYYPIT, normalisoiIp, verkko };
